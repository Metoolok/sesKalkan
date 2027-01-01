# Değişiklikler

## 1.1.0 (1 Ocak 2027)

- Canlı dinleme: telefon hoparlördeyken mikrofondan dinler, risk her 10 saniyede yenilenir.
- Yapay ses skoru artık riske katılmıyor. Eskiden gerçek seslere sahte dediği için normal görüşmede "Dikkat" uyarısını 10/52'den 23/52'ye çıkarabiliyordu.
- Risk son 60 kelimeye bakılarak hesaplanıyor; uzun görüşmede ilgisiz sözler birikmiyor.
- Kurallar v3: günlük konuşmada yanlış alarm veren geniş kalıplar daraltıldı, garantili kazanç vaadi ve yeni ifadeler eklendi.
- Anlam katmanı (`src/meaning.py`): ayarlanana kadar kapalıdır.
- Whisper'ın sessizlikte uydurduğu cümleler ("Altyazı M.K." gibi) ve takılıp tekrarladığı sözler temizleniyor.
- Geçici ses dosyaları uygulama kapanırken ve açılırken siliniyor.
- Bağımsız test düzeni: senaryo toplama formu, kural dondurma ve tek seferlik ölçüm.
- Tanıtım videosuna yeni arayüz eklendi, video README içinde oynuyor
- Arayüz baştan tasarlandı: tek bakışta okunan uyarı, telefon ekranına uyum, koyu temalı bilgisayarda da aynı yüksek karşıtlık.
- Konuşma metninde ve raporda uyarıya yol açan ifadeler işaretleniyor.
- Yazı tipleri artık internetten indirilmiyor.

## 1.0.0 (1 Ocak 2027)

- Görüşme 10 saniyelik adımlarla işleniyor; risk ve ilk uyarı anı zaman çizgisinde görünüyor.
- Yeni arayüz: büyük uyarı, "Şimdi ne yapmalısın?" önerileri ve gerekçe.
- İndirilebilir HTML raporu.
- Kurallar v2: uzaktan erişim, korkutucu sorun ve "TL" ile yazılan tutarlar eklendi; normal görüşme işaretleri riski azaltıyor.
- Erken uyarı ölçümü (`src/early_warning.py`) ve elle işaretli talep cümleleri.
- Windows için `kur.bat` ve `baslat.bat`, sunucu için `Dockerfile`.
- Ürün planı ve ayrıntılı sonuç sayfası.

## 0.1.0 (22 Aralık 2026)

- İlk çalışan prototip, telefon hattı deneyleri, Türkçe senaryolar ve donmuş v1 kuralları.
