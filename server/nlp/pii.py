"""Kişisel veri (PII) tespiti ve maskeleme.

Üç katman, birbirini tamamlar:
1. Düzenli ifadeler + doğrulama algoritmaları (yanlış pozitifi azaltır):
   EMAIL, PHONE, TCKN (kontrol haneleri), IBAN (mod-97), CREDIT_CARD (Luhn), IP_ADDRESS
2. Kural tabanlı varlıklar: unvan kalıpları ("Dr. X", "Ayşe Hanım") → PERSON,
   kurum ekleri ("... Üniversitesi", "... A.Ş.") → ORGANIZATION
3. (İsteğe bağlı) BERT NER: TR için savasy/bert-base-turkish-ner-cased,
   EN için dslim/bert-base-NER. `uv sync --extra ner` ile kurulur,
   NER_ENABLED=0 ile kapatılabilir. Kurulu değilse 1+2 yine çalışır.
"""

from __future__ import annotations

import logging
import os
import re
from collections import Counter
from dataclasses import asdict, dataclass

from .text_utils import PLACEHOLDER_RE

log = logging.getLogger(__name__)

ENTITY_TYPES = (
    "PERSON", "ORGANIZATION", "LOCATION",
    "EMAIL", "PHONE", "TCKN", "IBAN", "CREDIT_CARD", "IP_ADDRESS",
)
# Çakışmada hangi tür kazanır (küçük = öncelikli). Doğrulanmış regex > NER.
_PRIORITY = {t: i for i, t in enumerate(
    ["EMAIL", "IBAN", "CREDIT_CARD", "TCKN", "PHONE", "IP_ADDRESS",
     "PERSON", "ORGANIZATION", "LOCATION"])}


@dataclass
class Entity:
    type: str
    text: str
    start: int
    end: int
    method: str          # regex | rule | ner
    score: float = 1.0


# ---------------------------------------------------------------- doğrulayıcılar
def _valid_tckn(s: str) -> bool:
    d = [int(c) for c in s]
    if len(d) != 11 or d[0] == 0:
        return False
    d10 = ((d[0] + d[2] + d[4] + d[6] + d[8]) * 7 - (d[1] + d[3] + d[5] + d[7])) % 10
    return d10 == d[9] and sum(d[:10]) % 10 == d[10]


def _valid_luhn(s: str) -> bool:
    digits = [int(c) for c in re.sub(r"\D", "", s)]
    if not 13 <= len(digits) <= 19:
        return False
    total = 0
    for i, n in enumerate(reversed(digits)):
        if i % 2:
            n *= 2
            n -= 9 if n > 9 else 0
        total += n
    return total % 10 == 0


def _valid_iban(s: str) -> bool:
    s = re.sub(r"\s", "", s).upper()
    if not 15 <= len(s) <= 34:
        return False
    rearranged = s[4:] + s[:4]
    numeric = "".join(str(int(c, 36)) for c in rearranged)
    return int(numeric) % 97 == 1


def _valid_phone(s: str) -> bool:
    return 10 <= len(re.sub(r"\D", "", s)) <= 15


def _valid_ip(s: str) -> bool:
    return all(0 <= int(p) <= 255 for p in s.split("."))


# ---------------------------------------------------------------- regex katmanı
_UPPER = "A-ZÇĞİÖŞÜ"
_LOWER = "a-zçğıöşü"
_NAME = rf"[{_UPPER}][{_LOWER}]+"

_REGEX_RULES: list[tuple[str, re.Pattern, object]] = [
    ("EMAIL", re.compile(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+"), None),
    ("IBAN", re.compile(r"\b[A-Z]{2}\d{2}(?:\s?[A-Z0-9]{4}){2,7}(?:\s?[A-Z0-9]{1,4})?\b"), _valid_iban),
    ("CREDIT_CARD", re.compile(r"(?<!\d)(?:\d[ -]?){12,18}\d(?!\d)"), _valid_luhn),
    ("TCKN", re.compile(r"(?<!\d)[1-9]\d{10}(?!\d)"), _valid_tckn),
    ("PHONE", re.compile(
        r"(?<![\w+])(?:\+\d{1,3}[\s.-]?)?(?:\(?0?\d{3}\)?[\s.-]?)\d{3}[\s.-]?\d{2}[\s.-]?\d{2}(?!\d)"),
        _valid_phone),
    # Uluslararası serbest biçim: +44 20 7946 0000, +1 (555) 010-9999
    ("PHONE", re.compile(r"(?<![\w+])\+\d{1,3}(?:[\s.-]?\(?\d{2,4}\)?){2,5}(?!\d)"), _valid_phone),
    ("IP_ADDRESS", re.compile(r"(?<![\d.])(?:\d{1,3}\.){3}\d{1,3}(?![\d.])"), _valid_ip),
]

_PERSON_RULES = [
    # Unvan + 1-3 büyük harfle başlayan kelime → yalnızca isim kısmı maskelenir
    re.compile(
        rf"(?:\b(?:Prof|Doç|Dr|Av|Öğr\.\s?Gör|Arş\.\s?Gör|Mr|Mrs|Ms)\.|\b(?:Sayın|Bay|Bayan))\s+"
        rf"(?P<name>{_NAME}(?:\s+{_NAME}){{0,2}})"),
    re.compile(rf"\b(?P<name>{_NAME}(?:\s+{_NAME})?)\s+(?:Hanım|Bey)\b"),
]
_ORG_RULE = re.compile(
    rf"(?P<name>(?:[{_UPPER}][\w&.-]*\s+){{1,5}}"
    r"(?:Üniversitesi|Bakanlığı|Hastanesi|Belediyesi|Holding|Vakfı|Derneği|Enstitüsü|Kurumu|"
    r"A\.Ş\.|Ltd\.(?:\s?Şti\.)?|University|Institute|Hospital|Inc\.|Corporation|Ltd\.))")


def _regex_entities(text: str) -> list[Entity]:
    found: list[Entity] = []
    for etype, pattern, validator in _REGEX_RULES:
        for m in pattern.finditer(text):
            if validator is None or validator(m.group()):
                found.append(Entity(etype, m.group(), m.start(), m.end(), "regex"))
    for pattern in _PERSON_RULES:
        for m in pattern.finditer(text):
            found.append(Entity("PERSON", m.group("name"), m.start("name"), m.end("name"), "rule", 0.9))
    for m in _ORG_RULE.finditer(text):
        found.append(Entity("ORGANIZATION", m.group("name"), m.start("name"), m.end("name"), "rule", 0.9))
    return found


# ---------------------------------------------------------------- NER katmanı
_NER_MODELS = {
    "tr": os.getenv("NER_MODEL_TR", "savasy/bert-base-turkish-ner-cased"),
    "en": os.getenv("NER_MODEL_EN", "dslim/bert-base-NER"),
}
_LABEL_MAP = {"PER": "PERSON", "PERSON": "PERSON", "ORG": "ORGANIZATION",
              "ORGANIZATION": "ORGANIZATION", "LOC": "LOCATION", "LOCATION": "LOCATION"}
_pipelines: dict[str, object] = {}


def ner_enabled() -> bool:
    return os.getenv("NER_ENABLED", "1").lower() not in ("0", "false", "no")


def _get_pipeline(lang: str):
    if lang in _pipelines:
        return _pipelines[lang]
    pipe = None
    try:
        from transformers import pipeline  # ağır import: yalnızca gerekince
        pipe = pipeline("token-classification", model=_NER_MODELS[lang],
                        aggregation_strategy="simple")
    except ImportError:
        log.warning("transformers yüklü değil; NER kapalı (uv sync --extra ner).")
    except Exception as exc:  # model indirilemedi vb.
        log.warning("NER modeli yüklenemedi (%s): %s", _NER_MODELS[lang], exc)
    _pipelines[lang] = pipe
    return pipe


def ner_available(lang: str) -> bool:
    return ner_enabled() and _get_pipeline(lang) is not None


def _ner_entities(text: str, lang: str, min_score: float = 0.7) -> list[Entity]:
    pipe = _get_pipeline(lang) if ner_enabled() else None
    if pipe is None:
        return []
    found: list[Entity] = []
    # BERT 512 token sınırı: cümle benzeri parçalar halinde, ofsetleri koruyarak
    for chunk in re.finditer(r"[^\n.!?]+[.!?]*", text):
        if not chunk.group().strip():
            continue
        for ent in pipe(chunk.group()):
            etype = _LABEL_MAP.get(ent["entity_group"])
            if etype is None or ent["score"] < min_score:
                continue
            start, end = chunk.start() + ent["start"], chunk.start() + ent["end"]
            found.append(Entity(etype, text[start:end], start, end, "ner", round(float(ent["score"]), 3)))
    return found


# ---------------------------------------------------------------- ana API
def _resolve_overlaps(cands: list[Entity], protected: list[tuple[int, int]]) -> list[Entity]:
    accepted: list[Entity] = []
    taken = list(protected)
    for e in sorted(cands, key=lambda e: (_PRIORITY[e.type], -(e.end - e.start), -e.score)):
        if any(e.start < b and a < e.end for a, b in taken):
            continue
        accepted.append(e)
        taken.append((e.start, e.end))
    return sorted(accepted, key=lambda e: e.start)


def detect(text: str, lang: str) -> dict:
    # Daha önce maskelenmiş yer tutucular PII sayılmaz ve NER'e takılmaz.
    protected = [(m.start(), m.end()) for m in PLACEHOLDER_RE.finditer(text)]
    entities = _resolve_overlaps(_regex_entities(text) + _ner_entities(text, lang), protected)
    return {
        "pii_found": bool(entities),
        "entity_count": len(entities),
        "counts_by_type": dict(Counter(e.type for e in entities)),
        "entities": [asdict(e) for e in entities],
        "already_masked_placeholders": len(protected),
        "ner_model_used": ner_available(lang),
    }


def mask(text: str, lang: str, entity_types: list[str] | None = None) -> dict:
    """Varlıkları numaralı yer tutucularla değiştirir: aynı değer → aynı etiket.

    Not: Varlık listesi LLM'den alınmaz, sunucu metni yeniden tarar. Böylece
    LLM ofsetleri bozamaz ya da var olmayan bir varlık uyduramaz.
    """
    if entity_types:
        unknown = sorted(set(entity_types) - set(ENTITY_TYPES))
        if unknown:
            raise ValueError(f"Unknown entity types {unknown}. Allowed: {list(ENTITY_TYPES)}")
    all_entities = [Entity(**e) for e in detect(text, lang)["entities"]]
    selected = [e for e in all_entities if not entity_types or e.type in entity_types]

    # Numara sayaçları metinde zaten var olan yer tutuculardan devam eder
    counters: Counter = Counter()
    for ph in PLACEHOLDER_RE.findall(text):
        m = re.match(r"\[([A-Z_]+?)_(\d+)\]", ph)
        if m:
            counters[m.group(1)] = max(counters[m.group(1)], int(m.group(2)))

    labels: dict[tuple[str, str], str] = {}
    for e in selected:
        key = (e.type, " ".join(e.text.lower().split()))
        if key not in labels:
            counters[e.type] += 1
            labels[key] = f"[{e.type}_{counters[e.type]}]"

    masked = text
    for e in sorted(selected, key=lambda e: e.start, reverse=True):
        masked = masked[: e.start] + labels[(e.type, " ".join(e.text.lower().split()))] + masked[e.end :]

    return {
        "masked_text": masked,
        "masked_count": len(selected),
        "masked_by_type": dict(Counter(e.type for e in selected)),
        "placeholders": sorted(set(labels.values())),
        "skipped_types": sorted({e.type for e in all_entities} - {e.type for e in selected}),
    }
