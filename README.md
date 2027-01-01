# SesKalkan

**Telefon görüşmesindeki dolandırıcılık işaretlerini, para ya da kod istenmeden önce fark etmeyi hedefleyen Türkçe uyarı sistemi.**

[![tests](https://github.com/Metoolok/sesKalkan/actions/workflows/tests.yml/badge.svg)](https://github.com/Metoolok/sesKalkan/actions/workflows/tests.yml)



https://github.com/user-attachments/assets/f82b5598-28b9-4031-8a8c-8124a1e6c5ed



*Yazılı bir senaryodan canlandırma; konuşma metni hazır verildi. Risk değerleri projenin kendi kurallarıyla hesaplandı. [Videonun tamamı](docs/tanitim.mp4)*

## Ne işe yarar?

Arayan kişi kendini polis, banka ya da yakının gibi tanıtır, korkutur, acele ettirir ve sonunda para veya kod ister. SesKalkan görüşmeyi 10 saniyelik adımlarla dinler ve üç şeyi gösterir:

- **Risk seviyesi:** Güvenli, Dikkat veya Yüksek risk
- **Nedeni:** "Acele ettiriliyor", "Görüşmenin gizli tutulması isteniyor" gibi açık gerekçeler
- **Ne yapmalı:** Telefonu kapat, kurumu kendin ara, kod söyleme

İki kullanım yolu var: **kayıttan analiz** ya da telefonu hoparlöre alıp **canlı dinleme**.

Özellikle bu aramalarda hedef alınan yaşlılar ve onların yakınları düşünülerek büyük yazı ve kısa cümlelerle tasarlandı.

![Analiz ekranı](docs/arayuz.png)

*Ekran görüntüsünde arayüzü göstermek için hazır metin kullanılmıştır.*

## Kurulum

**Windows**

1. [Python 3.11](https://www.python.org/downloads/release/python-3119/) kur.
2. Yeşil **Code** düğmesinden **Download ZIP** ile projeyi indir ve aç.
3. `kur.bat` dosyasına çift tıkla. NVIDIA ekran kartı varsa onu, yoksa işlemciyi kullanır.
4. `baslat.bat` dosyasına çift tıkla. Arayüz tarayıcıda açılır.

Modeller ilk analizde iner (yaklaşık 2,5 GB). Canlı dinleme için NVIDIA ekran kartı önerilir; işlemciyle analiz görüşmenin gerisinde kalabilir.

**Docker**

```bash
docker build -t seskalkan .
docker run -p 127.0.0.1:7860:7860 -v seskalkan-modeller:/home/app/.cache seskalkan
```

Ardından `http://localhost:7860` adresini aç.

## Nasıl çalışır?

```mermaid
flowchart LR
    S["Kayıt ya da mikrofon<br/>10 sn'lik adımlar"] --> W["Whisper<br/>yazıya çevirir"]
    W --> K["Kurallar<br/>11 şüphe kalıbı"]
    W --> M["Anlam katmanı<br/>örnek cümlelere benzerlik"]
    K --> F["Son 60 kelimenin riski"]
    M --> F
    F --> U["Uyarı, neden, öneri, rapor"]
    S -.-> A["Yapay ses modülü<br/>yalnızca bilgi"]
```

- **Şüphe kalıpları:** para talebi, kod veya şifre, uzaktan erişim, resmî kurum iddiası, korkutucu sorun, aciliyet, tehdit, gizlilik, yakının zor durumu, ödül vaadi, garantili kazanç vaadi.
- **Kayan pencere:** Risk, görüşmenin tamamına değil son 60 kelimeye bakılarak hesaplanır. Böylece uzun ve masum bir görüşmede ilgisiz sözler birleşip uyarı üretmez. Riskli bölüm geride kalınca uyarı silinmez.
- **Normal görüşme işaretleri:** yüz yüze işlem önerisi, acele ettirmeme, kod ya da ücret istenmediğinin söylenmesi. Para, kod, tehdit, gizlilik, uzaktan erişim veya kazanç vaadi varsa bunlar **yok sayılır**; dolandırıcı tek cümleyle riski düşüremez.
- **Anlam katmanı:** Kuralların kaçırdığı, başka kelimelerle söylenmiş cümleleri bulmak için eklendi. Eşiği `python -m src.meaning` ile geliştirme verisinde seçilir; bu yapılmadan ya da katman yanlış alarmı artırıyorsa **kapalı** kalır.
- **Yapay ses modülü** riske katılmaz. Gerçek seslere de sahte diyebildiği için sonucu yalnızca "Gelişmiş" bölümünde gösterilir.

## Ne kadar iyi çalışıyor?

| Ölçüm | Sonuç |
|---|---|
| Para ya da kod istenmeden önce en az "Dikkat" uyarısı | 53 dolandırıcılığın 35'i |
| Normal görüşmede "Dikkat" uyarısı | 52 görüşmenin 7'si |
| Normal görüşmede "Yüksek risk" uyarısı | 52 görüşmenin 0'ı |
| **Başka kelimelerle yazılmış 20 dolandırıcılıkta en az "Dikkat"** (yalnızca kurallar) | **5/20** |
| Aynı setteki normal görüşmelerde "Dikkat" | 1/20 |
| Sahte ses hatası (EER): temiz ses, telefon, telefona uyarlanmış | %11,4, %37,0, %23,8 |

İlk üç satır, kuralların geliştirildiği senaryolarla ölçüldü; bağımsız başarı olarak okunmamalıdır. Dördüncü satır bunu açıkça gösteriyor: **kurallar tanıdık ifadelerde iyi, yeni ifadelerde zayıf.** Anlam katmanı bu yüzden eklendi. Başkalarının yazacağı en az 40 senaryoyla bağımsız test sırada: [docs/senaryo_formu.md](docs/senaryo_formu.md). Bütün deneyler: [docs/sonuclar.md](docs/sonuclar.md)

## Mahremiyet

- Ses ve metin **kurulu olduğu bilgisayarda** işlenir, dışarı gönderilmez. İnternet yalnızca kurulum ve model indirmek için gerekir.
- Yüklenen ya da mikrofondan gelen ses, analiz sırasında geçici klasöre yazılır. Klasör uygulama kapanırken ve her açılışta silinir.
- Görüşme kaydetmenin ve işlemenin hukuki koşulları vardır. Ayrıntı ve ürünleşme planı: [docs/urun.md](docs/urun.md)

## Sınırlamalar

- Canlı dinleme mikrofonla çalışır, **telefon hattına doğrudan bağlanmaz**. Hoparlörden gelen ses yazıya çevirmeyi zorlaştırır; gerçek telefon görüşmesinde henüz ölçülmedi.
- Kuralların tanımadığı ifadelerle anlatılan dolandırıcılık kaçabilir (yukarıdaki 5/20).
- Türkçe yapay ses tespiti güvenilir değildir: farklı mikrofonla kaydedilen gerçek seslere yanlış alarm verebiliyor.
- Boğuk veya alçak sesli konuşmada yazıya çevirme bozulur, dolandırıcılık kaçabilir.
- Arkadaşlar arasındaki masum kod paylaşımı ya da para isteği "Dikkat" uyarısı verebilir.
- Telefon hattı koşulu simülasyondur. Kural ağırlıkları ve eşikler elle seçildi.

> Sonuç kesin hüküm değil, uyarıdır. "Güvenli" yazması görüşmenin güvenli olduğunu garanti etmez.

## Geliştirme

```powershell
pip install pytest
pytest -q
python -m src.early_warning   # erken uyarı ve uzun görüşme ölçümü
python -m src.meaning         # anlam katmanının eşiğini seçer, açar ya da kapalı bırakır
```

| Klasör | İçerik |
|---|---|
| `app/` | Web arayüzü ve ses kayıt sayfası |
| `src/` | Analiz motoru ve deneyler |
| `scenarios/` | Türkçe telefon senaryoları |
| `results/` | Ölçüm tabloları |
| `docs/` | Sonuçlar, ürün planı, görseller |

Değişiklikler: [CHANGELOG.md](CHANGELOG.md)

## Etik ve haklar

Klon ses yalnızca kendi sesimizden ya da yazılı izin veren gönüllülerden üretilir, ses kayıtları depoda paylaşılmaz. Senaryolardaki isim ve bilgiler uydurmadır.

Projenin lisansı yoktur; tüm hakları saklıdır. Kullanılan veri ve modellerin kendi lisansları geçerlidir.
