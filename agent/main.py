"""Komut satırı girişi.

Örnekler:
  uv run python -m agent.main -f examples/tr_pii_akademik.txt "Bu metni lise düzeyine indir, kişisel verileri gizle"
  uv run python -m agent.main "Type-Token Ratio nedir?"
  uv run python -m agent.main            # etkileşimli mod
"""

from __future__ import annotations

import argparse
import asyncio
from pathlib import Path

from .config import settings
from .core import TextAuditorAgent
from .ui import RichReporter, console


async def _interactive(agent: TextAuditorAgent) -> None:
    console.print("[bold]Etkileşimli mod.[/] Komutlar: [cyan]:dosya <yol>[/] doküman yükler, "
                  "[cyan]:cik[/] çıkış. Diğer her şey ajana gider.")
    pending_path: str | None = None
    while True:
        try:
            line = console.input("[bold magenta]siz> [/]").strip()
        except (EOFError, KeyboardInterrupt):
            break
        if not line:
            continue
        if line in (":cik", ":q", "exit"):
            break
        if line.startswith(":dosya "):
            pending_path = line.split(maxsplit=1)[1]
            console.print(f"Sonraki istekle birlikte yüklenecek: {pending_path}")
            continue
        await agent.run(line, document_path=pending_path)
        pending_path = None


async def _main(args: argparse.Namespace) -> None:
    where = "yerel" if settings.is_local else "BULUT (metin sağlayıcıya gönderilir!)"
    console.print(f"[grey50]LLM: {settings.model} @ {settings.base_url} [{where}][/]")
    async with TextAuditorAgent(RichReporter(verbose=args.verbose)) as agent:
        if args.request:
            path = str(Path(args.file).resolve()) if args.file else None
            await agent.run(args.request, document_path=path)
        else:
            await _interactive(agent)


def main() -> None:
    p = argparse.ArgumentParser(description="MCP tabanlı metin kalite / PII / benzerlik denetçisi")
    p.add_argument("request", nargs="?", help="Doğal dilde istek (boşsa etkileşimli mod)")
    p.add_argument("-f", "--file", help="Denetlenecek metin dosyası (.txt/.md)")
    p.add_argument("-v", "--verbose", action="store_true", help="Araç sonuçlarını tam göster")
    asyncio.run(_main(p.parse_args()))


if __name__ == "__main__":
    main()
