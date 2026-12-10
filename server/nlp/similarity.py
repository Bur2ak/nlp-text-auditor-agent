"""Yerel korpusa karşı TF-IDF kosinüs benzerliği.

Neden karakter n-gram (char_wb, 3-5)? Türkçe eklemeli bir dil: "üniversite",
"üniversitesinde", "üniversitelerdeki" kelime düzeyinde farklı token'lardır,
ama ortak karakter n-gram'ları çoktur. Karakter n-gram'lar hem TR hem EN için
kök/ek değişimine dayanıklı bir benzerlik verir.

İki düzeyde ölçüm yapılır:
- Doküman düzeyi: tüm metin ↔ her korpus dosyası
- Cümle düzeyi: her girdi cümlesi ↔ korpustaki her cümle (kopyalanmış pasajları bulur)
"""

from __future__ import annotations

from pathlib import Path

from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity

from .text_utils import detect_language, normalize_case, split_sentences, words

CORPUS_EXTENSIONS = {".txt", ".md"}
MIN_SENTENCE_WORDS = 5


class CorpusError(RuntimeError):
    pass


def load_corpus(corpus_dir: str | Path) -> dict[str, str]:
    path = Path(corpus_dir)
    if not path.is_dir():
        raise CorpusError(f"Corpus directory not found: {path}")
    docs = {
        f.name: f.read_text(encoding="utf-8")
        for f in sorted(path.rglob("*"))
        if f.suffix.lower() in CORPUS_EXTENSIONS and f.is_file()
    }
    docs = {k: v for k, v in docs.items() if v.strip()}
    if not docs:
        raise CorpusError(f"Corpus directory is empty: {path}")
    return docs


def check(text: str, lang: str, corpus_dir: str | Path, top_k: int = 3,
          threshold: float = 0.6) -> dict:
    docs = load_corpus(corpus_dir)

    corpus_sents: list[tuple[str, str]] = [
        (name, s) for name, body in docs.items() for s in split_sentences(body)
        if len(words(s)) >= MIN_SENTENCE_WORDS
    ]
    query_sents = [s for s in split_sentences(text) if len(words(s)) >= MIN_SENTENCE_WORDS]
    if not query_sents:
        raise ValueError(f"Text has no sentence with at least {MIN_SENTENCE_WORDS} words to compare.")

    def prep(s: str) -> str:
        return normalize_case(s, detect_language(s)["language"])

    vec = TfidfVectorizer(analyzer="char_wb", ngram_range=(3, 5), sublinear_tf=True,
                          preprocessor=prep)
    vec.fit([s for _, s in corpus_sents] + query_sents + list(docs.values()) + [text])

    # Doküman düzeyi
    doc_sims = cosine_similarity(vec.transform([text]), vec.transform(list(docs.values())))[0]
    doc_scores = sorted(zip(docs.keys(), doc_sims), key=lambda x: -x[1])

    # Cümle düzeyi
    matches = []
    if corpus_sents:
        sims = cosine_similarity(vec.transform(query_sents), vec.transform([s for _, s in corpus_sents]))
        for qi, q in enumerate(query_sents):
            ci = int(sims[qi].argmax())
            matches.append({
                "input_sentence": q,
                "corpus_source": corpus_sents[ci][0],
                "corpus_passage": corpus_sents[ci][1],
                "similarity": round(float(sims[qi, ci]), 3),
            })
    matches.sort(key=lambda m: -m["similarity"])
    flagged = [m for m in matches if m["similarity"] >= threshold]
    max_sim = matches[0]["similarity"] if matches else 0.0

    return {
        "corpus_documents": len(docs),
        "corpus_sentences": len(corpus_sents),
        "threshold": threshold,
        "max_sentence_similarity": max_sim,
        "exceeds_threshold": max_sim >= threshold,
        "flagged_sentence_count": len(flagged),
        "flagged_ratio": round(len(flagged) / len(query_sents), 2),
        "most_similar_documents": [
            {"source": n, "similarity": round(float(s), 3)} for n, s in doc_scores[:top_k]
        ],
        "top_matches": matches[:top_k],
    }
