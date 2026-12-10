"""Sunucu tarafı durum yönetimi: dokümanlar ve sürümleri.

Araçlar ham metin yerine `doc_id` ile çalışır:
- Uzun metin her araç çağrısında LLM'den geçmez (bağlam ve token tasarrufu)
- Her maskeleme / yeniden yazım yeni bir sürüm olur → skor geçmişi izlenebilir
- Yeniden yazım sayısına üst sınır (MAX_REVISIONS) sunucuda zorlanır;
  LLM döngüyü sonsuza kadar sürdüremez.
"""

from __future__ import annotations

import itertools
from dataclasses import dataclass, field
from datetime import datetime


@dataclass
class Version:
    number: int
    text: str
    operation: str            # load | mask | revision
    note: str = ""
    metrics: dict = field(default_factory=dict)
    created_at: str = field(default_factory=lambda: datetime.now().strftime("%H:%M:%S"))


@dataclass
class Document:
    doc_id: str
    language: str
    versions: list[Version] = field(default_factory=list)

    @property
    def current(self) -> Version:
        return self.versions[-1]

    @property
    def revisions_used(self) -> int:
        return sum(v.operation == "revision" for v in self.versions)

    def history(self) -> list[dict]:
        return [
            {"version": v.number, "operation": v.operation, "note": v.note,
             "chars": len(v.text), **v.metrics}
            for v in self.versions
        ]


class DocumentStore:
    def __init__(self, max_revisions: int = 3):
        self.max_revisions = max_revisions
        self._docs: dict[str, Document] = {}
        self._ids = itertools.count(1)

    def create(self, text: str, language: str, note: str = "") -> Document:
        doc = Document(doc_id=f"doc_{next(self._ids)}", language=language)
        doc.versions.append(Version(1, text, "load", note))
        self._docs[doc.doc_id] = doc
        return doc

    def get(self, doc_id: str) -> Document:
        if doc_id not in self._docs:
            known = ", ".join(self._docs) or "none (call load_document first)"
            raise KeyError(f"Unknown doc_id '{doc_id}'. Known documents: {known}")
        return self._docs[doc_id]

    def add_version(self, doc_id: str, text: str, operation: str, note: str = "") -> Version:
        doc = self.get(doc_id)
        if operation == "revision" and doc.revisions_used >= self.max_revisions:
            raise RuntimeError(
                f"Revision limit reached ({self.max_revisions}). Stop rewriting and report "
                "the best version so far to the user.")
        v = Version(doc.current.number + 1, text, operation, note)
        doc.versions.append(v)
        return v
