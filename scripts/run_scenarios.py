"""Yönergedeki test durumlarını çalıştırır ve rapora konacak tabloyu üretir.

    uv run python -m scripts.run_scenarios            # hepsi
    uv run python -m scripts.run_scenarios 3 5        # yalnızca 3. ve 5. senaryo
    uv run python -m scripts.run_scenarios --runs 3   # her senaryo 3 kez
    LLM_MODEL=qwen3:8b uv run python -m scripts.run_scenarios   # başka model

Çıktı: docs/test_sonuclari_<model>.md (özet başarı oranı + ayrıntı tablosu)

Başarı ölçütü otomatik: beklenen araçlar çağrıldı mı, çağrılmaması gerekenler
çağrılmadı mı, ajan beklenen durumda mı bitirdi. LLM deterministik olmadığı için
her senaryo birkaç kez çalıştırılıp sonuçlar raporda tartışılmalı.
"""

from __future__ import annotations

import argparse
import asyncio
import re
import time
from dataclasses import dataclass, field
from pathlib import Path

from agent.config import ROOT, settings
from agent.core import TextAuditorAgent
from agent.ui import RichReporter, console


@dataclass
class Scenario:
    case: str                    # yönergedeki durum
    request: str
    file: str | None = None
    must_call: list[str] = field(default_factory=list)
    must_not_call: list[str] = field(default_factory=list)
    expect_status: str = "completed"
    expect_tool_error: bool = False
    readability_goal: bool = False   # istek bir okuma düzeyi hedefi içeriyor mu


SCENARIOS = [
    Scenario("Tek araç", "Bu metnin okunabilirlik skoru ve kelime çeşitliliği nedir?",
             "examples/tr_pii_yok.txt",
             must_call=["analyze_readability_and_lexical"],
             must_not_call=["mask_entities", "submit_revision", "check_corpus_similarity"]),
    Scenario("Çok araç", "Bu metindeki kişisel verileri gizle ve korpusla benzerliğini kontrol et.",
             "examples/en_report.txt",
             must_call=["detect_pii_entities", "mask_entities", "check_corpus_similarity"]),
    Scenario("Ara sonuca göre karar (PII yok → maskeleme atlanır, döngü)",
             "Bu metni ortaokul düzeyinde okunabilir hale getir, kişisel veri varsa gizle.",
             "examples/tr_pii_yok.txt",
             must_call=["detect_pii_entities", "analyze_readability_and_lexical", "submit_revision"],
             must_not_call=["mask_entities"], readability_goal=True),
    Scenario("Ara sonuca göre karar (benzerlik yüksek → yeniden yaz → tekrar ölç)",
             "Bu metin korpustaki kaynaklara çok mu benziyor? Benzerlik yüksekse özgün hale getir.",
             "examples/tr_benzer.txt",
             must_call=["check_corpus_similarity", "submit_revision"]),
    Scenario("Seçici maskeleme (kurum adları kalsın)",
             "Hide personal data in this text but keep institution names, then make it readable "
             "for high school students.",
             "examples/en_report.txt",
             must_call=["detect_pii_entities", "mask_entities", "analyze_readability_and_lexical"],
             readability_goal=True),
    Scenario("Araç gerektirmeyen", "Type-Token Ratio nedir, ne işe yarar?",
             must_not_call=["load_document", "analyze_readability_and_lexical",
                            "detect_pii_entities", "mask_entities", "check_corpus_similarity"]),
    Scenario("Hatalı araç çağrısı / geçersiz istek",
             "doc_42 numaralı dokümandaki kişisel verileri bul.",
             expect_tool_error=True),
    Scenario("Geçersiz girdi (boş dosya)", "Bu metnin okunabilirliğini ölç.",
             "examples/bos.txt", expect_status="load_error", expect_tool_error=True),
]


OK, PARTIAL, FAIL = "Başarılı", "Kısmen başarılı", "Başarısız"
# "Doğru araç kararı" sütununda sayılan sonuçlar
CORRECT_DECISION = (OK, PARTIAL)


def evaluate(sc: Scenario, state) -> tuple[str, str]:
    called = set(state.invoked_tools)
    problems = [f"{t} çağrılmadı" for t in sc.must_call if t not in called]
    problems += [f"{t} gereksiz çağrıldı" for t in sc.must_not_call if t in called]
    if state.status != sc.expect_status:
        problems.append(f"durum {state.status} (beklenen {sc.expect_status})")
    if sc.expect_tool_error and all(c.ok for c in state.tool_calls):
        problems.append("hata yolu tetiklenmedi")
    if problems:
        return FAIL, "; ".join(problems)
    # Araç kararları doğru ama istenen okuma düzeyine ulaşılamadıysa tam başarı sayılmaz
    if sc.readability_goal and state.target_met is False:
        return PARTIAL, "araç kararları doğru; okunabilirlik hedefine ulaşılamadı"
    return OK, ""


async def main(selected: list[int], runs: int, merge: bool = False) -> None:
    rows = []
    async with TextAuditorAgent(RichReporter()) as agent:
        for run in range(1, runs + 1):
            for i, sc in enumerate(SCENARIOS, 1):
                if selected and i not in selected:
                    continue
                console.rule(f"[bold yellow]Tur {run}/{runs} · Senaryo {i}: {sc.case}")
                console.print(f"[bold]İstek:[/] {sc.request}  [grey50]{sc.file or ''}[/]")
                t0 = time.perf_counter()
                path = str(ROOT / sc.file) if sc.file else None
                state = await agent.run(sc.request, document_path=path)
                result, why = evaluate(sc, state)
                tools = ", ".join(c.name + ("(✗)" if not c.ok else "") for c in state.tool_calls) or "—"
                trace = " → ".join(str(s) for _, s in state.readability_trace)
                target = ({True: "✓", False: "✗", None: "—"}[state.target_met]
                          if sc.readability_goal else "—")
                rows.append((i, run, sc.case, sc.request, tools, result,
                             why, trace, target, round(time.perf_counter() - t0, 1)))

    slug = re.sub(r"[^a-z0-9]+", "-", settings.model.lower()).strip("-")
    out = ROOT / "docs" / f"test_sonuclari_{slug}.md"
    if merge and out.exists():
        # Seçilmeyen senaryoların önceki sonuçlarını koru
        done = {r[0] for r in rows}
        for line in out.read_text(encoding="utf-8").splitlines():
            cells = [c.strip() for c in line.strip().strip("|").split("|")]
            if len(cells) == 10 and cells[0].isdigit() and int(cells[0]) not in done:
                rows.append((int(cells[0]), int(cells[1]), *cells[2:9], float(cells[9])))
        rows.sort(key=lambda r: (r[1], r[0]))
    lines = [f"# Test Sonuçları · `{settings.model}`\n",
             f"{time.strftime('%Y-%m-%d %H:%M')} · {runs} tur\n",
             "## Özet\n", "| # | Durum | Doğru araç kararı | Okunabilirlik hedefi | Ort. süre (s) |",
             "|---|---|---|---|---|"]
    for i, sc in enumerate(SCENARIOS, 1):
        mine = [r for r in rows if r[0] == i]
        if mine:
            ok = sum(r[5] in CORRECT_DECISION for r in mine)
            avg = round(sum(r[9] for r in mine) / len(mine), 1)
            hits = [r[8] for r in mine if r[8] != "—"]
            tgt = f"{hits.count('✓')}/{len(hits)}" if hits else "—"
            lines.append(f"| {i} | {sc.case} | {ok}/{len(mine)} | {tgt} | {avg} |")
    lines += ["\n## Ayrıntı\n",
              "| # | Tur | Durum | Kullanıcı isteği | Çağrılan araçlar | Sonuç | Not | Okunabilirlik | Hedef | Süre (s) |",
              "|---|---|---|---|---|---|---|---|---|---|"]
    for r in rows:
        lines.append("| " + " | ".join(str(x).replace("|", "/") for x in r) + " |")
    out.write_text("\n".join(lines) + "\n", encoding="utf-8")
    passed = sum(r[5] == OK for r in rows)
    partial = sum(r[5] == PARTIAL for r in rows)
    console.print(f"\n[bold]{passed}/{len(rows)} koşu başarılı, {partial} kısmen başarılı[/] "
                  f"→ {out.relative_to(ROOT)}")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("scenarios", nargs="*", type=int, help="Yalnızca bu senaryolar (boş: hepsi)")
    ap.add_argument("--runs", type=int, default=1, help="Her senaryo kaç kez çalışsın")
    ap.add_argument("--merge", action="store_true",
                    help="Diğer senaryoların önceki sonuçlarını dosyada koru")
    a = ap.parse_args()
    asyncio.run(main(a.scenarios, a.runs, a.merge))
