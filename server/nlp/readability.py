"""Okunabilirlik ve sözcüksel çeşitlilik ölçümleri.

- Türkçe: Ateşman (1997) formülü — Flesch Reading Ease'in Türkçe uyarlaması.
    skor = 198.825 − 40.175 × (hece/kelime) − 2.610 × (kelime/cümle)
  Türkçede her hecede tam bir ünlü olduğundan hece sayısı = ünlü sayısı.
- İngilizce: Flesch Reading Ease (1948).
    skor = 206.835 − 1.015 × (kelime/cümle) − 84.6 × (hece/kelime)
  İngilizce hece sayımı sezgisel (ünlü grupları + sessiz 'e' kuralı).
"""

from __future__ import annotations

import math
import re

from .text_utils import normalize_case, split_sentences, words

_TR_VOWELS = set("aeıioöuüâîû")

# (alt sınır, seviye, sınıf düzeyi) — yüksekten düşüğe
_LEVELS = {
    "tr": [  # Ateşman (1997)
        (90, "çok kolay", "4. sınıf"),
        (70, "kolay", "5-6. sınıf"),
        (50, "orta güçlükte", "7-8. sınıf"),
        (30, "zor", "9-10. sınıf (lise)"),
        (-math.inf, "çok zor", "lisans ve üstü"),
    ],
    "en": [  # Flesch (1948)
        (90, "very easy", "5th grade"),
        (80, "easy", "6th grade"),
        (70, "fairly easy", "7th grade"),
        (60, "standard", "8th-9th grade"),
        (50, "fairly difficult", "10th-12th grade (high school)"),
        (30, "difficult", "college"),
        (-math.inf, "very difficult", "college graduate"),
    ],
}

# Hedef seviye → ulaşılması gereken minimum skor
TARGET_LEVELS = {
    "tr": {"primary": 70, "middle_school": 50, "high_school": 30, "university": 0},
    "en": {"primary": 80, "middle_school": 70, "high_school": 50, "university": 30},
}
TARGET_ALIASES = {
    "ilkokul": "primary", "ortaokul": "middle_school", "lise": "high_school",
    "üniversite": "university", "universite": "university", "elementary": "primary",
    "middle": "middle_school", "high": "high_school", "highschool": "high_school",
    "college": "university",
}


def count_syllables(word: str, lang: str) -> int:
    if lang == "tr":
        return max(1, sum(ch in _TR_VOWELS for ch in normalize_case(word, "tr")))
    w = re.sub(r"[^a-z]", "", word.lower())
    if len(w) <= 3:
        return 1
    w = re.sub(r"(?:[^laeiouy]es|ed|[^laeiouy]e)$", "", w)
    w = re.sub(r"^y", "", w)
    return max(1, len(re.findall(r"[aeiouy]{1,2}", w)))


def _level(score: float, lang: str) -> tuple[str, str]:
    for lower, label, grade in _LEVELS[lang]:
        if score >= lower:
            return label, grade
    raise AssertionError("unreachable")


def resolve_target(target_level: str | None, lang: str) -> tuple[str, float] | None:
    if not target_level:
        return None
    key = TARGET_ALIASES.get(target_level.strip().lower(), target_level.strip().lower())
    if key not in TARGET_LEVELS[lang]:
        allowed = sorted(TARGET_LEVELS[lang]) + sorted(TARGET_ALIASES)
        raise ValueError(f"Unknown target_level '{target_level}'. Allowed: {', '.join(allowed)}")
    return key, TARGET_LEVELS[lang][key]


def _mattr(tokens: list[str], window: int = 50) -> float:
    """Moving-Average TTR: TTR'nin metin uzunluğuna duyarlılığını azaltır."""
    if len(tokens) <= window:
        return len(set(tokens)) / len(tokens)
    ratios = [len(set(tokens[i : i + window])) / window for i in range(len(tokens) - window + 1)]
    return sum(ratios) / len(ratios)


def analyze(text: str, lang: str, target_level: str | None = None,
            target_score: float | None = None) -> dict:
    sentences = split_sentences(text)
    tokens = words(text)
    if not sentences or not tokens:
        raise ValueError("Text contains no analyzable words.")

    syllables = sum(count_syllables(t, lang) for t in tokens)
    wps = len(tokens) / len(sentences)          # kelime / cümle
    spw = syllables / len(tokens)               # hece / kelime
    if lang == "tr":
        score, formula = 198.825 - 40.175 * spw - 2.610 * wps, "Ateşman (1997)"
    else:
        score, formula = 206.835 - 1.015 * wps - 84.6 * spw, "Flesch Reading Ease (1948)"
    label, grade = _level(score, lang)

    lowered = [normalize_case(t, lang) for t in tokens]
    longest = sorted(sentences, key=lambda s: len(words(s)), reverse=True)[:3]

    result = {
        "language": lang,
        "sentence_count": len(sentences),
        "word_count": len(tokens),
        "avg_sentence_length": round(wps, 2),
        "avg_syllables_per_word": round(spw, 2),
        "type_token_ratio": round(len(set(lowered)) / len(lowered), 3),
        "mattr": round(_mattr(lowered), 3),
        "readability_formula": formula,
        "readability_score": round(score, 1),
        "level": label,
        "grade": grade,
        "longest_sentences": [
            {"words": len(words(s)), "text": s if len(s) <= 180 else s[:177] + "..."}
            for s in longest
        ],
    }

    target = None
    if target_score is not None:
        target = ("custom", float(target_score))
    else:
        target = resolve_target(target_level, lang)
    if target:
        name, minimum = target
        result["target"] = {
            "level": name,
            "min_score": minimum,
            "meets_target": score >= minimum,
            "gap": round(max(0.0, minimum - score), 1),
        }
    return result
