"""Ortak metin işleme yardımcıları: dil algılama, cümle bölme, kelime ayırma.

Bilinçli olarak harici NLP kütüphanesi kullanılmıyor: her adım raporda ve
sunumda açıklanabilsin diye kurallar açıkça yazıldı.
"""

from __future__ import annotations

import re

# mask_entities aracının ürettiği yer tutucular: [PERSON_1], [EMAIL_2] ...
PLACEHOLDER_RE = re.compile(
    r"\[(?:PERSON|ORGANIZATION|LOCATION|EMAIL|PHONE|TCKN|IBAN|CREDIT_CARD|IP_ADDRESS)(?:_\d+)?\]"
)

# Harf dizisi + isteğe bağlı kesme işaretli ek (Ankara'da, Ahmet’in, don't)
WORD_RE = re.compile(r"[^\W\d_]+(?:['’][^\W\d_]+)*", re.UNICODE)

_SENT_SPLIT_RE = re.compile(r"(?<=[.!?…])\s+(?=[\"“'(\[]?[A-ZÇĞİÖŞÜ0-9])")
_PARAGRAPH_RE = re.compile(r"\n\s*\n|\n(?=\s*[-•*]\s)")

_ABBREVIATIONS = {
    # Türkçe
    "dr", "prof", "doç", "doc", "av", "yrd", "öğr", "gör", "arş", "vb", "vs",
    "örn", "bkz", "sn", "no", "tel", "st", "cad", "sok", "mah", "şti", "ltd",
    # İngilizce
    "mr", "mrs", "ms", "jr", "sr", "etc", "e.g", "i.e", "vs", "inc", "fig", "approx",
}

_TR_STOPWORDS = {
    "ve", "bir", "bu", "da", "de", "ile", "için", "olarak", "çok", "daha", "ne",
    "gibi", "olan", "ama", "şu", "ki", "mi", "ya", "her", "en", "kadar", "sonra",
    "göre", "veya", "ise", "değil", "olan", "bu", "üzerinde", "arasında", "tarafından",
}
_EN_STOPWORDS = {
    "the", "and", "of", "to", "a", "in", "is", "that", "for", "it", "with", "as",
    "was", "on", "are", "be", "this", "by", "an", "or", "from", "at", "which",
    "have", "not", "were", "has", "their", "can", "will",
}
_TR_CHARS = set("çğıöşüÇĞİÖŞÜ")

SUPPORTED_LANGUAGES = ("tr", "en")


def normalize_case(text: str, lang: str) -> str:
    """Dile duyarlı küçük harfe çevirme (Türkçede I→ı, İ→i)."""
    if lang == "tr":
        text = text.replace("I", "ı").replace("İ", "i")
    return text.lower()


def detect_language(text: str) -> dict:
    """Durak kelimeleri + Türkçeye özgü harflerle basit dil tespiti.

    Döndürür: {"language": "tr"|"en", "confidence": 0..1}
    """
    tokens = [t.lower() for t in WORD_RE.findall(text)]
    if not tokens:
        return {"language": "tr", "confidence": 0.0}
    tr_score = sum(t in _TR_STOPWORDS for t in tokens)
    tr_score += sum(any(c in _TR_CHARS for c in t) for t in tokens)
    en_score = sum(t in _EN_STOPWORDS for t in tokens)
    total = tr_score + en_score
    if total == 0:
        return {"language": "tr", "confidence": 0.0}
    lang = "tr" if tr_score >= en_score else "en"
    return {"language": lang, "confidence": round(max(tr_score, en_score) / total, 2)}


def _ends_with_abbreviation(chunk: str) -> bool:
    m = re.search(r"(\w+(?:\.\w+)?)\.$", chunk)
    if not m:
        return False
    word = m.group(1).lower()
    return word in _ABBREVIATIONS or len(word) == 1


def split_sentences(text: str) -> list[str]:
    """Paragraflara, sonra noktalama + büyük harf sınırından cümlelere böler.

    "Dr. Ayşe" gibi kısaltmalar yanlışlıkla bölünmesin diye parçalar birleştirilir.
    Noktalama işaretiyle bitmeyen satırlar (başlıklar) ayrı cümle sayılır.
    """
    sentences: list[str] = []
    for paragraph in _PARAGRAPH_RE.split(text.strip()):
        paragraph = " ".join(paragraph.split())
        if not paragraph:
            continue
        merged: list[str] = []
        for part in _SENT_SPLIT_RE.split(paragraph):
            part = part.strip()
            if not part:
                continue
            if merged and _ends_with_abbreviation(merged[-1]):
                merged[-1] = f"{merged[-1]} {part}"
            else:
                merged.append(part)
        sentences.extend(merged)
    return sentences


def words(text: str) -> list[str]:
    """Kelime listesi. Yer tutucular tek heceli tek kelime ("X") sayılır."""
    return WORD_RE.findall(PLACEHOLDER_RE.sub(" X ", text))


def placeholders_in(text: str) -> list[str]:
    return PLACEHOLDER_RE.findall(text)
