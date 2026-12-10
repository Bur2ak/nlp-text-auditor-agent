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

1. **LLM (planlama ve karar):** Varsayılan model, Ollama üzerinde yerel çalışan Qwen3'tür. Ajan OpenAI uyumlu bir API kullandığı için bulut modellerine (Gemini, Claude) tek bir yapılandırma satırıyla geçilebilir.
2. **MCP Client (ajan döngüsü):** MCP sunucusunu stdio üzerinden alt süreç olarak başlatır. Araçları `list_tools()` ile **keşfeder**, yani araç adları ve şemaları kodda sabit yazılı değildir. LLM'in istediği araçları `call_tool()` ile çağırır ve sonuçları gözlem olarak LLM'e geri verir.
3. **MCP Server (FastMCP):** NLP araçlarını ve dokümanların sürüm geçmişini barındırır.

**Karar mekanizması.** Sistem istemi araçlar için sabit bir sıra vermez, yalnızca karar kuralları tanımlar. Örnekler: "`pii_found` false ise maskeleme yapma", "`target.meets_target` false ise yeniden yaz ve tekrar ölç", "benzerlik eşiği aşıldıysa ilgili cümleleri özgünleştir", "kavramsal bir soruysa araç çağırma". Böylece aynı istek, farklı metinlerde farklı araç zincirleri üretir.

**Durum yönetimi.** Durum iki katmanda tutulur:
- **Sunucu:** Her doküman bir `doc_id` alır. Her maskeleme ya da yeniden yazım yeni bir sürüm oluşturur ve her sürümün skorları saklanır. Bu sayede uzun metin her araç çağrısında LLM'den tekrar geçmez.
- **Ajan:** Adım sayısı, çağrı geçmişi ve skorların sürümlere göre değişimi (`AgentState`) tutulur.

**Tamamlanma kontrolü.** LLM araç çağırmayı bıraktığında ajan hemen bitirmez. Son revizyonun ölçülüp ölçülmediğini kontrol eder. Ölçülmediyse LLM'i döngüye geri gönderir. Bu kontrol, testlerde gözlenen "ölçülmemiş skoru raporlama" hatasını önlemek için eklendi.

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

Python 3.12, MCP Python SDK (FastMCP, 1.x), OpenAI Python istemcisi (OpenAI uyumlu uç nokta), Ollama, Qwen3 4B Instruct ve Qwen3 8B, scikit-learn (TF-IDF), HuggingFace Transformers (NER), Rich (terminal arayüzü), pytest.

## 5. Test senaryoları ve sonuçlar

<<SONUÇLAR>>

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
- Bulut bir LLM seçilirse metin, maskelenmeden önce sağlayıcıya gönderilmiş olur.

## 7. Grup üyelerinin katkıları

| Üye | Katkı |
|---|---|
| Burak | *[doldurulacak]* |
| Buğra Enes Demirel | *[doldurulacak]* |
| Kemal | *[doldurulacak]* |
