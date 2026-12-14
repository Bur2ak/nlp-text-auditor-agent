# Model Karşılaştırması

Ajan kodu, MCP sunucusu ve sistem istemi bütün ölçümlerde aynıdır. Değişen tek şey `.env` dosyasındaki LLM ayarlarıdır. Ölçümler Apple M4 (16 GB) üzerinde, 11 Aralık 2026'da alındı.

Ham sonuçlar:
- Güncel yerel: [test_sonuclari_auditor-4b.md](test_sonuclari_auditor-4b.md)
- Eski 4096 bağlam (hata analizi için): [eski_4096_baglam/](eski_4096_baglam/)

## 1. Senaryo testleri: yerel Qwen3 4B, 16K bağlam (`auditor-4b`, 8 senaryo × 2 tur)

| # | Senaryo | Doğru araç kararı | Okunabilirlik hedefi | Ort. süre (s) |
|---|---|---|---|---|
| 1 | Tek araç | 2/2 | — | 15.6 |
| 2 | Çok araç (PII gizle + benzerlik) | 2/2 | — | 29.6 |
| 3 | PII yok → maskeleme atlanır, ortaokul hedefi için döngü | 2/2 | 0/2 | 112.0 |
| 4 | Benzerlik yüksek → yeniden yaz → tekrar ölç | 2/2 | — | 45.9 |
| 5 | Seçici maskeleme (kurum adları kalsın, EN) + lise hedefi | 2/2 | 2/2 | 45.3 |
| 6 | Araç gerektirmeyen soru | 2/2 | — | 13.1 |
| 7 | Hatalı istek (`doc_42` yok) | 2/2 | — | 4.8 |
| 8 | Geçersiz girdi (boş dosya) | 2/2 | — | 0.0 |
| | **Toplam** | **16/16** | **2/4** | |

**Senaryo 3'te hedef neden tutmadı?** Ortaokul hedefi Ateşman ≥ 50 demek. Model metni iki turda da sadeleştirdi (−25.8 → 44.5 ve −25.8 → 34.0), ama 3 revizyon hakkı bitmeden 50'ye ulaşamadı. Ajan burada doğru davrandı: Revizyon sınırına uydu, son sürümü ölçtü ve hedefin tutmadığını açıkça raporladı. Başarısızlık modelin yeniden yazma kapasitesinde, karar mekanizmasında değil.

## 2. Bağlam uzunluğunun etkisi: aynı model, 4096 ve 16K

| # | 4096 bağlam: karar / süre (s) | 16K bağlam: karar / süre (s) |
|---|---|---|
| 1 | 2/2 · 55.6 | 2/2 · 15.6 |
| 2 | 2/2 · 118.5 | 2/2 · 29.6 |
| 3 | **1/2** · 444.9 | 2/2 · 112.0 |
| 4 | 2/2 · 74.9 | 2/2 · 45.9 |
| 5 | 2/2 · 71.8 | 2/2 · 45.3 |
| 6 | 2/2 · 17.5 | 2/2 · 13.1 |
| 7 | 2/2 · 5.7 | 2/2 · 4.8 |

Ollama varsayılan olarak 4096 token bağlamla çalışır. Sistem istemi ve 7 aracın şeması tek başına ~2.5K token tutar. Birkaç araç sonucundan sonra bağlam doluyor ve Ollama konuşmanın **başını, yani sistem istemini sessizce kesiyordu**. Belirtiler: aynı aracı tekrar tekrar çağırma, araç çağırmadan "maskeledim" deme ve çok yavaş çalışma. 8B modelde bir kez araç çağrısı uydurma da görüldü. Bağlamı `num_ctx 16384` ile artırmak (`scripts/ollama_modelleri_kur.sh`) bu sorunları çözdü ve senaryoları 2-4 kat hızlandırdı. Ajan artık açılışta bağlamı kontrol ediyor ve kısaysa uyarıyor.

## 3. Hız: ana demo (yerel ve Gemini)

İstek: *"Bu metni lise düzeyine indir ve kişisel verileri gizle"*, `examples/tr_pii_akademik.txt`, NER açık.

| Model | Süre | Adım | Okunabilirlik (lise ≥ 30) | PII |
|---|---|---|---|---|
| `auditor-4b` (yerel, 16K) | ~560 s | 14 (adım sınırı) | −23.5 → 39.9 ✓ | 7 → kayıt yok |
| `gemini-3.5-flash` (bulut) | **~15 s** | 7 | −23.5 → 31.4–38.8 ✓ | 7 → 0–1 |

Gemini satırı 11 Aralık'taki birkaç çalıştırmanın aralığıdır (ham çıktılar repoda saklanmadı). Bir çalıştırmada yeniden yazımdan sonra NER'in bulduğu 1 `ORGANIZATION` kaldı ve ajan bunu maskelemeden bitirdi. Bunun gerçek bir sızıntı mı, yoksa sadeleştirilmiş metindeki bir NER yanlış pozitifi mi olduğu incelenmedi. Bir çalıştırma da Gemini'nin geçici HTTP 503 hatasıyla son adımda durdu; bu yüzden 5xx hatalarında yeniden deneme eklendi.

**Gemini ücretsiz katmanının sınırları:** Dakikada 5 istek, model başına günde 20 istek. Bir ana demo ~8 istek harcar. 8 senaryo × 2 tur ise ~130 istek gerektirir. Bu yüzden Gemini'yle tam senaryo testi henüz yapılmadı. Kota elverdikçe şu komutla eklenecek:

```bash
uv run python -m scripts.run_scenarios 1 2 --merge   # .env'de Gemini seçiliyken, günde birkaç senaryo
```

## 4. Sonuç

- **Karar kalitesi** (hangi aracın ne zaman çağrılacağı) küçük yerel modelde de yeterli: 16/16.
- **Yeniden yazma kalitesi** model boyutuna bağlı. 4B model zor hedeflerde (ortaokul) 3 revizyonda yetişemiyor.
- **Hız** canlı demo için belirleyici. Yerel 4B ana demoyu ~9 dakikada, Gemini ~15 saniyede bitiriyor. Demoda Gemini kullanılıyor.
- **Gizlilik:** Gerçek kişisel veri içeren metinlerde yerel model tercih edilmeli. Bulut modelinde metin, maskelenmeden önce sağlayıcıya gider.
