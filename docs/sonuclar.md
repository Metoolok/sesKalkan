# Ölçüm sonuçları

Bu sayfa, README'deki özetin arkasındaki bütün deneyleri içerir. Kısa bilgi için [README](../README.md) yeterlidir.

## Erken uyarı (v1.1.0, kurallar v3)

Metinler cümle cümle verildi; sistem her adımda yalnızca o ana kadar söylenenleri gördü. Para, kod, değerli eşya ya da program kurulumu istenen ilk cümle `scenarios/talep_anlari.csv` dosyasında yapay zekâ yardımıyla elle işaretlendi, kurallarla bulunmadı. Anlam katmanı kapalıydı.

| Set | Seviye | Talepten önce | Talep cümlesinde | Sonra | Uyarı yok | Normalde uyarı |
|---|---|---|---|---|---|---|
| Geliştirme (60) | Dikkat | 24/30 | 6 | 0 | 0 | 4/30 |
| Geliştirme (60) | Yüksek risk | 8/30 | 15 | 3 | 4 | 0/30 |
| Geliştirme (30) | Dikkat | 8/15 | 6 | 1 | 0 | 2/15 |
| Geliştirme (30) | Yüksek risk | 4/15 | 5 | 4 | 2 | 0/15 |
| 15 kısa senaryo | Dikkat | 3/8 | 5 | 0 | 0 | 1/7 |
| 15 kısa senaryo | Yüksek risk | 1/8 | 3 | 0 | 4 | 0/7 |

| Sürüm | Talepten önce "Dikkat" | Talepten önce "Yüksek risk" | Normalde "Dikkat" |
|---|---|---|---|
| v1 | 20/53 | 3/53 | 9/52 |
| v2 (1.0.0) | 35/53 | 13/53 | 10/52 |
| v3 (1.1.0) | 35/53 | 13/53 | 7/52 |

Kalan 7 uyarının hepsi aile ya da arkadaş arasında gerçekten para, kod veya gizlilik istenen görüşmelerdir.

**Nasıl okunmalı?** Bu 105 senaryonun tamamı artık geliştirme verisidir; v3 yazılırken 15 kısa senaryonun metinleri de görüldü. Ölçüm yazılı metinle yapıldı; gerçek seste yazıya çevirme hatası sonucu düşürebilir.

### Kurallar yeni ifadelere genelleşiyor mu?

Hayır, yeterince değil. Kurallar v3 bitirildikten sonra, bilinen kalıplardan kaçınılarak 40 yeni görüşme yazıldı (`scenarios/ek_yapay.csv`) ve kurallar bu sonuca göre değiştirilmedi.

| Kurallar | Dolandırıcılıkta en az "Dikkat" | "Yüksek risk" | Normalde "Dikkat" |
|---|---|---|---|
| v2 | 5/20 | 1/20 | 2/20 |
| v3 | 5/20 | 1/20 | 1/20 |

Geliştirme setindeki 53/53 ile buradaki 5/20 arasındaki fark, kuralların ezberlediği ifadelerin dışında zayıf kaldığını gösterir. Set yapay zekâ tarafından ve bilerek zor yazıldı, bu yüzden gerçek oranın tahmini değil, bir uyarıdır. Anlam katmanı bu açık için eklendi; aynı set onun eşik seçiminde kullanılmaz.

### Uzun ve normal görüşmeler

Tek başına uyarı vermeyen normal senaryolar art arda eklendi. Görüşme boyunca çıkan her "Dikkat", ilgisiz sözlerin birikmesindendir.

| Kısa senaryo sayısı | Yaklaşık süre | "Dikkat" (v3) |
|---|---|---|
| 2 | 0,5 dk | %0,5 |
| 4 | 1 dk | %1,5 |
| 8 | 2 dk | %1,6 |

Aynı yöntemle 1.0.0 sürümü 8 senaryoda yaklaşık %20 uyarı veriyordu. "Yüksek risk" iki sürümde de çıkmadı.

### Yapay ses skorunun etkisi

1.0.0 sürümünde yapay ses skoru risk hesabına katılıyordu, ama yukarıdaki ölçümler onsuz yapılmıştı. Skor 0,9 kabul edildiğinde (model kendi gerçek kayıtlarımızda çoğunlukla 0,8'in üstünde skor verdi) normal görüşmelerde "Dikkat" 10/52'den 23/52'ye çıkıyordu. 1.1.0'da skor riske katılmıyor.

### Kuralların son hâli (v3)

| Set | Doğru | Yanlış alarm | Kaçırma |
|---|---|---|---|
| 60 senaryo | 59/60 | 1/30 | 0/30 |
| 30 senaryo | 30/30 | 0/15 | 0/15 |
| 15 kısa senaryo | 14/15 | 0/7 | 1/8 |
| 40 ek yapay senaryo | 22/40 | 1/20 | 17/20 |

Eşik 0,5'tir. Bu tablo için komut: `python -m src.evaluate_rules scenarios/senaryolar.csv scenarios/senaryolar_test.csv scenarios/gorulmemis.csv scenarios/ek_yapay.csv`

> Aşağıdaki bölümler v1 kurallarıyla (`kurallar-v1`) ölçüldü ve değiştirilmedi.

## Telefon hattının sahte ses tespitine etkisi

Temiz kayıtlarla eğitilen sahte ses modeli, telefon sesinde ciddi biçimde bozuluyor. Eğitim verisinin yarısını telefon kalitesine çevirmek, kaybın yaklaşık yarısını geri kazandırıyor.

| Deney | Eğitim | Test | EER | %95 güven aralığı |
|---|---|---|---|---|
| A | Temiz | Temiz | **%11,4** | 9,6 – 13,6 |
| B | Temiz | Telefon | **%37,0** | 33,5 – 40,0 |
| C | Yarısı telefon | Telefon | **%23,8** | 21,4 – 26,8 |
| Ek | Yarısı telefon | Temiz | %14,6 | 12,6 – 17,1 |

*EER: yanlış alarm ile kaçırma oranının eşitlendiği hata oranı. Düşük olması iyidir, %50 rastgele tahmindir.*

Test setindeki sahte sesler, modelin eğitimde hiç görmediği yöntemlerle üretilmiştir.

## Telefon simülasyonu

16 kHz → 8 kHz → 300–3400 Hz filtre → μ-law (G.711, 8 bit) → 10–25 dB SNR gürültü → 16 kHz

![Temiz ses ve telefon simülasyonu](spektrogram.png)

## Diğer sonuçlar

**Türkçe dolandırıcılık kuralları (metin üzerinde)**

| Set | Doğru | Not |
|---|---|---|
| 60 senaryo | 59/60 | Geliştirme seti |
| 30 senaryo | 30/30 | Hataları görülüp kurallar düzeltildi (önce 28/30), görülmemiş veri sayılmaz |
| **15 görülmemiş senaryo** | **11/15** | **Asıl sonuç.** Kurallar önceden `kurallar-v1` etiketiyle donduruldu |

**Görülmemiş senaryolar** (8 dolandırıcılık, 7 normal; bir kez ölçüldü)

| Yöntem | Doğru | Yanlış alarm | Kaçırma |
|---|---|---|---|
| Kurallar | 11/15 (%73,3) | 0/7 | 4/8 |
| TF-IDF | 13/15 (%86,7) | 1/7 | 1/8 |

Geliştirme setindeki 89/90 sonucuna göre belirgin düşüş, kuralların o senaryolara fazla uyduğunu gösterir. Set küçük olduğu için iki yöntem arasındaki fark kesin değildir. Kaçan dört senaryonun üçü demoda "Dikkat" seviyesine girer; sahte teknik destek senaryosu ise tamamen kaçar. Senaryoların bir kısmını bir arkadaşımız, bir kısmını yapay zekâ yazdı. Metinlerden yalnızca tırnak içindeki konuşmalar kullanıldı ve kurallar bu sonuca göre değiştirilmedi.

**Yapay sesle okutulan 20 Türkçe senaryo** (geliştirme setlerinden seçildi)

| Koşul | Kelime hatası (WER) | İçerik kararı doğru | Yapay ses yakalandı |
|---|---|---|---|
| Temiz | %9,5 | 20/20 | 20/20 |
| Telefon | %9,5 | 20/20 | 20/20 |

Bu sesler, akustik modelin Türkçe eğitiminde kullanılan ses üreticisiyle hazırlandı. Bu yüzden son sütun kolay bir sınavdır; görülmemiş üreticiyle sonuç aşağıdadır.

**Gerçek insan sesinde yazıya çevirme** (tek kişi, 15 kayıt)

| Model | Kelime hatası, temiz | Kelime hatası, telefon |
|---|---|---|
| whisper-small | %34,6 | %54,6 |
| whisper-large-v3-turbo | %19,8 | %35,0 |

Net alınan 10 kayıtta büyük modelin hatası yaklaşık %9'dur. Alçak sesli ve boğuk 10 kayıtta %52'ye çıkmıştır.

**Kurallar ve TF-IDF** (90 geliştirme senaryosu)

| Yöntem | Doğruluk | Yanlış alarm | Kaçırma |
|---|---|---|---|
| Kurallar | %98,9 | %2,2 | %0,0 |
| TF-IDF, harf parçaları | %98,2 | %1,5 | %2,0 |
| TF-IDF, kelimeler | %97,9 | %4,2 | %0,0 |

Kurallar bu senaryolara bakılarak yazıldı, TF-IDF ise çapraz doğrulamayla ölçüldü; karşılaştırma tam adil değildir. TF-IDF'in en belirleyici kelimelerinden biri "ve" çıktı, yani model kısmen yazım tarzını öğrenmiş olabilir. Demoda, nedenini açıklayabildiği için kurallar kullanılıyor.

**Hazır modelle karşılaştırma** (aynı 1000 test sesi)

| Model | Temiz EER | Telefon EER |
|---|---|---|
| Hazır model | %33,4 | %50,8 |
| Bu projedeki model | %14,6 | %23,8 |

Karşılaştırma bizim modelin lehinedir: model aynı veri setinin eğitim bölümüyle eğitilmiştir.

## Türkçe akustik denemeler

İngilizce veriyle eğitilen model Türkçede çalışmadı. İki iyileştirme denendi:

| Eğitim | Türkçe temiz EER | Türkçe telefon EER | Kendi kayıtlarımızda yanlış alarm (temiz) |
|---|---|---|---|
| Yalnızca İngilizce | %63,0 | %66,0 | 10/10 |
| İngilizce + Türkçe | %12,0 | %3,0 | 10/10 |
| + rastgele mikrofon etkisi | %41,0 | %19,0 | 13/15 |

Türkçe test 100 gerçek (FLEURS) ve 100 yapay (MMS-TTS) sesten oluşur. İkinci satırdaki düşük hataya rağmen model, tek kişinin farklı mikrofonla kaydettiği gerçek seslere sahte dedi. Yani kısmen sahteliği değil, veri setinin kayıt koşullarını öğrenmiş olabilir. Bu nedenle bu sayılar gerçek kullanım başarısı olarak okunmamalıdır. Aynı kişinin boğuk kayıtlarında yanlış alarm 0/10'a indi; bu bir iyileşme değil, modelin kayıt kalitesinden etkilendiğinin başka bir göstergesidir.

## Deneyleri tekrarlama

1. [ASVspoof 2019](https://zenodo.org/records/6906306) kaydından `LA.zip` dosyasını indirip `C:\Veri` içine açın. Farklı bir klasör için `src/data_prep.py` içindeki `LA_ROOT` değerini değiştirin.
2. Sırayla çalıştırın:

```powershell
python -m src.data_prep       # dengeli eğitim ve test listeleri
python -m src.embeddings      # wav2vec 2.0 temsilleri
python -m src.experiments     # A, B, C deneyleri ve model
python -m src.evaluate_rules  # Türkçe kurallar
python -m src.early_warning   # erken uyarı ve uzun görüşme
python -m src.meaning         # anlam katmanı
python -m src.turkish_data    # Türkçe gerçek ve yapay sesler
python -m src.turkish_train   # demodaki akustik model
python -m src.voice_test      # seslendirilmiş senaryolar
```

## Veri ve modeller

- **Sahte ses:** ASVspoof 2019 LA. Eğitim 1000 gerçek + 1000 sahte (A01–A06), test 500 gerçek + 500 sahte (A07–A18, A16 hariç). Eğitim ve testte ortak konuşmacı yoktur.
- **Temsil:** `facebook/wav2vec2-base`, dondurulmuş, 3. katman. Katman yalnızca eğitim verisinde çapraz doğrulamayla seçildi.
- **Türkçe gerçek ses:** [FLEURS](https://huggingface.co/datasets/google/fleurs) (CC-BY-4.0). **Türkçe yapay ses:** eğitimde edge-tts, testte `facebook/mms-tts-tur` (CC-BY-NC-4.0).
- **Yazıya çevirme:** `openai/whisper-large-v3-turbo`
- **Hazır sahte ses modeli:** `abhishtagatya/wav2vec2-base-960h-itw-deepfake`

