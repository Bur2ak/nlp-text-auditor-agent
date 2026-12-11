"""Ajan tarafı görev durumu (State Management).

Sunucu dokümanın sürümlerini tutar; ajan ise görevin kendisini izler:
hangi adımda olduğu, hangi araçları hangi argümanlarla çağırdığı, sonuçların
başarılı olup olmadığı ve skorların nasıl değiştiği.
"""

from __future__ import annotations

from dataclasses import dataclass, field


MEASUREMENT_TOOLS = {"analyze_readability_and_lexical", "check_corpus_similarity"}


@dataclass
class ToolCallRecord:
    step: int
    name: str
    arguments: dict
    ok: bool
    result: dict | str
    duration_s: float


@dataclass
class AgentState:
    request: str
    doc_id: str | None = None
    step: int = 0
    status: str = "running"      # running | completed | max_steps | llm_error
    tool_calls: list[ToolCallRecord] = field(default_factory=list)
    readability_trace: list[tuple[int, float]] = field(default_factory=list)  # (version, score)
    pii_trace: list[tuple[int, int]] = field(default_factory=list)            # (version, count)
    similarity_trace: list[tuple[int, float]] = field(default_factory=list)   # (version, max sim)
    final_answer: str = ""
    target_met: bool | None = None       # son ölçümde hedef tuttu mu (hedef verilmişse)
    revisions_left: int | None = None

    def record(self, rec: ToolCallRecord) -> None:
        self.tool_calls.append(rec)
        if not rec.ok or not isinstance(rec.result, dict):
            return
        r, v = rec.result, rec.result.get("version")
        if rec.name == "load_document":
            self.doc_id = r.get("doc_id")
        elif rec.name == "analyze_readability_and_lexical":
            self.readability_trace.append((v, r["readability_score"]))
            if "target" in r:
                self.target_met = r["target"]["meets_target"]
        elif rec.name == "detect_pii_entities":
            self.pii_trace.append((v, r["entity_count"]))
        elif rec.name in ("submit_revision", "get_document"):
            if "revisions_left" in r:
                self.revisions_left = r["revisions_left"]
            elif "max_revisions" in r:
                self.revisions_left = r["max_revisions"] - r["revisions_used"]
        elif rec.name == "check_corpus_similarity":
            self.similarity_trace.append((v, r["max_sentence_similarity"]))

    def unverified_revision(self) -> int | None:
        """Ölçülmemiş son revizyonun sürüm numarası (yoksa None).

        "Task Completed?" kontrolü: ajan, yeniden yazdığı metni ölçmeden
        "hedefe ulaştım" diyemesin.
        """
        last_rev = None
        for c in self.tool_calls:
            if not c.ok or not isinstance(c.result, dict):
                continue
            if c.name == "submit_revision":
                last_rev = c.result.get("version")
            elif c.name in MEASUREMENT_TOOLS and c.result.get("version") == last_rev:
                last_rev = None
        return last_rev

    @property
    def invoked_tools(self) -> list[str]:
        # load_document'ı ajan kendisi çağırdığında (dosya girdisi) raporda ayrı gösterilir
        return [c.name for c in self.tool_calls]
