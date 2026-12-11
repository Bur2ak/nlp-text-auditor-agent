"""Terminal arayüzü: canlı demoda araç çağrıları ve sonuçlarının GÖRÜNÜR olması için."""

from __future__ import annotations

import json

from rich.console import Console
from rich.markdown import Markdown
from rich.panel import Panel
from rich.table import Table

from .state import AgentState, ToolCallRecord

console = Console()

# Her aracın sonucundan sunumda gösterilecek kısa özet
_SUMMARY_KEYS = {
    "load_document": ["doc_id", "language", "chars"],
    "analyze_readability_and_lexical": ["version", "readability_score", "level", "grade",
                                        "avg_sentence_length", "type_token_ratio", "target"],
    "detect_pii_entities": ["version", "pii_found", "counts_by_type", "ner_model_used"],
    "mask_entities": ["version", "changed", "masked_by_type", "placeholders"],
    "check_corpus_similarity": ["version", "max_sentence_similarity", "exceeds_threshold",
                                "flagged_sentence_count", "most_similar_documents"],
    "get_document": ["version", "revisions_used", "max_revisions"],
    "submit_revision": ["version", "revisions_left", "placeholder_check"],
}


def _short(value, limit: int = 140) -> str:
    s = value if isinstance(value, str) else json.dumps(value, ensure_ascii=False)
    return s if len(s) <= limit else s[: limit - 3] + "..."


class RichReporter:
    def __init__(self, verbose: bool = False):
        self.verbose = verbose

    def tools_discovered(self, tools) -> None:
        table = Table(title="MCP Tool Discovery (list_tools)", show_lines=False)
        table.add_column("Araç", style="cyan", no_wrap=True)
        table.add_column("Açıklama")
        for t in tools:
            table.add_row(t.name, (t.description or "").strip().splitlines()[0])
        console.print(table)

    def step(self, n: int) -> None:
        console.rule(f"[bold]Adım {n}[/] · LLM karar veriyor", style="grey50")

    def thought(self, text: str) -> None:
        console.print(f"[italic grey62]💭 {_short(text, 300)}[/]")

    def tool_call(self, name: str, args: dict) -> None:
        shown = {k: (_short(v, 60) if isinstance(v, str) else v) for k, v in args.items()}
        console.print(f"[bold cyan]🔧 {name}[/]({_short(shown, 200)})")

    def tool_result(self, rec: ToolCallRecord) -> None:
        if not rec.ok:
            console.print(Panel(_short(rec.result, 400), title=f"❌ {rec.name} hata",
                                border_style="red"))
            return
        r = rec.result
        if self.verbose or not isinstance(r, dict):
            body = _short(r, 1500)
        else:
            body = "\n".join(f"[bold]{k}[/]: {_short(r[k])}"
                             for k in _SUMMARY_KEYS.get(rec.name, list(r)[:6]) if k in r)
        console.print(Panel(body, title=f"✅ {rec.name} · {rec.duration_s}s",
                            border_style="green", expand=False))

    def rate_limited(self, delay: float) -> None:
        console.print(f"[yellow]⏳ LLM hız sınırı (429) — {delay:.0f} sn bekleniyor…[/yellow]")

    def server_busy(self, status: int, delay: float, attempt: int, total: int) -> None:
        console.print(f"[yellow]⏳ LLM sağlayıcısı geçici olarak yanıt veremiyor ({status}) — "
                      f"{delay:.0f} sn sonra yeniden denenecek ({attempt}/{total})…[/yellow]")

    def completion_check(self, note: str) -> None:
        console.print(f"[bold yellow]⚠ Görev tamamlandı mı? → Hayır.[/] [yellow]{note}[/]")

    def final(self, state: AgentState) -> None:
        traces = [("Okunabilirlik", state.readability_trace),
                  ("PII sayısı", state.pii_trace),
                  ("Maks. benzerlik", state.similarity_trace)]
        if any(t for _, t in traces):
            table = Table(title="Ara sonuçların değişimi (sürüm → değer)")
            table.add_column("Ölçüm")
            table.add_column("İlerleme")
            for label, trace in traces:
                if trace:
                    table.add_row(label, "  →  ".join(f"v{v}: {s}" for v, s in trace))
            console.print(table)
        console.print(f"[grey50]Durum: {state.status} · adım: {state.step} · "
                      f"çağrılan araçlar: {', '.join(state.invoked_tools) or 'yok'}[/]")
        style = "green" if state.status == "completed" else "yellow"
        console.print(Panel(Markdown(state.final_answer or "(boş yanıt)"),
                            title="🤖 Nihai Yanıt", border_style=style))
