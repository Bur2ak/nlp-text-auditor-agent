# Test Sonuçları · `qwen3:8b`

2026-12-11 02:12 · 2 tur

## Özet

| # | Durum | Doğru araç kararı | Okunabilirlik hedefi | Ort. süre (s) |
|---|---|---|---|---|
| 1 | Tek araç | 2/2 | — | 38.1 |
| 2 | Çok araç | 2/2 | — | 65.8 |
| 3 | Ara sonuca göre karar (PII yok → maskeleme atlanır, döngü) | 2/2 | 1/2 | 289.3 |
| 4 | Ara sonuca göre karar (benzerlik yüksek → yeniden yaz → tekrar ölç) | 2/2 | — | 179.2 |
| 5 | Seçici maskeleme (kurum adları kalsın) | 2/2 | 1/2 | 642.5 |
| 6 | Araç gerektirmeyen | 2/2 | — | 66.6 |
| 7 | Hatalı araç çağrısı / geçersiz istek | 2/2 | — | 35.7 |
| 8 | Geçersiz girdi (boş dosya) | 2/2 | — | 0.1 |

## Ayrıntı

| # | Tur | Durum | Kullanıcı isteği | Çağrılan araçlar | Sonuç | Not | Okunabilirlik | Hedef | Süre (s) |
|---|---|---|---|---|---|---|---|---|---|
| 1 | 1 | Tek araç | Bu metnin okunabilirlik skoru ve kelime çeşitliliği nedir? | load_document, analyze_readability_and_lexical | Başarılı |  | -25.8 | — | 28.5 |
| 2 | 1 | Çok araç | Bu metindeki kişisel verileri gizle ve korpusla benzerliğini kontrol et. | load_document, detect_pii_entities, mask_entities, check_corpus_similarity | Başarılı |  |  | — | 33.9 |
| 3 | 1 | Ara sonuca göre karar (PII yok → maskeleme atlanır, döngü) | Bu metni ortaokul düzeyinde okunabilir hale getir, kişisel veri varsa gizle. | load_document, detect_pii_entities, analyze_readability_and_lexical, submit_revision, analyze_readability_and_lexical, submit_revision, analyze_readability_and_lexical, submit_revision | Başarılı |  | -25.8 → 24.9 → 47.2 | ✗ | 257.4 |
| 4 | 1 | Ara sonuca göre karar (benzerlik yüksek → yeniden yaz → tekrar ölç) | Bu metin korpustaki kaynaklara çok mu benziyor? Benzerlik yüksekse özgün hale getir. | load_document, check_corpus_similarity, get_document, submit_revision, check_corpus_similarity, submit_revision, check_corpus_similarity, submit_revision(✗), analyze_readability_and_lexical | Başarılı |  | 46.8 | — | 212.5 |
| 5 | 1 | Seçici maskeleme (kurum adları kalsın) | Hide personal data in this text but keep institution names, then make it readable for high school students. | load_document, detect_pii_entities, mask_entities, analyze_readability_and_lexical, submit_revision, analyze_readability_and_lexical, submit_revision, analyze_readability_and_lexical, submit_revision, analyze_readability_and_lexical | Başarılı |  | 7.9 → 37.0 → 49.5 → 52.9 | ✓ | 479.1 |
| 6 | 1 | Araç gerektirmeyen | Type-Token Ratio nedir, ne işe yarar? | — | Başarılı |  |  | — | 39.2 |
| 7 | 1 | Hatalı araç çağrısı / geçersiz istek | doc_42 numaralı dokümandaki kişisel verileri bul. | detect_pii_entities(✗) | Başarılı |  |  | — | 22.2 |
| 8 | 1 | Geçersiz girdi (boş dosya) | Bu metnin okunabilirliğini ölç. | load_document(✗) | Başarılı |  |  | — | 0.0 |
| 1 | 2 | Tek araç | Bu metnin okunabilirlik skoru ve kelime çeşitliliği nedir? | load_document, analyze_readability_and_lexical | Başarılı |  | -25.8 | — | 47.7 |
| 2 | 2 | Çok araç | Bu metindeki kişisel verileri gizle ve korpusla benzerliğini kontrol et. | load_document, detect_pii_entities, mask_entities, check_corpus_similarity | Başarılı |  |  | — | 97.6 |
| 3 | 2 | Ara sonuca göre karar (PII yok → maskeleme atlanır, döngü) | Bu metni ortaokul düzeyinde okunabilir hale getir, kişisel veri varsa gizle. | load_document, detect_pii_entities, analyze_readability_and_lexical, submit_revision, analyze_readability_and_lexical, submit_revision, analyze_readability_and_lexical | Başarılı |  | -25.8 → 30.7 → 52.0 | ✓ | 321.2 |
| 4 | 2 | Ara sonuca göre karar (benzerlik yüksek → yeniden yaz → tekrar ölç) | Bu metin korpustaki kaynaklara çok mu benziyor? Benzerlik yüksekse özgün hale getir. | load_document, check_corpus_similarity, get_document, submit_revision, check_corpus_similarity | Başarılı |  |  | — | 146.0 |
| 5 | 2 | Seçici maskeleme (kurum adları kalsın) | Hide personal data in this text but keep institution names, then make it readable for high school students. | load_document, detect_pii_entities, mask_entities, analyze_readability_and_lexical, get_document, submit_revision, analyze_readability_and_lexical, submit_revision, analyze_readability_and_lexical, submit_revision, analyze_readability_and_lexical | Başarılı |  | 7.9 → 45.0 → 47.7 → 45.5 | ✗ | 806.0 |
| 6 | 2 | Araç gerektirmeyen | Type-Token Ratio nedir, ne işe yarar? | — | Başarılı |  |  | — | 93.9 |
| 7 | 2 | Hatalı araç çağrısı / geçersiz istek | doc_42 numaralı dokümandaki kişisel verileri bul. | detect_pii_entities(✗) | Başarılı |  |  | — | 49.2 |
| 8 | 2 | Geçersiz girdi (boş dosya) | Bu metnin okunabilirliğini ölç. | load_document(✗) | Başarılı |  |  | — | 0.1 |
