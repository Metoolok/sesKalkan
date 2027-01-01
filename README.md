# SesKalkan

**Telefon görüşmesindeki dolandırıcılık işaretlerini, para ya da kod istenmeden önce fark etmeyi hedefleyen Türkçe uyarı sistemi.**

[![tests](https://github.com/Metoolok/sesKalkan/actions/workflows/tests.yml/badge.svg)](https://github.com/Metoolok/sesKalkan/actions/workflows/tests.yml)





https://github.com/user-attachments/assets/624bcf92-2a4e-457a-820d-2c7b7b7fa286





*Yazılı bir senaryodan canlandırma. Risk değerleri projenin kendi kurallarıyla hesaplandı. [Videonun tamamı](docs/tanitim.mp4)*

## Ne işe yarar?

Arayan kişi kendini polis, banka ya da yakının gibi tanıtır, korkutur, acele ettirir ve sonunda para veya kod ister. SesKalkan görüşme kaydını 10 saniyelik adımlarla dinler ve üç şeyi gösterir:

- **Risk seviyesi:** Güvenli, Dikkat veya Yüksek risk
- **Nedeni:** "Acele ettiriliyor", "Görüşmenin gizli tutulması isteniyor" gibi açık gerekçeler
- **Ne yapmalı:** Telefonu kapat, kurumu kendin ara, kod söyleme

Özellikle bu aramalarda hedef alınan yaşlılar ve onların yakınları düşünülerek büyük yazı ve kısa cümlelerle tasarlandı.

![Analiz ekranı](docs/arayuz.png)

*Ekran görüntüsünde arayüzü göstermek için hazır metin kullanılmıştır.*

## Kurulum

**Windows**

1. [Python 3.11](https://www.python.org/downloads/release/python-3119/) kur.
2. Yeşil **Code** düğmesinden **Download ZIP** ile projeyi indir ve aç.
3. `kur.bat` dosyasına çift tıkla. NVIDIA ekran kartı varsa onu, yoksa işlemciyi kullanır.
4. `baslat.bat` dosyasına çift tıkla. Arayüz tarayıcıda açılır.

Modeller ilk analizde iner (yaklaşık 2 GB).

**Docker**

```bash
docker build -t seskalkan .
docker run -p 127.0.0.1:7860:7860 -v seskalkan-modeller:/home/app/.cache seskalkan
```

Ardından `http://localhost:7860` adresini aç.

## Nasıl çalışır?

```mermaid
flowchart LR
    S["Görüşme kaydı<br/>10 sn'lik adımlar"] --> W["Whisper<br/>yazıya çevirir"]
    S --> A["Yapay ses modülü<br/>deneysel"]
    W --> K["10 şüphe kalıbı<br/>3 normal görüşme işareti"]
    K --> F["Risk skoru"]
    A --> F
    F --> U["Uyarı, neden, öneri, rapor"]
```

- **Şüphe kalıpları:** para talebi, kod veya şifre, uzaktan erişim, resmî kurum iddiası, korkutucu sorun, aciliyet, tehdit, gizlilik, yakının zor durumu, ödül vaadi.
- **Normal görüşme işaretleri:** yüz yüze işlem önerisi, acele ettirmeme, kod ya da ücret istenmediğinin söylenmesi. Para, kod, tehdit, gizlilik veya uzaktan erişim varsa bunlar **yok sayılır**; dolandırıcı tek cümleyle riski düşüremez.
- **Yapay ses modülü** tek başına uyarı seviyesini yükseltmez.

## Ne kadar iyi çalışıyor?

| Ölçüm | Sonuç |
|---|---|
| Para ya da kod istenmeden önce en az "Dikkat" uyarısı | 53 dolandırıcılığın 35'i (eski kurallarda 20) |
| Normal görüşmede "Dikkat" uyarısı | 52 görüşmenin 10'u |
| Normal görüşmede "Yüksek risk" uyarısı | 52 görüşmenin 0'ı |
| Görülmemiş 15 senaryoda doğruluk (ilk kurallar) | 11/15 |
| Sahte ses hatası (EER): temiz ses, telefon, telefona uyarlanmış | %11,4, %37,0, %23,8 |

İlk üç satır, kuralların geliştirildiği senaryoları da içerir; bağımsız başarı olarak okunmamalıdır. Yeni kuralların görülmemiş senaryolardaki ölçümü henüz yapılmadı. Bütün deneyler ve yöntem: [docs/sonuclar.md](docs/sonuclar.md)

## Mahremiyet

- Ses ve metin **kurulu olduğu bilgisayarda** işlenir, dışarı gönderilmez. İnternet yalnızca kurulum ve model indirmek için gerekir.
- Rapor, sen indirmedikçe geçici klasörde kalır.
- Görüşme kaydetmenin ve işlemenin hukuki koşulları vardır. Ayrıntı ve ürünleşme planı: [docs/urun.md](docs/urun.md)

## Sınırlamalar

- Kayıt dosyasıyla çalışır, **canlı aramaya henüz bağlanmaz**. Akış, canlı görüşmeyi taklit eder.
- Türkçe yapay ses tespiti güvenilir değildir: farklı mikrofonla kaydedilen gerçek seslere yanlış alarm verebiliyor.
- Boğuk veya alçak sesli konuşmada yazıya çevirme bozulur, dolandırıcılık kaçabilir.
- Arkadaşlar arasındaki masum kod paylaşımı ya da para isteği "Dikkat" uyarısı verebilir.
- Telefon hattı koşulu simülasyondur. Kural ağırlıkları ve eşikler elle seçildi.

> Sonuç kesin hüküm değil, uyarıdır. "Güvenli" yazması görüşmenin güvenli olduğunu garanti etmez.

## Geliştirme

```powershell
pip install pytest
pytest -q
python -m src.early_warning   # erken uyarı ölçümü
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
