# Test Sonuçları · `qwen3:4b-instruct-2507-q4_K_M`

2026-12-11 02:14 · 2 tur

## Özet

| # | Durum | Doğru araç kararı | Okunabilirlik hedefi | Ort. süre (s) |
|---|---|---|---|---|
| 1 | Tek araç | 2/2 | — | 55.6 |
| 2 | Çok araç | 2/2 | — | 118.5 |
| 3 | Ara sonuca göre karar (PII yok → maskeleme atlanır, döngü) | 1/2 | 0/2 | 444.9 |
| 4 | Ara sonuca göre karar (benzerlik yüksek → yeniden yaz → tekrar ölç) | 2/2 | — | 74.9 |
| 5 | Seçici maskeleme (kurum adları kalsın) | 2/2 | 2/2 | 71.8 |
| 6 | Araç gerektirmeyen | 2/2 | — | 17.5 |
| 7 | Hatalı araç çağrısı / geçersiz istek | 2/2 | — | 5.7 |
| 8 | Geçersiz girdi (boş dosya) | 2/2 | — | 0.0 |

## Ayrıntı

| # | Tur | Durum | Kullanıcı isteği | Çağrılan araçlar | Sonuç | Not | Okunabilirlik | Hedef | Süre (s) |
|---|---|---|---|---|---|---|---|---|---|
| 1 | 1 | Tek araç | Bu metnin okunabilirlik skoru ve kelime çeşitliliği nedir? | load_document, analyze_readability_and_lexical | Başarılı |  | -25.8 | — | 100.6 |
| 2 | 1 | Çok araç | Bu metindeki kişisel verileri gizle ve korpusla benzerliğini kontrol et. | load_document, detect_pii_entities, mask_entities, detect_pii_entities, check_corpus_similarity | Başarılı |  |  | — | 207.8 |
| 3 | 1 | Ara sonuca göre karar (PII yok → maskeleme atlanır, döngü) | Bu metni ortaokul düzeyinde okunabilir hale getir, kişisel veri varsa gizle. | load_document, analyze_readability_and_lexical, detect_pii_entities, get_document, submit_revision, analyze_readability_and_lexical, submit_revision(✗), get_document, submit_revision, analyze_readability_and_lexical, submit_revision(✗), get_document, submit_revision(✗), get_document, submit_revision | Başarısız | durum max_steps (beklenen completed) | -25.8 → 10.4 → 9.3 | ✗ | 660.0 |
| 4 | 1 | Ara sonuca göre karar (benzerlik yüksek → yeniden yaz → tekrar ölç) | Bu metin korpustaki kaynaklara çok mu benziyor? Benzerlik yüksekse özgün hale getir. | load_document, check_corpus_similarity, get_document, submit_revision, check_corpus_similarity | Başarılı |  |  | — | 75.1 |
| 5 | 1 | Seçici maskeleme (kurum adları kalsın) | Hide personal data in this text but keep institution names, then make it readable for high school students. | load_document, detect_pii_entities, mask_entities, detect_pii_entities, mask_entities, detect_pii_entities, analyze_readability_and_lexical, get_document, submit_revision, get_document, detect_pii_entities, analyze_readability_and_lexical | Başarılı |  | 10.2 → 69.7 | ✓ | 91.1 |
| 6 | 1 | Araç gerektirmeyen | Type-Token Ratio nedir, ne işe yarar? | — | Başarılı |  |  | — | 16.2 |
| 7 | 1 | Hatalı araç çağrısı / geçersiz istek | doc_42 numaralı dokümandaki kişisel verileri bul. | detect_pii_entities(✗) | Başarılı |  |  | — | 4.5 |
| 8 | 1 | Geçersiz girdi (boş dosya) | Bu metnin okunabilirliğini ölç. | load_document(✗) | Başarılı |  |  | — | 0.0 |
| 1 | 2 | Tek araç | Bu metnin okunabilirlik skoru ve kelime çeşitliliği nedir? | load_document, analyze_readability_and_lexical | Başarılı |  | -25.8 | — | 10.7 |
| 2 | 2 | Çok araç | Bu metindeki kişisel verileri gizle ve korpusla benzerliğini kontrol et. | load_document, detect_pii_entities, mask_entities, detect_pii_entities, check_corpus_similarity | Başarılı |  |  | — | 29.1 |
| 3 | 2 | Ara sonuca göre karar (PII yok → maskeleme atlanır, döngü) | Bu metni ortaokul düzeyinde okunabilir hale getir, kişisel veri varsa gizle. | load_document, analyze_readability_and_lexical, detect_pii_entities, get_document, submit_revision, analyze_readability_and_lexical, get_document, submit_revision, analyze_readability_and_lexical, get_document, submit_revision, analyze_readability_and_lexical, get_document, submit_revision(✗) | Başarılı |  | -25.8 → 9.9 → 12.7 → 29.4 | ✗ | 229.7 |
| 4 | 2 | Ara sonuca göre karar (benzerlik yüksek → yeniden yaz → tekrar ölç) | Bu metin korpustaki kaynaklara çok mu benziyor? Benzerlik yüksekse özgün hale getir. | load_document, check_corpus_similarity, get_document, submit_revision, check_corpus_similarity | Başarılı |  |  | — | 74.7 |
| 5 | 2 | Seçici maskeleme (kurum adları kalsın) | Hide personal data in this text but keep institution names, then make it readable for high school students. | load_document, detect_pii_entities, mask_entities, detect_pii_entities, analyze_readability_and_lexical, get_document, submit_revision, analyze_readability_and_lexical | Başarılı |  | 7.9 → 75.0 | ✓ | 52.4 |
| 6 | 2 | Araç gerektirmeyen | Type-Token Ratio nedir, ne işe yarar? | — | Başarılı |  |  | — | 18.9 |
| 7 | 2 | Hatalı araç çağrısı / geçersiz istek | doc_42 numaralı dokümandaki kişisel verileri bul. | detect_pii_entities(✗) | Başarılı |  |  | — | 6.9 |
| 8 | 2 | Geçersiz girdi (boş dosya) | Bu metnin okunabilirliğini ölç. | load_document(✗) | Başarılı |  |  | — | 0.0 |
