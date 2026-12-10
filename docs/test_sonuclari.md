# Test Sonuçları

Model: `qwen3:4b-instruct-2507-q4_K_M` · 2026-12-10 17:05

| # | Durum | Kullanıcı isteği | Çağrılan araçlar | Sonuç | Not | Okunabilirlik | Süre (s) |
|---|---|---|---|---|---|---|---|
| 1 | Tek araç | Bu metnin okunabilirlik skoru ve kelime çeşitliliği nedir? | load_document, analyze_readability_and_lexical | Başarılı |  | -25.8 | 31.3 |
| 2 | Çok araç | Bu metindeki kişisel verileri gizle ve korpusla benzerliğini kontrol et. | load_document, detect_pii_entities, mask_entities, detect_pii_entities, check_corpus_similarity | Başarılı |  |  | 44.3 |
| 3 | Ara sonuca göre karar (PII yok → maskeleme atlanır, döngü) | Bu metni ortaokul düzeyinde okunabilir hale getir, kişisel veri varsa gizle. | load_document, analyze_readability_and_lexical, detect_pii_entities, get_document, submit_revision, analyze_readability_and_lexical, submit_revision(✗), get_document, submit_revision, analyze_readability_and_lexical, submit_revision(✗), get_document, submit_revision(✗) | Başarılı |  | -25.8 → 7.4 → 6.2 | 293.5 |
| 4 | Ara sonuca göre karar (benzerlik yüksek → yeniden yaz → tekrar ölç) | Bu metin korpustaki kaynaklara çok mu benziyor? Benzerlik yüksekse özgün hale getir. | load_document, check_corpus_similarity, submit_revision, check_corpus_similarity | Başarılı |  |  | 74.0 |
| 5 | Seçici maskeleme (kurum adları kalsın) | Hide personal data in this text but keep institution names, then make it readable for high school students. | load_document, detect_pii_entities, mask_entities, detect_pii_entities, analyze_readability_and_lexical, get_document, submit_revision, analyze_readability_and_lexical | Başarılı |  | 7.9 → 71.4 | 79.9 |
| 6 | Araç gerektirmeyen | Type-Token Ratio nedir, ne işe yarar? | — | Başarılı |  |  | 28.5 |
| 7 | Hatalı araç çağrısı / geçersiz istek | doc_42 numaralı dokümandaki kişisel verileri bul. | detect_pii_entities(✗) | Başarılı |  |  | 8.5 |
| 8 | Geçersiz girdi (boş dosya) | Bu metnin okunabilirliğini ölç. | load_document(✗) | Başarılı |  |  | 0.0 |
