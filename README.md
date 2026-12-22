# SesKalkan

Kayıtlı bir telefon konuşmasını dinleyip iki soruyu yanıtlayan prototip:

1. **Ses yapay zekâyla mı üretildi?** (akustik modül)
2. **Konuşma dolandırıcılık içeriyor mu?** (semantik modül)

İki yanıtı birleştirir ve **gerekçeli bir risk seviyesi** verir: Güvenli, Dikkat veya Yüksek risk.

> Sonuç kesin hüküm değil, uyarıdır.

https://github.com/user-attachments/assets/a912892b-0538-4b85-9305-043921323cf0

## Ana bulgu

Temiz kayıtlarla eğitilen sahte ses modeli, telefon sesinde ciddi biçimde bozuluyor. Eğitim verisinin yarısını telefon kalitesine çevirmek, kaybın yaklaşık yarısını geri kazandırıyor.

| Deney | Eğitim | Test | EER | %95 güven aralığı |
|---|---|---|---|---|
| A | Temiz | Temiz | **%11,4** | 9,6 – 13,6 |
| B | Temiz | Telefon | **%37,0** | 33,5 – 40,0 |
| C | Yarısı telefon | Telefon | **%23,8** | 21,4 – 26,8 |
| Ek | Yarısı telefon | Temiz | %14,6 | 12,6 – 17,1 |

*EER: yanlış alarm ile kaçırma oranının eşitlendiği hata oranı. Düşük olması iyidir, %50 rastgele tahmindir.*

Test setindeki sahte sesler, modelin eğitimde hiç görmediği yöntemlerle üretilmiştir.

## Sistem nasıl çalışır?

```mermaid
flowchart LR
    S["Ses kaydı"] --> A["Akustik modül<br/>wav2vec 2.0 + lojistik regresyon"]
    S --> W["Whisper<br/>konuşmayı yazıya çevirir"]
    W --> K["Semantik modül<br/>8 dolandırıcılık kalıbı"]
    A -->|p_sahte| F["Füzyon"]
    K -->|p_dol| F
    F --> R["Risk seviyesi + gerekçe"]
```

- **Semantik modül** sekiz kalıp arar: para talebi, kod/şifre talebi, otorite, aciliyet, tehdit, gizlilik, yakının acil durumu ve ödül. Ağırlıklar `p_dol = 1 - (1-w1)(1-w2)...` ile birleşir.
- **Risk skoru:** `max(p_dol, 0.3 * p_sahte + 0.7 * p_dol)`. İçerik açıkça dolandırıcılıksa, ses gerçek bir insana ait olsa bile risk yüksek kalır.
- **Seviyeler:** 0,35 altı Güvenli, 0,35–0,65 Dikkat, 0,65 ve üstü Yüksek risk.

## Telefon simülasyonu

16 kHz → 8 kHz → 300–3400 Hz filtre → μ-law (G.711, 8 bit) → 10–25 dB SNR gürültü → 16 kHz

![Temiz ses ve telefon simülasyonu](docs/spektrogram.png)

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

## Kurulum

Windows, Python 3.11 ve NVIDIA ekran kartıyla denendi.

```powershell
git clone https://github.com/Metoolok/sesKalkan.git
cd sesKalkan
py -3.11 -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install torch --index-url https://download.pytorch.org/whl/cu128
pip install -r requirements.txt
```

Demonun kullandığı küçük sınıflandırıcı depodadır. Demoyu açmak için:

```powershell
python -m app.app
```

İlk çalıştırmada modeller internetten iner.

## Deneyleri tekrarlama

1. [ASVspoof 2019](https://zenodo.org/records/6906306) kaydından `LA.zip` dosyasını indirip `C:\Veri` içine açın. Farklı bir klasör için `src/data_prep.py` içindeki `LA_ROOT` değerini değiştirin.
2. Sırayla çalıştırın:

```powershell
python -m src.data_prep       # dengeli eğitim ve test listeleri
python -m src.embeddings      # wav2vec 2.0 temsilleri
python -m src.experiments     # A, B, C deneyleri ve model
python -m src.evaluate_rules  # Türkçe kurallar
python -m src.turkish_data    # Türkçe gerçek ve yapay sesler
python -m src.turkish_train   # demodaki akustik model
python -m src.voice_test      # seslendirilmiş senaryolar
```

## Klasörler

| Klasör | İçerik |
|---|---|
| `src/` | Modüller, telefon simülasyonu ve deneyler |
| `app/` | Gradio demosu ve ses kayıt sayfası |
| `scenarios/` | Türkçe telefon senaryoları |
| `results/` | Sonuç tabloları |
| `docs/` | Görseller |

## Veri ve modeller

- **Sahte ses:** ASVspoof 2019 LA. Eğitim 1000 gerçek + 1000 sahte (A01–A06), test 500 gerçek + 500 sahte (A07–A18, A16 hariç). Eğitim ve testte ortak konuşmacı yoktur.
- **Temsil:** `facebook/wav2vec2-base`, dondurulmuş, 3. katman. Katman yalnızca eğitim verisinde çapraz doğrulamayla seçildi.
- **Türkçe gerçek ses:** [FLEURS](https://huggingface.co/datasets/google/fleurs) (CC-BY-4.0). **Türkçe yapay ses:** eğitimde edge-tts, testte `facebook/mms-tts-tur` (CC-BY-NC-4.0).
- **Yazıya çevirme:** `openai/whisper-large-v3-turbo`
- **Hazır sahte ses modeli:** `abhishtagatya/wav2vec2-base-960h-itw-deepfake`

## Sınırlamalar

- Akustik modül Türkçede deneyseldir: farklı mikrofonla kaydedilen gerçek seslere yanlış alarm verebiliyor. Bu yüzden tek başına risk seviyesini yükseltmez.
- Alçak sesli ya da boğuk konuşmada yazıya çevirme bozulur ve dolandırıcılık kaçırılabilir.
- Telefon koşulu simülasyondur, gerçek hat kaydıyla denenmedi.
- Kural ağırlıkları, füzyon ağırlıkları ve eşikler elle seçildi.
- Arkadaşlar arasındaki masum kod paylaşımı yanlış alarm verebilir, çünkü gerçek bir dolandırıcılıkla aynı duyulur.
- Türkçe sonuçlar az sayıda senaryoya dayanır.
- Kurallar "TL" ile yazılan tutarları ve uzaktan bağlantı/program kurdurma taleplerini henüz tanımıyor.
- Gerçek zamanlı dinleme, mobil uygulama ve operatör entegrasyonu kapsam dışıdır.

## Etik

- Klon ses yalnızca kendi sesimizden ya da yazılı izin veren gönüllülerden üretilir.
- Kimsenin sesi izinsiz kopyalanmaz, ses kayıtları depoda paylaşılmaz.
- Senaryolardaki isim ve bilgiler uydurmadır.
