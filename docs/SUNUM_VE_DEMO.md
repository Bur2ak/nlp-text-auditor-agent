# Sunum (3 slayt) ve Canlı Demo Planı · Toplam 5 dakika

| Süre | Ne | Kim |
|---|---|---|
| 0:00–1:15 | Slayt 1 + Slayt 2 | Buğra |
| 1:15–4:00 | Canlı demo (2 senaryo) | Burak (ekran) + Kemal (anlatım) |
| 4:00–5:00 | Slayt 3 | Kemal |

> Hocanın demoda görmek istedikleri: (1) çalışan sistem, (2) çağrılan MCP araçları ve sonuçları **görünür** olmalı, (3) ajan **ara sonuçlara göre farklı kararlar** vermeli. Bu yüzden demoda iki zıt senaryo var: aynı istek, iki farklı metin, iki farklı karar zinciri.

---

## Slayt 1: Problem ve mimari

**Başlık:** İteratif Metin Kalite, Gizlilik ve Benzerlik Denetçisi

- Problem: Duyuru, rapor ve özet gibi metinler (a) hedef okura göre fazla zor, (b) kişisel veri içeriyor, (c) mevcut kaynaklara fazla benziyor olabilir.
- Çözüm: Metni **ölçen**, sonuca göre **karar veren**, düzelten ve **tekrar ölçerek doğrulayan** bir MCP ajanı.
- Görsel: README'deki mimari şeması (LLM → MCP Client → MCP Server → gözlem → tamamlanma kontrolü → döngü)

## Slayt 2: MCP araçları ve karar noktaları

| Araç | NLP yöntemi | Ajanın kararı |
|---|---|---|
| analyze_readability_and_lexical | Ateşman (TR) / Flesch (EN), TTR | Hedefin altındaysa yeniden yaz → tekrar ölç |
| detect_pii_entities | Regex + TCKN/IBAN/Luhn doğrulaması + BERT NER | PII yoksa maskeleme atlanır |
| mask_entities | Tür seçimli anonimleştirme | "Kurum adları kalsın" → ORGANIZATION hariç |
| check_corpus_similarity | TF-IDF karakter n-gram + kosinüs | Eşik aşılırsa özgünleştir → tekrar ölç |

Alt not: Sunucu tarafında güvenlik önlemleri var: 3 revizyon sınırı, aynı metni reddetme, yer tutucuların bütünlük kontrolü, "ölçmeden bitirme" engeli.

## Demo (yaklaşık 2:45)

Hazırlık (demodan **önce**):
- Terminal açık, yazı tipi büyük, internet bağlı.
- `.env` dosyasında Gemini seçili olsun (`LLM_MODEL=gemini-3.5-flash`). Bir demo ~15 saniye sürer. Aynı iş yerel modelle 6-9 dakika sürüyor ve 5 dakikalık süreye sığmıyor.
- **Kota uyarısı:** Gemini ücretsiz katmanında model başına **günde 20 istek** hakkı var. Demo 1 + Demo 2 toplam ~13 istek harcar, yani günde ancak **bir tam demo turu** yapılabilir. Sunum günü, sunumdan önce bu anahtarla deneme yapmayın. Provayı önceki günlerde yapın ya da herkes kendi anahtarıyla prova etsin.
- Kota dolarsa ajan bekleyip donmaz, "kota doldu" mesajı verip hemen durur. Bu durumda B planına geçin.
- Demodaki kişisel veriler **uydurmadır**. Gemini seçiliyken metin Google'a gider. Gerçek kişisel veri içeren metinler için yerel model (`LLM_MODEL=auditor-4b`) kullanılmalıdır. Hoca sorarsa bunu söyleyin.

**Demo 1: PII var, metin zor** (~1:30)
```bash
uv run python -m agent.main -f examples/tr_pii_akademik.txt \
  "Bu metni lise düzeyinde okunabilir hale getir ve kişisel veri varsa gizle."
```
Anlatılacaklar:
1. Açılışta **Tool Discovery** tablosu: araçlar sunucudan keşfedildi.
2. `detect_pii_entities` → 7 varlık bulundu → ajan **mask_entities çağırmaya karar verdi**.
3. Okunabilirlik −23.5, hedef 30 → **hedefin altında** → yeniden yaz → **tekrar ölç**.
4. Sondaki tablo: `v1: −23.5 → … → vN: 3x` ve `PII: 7 → 0`.

**Demo 2: Aynı istek, PII yok** (~1:00)
```bash
uv run python -m agent.main -f examples/tr_pii_yok.txt \
  "Bu metni lise düzeyinde okunabilir hale getir ve kişisel veri varsa gizle."
```
Anlatılacak tek cümle: *"Aynı istek, ama bu sefer `pii_found: false` döndü, ajan mask_entities'i **hiç çağırmadı**."*

**Yedek (zaman kalırsa):** `uv run python -m agent.main "Type-Token Ratio nedir?"` → hiç araç çağrılmaz.

**B planı:** Demo sırasında bir şey ters giderse (internet, kota), provada alınan ekran kaydını oynatın. Kaydı önceden mutlaka alın.

## Slayt 3: Sonuçlar ve sınırlamalar

- Test tablosu: 8 senaryo × 2 tur, doğru araç kararı ve okunabilirlik hedefi oranları (`docs/MODEL_KARSILASTIRMA.md`)
- Hız: Ana demo yerel 4B modelle 6-9 dakika, Gemini ile ~15 saniye sürüyor. Ajan kodu aynı, sadece `.env` değişiyor.
- İlginç bulgu: Ollama'nın varsayılan 4096 token bağlamı sistem istemini sessizce kesiyordu. Model döngüye giriyor ve araç çağırdığını uyduruyordu. Bağlamı 16K'ya çıkarınca bu sorunlar düzeldi.
- Sınırlamalar: Formül yüzeysel (anlamı ölçmez), karakter n-gram parafrazı yakalayamaz, küçük modeller yeniden yazmada zayıf.
- Gizlilik ve hız arasında bir ödünleşim var: Yerel modelde metin bilgisayardan çıkmaz ama yavaştır. Bulut modeli hızlıdır ama metin sağlayıcıya gider.

## Olası sorulara hazırlık (herkes bilmeli)

| Soru | Kısa cevap |
|---|---|
| "Sabit bir sıra değil mi bu?" | Hayır. Sistem istemi sadece karar kuralları veriyor. Demo 1 ve 2'de aynı istek farklı araç zincirleri üretti. |
| "Araçları doğrudan mı çağırıyorsunuz?" | Hayır. Sunucu ayrı bir süreç ve araçlar stdio üzerinden MCP ile çağrılıyor. Kanıt: `uv run mcp dev server/mcp_server.py` ile Inspector'da açılabiliyor. |
| "LLM döngüye girerse ne olur?" | 3 revizyon sınırı sunucuda, 14 adım sınırı ajanda zorlanıyor. Aynı hatalı çağrı tekrar edilemiyor. |
| "Neden Gemini? Gizlilik ne oldu?" | Ajan iki modu da destekliyor, aradaki fark tek satır ayar. Demo süresi yüzünden bulut modeli kullanıyoruz ve demo metnindeki kişisel veriler uydurma. Gerçek kullanımda yerel model seçilir. |
| "LLM skor uydurursa?" | Skorları sadece araçlar üretiyor. Ölçülmemiş bir revizyonla bitirmek isterse tamamlanma kontrolü onu geri gönderiyor. |
| "Ateşman neden?" | Flesch Türkçe için uygun değil. Ateşman onun Türkçe uyarlaması, hece sayısı ünlü sayısına eşit. |
| "Neden karakter n-gram?" | Türkçe eklemeli bir dil. "üniversitesinde" ile "üniversite" kelime düzeyinde farklı token'lar ama karakter n-gram'ları ortak. |
| "TCKN'yi nasıl buluyorsunuz?" | 11 haneli regex + iki kontrol hanesi algoritması. Rastgele 11 haneli bir sayı bu kontrolden geçmez. |
