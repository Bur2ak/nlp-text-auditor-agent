"""NLP fonksiyonlarının birim testleri (LLM gerektirmez, hızlı).

    uv run pytest
"""

import os

os.environ["NER_ENABLED"] = "0"  # testlerde ağır modeller yüklenmesin

from pathlib import Path

import pytest

from server.nlp import pii, readability, similarity
from server.nlp.text_utils import detect_language, split_sentences
from server.store import DocumentStore

ROOT = Path(__file__).resolve().parent.parent
EX = ROOT / "examples"


# ------------------------------------------------------------ metin yardımcıları
def test_language_detection():
    assert detect_language((EX / "tr_pii_yok.txt").read_text(encoding="utf-8"))["language"] == "tr"
    assert detect_language((EX / "en_report.txt").read_text(encoding="utf-8"))["language"] == "en"


def test_sentence_split_keeps_abbreviations():
    assert split_sentences("Dr. Ayşe geldi. Prof. Dr. Ali de geldi! Sonra gittiler.") == [
        "Dr. Ayşe geldi.", "Prof. Dr. Ali de geldi!", "Sonra gittiler."]


# ------------------------------------------------------------ okunabilirlik
def test_turkish_syllables_equal_vowels():
    assert readability.count_syllables("okunabilirlik", "tr") == 6
    assert readability.count_syllables("İstanbul", "tr") == 3


def test_simpler_text_scores_higher():
    hard = (EX / "tr_pii_yok.txt").read_text(encoding="utf-8")
    easy = "Kent planı halkla yapılmalı. Halk karar sürecine katılmalı. Böylece itiraz azalır."
    assert readability.analyze(easy, "tr")["readability_score"] > \
        readability.analyze(hard, "tr")["readability_score"]


def test_target_level_and_aliases():
    r = readability.analyze("Kedi uyudu. Köpek koştu.", "tr", target_level="lise")
    assert r["target"]["level"] == "high_school" and r["target"]["meets_target"]
    with pytest.raises(ValueError):
        readability.analyze("Kedi uyudu.", "tr", target_level="anaokulu")


# ------------------------------------------------------------ PII
def test_validators():
    assert pii._valid_tckn("10000000146")
    assert not pii._valid_tckn("12345678901")
    assert pii._valid_luhn("4111 1111 1111 1111")
    assert pii._valid_iban("GB82 WEST 1234 5698 7654 32")


def test_detect_turkish_pii():
    found = pii.detect((EX / "tr_pii_akademik.txt").read_text(encoding="utf-8"), "tr")
    types = found["counts_by_type"]
    for t in ("EMAIL", "PHONE", "TCKN", "PERSON", "ORGANIZATION"):
        assert t in types, t


def test_no_pii_text():
    assert not pii.detect((EX / "tr_pii_yok.txt").read_text(encoding="utf-8"), "tr")["pii_found"]


def test_mask_selected_types_and_stable_numbering():
    text = "Mail: a@b.com, tekrar a@b.com. Kurum: Kuzey Anadolu Üniversitesi."
    out = pii.mask(text, "tr", ["EMAIL"])
    assert out["masked_text"].count("[EMAIL_1]") == 2       # aynı değer → aynı etiket
    assert "Üniversitesi" in out["masked_text"]               # seçilmeyen tür korunur
    assert out["skipped_types"] == ["ORGANIZATION"]
    assert not pii.detect(out["masked_text"], "tr")["counts_by_type"].get("EMAIL")


def test_mask_unknown_type():
    with pytest.raises(ValueError):
        pii.mask("x", "tr", ["FOO"])


# ------------------------------------------------------------ benzerlik
def test_copied_text_is_flagged():
    r = similarity.check((EX / "tr_benzer.txt").read_text(encoding="utf-8"), "tr", ROOT / "corpus")
    assert r["exceeds_threshold"] and r["flagged_sentence_count"] >= 2


def test_original_text_not_flagged():
    r = similarity.check((EX / "tr_pii_yok.txt").read_text(encoding="utf-8"), "tr", ROOT / "corpus")
    assert not r["exceeds_threshold"]


def test_empty_corpus(tmp_path):
    with pytest.raises(similarity.CorpusError):
        similarity.check("Bu bir deneme cümlesidir ve yeterince uzundur.", "tr", tmp_path)


# ------------------------------------------------------------ durum yönetimi
def test_revision_limit():
    store = DocumentStore(max_revisions=2)
    doc = store.create("metin", "tr")
    store.add_version(doc.doc_id, "a", "revision")
    store.add_version(doc.doc_id, "b", "revision")
    with pytest.raises(RuntimeError):
        store.add_version(doc.doc_id, "c", "revision")
    with pytest.raises(KeyError):
        store.get("doc_999")


# ------------------------------------------------------------ "Task Completed?" kontrolü
def test_unverified_revision_detection():
    from agent.state import AgentState, ToolCallRecord

    st = AgentState("x")
    st.record(ToolCallRecord(1, "submit_revision", {}, True, {"version": 2}, 0))
    assert st.unverified_revision() == 2
    st.record(ToolCallRecord(2, "analyze_readability_and_lexical", {}, True,
                             {"version": 2, "readability_score": 40.0}, 0))
    assert st.unverified_revision() is None


def test_hallucinated_tool_claim_detected():
    from agent.core import TextAuditorAgent
    from agent.state import AgentState, ToolCallRecord

    st = AgentState("x")
    st.record(ToolCallRecord(1, "detect_pii_entities", {}, True, {"version": 1, "entity_count": 3}, 0))
    names = {"detect_pii_entities", "mask_entities"}
    assert TextAuditorAgent._completion_problem(st, "mask_entities ile gizlendi", names)
    assert TextAuditorAgent._completion_problem(st, "detect_pii_entities 3 varlık buldu", names) is None


def test_unmet_target_with_revisions_left_blocks_finish():
    from agent.core import TextAuditorAgent
    from agent.state import AgentState, ToolCallRecord

    def run(request):
        st = AgentState(request)
        st.record(ToolCallRecord(1, "submit_revision", {}, True,
                                 {"version": 2, "revisions_left": 2}, 0))
        st.record(ToolCallRecord(2, "analyze_readability_and_lexical", {}, True,
                                 {"version": 2, "readability_score": 37.0,
                                  "target": {"meets_target": False}}, 0))
        return TextAuditorAgent._completion_problem(st, "bitti", set())

    assert "not met" in run("Bu metni lise düzeyine indir")
    assert run("Bu metin korpusa benziyor mu?") is None   # hedef istenmediyse zorlanmaz
