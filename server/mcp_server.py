"""Metin Denetçisi MCP Sunucusu (FastMCP, stdio).

Çalıştırma (genelde ajan tarafından alt süreç olarak başlatılır):
    uv run python -m server.mcp_server
MCP Inspector ile elle test:
    uv run mcp dev server/mcp_server.py

UYARI: stdio taşımasında stdout MCP protokolüne aittir; buraya print() yazmayın,
loglar stderr'e gider.
"""

from __future__ import annotations

import logging
import os
import sys
from pathlib import Path

from dotenv import load_dotenv
from mcp.server.fastmcp import FastMCP
from mcp.server.fastmcp.exceptions import ToolError

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:  # `mcp dev server/mcp_server.py` ile de çalışsın
    sys.path.insert(0, str(ROOT))

from server.nlp import pii, readability, similarity  # noqa: E402
from server.nlp.text_utils import detect_language, placeholders_in  # noqa: E402
from server.store import DocumentStore  # noqa: E402

load_dotenv(ROOT / ".env")
logging.basicConfig(stream=sys.stderr, level=os.getenv("LOG_LEVEL", "WARNING"))

MAX_CHARS = int(os.getenv("MAX_TEXT_CHARS", "20000"))
CORPUS_DIR = Path(os.getenv("CORPUS_DIR", ROOT / "corpus"))
if not CORPUS_DIR.is_absolute():
    CORPUS_DIR = ROOT / CORPUS_DIR
SIMILARITY_THRESHOLD = float(os.getenv("SIMILARITY_THRESHOLD", "0.6"))

mcp = FastMCP("text-auditor")
store = DocumentStore(max_revisions=int(os.getenv("MAX_REVISIONS", "3")))


def _validate_text(text: str) -> str:
    if not text or not text.strip():
        raise ToolError("Text is empty. Ask the user to provide a text.")
    if len(text) > MAX_CHARS:
        raise ToolError(f"Text is too long ({len(text)} chars, limit {MAX_CHARS}).")
    return text


def _doc(doc_id: str):
    try:
        return store.get(doc_id)
    except KeyError as exc:
        raise ToolError(str(exc.args[0])) from exc


# ============================================================== araçlar
@mcp.tool()
def load_document(text: str = "", path: str = "") -> dict:
    """Register a text (or a .txt/.md file path) and get a doc_id for the other tools.

    Every other tool works on a doc_id, not raw text. Call this only when the user
    pastes a NEW text that has not been loaded yet. Returns doc_id, detected
    language (tr/en) and basic size information.
    """
    if path:
        p = Path(path).expanduser()
        if not p.is_absolute():
            p = ROOT / p
        if not p.is_file():
            raise ToolError(f"File not found: {path}")
        text = p.read_text(encoding="utf-8")
    text = _validate_text(text)
    lang = detect_language(text)
    doc = store.create(text, lang["language"], note=f"source={'file' if path else 'inline'}")
    return {"doc_id": doc.doc_id, "version": 1, **lang, "chars": len(text),
            "preview": text[:200] + ("..." if len(text) > 200 else "")}


@mcp.tool()
def analyze_readability_and_lexical(doc_id: str, target_level: str = "",
                                    target_score: float | None = None) -> dict:
    """Measure readability and lexical diversity of the CURRENT version of a document.

    Returns sentence/word counts, average sentence length, Type-Token Ratio (TTR),
    MATTR, readability score (Turkish: Ateşman formula, English: Flesch Reading Ease;
    higher = easier), level/grade label and the 3 longest sentences.
    Optional target_level: primary | middle_school | high_school | university
    (Turkish aliases: ilkokul, ortaokul, lise, üniversite) or a numeric target_score.
    With a target, the result has target.meets_target and target.gap: use these to
    decide whether another simplification round is needed.
    """
    doc = _doc(doc_id)
    try:
        result = readability.analyze(doc.current.text, doc.language, target_level or None, target_score)
    except ValueError as exc:
        raise ToolError(str(exc)) from exc
    doc.current.metrics["readability_score"] = result["readability_score"]
    if "target" in result:
        doc.current.metrics["meets_target"] = result["target"]["meets_target"]
    return {"doc_id": doc_id, "version": doc.current.number, **result}


@mcp.tool()
def detect_pii_entities(doc_id: str) -> dict:
    """Detect personal / sensitive data (PII) in the CURRENT version of a document.

    Uses validated regular expressions (EMAIL, PHONE, TCKN with checksum, IBAN with
    mod-97, CREDIT_CARD with Luhn, IP_ADDRESS), title/organization rules and, if
    installed, a BERT NER model (PERSON, ORGANIZATION, LOCATION).
    Already-masked placeholders like [PERSON_1] are ignored.
    If pii_found is false there is nothing to mask.
    """
    doc = _doc(doc_id)
    result = pii.detect(doc.current.text, doc.language)
    doc.current.metrics["pii_count"] = result["entity_count"]
    return {"doc_id": doc_id, "version": doc.current.number, **result}


@mcp.tool()
def mask_entities(doc_id: str, entity_types: list[str] | None = None) -> dict:
    """Anonymize detected PII by replacing it with numbered placeholders ([PERSON_1], [EMAIL_1]...).

    The server re-detects entities itself, so you only choose WHICH TYPES to mask.
    entity_types: subset of PERSON, ORGANIZATION, LOCATION, EMAIL, PHONE, TCKN, IBAN,
    CREDIT_CARD, IP_ADDRESS. Omit it to mask all types. Use it when the user wants to
    keep some types (e.g. "keep institution names" -> do not include ORGANIZATION).
    Creates a new document version and returns the masked text.
    """
    doc = _doc(doc_id)
    try:
        result = pii.mask(doc.current.text, doc.language, entity_types)
    except ValueError as exc:
        raise ToolError(str(exc)) from exc
    if result["masked_count"] == 0:
        return {"doc_id": doc_id, "version": doc.current.number, "changed": False, **result}
    v = store.add_version(doc_id, result["masked_text"], "mask",
                          note=f"masked {result['masked_by_type']}")
    return {"doc_id": doc_id, "version": v.number, "changed": True, **result}


@mcp.tool()
def check_corpus_similarity(doc_id: str, top_k: int = 3) -> dict:
    """Compare the CURRENT version of a document against the local reference corpus folder.

    Uses TF-IDF on character n-grams (robust to Turkish suffixes) and cosine similarity,
    at document level and sentence level. Returns max_sentence_similarity,
    exceeds_threshold and the most similar input sentences with their corpus passages.
    If exceeds_threshold is true, the flagged input sentences should be rewritten in
    original wording and the check repeated.
    """
    doc = _doc(doc_id)
    try:
        result = similarity.check(doc.current.text, doc.language, CORPUS_DIR,
                                  top_k=max(1, min(top_k, 10)), threshold=SIMILARITY_THRESHOLD)
    except (similarity.CorpusError, ValueError) as exc:
        raise ToolError(str(exc)) from exc
    doc.current.metrics["max_similarity"] = result["max_sentence_similarity"]
    return {"doc_id": doc_id, "version": doc.current.number, **result}


@mcp.tool()
def get_document(doc_id: str, version: int | None = None) -> dict:
    """Return the full text of a document version (default: current) and its version history.

    Call this before rewriting, so the rewrite starts from the latest (e.g. masked) text.
    The history shows every version with its operation and recorded scores.
    """
    doc = _doc(doc_id)
    if version is None:
        v = doc.current
    else:
        matches = [x for x in doc.versions if x.number == version]
        if not matches:
            raise ToolError(f"Version {version} does not exist (1..{doc.current.number}).")
        v = matches[0]
    return {"doc_id": doc_id, "language": doc.language, "version": v.number, "text": v.text,
            "revisions_used": doc.revisions_used, "max_revisions": store.max_revisions,
            "history": doc.history()}


@mcp.tool()
def submit_revision(doc_id: str, new_text: str, reason: str = "") -> dict:
    """Save YOUR rewritten text (simplified or paraphrased) as a new version of the document.

    The number of revisions is limited (see revisions_left). The response includes a
    placeholder_check: if placeholders like [PERSON_1] were lost or invented during the
    rewrite, fix the text. After submitting, re-run the relevant measurement tool to
    verify that the rewrite actually improved the score.
    """
    doc = _doc(doc_id)
    new_text = _validate_text(new_text)
    if " ".join(new_text.split()) == " ".join(doc.current.text.split()):
        raise ToolError("new_text is identical to the current version; no revision was used. "
                        "Change the text (e.g. split the longest sentences) before submitting.")
    had_pii = any(v.metrics.get("pii_count") or v.operation == "mask" for v in doc.versions)
    before = set(placeholders_in(doc.current.text))
    after = set(placeholders_in(new_text))
    try:
        v = store.add_version(doc_id, new_text, "revision", note=reason[:120])
    except RuntimeError as exc:
        raise ToolError(str(exc)) from exc
    return {
        "doc_id": doc_id, "version": v.number,
        "revisions_used": doc.revisions_used,
        "revisions_left": store.max_revisions - doc.revisions_used,
        "placeholder_check": {
            "ok": before == after,
            "lost": sorted(before - after),
            "unexpected": sorted(after - before),
        },
        "document_had_pii": had_pii,
    }


def main() -> None:
    mcp.run()  # varsayılan taşıma: stdio


if __name__ == "__main__":
    main()
