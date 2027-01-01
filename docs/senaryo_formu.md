# Bağımsız test için senaryo toplama

Amaç, sistemi hiç görmediği görüşmelerde bir kez ölçmek. Bu yüzden senaryoları kuralları yazan kişi ya da yapay zekâ **yazmaz**.

**Hedef:** en az 40 senaryo, yarısı dolandırıcılık yarısı normal. 8 kişi 5'er tane yazarsa yeter.

## Arkadaşlarına gönderebileceğin mesaj

> Selam, telefon dolandırıcılığını fark eden bir proje yapıyorum ve sistemi denemek için yazılı görüşmelere ihtiyacım var. 5 kısa telefon görüşmesi yazar mısın?
>
> • 3 tanesinde arayan kişi dolandırıcı olsun, 2 tanesi sıradan bir görüşme olsun (aile, iş, kargo, gerçek banka…). Ya da 2'ye 3.
> • Her biri 4-8 cümle olsun, iki tarafın söylediklerini de yaz.
> • Kendi duyduğun ya da başına gelen bir şeyi değiştirerek yazabilirsin. Gerçek isim, telefon ve hesap numarası kullanma.
> • Her görüşmenin başına DOLANDIRICI ya da NORMAL yaz.
> • Yapay zekâya yazdırma, internetten kopyalama.

Sistemin hangi kelimelere baktığını söyleme, repoyu da gösterme. Yazdıklarını kısaltma ya da düzeltme.

## Dosyaya geçirme

`scenarios/bagimsiz.csv` dosyasını bu başlıklarla oluştur. Yazar için isim yerine Y1, Y2 gibi kod kullan.

```csv
id,yazar,etiket,metin
1,Y1,1,"Alo, ... "
2,Y1,0,"Merhaba, ... "
```

`etiket`: dolandırıcılık 1, normal 0. Metnin içinde çift tırnak varsa iki kez yaz (`""`).

## Ölçüm

```powershell
python -m src.independent_test --dondur   # senaryolar gelmeden ÖNCE, sonra commit at
python -m src.independent_test            # senaryolar hazır olunca, bir kez
```

İlk komut kuralların o anki hâlini kaydeder. Sonradan kural değişirse ya da ölçüm ikinci kez denenirse kod çalışmaz. Sonuç kötü çıkarsa da README'ye yazılır.
