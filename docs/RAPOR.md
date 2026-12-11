---
title: "İteratif Metin Kalite, Gizlilik (PII) ve Benzerlik Denetçisi"
subtitle: "CSE452 Doğal Dil İşleme · MCP Tabanlı Ajan Sistemi Projesi"
---

**Grup üyeleri:** Burak [Soyad, No] · Buğra Enes Demirel [No] · Kemal [Soyad, No]
**Kaynak kod:** https://github.com/Bur2ak/nlp-text-auditor-agent

## 1. Problem tanımı ve amaç

Kurumların yayımladığı özet, duyuru ve rapor gibi metinlerde sık görülen üç sorun var. Metin hedef okur için fazla zor olabilir, kişisel veri (ad, e-posta, telefon, T.C. kimlik no, IBAN) içerebilir ya da mevcut kaynaklara fazla benzeyebilir. Bu sorunları gidermek genelde birkaç tur süren bir "ölç, düzelt, tekrar ölç" işi gerektirir.

Projenin amacı bu süreci yürüten bir **ajan** geliştirmektir. Ajan, kullanıcının doğal dildeki isteğini (ör. *"Bu metni lise düzeyinde okunabilir hale getir ve kişisel veri varsa gizle"*) anlar ve metni NLP araçlarıyla ölçer. **Ara sonuçlara göre** hangi aracın çağrılacağına karar verir. Hedefe ulaşılana ya da revizyon hakkı bitene kadar döngüyü sürdürür. Ölçümleri LLM yapmaz. Bütün ölçümler, MCP sunucusundaki deterministik NLP araçları tarafından yapılır.

## 2. Ajan mimarisi

![Mimari](mimari.png)
*(README'deki mermaid şeması; rapora görsel olarak eklenecek)*

Sistem üç bileşenden oluşur:

1. **LLM (planlama ve karar):** Varsayılan model, Ollama üzerinde yerel çalışan Qwen3'tür. Canlı demoda hız için Gemini kullanılır. Ajan OpenAI uyumlu bir API kullandığı için bulut modellerine (Gemini, Claude) tek bir yapılandırma satırıyla geçilebilir.
2. **MCP Client (ajan döngüsü):** MCP sunucusunu stdio üzerinden alt süreç olarak başlatır. Araçları `list_tools()` ile **keşfeder**, yani araç adları ve şemaları kodda sabit yazılı değildir. LLM'in istediği araçları `call_tool()` ile çağırır ve sonuçları gözlem olarak LLM'e geri verir.
3. **MCP Server (FastMCP):** NLP araçlarını ve dokümanların sürüm geçmişini barındırır.

**Karar mekanizması.** Sistem istemi araçlar için sabit bir sıra vermez, yalnızca karar kuralları tanımlar. Örnekler: "`pii_found` false ise maskeleme yapma", "`target.meets_target` false ise yeniden yaz ve tekrar ölç", "benzerlik eşiği aşıldıysa ilgili cümleleri özgünleştir", "kavramsal bir soruysa araç çağırma". Böylece aynı istek, farklı metinlerde farklı araç zincirleri üretir.

**Durum yönetimi.** Durum iki katmanda tutulur:
- **Sunucu:** Her doküman bir `doc_id` alır. Her maskeleme ya da yeniden yazım yeni bir sürüm oluşturur ve her sürümün skorları saklanır. Bu sayede uzun metin her araç çağrısında LLM'den tekrar geçmez.
- **Ajan:** Adım sayısı, çağrı geçmişi ve skorların sürümlere göre değişimi (`AgentState`) tutulur.

**Tamamlanma kontrolü ("Görev tamamlandı mı?").** LLM araç çağırmayı bıraktığında ajan hemen bitirmez, nihai yanıtı yapılanlarla karşılaştırır:
- Son revizyon ölçülmediyse LLM döngüye geri gönderilir.
- Kullanıcı bir okunabilirlik düzeyi istediyse ve hedef tutmadığı halde revizyon hakkı kaldıysa, LLM'den tekrar denemesi istenir.
- Yanıtta adı geçen ama hiç çağrılmamış araçlar varsa (ör. "maskeledim" deyip `mask_entities` çağırmamak), LLM uyarılır.

En fazla 3 kez geri gönderilir. Bu kontroller testlerde gözlenen hatalara karşılık eklendi (bkz. 5.2).

## 3. MCP sunucusu ve araçlar

| Araç | Yöntem | Çıktı / karar sinyali |
|---|---|---|
| `analyze_readability_and_lexical` | TR: Ateşman (1997) `198.825 − 40.175·(hece/kelime) − 2.610·(kelime/cümle)`, hece = ünlü sayısı. EN: Flesch Reading Ease. TTR, MATTR, en uzun cümleler. | skor, seviye, `meets_target`, `gap` |
| `detect_pii_entities` | Regex + doğrulama: TCKN kontrol haneleri, IBAN mod-97, kredi kartı Luhn. Unvan/kurum kuralları. BERT NER (TR: `savasy/bert-base-turkish-ner-cased`, EN: `dslim/bert-base-NER`). Çakışmalar öncelik sırasıyla çözülür. | `pii_found`, türlere göre sayım |
| `mask_entities` | Sunucu varlıkları kendisi yeniden tespit eder ve ofsete göre değiştirir. Aynı değer aynı etiketi alır (`[PERSON_1]`). Ajan yalnızca **türleri** seçer. | yeni sürüm, maskelenmiş metin |
| `check_corpus_similarity` | TF-IDF, karakter n-gram (3–5) ve kosinüs benzerliği; doküman ve cümle düzeyinde. Karakter n-gram, Türkçenin eklemeli yapısına dayanıklıdır. | `exceeds_threshold`, en benzer pasajlar |
| `load_document`, `get_document`, `submit_revision` | Sürüm yönetimi. Yer tutucu bütünlüğü kontrol edilir, aynı metin reddedilir, revizyon sınırı (3) uygulanır. | sürüm, `placeholder_check`, `revisions_left` |

**Hata yönetimi.** Araç hataları MCP üzerinden `isError` olarak döner ve LLM bunları okuyup karar verir. Yakalanan durumlar: boş metin, bilinmeyen `doc_id`, geçersiz varlık türü, boş korpus, revizyon sınırı. Ajan tarafında ayrıca bilinmeyen araç adı, bozuk JSON argümanı, aynı hatalı çağrının tekrarı, LLM bağlantı hatası ve adım sınırı (14) ele alınır.

## 4. Kullanılan teknolojiler

Python 3.12, MCP Python SDK (FastMCP, 1.x), OpenAI Python istemcisi (OpenAI uyumlu uç nokta), Ollama, Qwen3 4B Instruct ve Qwen3 8B (yerel), Google Gemini 3.5 Flash (bulut, OpenAI uyumlu uç nokta), scikit-learn (TF-IDF), HuggingFace Transformers (NER), Rich (terminal arayüzü), pytest.

## 5. Test senaryoları ve sonuçlar

Sekiz senaryo, hocanın istediği test türlerini kapsar: tek araç, çok araç, ara sonuca göre karar (iki farklı senaryo), araç gerektirmeyen istek, hatalı araç çağrısı ve geçersiz girdi. Her senaryo iki kez çalıştırıldı. Değerlendirme betiği (`scripts/run_scenarios.py`) her çalıştırmada beklenen araçların çağrılıp çağrılmadığını ve gereksiz araçların çağrılmadığını kontrol eder. Örneğin PII bulunmayan metinde `mask_entities` çağrılmamalıdır. Okunabilirlik hedefinin tutup tutmadığı ayrıca raporlanır. Ayrıntılı tablolar `docs/MODEL_KARSILASTIRMA.md` dosyasındadır.

**5.1 Yerel model (Qwen3 4B, 16K bağlam)**

| # | Senaryo | Doğru araç kararı | Okunabilirlik hedefi | Ort. süre (s) |
|---|---|---|---|---|
| 1 | Tek araç (okunabilirlik ölç) | 2/2 | — | 15.6 |
| 2 | Çok araç (PII gizle + benzerlik) | 2/2 | — | 29.6 |
| 3 | PII yok → maskeleme atlanır, ortaokul hedefi için döngü | 2/2 | 0/2 | 112.0 |
| 4 | Benzerlik yüksek → yeniden yaz → tekrar ölç | 2/2 | — | 45.9 |
| 5 | Seçici maskeleme (kurum adları kalsın, EN) + lise hedefi | 2/2 | 2/2 | 45.3 |
| 6 | Araç gerektirmeyen soru | 2/2 | — | 13.1 |
| 7 | Var olmayan doküman (`doc_42`) | 2/2 | — | 4.8 |
| 8 | Boş dosya | 2/2 | — | 0.0 |

Ajan 16 çalıştırmanın hepsinde doğru araç kararını verdi. Aynı istek farklı metinlerde farklı zincirler üretti: Senaryo 3'te `pii_found: false` döndüğü için `mask_entities` hiç çağrılmadı, Senaryo 2'de ise çağrıldı. Senaryo 4'te benzerlik eşiği aşıldığı için metin yeniden yazıldı ve benzerlik tekrar ölçüldü. Senaryo 5'te İngilizce metinde yalnızca kurum adları dışındaki varlıklar maskelendi ve okunabilirlik 10.2 → 71.4 ile 7.9 → 75.0'e çıktı.

Okunabilirlik hedefi Senaryo 3'te iki turda da tutmadı. Ortaokul hedefi Ateşman ≥ 50'dir. Model metni −25.8'den 44.5'e ve 34.0'a kadar sadeleştirdi, ama 3 revizyon hakkı içinde 50'ye ulaşamadı. Ajan burada revizyon sınırına uydu, son sürümü ölçtü ve hedefin tutmadığını açıkça raporladı. Yani karar mekanizması doğru çalıştı, sınırlayıcı olan küçük modelin yeniden yazma kapasitesiydi.

**5.2 Başarısız sonuçların analizi: 4096 token bağlam**

İlk test turunda Ollama'nın varsayılan bağlamı (4096 token) kullanıldı. Sistem istemi ve araç şemaları tek başına ~2.5K token tuttuğundan, birkaç araç sonucundan sonra Ollama konuşmanın başını, yani **sistem istemini sessizce kesti**. Gözlenen hatalar:
- Model aynı aracı tekrar tekrar çağırdı ve adım sınırına (14) takıldı.
- 8B model `mask_entities`'i hiç çağırmadan yanıtında "PII 5 → 0" yazdı (araç çağrısı uydurma).
- Bir revizyon ölçülmeden yeni skor raporlandı.
- Revizyon hakkı varken hedefe ulaşmadan bitirildi.

Bu hatalar iki şekilde ele alındı. Birincisi kök neden düzeltildi: Modeller 16K bağlamla yeniden tanımlandı ve ajan açılışta bağlam uzunluğunu kontrol edip kısaysa uyarıyor. İkincisi, ajana model ne olursa olsun çalışan bir **tamamlanma kontrolü** eklendi (Bölüm 2). Düzeltmeden sonra aynı 4B model, Senaryo 3'teki 1/2 kararı 2/2'ye çıkardı ve senaryolar 2-4 kat hızlandı (Senaryo 3: 445 s → 112 s).

**5.3 Hız: yerel ve bulut modeli**

Ana demo (lise düzeyi + PII gizleme, NER açık) yerel 4B modelle ~560 saniye sürdü (okunabilirlik −23.5 → 39.9, hedef tuttu). Bu, 5 dakikalık sunum süresine sığmıyor. Aynı istek, ajan kodunda değişiklik yapmadan yalnızca `.env` ayarıyla `gemini-3.5-flash` modeline yönlendirildiğinde **7 adımda ~15 saniyede** tamamlandı. Okunabilirlik −23.5 → 31.4'e çıktı ve hedef tuttu; PII sayısı 7 → 1'e indi. Kalan bir `ORGANIZATION` varlığının gerçek bir sızıntı mı yoksa NER yanlış pozitifi mi olduğu incelenecek.

Gemini'ye geçerken iki uyumluluk sorunu çıktı:
1. Gemini 3, araç çağrılarına eklediği "thought signature" alanının bir sonraki istekte geri gönderilmesini istiyor. Ajan araç çağrılarını elle yeniden kurduğu için bu alan düşüyordu ve ikinci adımda HTTP 400 alınıyordu. Çözüm: Çağrılar `model_dump()` ile olduğu gibi geri gönderiliyor.
2. Ücretsiz katmanın sınırı dakikada 5, günde 20 istektir. Ajan dakikalık sınırda sağlayıcının önerdiği süre kadar bekleyip yeniden dener. Günlük kota dolduğunda ise beklemek yerine hemen durur. Bu kota yüzünden 8 senaryonun tamamı henüz Gemini ile çalıştırılamadı.

## 6. Avantajlar ve sınırlamalar

**Avantajlar**
- Ölçümler deterministik NLP araçlarından gelir, LLM skor uyduramaz. Tamamlanma kontrolü, ölçülmemiş bir sonucun raporlanmasını engeller.
- Gizlilik: LLM yerel çalışır, kişisel veriler bilgisayardan çıkmaz.
- Türkçe ve İngilizce desteklenir, dil otomatik algılanır.
- Güvenlik önlemleri (revizyon sınırı, aynı metni reddetme, yer tutucu kontrolü) sunucuda zorlanır, LLM'in davranışına bağlı değildir.

**Sınırlamalar**
- Ateşman ve Flesch yüzeysel formüllerdir (cümle ve kelime uzunluğu). Anlam bütünlüğünü ölçmezler.
- Karakter n-gram benzerliği, farklı kelimelerle anlatılmış (parafraz) kopyaları yakalayamaz. Embedding tabanlı bir benzerlik ölçümü gelecekte eklenebilir.
- Küçük yerel modeller yeniden yazmada zayıftır, büyük modeller ise yavaştır (bkz. Bölüm 5).
- NER kurulmadığında kişi adları yalnızca unvan kurallarıyla bulunabilir.
- Bulut bir LLM seçilirse metin, maskelenmeden önce sağlayıcıya gönderilmiş olur. Yani gizlilik ile hız arasında bir ödünleşim vardır.
- Gemini'nin ücretsiz katmanı (günde 20 istek) kapsamlı testlere yetmez.

## 7. Grup üyelerinin katkıları

| Üye | Katkı |
|---|---|
| Burak | *[doldurulacak]* |
| Buğra Enes Demirel | *[doldurulacak]* |
| Kemal | *[doldurulacak]* |
