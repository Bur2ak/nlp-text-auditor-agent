# Proje Analizi ve Yol Haritası

## 1. Yönerge maddeleri → projede nerede?

| Yönerge şartı | Karşılığı |
|---|---|
| En az 1 MCP Server, en az 3 araç | `server/mcp_server.py`: FastMCP, 7 araç (4'ü NLP aracı, 3'ü durum/sürüm aracı) |
| Araçlar MCP protokolüyle çağrılmalı | Ajan sunucuyu stdio alt süreci olarak başlatır. Doğrudan fonksiyon çağrısı **yok**. |
| Tool Discovery | `agent/core.py` içindeki `discover_tools()` → `list_tools()`. Araç adları ve şemaları kodda sabit yazılı değil. |
| Dynamic Tool Selection | Sistem istemi sabit bir sıra değil, karar kuralları verir. Seçimi LLM yapar. |
| State Management | Sunucu tarafı: `doc_id` + sürümler + skorlar. Ajan tarafı: `AgentState` (çağrı geçmişi, skorların değişimi). |
| Agent Loop | `submit_revision` → tekrar ölçüm → hedef tuttu mu? → yeni tur |
| Termination | LLM araç çağırmayı bırakınca biter. Ama ajan bitirmeden önce **tamamlanma kontrolü** yapılır: son revizyon ölçülmediyse ajan geri gönderilir. Ayrıca adım sınırı (14) ve revizyon sınırı (3) var. |
| Error Handling | `ToolError` → `isError`, bilinmeyen araç, bozuk JSON, aynı hatalı çağrının tekrarı, LLM bağlantı hatası, boş metin, boş korpus, aynı metnin tekrar gönderilmesi |
| 5 test durumu | `scripts/run_scenarios.py`: 8 senaryo, otomatik başarı ölçütüyle |
| "Sabit sıralı sistem yetersiz" | PII yoksa `mask` atlanır, seçici maskeleme yapılır, skor durumuna göre döngü sürer |

## 2. Arkadaşların önerilerinden hangileri uygulandı?

| Öneri | Durum |
|---|---|
| Dil seçimi (Ateşman / Flesch) | ✅ İkisi de var, dil otomatik algılanıyor |
| Benzerlik sonucunu döngüye bağlamak | ✅ Eşik aşılırsa yeniden yaz ve tekrar ölç |
| Yeniden yazımdan sonra PII kontrolünü tekrar çalıştırmak | ✅ İstemde kural olarak var. Ayrıca `submit_revision` yer tutucuları kontrol ediyor |
| `mask_entities` imzası (`entity_types` + `doc_id`) | ✅ Varlıkları LLM vermiyor, sunucu kendisi yeniden tespit ediyor |
| Döngüye üst sınır | ✅ `MAX_REVISIONS=3`, sunucuda zorlanıyor |
| Bulut LLM'e giden PII sorunu | ✅ Varsayılan yerel Ollama, bulutta uyarı gösteriliyor |

## 3. Gözlenen sınırlamalar (rapora yazılmalı)

- **Küçük model (qwen3 4B) yeniden yazmada zayıf.** Bir çalıştırmada aynı metni art arda gönderdi; sunucu bunu reddetti. Skor −25.8'den sadece 7.4'e çıktı. Daha büyük bir modelle (qwen3:8b ya da Gemini/Claude) karşılaştırma tablosu yapmak raporu güçlendirir.
- 4B model hedef seviyeyi bir kez yanlış eşledi (lise → middle_school). İstemde Türkçe karşılıklar eklenerek düzeltildi.
- Ateşman, cümle ve kelime uzunluğuna dayalı yüzeysel bir formül. Anlamı ölçmez, yani "kısa ama anlamsız" bir metin de yüksek skor alabilir.
- NER kapalıyken kişi adı tespiti yalnızca unvan kurallarına dayanıyor ("Dr. X", "X Bey"). Unvansız isimler kaçar.
- Benzerlik ölçümü yüzeyseldir (karakter n-gram). Başka kelimelerle anlatılmış (parafraz) kopyaları yakalayamaz. Gelecekte embedding tabanlı benzerlik eklenebilir.

## 4. Önerilen görev dağılımı

> Yönerge: "Her üye aktif katkı vermeli ve sistemin nasıl çalıştığını açıklayabilmeli."

| Üye | Sorumluluk | Dosyalar |
|---|---|---|
| Burak | Ajan döngüsü, MCP client, LLM entegrasyonu, demo akışı | `agent/` |
| Buğra | Okunabilirlik + benzerlik araçları, korpusun genişletilmesi, eşik ayarı | `server/nlp/readability.py`, `similarity.py`, `corpus/` |
| Kemal | PII + maskeleme, NER entegrasyonu, test senaryoları, rapor tablosu | `server/nlp/pii.py`, `tests/`, `scripts/` |
| Hep birlikte | Rapor (5 sayfa), sunum (3 slayt), demo provası | `docs/` |

## 5. Yapılacaklar

- [ ] Herkes repoyu klonlayıp `uv run pytest` ve ana demoyu kendi bilgisayarında çalıştırsın
- [x] Korpusu genişletmek: 14 metin (8 TR, 6 EN)
- [x] Daha büyük bir modelle (qwen3:8b) senaryoları çalıştırıp 4B ile karşılaştırmak → `MODEL_KARSILASTIRMA.md`
- [x] Senaryoları yerel 4B (16K) ile 2 tur çalıştırıp rapora yazmak: 16/16 doğru karar
- [ ] Gemini ile senaryolar: ücretsiz kota günde 20 istek, günde 1-2 senaryo `--merge` ile eklenecek
- [ ] Gemini demosunda kalan 1 `ORGANIZATION` varlığını incelemek (sızıntı mı, NER yanlış pozitifi mi?)
- [ ] Demo provası, Gemini ile (sunum günü bu anahtarla deneme yapmayın, kota günde 1 tur)
- [x] Rapor: araç tablosu, test tablosu, hata analizi
- [ ] Rapor: mimari diyagramı görsel olarak eklemek, grup üyelerinin numaraları ve katkıları
- [ ] Sunum: 1) Problem + mimari, 2) Araçlar + karar noktaları, 3) Sonuçlar + sınırlamalar
