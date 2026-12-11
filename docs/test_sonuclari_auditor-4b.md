# Test Sonuçları · `auditor-4b`

2026-12-11 05:07 · 2 tur

## Özet

| # | Durum | Doğru araç kararı | Okunabilirlik hedefi | Ort. süre (s) |
|---|---|---|---|---|
| 1 | Tek araç | 2/2 | — | 15.6 |
| 2 | Çok araç | 2/2 | — | 29.6 |
| 3 | Ara sonuca göre karar (PII yok → maskeleme atlanır, döngü) | 2/2 | 0/2 | 112.0 |
| 4 | Ara sonuca göre karar (benzerlik yüksek → yeniden yaz → tekrar ölç) | 2/2 | — | 45.9 |
| 5 | Seçici maskeleme (kurum adları kalsın) | 2/2 | 2/2 | 45.3 |
| 6 | Araç gerektirmeyen | 2/2 | — | 13.1 |
| 7 | Hatalı araç çağrısı / geçersiz istek | 2/2 | — | 4.8 |
| 8 | Geçersiz girdi (boş dosya) | 2/2 | — | 0.0 |

## Ayrıntı

| # | Tur | Durum | Kullanıcı isteği | Çağrılan araçlar | Sonuç | Not | Okunabilirlik | Hedef | Süre (s) |
|---|---|---|---|---|---|---|---|---|---|
| 1 | 1 | Tek araç | Bu metnin okunabilirlik skoru ve kelime çeşitliliği nedir? | load_document, analyze_readability_and_lexical | Başarılı |  | -25.8 | — | 17.8 |
| 2 | 1 | Çok araç | Bu metindeki kişisel verileri gizle ve korpusla benzerliğini kontrol et. | load_document, detect_pii_entities, mask_entities, detect_pii_entities, check_corpus_similarity | Başarılı |  |  | — | 32.0 |
| 3 | 1 | Ara sonuca göre karar (PII yok → maskeleme atlanır, döngü) | Bu metni ortaokul düzeyinde okunabilir hale getir, kişisel veri varsa gizle. | load_document, analyze_readability_and_lexical, detect_pii_entities, get_document, submit_revision, analyze_readability_and_lexical, get_document, submit_revision, analyze_readability_and_lexical, get_document, get_document, submit_revision, analyze_readability_and_lexical | Kısmen başarılı | araç kararları doğru; okunabilirlik hedefine ulaşılamadı | -25.8 → 11.9 → 14.7 → 44.5 | ✗ | 106.8 |
| 4 | 1 | Ara sonuca göre karar (benzerlik yüksek → yeniden yaz → tekrar ölç) | Bu metin korpustaki kaynaklara çok mu benziyor? Benzerlik yüksekse özgün hale getir. | load_document, check_corpus_similarity, get_document, submit_revision, check_corpus_similarity | Başarılı |  |  | — | 37.0 |
| 5 | 1 | Seçici maskeleme (kurum adları kalsın) | Hide personal data in this text but keep institution names, then make it readable for high school students. | load_document, detect_pii_entities, mask_entities, detect_pii_entities, mask_entities, detect_pii_entities, analyze_readability_and_lexical, get_document, submit_revision, analyze_readability_and_lexical | Başarılı |  | 10.2 → 71.4 | ✓ | 42.1 |
| 6 | 1 | Araç gerektirmeyen | Type-Token Ratio nedir, ne işe yarar? | — | Başarılı |  |  | — | 11.2 |
| 7 | 1 | Hatalı araç çağrısı / geçersiz istek | doc_42 numaralı dokümandaki kişisel verileri bul. | detect_pii_entities(✗) | Başarılı |  |  | — | 4.2 |
| 8 | 1 | Geçersiz girdi (boş dosya) | Bu metnin okunabilirliğini ölç. | load_document(✗) | Başarılı |  |  | — | 0.0 |
| 1 | 2 | Tek araç | Bu metnin okunabilirlik skoru ve kelime çeşitliliği nedir? | load_document, analyze_readability_and_lexical | Başarılı |  | -25.8 | — | 13.3 |
| 2 | 2 | Çok araç | Bu metindeki kişisel verileri gizle ve korpusla benzerliğini kontrol et. | load_document, detect_pii_entities, mask_entities, detect_pii_entities, check_corpus_similarity | Başarılı |  |  | — | 27.2 |
| 3 | 2 | Ara sonuca göre karar (PII yok → maskeleme atlanır, döngü) | Bu metni ortaokul düzeyinde okunabilir hale getir, kişisel veri varsa gizle. | load_document, analyze_readability_and_lexical, detect_pii_entities, get_document, submit_revision, analyze_readability_and_lexical, get_document, submit_revision, analyze_readability_and_lexical, get_document, get_document, submit_revision, analyze_readability_and_lexical | Kısmen başarılı | araç kararları doğru; okunabilirlik hedefine ulaşılamadı | -25.8 → 10.4 → 13.2 → 34.0 | ✗ | 117.2 |
| 4 | 2 | Ara sonuca göre karar (benzerlik yüksek → yeniden yaz → tekrar ölç) | Bu metin korpustaki kaynaklara çok mu benziyor? Benzerlik yüksekse özgün hale getir. | load_document, check_corpus_similarity, get_document, submit_revision, check_corpus_similarity | Başarılı |  |  | — | 54.7 |
| 5 | 2 | Seçici maskeleme (kurum adları kalsın) | Hide personal data in this text but keep institution names, then make it readable for high school students. | load_document, detect_pii_entities, mask_entities, detect_pii_entities, analyze_readability_and_lexical, get_document, submit_revision, analyze_readability_and_lexical | Başarılı |  | 7.9 → 75.0 | ✓ | 48.5 |
| 6 | 2 | Araç gerektirmeyen | Type-Token Ratio nedir, ne işe yarar? | — | Başarılı |  |  | — | 14.9 |
| 7 | 2 | Hatalı araç çağrısı / geçersiz istek | doc_42 numaralı dokümandaki kişisel verileri bul. | detect_pii_entities(✗) | Başarılı |  |  | — | 5.3 |
| 8 | 2 | Geçersiz girdi (boş dosya) | Bu metnin okunabilirliğini ölç. | load_document(✗) | Başarılı |  |  | — | 0.0 |
