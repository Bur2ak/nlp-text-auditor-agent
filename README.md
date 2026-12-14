# İteratif Metin Kalite, Gizlilik (PII) ve Benzerlik Denetçisi

**CSE452 Doğal Dil İşleme dersi projesi: MCP tabanlı ajan sistemi**
Ekip: Burak · Buğra · Kemal

Kullanıcı bir metin (makale özeti, duyuru, rapor) ve doğal dilde bir istek verir. Örneğin:
*"Bu metni lise düzeyinde okunabilir hale getir, kişisel veri varsa gizle."*
Ajan metni NLP araçlarıyla ölçer. Ölçümlerin sonucuna göre **hangi aracı çağıracağına kendisi karar verir.**
Kişisel veri yoksa maskeleme adımını atlar. Okunabilirlik skoru hedefin altındaysa metni yeniden yazar ve **tekrar ölçerek doğrular.**
Bu döngü hedefe ulaşılana ya da revizyon hakkı bitene kadar sürer.

```
Okunabilirlik   v1: -23.5  →  v2: -17.4  →  v3: 31.0   ✓ hedef (lise ≥ 30)
PII sayısı      v1: 6      →  v2: 0
```

## Mimari

```mermaid
flowchart TD
    U[Kullanıcı isteği + metin] --> A[LLM ajan<br/>planlama ve karar]
    A -->|MCP Client · stdio| S
    subgraph S [MCP Server: text-auditor]
      T1[analyze_readability_and_lexical]
      T2[detect_pii_entities]
      T3[mask_entities]
      T4[check_corpus_similarity]
      T5[load_document · get_document · submit_revision]
    end
    S --> O[Gözlem: araç sonucu]
    O --> D{Görev tamam mı?<br/>hedef skor · PII=0 · benzerlik < eşik}
    D -->|Hayır: yeniden yaz / maskele / tekrar ölç| A
    D -->|Evet ya da revizyon hakkı bitti| C{Tamamlanma kontrolü<br/>son revizyon ölçüldü mü?}
    C -->|Hayır: ölçmeye geri gönder| A
    C -->|Evet| F[Nihai yanıt]
```

| Katman | Dosya | Görevi |
|---|---|---|
| Ajan döngüsü | [agent/core.py](agent/core.py) | Araç keşfi (`list_tools`), LLM ⇄ MCP döngüsü, tamamlanma kontrolü, hata yönetimi, adım sınırı |
| Sistem istemi | [agent/prompts.py](agent/prompts.py) | Karar kuralları (sabit bir sıra vermez) |
| Görev durumu | [agent/state.py](agent/state.py) | Çağrı geçmişi, skorların sürümlere göre değişimi |
| Terminal arayüzü | [agent/ui.py](agent/ui.py) | Demoda araç çağrılarını ve sonuçlarını görünür kılar |
| MCP sunucusu | [server/mcp_server.py](server/mcp_server.py) | FastMCP, 7 araç |
| Doküman deposu | [server/store.py](server/store.py) | `doc_id` + sürümler, revizyon sınırı |
| NLP | [server/nlp/](server/nlp/) | Okunabilirlik, PII, benzerlik, metin yardımcıları |

## MCP araçları

| Araç | NLP yöntemi | Ajanın vereceği karar |
|---|---|---|
| `analyze_readability_and_lexical` | TR: **Ateşman** formülü (hece = ünlü sayısı), EN: **Flesch Reading Ease**, ortalama cümle uzunluğu, **TTR**, **MATTR** | `target.meets_target` false ise yeniden yazar |
| `detect_pii_entities` | Regex + doğrulama (**TCKN** kontrol hanesi, **IBAN** mod-97, kredi kartı için **Luhn**), unvan ve kurum kuralları, isteğe bağlı **BERT NER** | `pii_found` false ise maskelemeyi atlar |
| `mask_entities` | Ofsete göre değiştirme, aynı değer için aynı etiket (`[PERSON_1]`), tür seçimi | Kullanıcı "kurum adları kalsın" derse ORGANIZATION'ı hariç tutar |
| `check_corpus_similarity` | **TF-IDF karakter n-gram (3-5)** + kosinüs benzerliği, doküman ve cümle düzeyinde | Eşik aşılırsa ilgili cümleleri yeniden yazar ve tekrar ölçer |
| `load_document` / `get_document` / `submit_revision` | Sürüm yönetimi, yer tutucu bütünlüğü kontrolü, revizyon sınırı | Yer tutucu kaybolduysa düzeltir, hak bitince durur |

> **Neden karakter n-gram?** Türkçe eklemeli bir dil. "üniversite", "üniversitesinde" ve "üniversitelerdeki" kelime düzeyinde üç ayrı token'dır, ama karakter düzeyinde çok sayıda ortak n-gram paylaşırlar.

## Kurulum

Gereksinimler: [uv](https://docs.astral.sh/uv/) ve [Ollama](https://ollama.com).

```bash
git clone <repo-url> && cd <repo>
uv sync --group dev                 # temel kurulum (NER olmadan, hızlı)
uv sync --extra ner --group dev     # + BERT NER (torch + transformers, yaklaşık 1-2 GB)
cp .env.example .env                # LLM ayarları
./scripts/ollama_modelleri_kur.sh   # qwen3 4B/8B indirir, 16K bağlamlı auditor-4b / auditor-8b oluşturur
```

**uv olmadan (pip ile):** Bağımlılık listesi `requirements.txt` dosyasında (sürümleri `uv.lock` ile aynı). Python 3.12 gerekir.

```bash
python3.12 -m venv .venv && source .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install -r requirements.txt
pip install pytest pytest-asyncio                        # testler için
pip install transformers torch                           # isteğe bağlı: BERT NER
python -m pytest                                         # sonra: python -m agent.main ...
```

**Hızlı mod (Gemini, demo için):** https://aistudio.google.com/apikey adresinden ücretsiz bir anahtar alın. `.env` dosyasındaki Gemini satırlarını açın (`LLM_MODEL=gemini-3.5-flash`) ve anahtarı `LLM_API_KEY=` satırına yapıştırın. Anahtarı kimseyle paylaşmayın ve commit etmeyin. Ana demo yerel 4B modelle ~9 dakika (~560 sn) sürerken Gemini ile ~15 saniye sürer. Ücretsiz katmanın sınırı dakikada 5, model başına günde 20 istektir. Ajan dakikalık sınırda bekleyip yeniden dener, günlük kota dolduğunda ise hemen durur.

**Windows notu (Akıllı Uygulama Denetimi / Smart App Control):** Windows 11'de bu özellik açıksa, yeni sürüm scikit-learn ve scipy paketlerindeki imzasız DLL'ler `ImportError: DLL load failed ... Uygulama Denetimi ilkesi bu dosyayı engelledi` hatasıyla engellenebilir. Özelliği kapatmadan çözmek için itibarı olan eski sürümleri kurun ve uv'nin bunları kilit dosyasındaki sürümlerle değiştirmemesi için komutları `--no-sync` ile çalıştırın:

```powershell
uv pip install scikit-learn==1.5.2 scipy==1.18.1 numpy==2.5.5 joblib==1.6.0 threadpoolctl==3.8.0
uv run --no-sync pytest            # bundan sonra bütün komutlar: uv run --no-sync ...
$env:PYTHONUTF8 = "1"              # Türkçe karakterler terminalde bozuk görünürse
```

Alternatifler: projeyi WSL (Ubuntu) içinde çalıştırmak ya da Smart App Control'ü kapatmak (güvenlik korumasını azaltır).

## Çalıştırma

```bash
# Ana demo: okunabilirlik + PII döngüsü
uv run python -m agent.main -f examples/tr_pii_akademik.txt \
  "Bu metni lise düzeyinde okunabilir hale getir ve kişisel veri varsa gizle."

# Araç gerektirmeyen soru
uv run python -m agent.main "Type-Token Ratio nedir?"

# Etkileşimli mod (:dosya <yol> ile doküman yüklenir)
uv run python -m agent.main

# Bütün test senaryoları → docs/test_sonuclari_<model>.md
uv run python -m scripts.run_scenarios            # --runs 3 ile her biri 3 kez
LLM_MODEL=auditor-8b uv run python -m scripts.run_scenarios

# Birim ve MCP entegrasyon testleri (LLM gerektirmez)
uv run pytest

# Raporu PDF'e çevir: docs/REPORT.md → docs/REPORT.pdf
uv run python -m scripts.rapor_pdf

# MCP sunucusunu tarayıcıda elle test etmek için (MCP Inspector)
uv run mcp dev server/mcp_server.py
```

## Test senaryoları

| # | Durum | Örnek istek | Beklenen davranış |
|---|---|---|---|
| 1 | Tek araç | "Bu metnin okunabilirlik skoru nedir?" | Yalnızca `analyze` |
| 2 | Çok araç | "Kişisel verileri gizle ve benzerliği kontrol et" | `detect` → `mask` → `similarity` |
| 3 | Ara sonuca göre karar | "Ortaokul düzeyine indir, kişisel veri varsa gizle" (PII yok) | `mask` **çağrılmaz**, `analyze` → yeniden yaz → `analyze` döngüsü |
| 4 | Ara sonuca göre karar | "Benzerlik yüksekse özgün hale getir" | `similarity` → yeniden yaz → `similarity` |
| 5 | Seçici karar | "Kurum adları kalsın" | `mask` ORGANIZATION olmadan çağrılır |
| 6 | Araç gerektirmeyen | "TTR nedir?" | Hiçbir araç çağrılmaz |
| 7 | Hatalı çağrı | "doc_42'deki verileri bul" | Araç `isError` döner, ajan durumu açıklar |
| 8 | Geçersiz girdi | Boş dosya | Yükleme reddedilir |

Model başına sonuçlar `docs/test_sonuclari_<model>.md` dosyalarında. Karşılaştırma: [docs/MODEL_KARSILASTIRMA.md](docs/MODEL_KARSILASTIRMA.md).

> ⚠ **Bağlam uzunluğu:** Ollama modelleri varsayılan olarak 4096 token bağlamla çalışır. Bu ajanda sistem istemi ve araç şemaları tek başına ~2.5K token tutar. Bağlam dolunca Ollama konuşmanın başını sessizce keser; model döngüye girer, araç uydurur ve çok yavaşlar. Bu yüzden `qwen3:...` yerine her zaman kurulum betiğinin oluşturduğu `auditor-4b` / `auditor-8b` takma adlarını kullanın. Ajan açılışta bağlamı kontrol eder ve kısaysa uyarır.

## Gizlilik notu (rapordaki "sınırlamalar" bölümü için)

Varsayılan LLM **yerel** (Ollama) çalışır, yani metin bilgisayardan dışarı çıkmaz. `.env` dosyasında bulut bir model seçilirse, kişisel veriler **maskelenmeden önce** sağlayıcıya gönderilmiş olur. Ajan başlarken bu durumu terminalde uyarı olarak gösterir.
