"""Raporu PDF'e çevirir (A4). Yönerge: rapor PDF, en fazla 5 sayfa.

    uv run python -m scripts.rapor_pdf            # docs/REPORT.md → docs/REPORT.pdf
Windows'ta Smart App Control varsa `uv run --no-sync ...` kullanın (bkz. README).

Ek Python paketi gerekmez: Markdown, tarayıcıda marked.js ile HTML'e çevrilir ve
Chrome / Edge "headless" modda PDF'e yazdırılır. İnternet bağlantısı gerekir (marked.js CDN).
"""

from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
REPORTS = {"en": "REPORT"}  # dil → docs/<ad>.md ve docs/<ad>.pdf
# Doldurulmamış alan işaretleri (her iki dilde)
PLACEHOLDER_RE = re.compile(
    r"\[(?:SOYAD|ÖĞRENCİ NO|DOLDURULACAK|SURNAME|STUDENT ID|TO BE FILLED)[^\]]*\]")
MAX_PAGES = 5

BROWSERS = [
    os.environ.get("BROWSER_PATH", ""),
    r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
    r"C:\Program Files\Microsoft\Edge\Application\msedge.exe",
    r"C:\Program Files\Google\Chrome\Application\chrome.exe",
    "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
    "/Applications/Microsoft Edge.app/Contents/MacOS/Microsoft Edge",
    shutil.which("google-chrome") or "", shutil.which("chromium") or "",
    shutil.which("chromium-browser") or "", shutil.which("msedge") or "",
]

# Düzen: bölümün final proje raporu şablonu (kapak sayfası, Times, numaralı başlıklar,
# çerçeveli tablolar, kırmızı şekil altyazıları, altta ortalı sayfa numarası) + renk vurguları.
CSS = """
/* Renkler mimari diyagramıyla uyumlu: lacivert başlıklar, camgöbeği vurgu, açık mavi tablo başı. */
:root { --navy: #1F3864; --teal: #0F766E; --accent: #C55A11; --head: #DCE6F2; --stripe: #F4F8FC;
        --rule: #7F9CC4; }
@page { size: A4; margin: 14mm 18mm 14mm 18mm;
        @bottom-center { content: counter(page); font-family: "Times New Roman", serif;
                         font-size: 10pt; color: #1F3864; } }
body { font-family: "Times New Roman", Times, serif; font-size: 10.5pt;
       line-height: 1.3; color: #111; }
.cover { page-break-after: always; text-align: center; padding-top: 30mm; }
.institution { font-weight: bold; font-size: 12pt; line-height: 2; color: var(--navy); }
.cover-title { font-weight: bold; font-size: 18pt; margin-top: 40mm; color: var(--navy);
               letter-spacing: 0.5pt; }
.cover-title::after { content: ""; display: block; width: 60mm; margin: 6pt auto 0;
                      border-bottom: 2pt solid var(--accent); }
.cover-subtitle { font-weight: bold; font-size: 15pt; margin-top: 10pt; color: var(--teal); }
.cover-name { font-weight: bold; font-size: 11.5pt; margin-top: 8pt; color: #333; }
table.info { width: 86%; margin: 24mm auto 0; font-size: 11pt; }
table.info td, table.info th { padding: 7pt 8pt; vertical-align: middle; }
table.info td:first-child { width: 32%; font-weight: bold; color: var(--navy); }
/* Başlıklar: üstte geniş, altta dar boşluk; başlık sayfa sonunda yalnız kalmaz. */
h2 { font-size: 15pt; margin: 14pt 0 6pt; padding-bottom: 2pt; color: var(--navy);
     border-bottom: 1.5pt solid var(--rule); break-after: avoid; page-break-after: avoid; }
/* Paragraflar: iki yana yaslı, heceleme ile geniş boşluklar önlenir, satır yetimleri yok. */
p, ul, ol { margin: 0 0 5pt; text-align: justify; text-justify: inter-word;
            hyphens: auto; -webkit-hyphens: auto; orphans: 3; widows: 3; }
/* Listeyi tanıtan cümle sayfa sonunda listesinden ayrılmaz. */
p:has(+ ol), p:has(+ ul) { break-after: avoid; page-break-after: avoid; }
ul, ol { padding-left: 18pt; }
li { margin: 0 0 2pt; }
li::marker { color: var(--teal); font-weight: bold; }
strong { color: var(--navy); }
table { border-collapse: collapse; width: 100%; margin: 6pt 0 8pt; font-size: 9.2pt;
        page-break-inside: avoid; }
th, td { border: 1px solid var(--rule); padding: 3pt 5pt; vertical-align: middle; text-align: left;
         hyphens: manual; }
th { font-weight: bold; background: var(--head); color: var(--navy);
     border-bottom: 1.5pt solid var(--navy); }
tr:nth-child(even) td { background: var(--stripe); }
td code, .nowrap, td:first-child { white-space: nowrap; }
table.members td:nth-child(-n+2), table.members th:nth-child(-n+2) { white-space: nowrap; }
code { font-family: Consolas, Menlo, monospace; font-size: 8.4pt; hyphens: none; color: var(--teal); }
img { display: block; max-width: 90%; margin: 4pt auto 0; }
.caption { color: #c00000; font-weight: bold; text-align: center; margin: 3pt 0 6pt; }
.note { font-size: 8.8pt; font-style: italic; color: #444; }
"""


def find_browser() -> str:
    for b in BROWSERS:
        if b and Path(b).is_file():
            return b
    sys.exit("Chrome ya da Edge bulunamadı. BROWSER_PATH ortam değişkeniyle yolunu verin.")


def build_html(md: str, lang: str = "en") -> str:
    title = ""
    m = re.match(r"^---\n(.*?)\n---\n", md, re.DOTALL)
    if m:  # YAML ön bilgisi: title (kapak sayfası Markdown içinde HTML olarak durur)
        for line in m.group(1).splitlines():
            k, _, v = line.partition(":")
            if k.strip() == "title":
                title = v.strip().strip('"')
        md = md[m.end():]
    base = (ROOT / "docs").as_uri() + "/"
    return f"""<!DOCTYPE html><html lang="{lang}"><head><meta charset="utf-8">
<title>{title}</title><base href="{base}"><style>{CSS}</style>
<script src="https://cdn.jsdelivr.net/npm/marked@12/marked.min.js"></script></head>
<body><div id="c"></div>
<script>document.getElementById("c").innerHTML = marked.parse({json.dumps(md)});</script>
</body></html>"""


def count_pages(pdf: bytes) -> int:
    return len(re.findall(rb"/Type\s*/Page(?![s\w])", pdf))


def render(lang: str, browser: str) -> bool:
    """Bir raporu PDF'e çevirir; sayfa sınırı aşılmadıysa True döner."""
    src = ROOT / "docs" / f"{REPORTS[lang]}.md"
    out = ROOT / "docs" / f"{REPORTS[lang]}.pdf"
    text = src.read_text(encoding="utf-8")
    with tempfile.TemporaryDirectory() as tmp:
        page = Path(tmp) / "rapor.html"
        page.write_text(build_html(text, lang), encoding="utf-8")
        subprocess.run(
            [browser, "--headless=new", "--disable-gpu", "--no-pdf-header-footer",
             "--allow-file-access-from-files", f"--user-data-dir={Path(tmp) / 'profil'}",
             "--virtual-time-budget=10000", f"--print-to-pdf={out}", page.as_uri()],
            check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=120)
    pages = count_pages(out.read_bytes())
    print(f"{out.relative_to(ROOT)}: {pages} sayfa")
    leftovers = PLACEHOLDER_RE.findall(text)
    if leftovers:
        print(f"  ⚠ {src.name} içinde doldurulmamış {len(leftovers)} alan var: "
              f"{', '.join(sorted(set(leftovers)))[:160]}")
    if pages > MAX_PAGES:
        print(f"  ⚠ Yönerge en fazla {MAX_PAGES} sayfa istiyor: metni kısaltın.")
        return False
    return True


def main() -> None:
    langs = sys.argv[1:] or ["en"]
    unknown = [x for x in langs if x not in REPORTS]
    if unknown:
        sys.exit(f"Bilinmeyen dil: {unknown}. Seçenekler: {sorted(REPORTS)}")
    browser = find_browser()
    ok = [render(lang, browser) for lang in langs]
    if not all(ok):
        sys.exit(1)


if __name__ == "__main__":
    main()
