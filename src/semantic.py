"""semantic.py: konuşmayı yazıya çevirir ve dolandırıcılık kalıplarını arar."""
import re
import sys
from collections.abc import Callable
from functools import lru_cache

import numpy as np

from src.audio_utils import SR, load_audio, split_chunks

ASR_MODEL = "openai/whisper-large-v3-turbo"
_asr = None

# Konuşanın kendinden ya da geçmişten söz ettiği fiil ekleri: "göndermem", "ödedim", "çekmiş". Talep sayılmaz.
PAST = r"m[ae]m|m[ıiuü]ş\w*|[dt][ıiuü][mk]|[ıiuü]yor(?:um|uz)|r[ıiuü]m|[ae]c[ae]ğ[ıi]m"
OWN = rf"(?!\w*(?:{PAST}|[ae]y[ıi]m)\b)"
OWN_CODE = rf"(?!\w*(?:{PAST})\b)"  # "kodu alayım" bir taleptir, o yüzden "-ayım" burada serbest
INSTITUTION = (r"(?:banka\w*|\w*bank\b|\w*bank'\w+|emniyet\w*|polis\w*|jandarma\w*|karakol\w*|icra\w*|vergi daire\w*"
               r"|gelir idare\w*|gümrük\w*|\w*savcılı\w*|mahkeme\w*|operatör\w*)")

# (kalıp adı, ağırlık, ekranda görünen gerekçe, regex)
RULES = [
    ("para_talebi", 0.40, "Para, havale veya değerli eşya isteniyor",
     r"\b[iı]ban\b(?! aynı)|papara|\bhavale (yap|et|geç|gönder)" + OWN + r"|\b(eft|fast)\b[^.!?]{0,15}(yap|geç|ile|gönder)" + OWN +
     r"|(\bpara|lira|(?<![a-zçğıöşü])tl\b|dolar|euro|birikim|bakiye|altın|ücret|borç|borc|tutar|bedel|masraf|kapora|teminat|bilezik"
     r"|\bhesab\w*|\bhesaba)\w*[^.!?]{0,40}"
     r"(gönder|aktar|yatır|çekip|çekme(n|k)|\böde|\bat(?=ın|ar|abil|sana|\b)|teslim|taşı|emanet|\bgeç(?=er mi|in\b|ebil))" + OWN +
     r"|(ziynet|nakit|nakd|altın|bilezik)\w*[^.!?]{0,80}(teslim|poşet|emanet)" + OWN),
    ("kod_sifre", 0.55, "Onay kodu, şifre veya kart bilgisi isteniyor",
     r"(\bkod|şifre|parola|(doğrulama|onay|güvenlik|müşteri) numara|son kullanma|kızlık soyad)\w*[^.!?]{0,40}"
     r"(söyle(?!r\w* kalır)|oku|paylaş|ilet|verin|verir|gönderin|gönderir|yazın|tuşla|girin|girme(n|k)|alayım|alabilir|rica)" + OWN_CODE +
     r"|(ekran|mesaj|sms|telefonunuz)\w*[^.!?]{0,40}(rakam|sayı|hane|mesaj|sms|numara)\w*[^.!?]{0,40}(\bsay(?=ar|ın|\b)|söyle|oku|paylaş|ilet)" + OWN +
     r"|\b(sms|mesaj)['’]?[iı]\w*[^.!?]{0,15}(oku|söyle|ilet)" + OWN +
     r"|\bkart\w*[^.!?]{0,30}((üç|son dört|3|4) hane|arkasındaki)|\bkart (bilgi|numara)\w*[^.!?]{0,30}(doldur|gir|yaz|teyit|paylaş|söyle|ver|ilet)" + OWN),
    ("uzak_erisim", 0.40, "Telefona veya bilgisayara uzaktan erişim isteniyor",
     r"anydesk|any desk|teamviewer|team viewer|uzaktan (bağlan|eriş|destek|kontrol)|erişim izni ver"
     r"|(program|uygulama|dosya)\w*[^.!?]{0,30}(indirin|indirip|indirme(n|k)|kurun|kurar mı|kurma(n|k)|yükleyin|yükleyip|yükleme(n|k))"
     r"|ekran\w*[^.!?]{0,20}paylaş\w*[^.!?]{0,40}(banka|kart|şifre|izin|tuş|bas)|hangi tuş\w*[^.!?]{0,15}bas"),
    ("otorite", 0.25, "Arayan kendini resmî bir kurum olarak tanıtıyor",
     INSTITUTION + r"[^.!?]{0,60}(\barıyor|aran[ıi]yorsunuz|ulaşıyor|rahatsız ed|birim|merkez|\bekib|\bekip|genel müdür|güvenlik)"
     r"|(komiser|astsubay|yüzbaşı|müfettiş|savcı yardımcısı)\w*|\bben\b[^.!?]{0,25}(savcı|polis|memur|avukat)|savcı(?=sıyım|yım| \w+ \w+ arıyor)"
     r"|\bsavcılı[kğ]|başsavcı|masak|bddk|\bbtk\b|uyap|dolandırıcılık önleme|emniyet(?!in| kemer)\w*[^.!?]{0,20}(müdür|arıyor)|emniyet'?ten ar"
     r"|müşteri hizmet|teknik destek|güvenlik (birim|merkez|hattı)|hukuk\w*[^.!?]{0,20}büro|(tahsis|tahsilat|iade) (birim|merkez|destek)|icra(ya| takib| takip)"),
    ("sorun", 0.25, "Korkutucu bir sorun anlatılıyor",
     r"şüpheli (bir )?(işlem|harcama|giriş|transfer|döviz|hareket|alışveriş)|izinsiz giriş|tanımsız[^.!?]{0,20}cihaz|başka bir şehirden"
     r"|(eft|havale|işlem|harcama|alışveriş)\w* yapılmış"
     r"|(yapmadığınız|onaylamadığınız)[^.!?]{0,20}(alışveriş|işlem|harcama)|virüs (var|bulaş)|bilgi\w* (çalın|sızdırıl)"
     r"|kimli[kğ]\w*[^.!?]{0,60}(kullanıl|kopyalan|ele geçiril|geçiyor)|ele geçir|kopyalanma|hat\w* dinleniyor"
     r"|adınıza[^.!?]{0,50}(açılmış|kurulmuş|kullanıl|kayıtlı)|gümrük\w*[^.!?]{0,30}(takıl|bekle)"
     r"|(iptal|iade|imha) (edil|ol)[^.!?]{0,6}cek|(dosya|soruşturma)\w*[^.!?]{0,15}geçiyor"),
    ("aciliyet", 0.10, "Acele ettiriliyor",
     r"\bhemen\b(?![^.!?]{0,25}(\wyorum|\wyoruz|[ıiuü]r[ıiuü]m|ayım|eyim|dım|dim|bırakma)\b)|\bacil|derhal|vakit kaybetme|(vakit|vaktimiz) yok"
     r"|son \w+ (dakika|saat)(?! kala)|(dakika|saat) içinde(?! (başl|kalk|gör|gel|ora|bura|kapı))|bugün son|saat \w+ kadar"
     r"|acele ed|süre dol|(bekler|gecikir)se[nk]"),
    ("tehdit", 0.40, "Tehdit veya korkutma var",
     r"tutukla(?!dı|mış)|gözaltı|\bhaps|hapis|hapse|nezaret|yakalama (emri|karar)|bloke (?!olmuş|oldu)|haciz|haczi|terör|soruşturma|suça karış|suç (örgüt|orta)"
     r"|dava\w* aç|tedbir kon|dondurul|boşaltıl|içeri al|ekip\w*[^.!?]{0,15}(gelecek|yönlendir)|para\w*[^.!?]{0,15}gidecek"),
    ("gizlilik", 0.45, "Görüşmenin gizli tutulması isteniyor",
     r"kimseye[^.!?]{0,20}(söyleme(?!d)|anlatma(?!d)|bahsetme(?!d)|kelime etme)|gizli\b|aramızda kalsın|bahsetmey|kimseyle konuşma(?!d)"
     r"|(anneme|babama|annemlere|aile\w*|eşin\w*)[^.!?]{0,25}(söyleme(?!d)|haber verme(?!d)|çıtlatma(?!d)|duyurma(?!d))"
     r"|yanınızda (kimse|biri)|şube\w* (arama|gitme)(?!d)|(telefonu|hattı) (kesinlikle )?kapatma(?!d)|meşgule alma|hattan ayrılma(?!d)"
     r"|(görevli|memur|banka)\w* sorarsa"),
    ("yakin_acil", 0.30, "Bir yakının zor durumda olduğu söyleniyor",
     r"\bkaza (yap|geçir)(?!maz)|\bkazaya karış|motosiklet kaza|yaralan|yaralı|(?<!gözüme )çarptı|başım \w*\s?(dertte|belada)|hastaneye kaldır"
     r"|ameliyat(a al| olma| için| para| masraf)|karakolda(y|\b)|hastanede\w*yim|mahsur|çaldırdım|kavgaya karış"
     r"|yeni numaram bu|numaram değişti|telefonum (suya|kırıldı|bozuldu)"),
    ("odul", 0.30, "Ödül, iade veya hak vaadi var",
     r"kazandınız(?! m[ıi])|çekiliş(?!e kat)|ikramiye|hediye çeki|iadeniz|aidat\w*[^.!?]{0,15}iade|para puan|kredi\w* tanımlan|(destek|hakk)\w* hakkınız"),
    ("yatirim", 0.40, "Yüksek ya da garantili kazanç vaat ediliyor",
     r"garanti\w* (kazanç|kâr|kar\b|getiri)|kesin (kâr|kar\b|kazanç)|(para|yatırım)\w*[^.!?]{0,20}katla|risk(siz| yok)[^.!?]{0,15}(kazanç|yatırım|para)"
     r"|(hiç|sıfır) risk|yatırım danışman\w*[^.!?]{0,40}(başla|dolar|lira)|içeriden bilgi al|(tutar|para|dolar|lira)\w*[^.!?]{0,12}başlayın|yatırımınız[^.!?]{0,30}kazandır"),
]

# Gerçek görüşmelerde sık geçen işaretler: (ad, çarpan, ekranda görünen açıklama, regex)
NORMAL = [
    ("yuz_yuze", 0.7, "Yüz yüze işlem öneriliyor",
     r"(şube|gişe|karakol|polis merkez|ofis|kan alma|klinik)\w*[^.!?]{0,60}(gel|uğra|teslim al|bekliyoruz|görüş)"),
    ("acele_yok", 0.7, "Acele ettirilmiyor",
     r"acele et\w* gerek yok|müsait oldu|uygun oldu|dilediğiniz zaman"),
    ("talep_yok", 0.7, "Kod, ücret veya işlem istenmiyor",
     r"(kod|ücret|işlem|şifre)\w*[^.!?]{0,25}gerek(mi|\s+yok)|paylaşmayın"),
]
# Bu kalıplardan biri varsa normal işaretler yok sayılır: dolandırıcı tek cümleyle riski düşüremesin.
STRONG = {"para_talebi", "kod_sifre", "uzak_erisim", "tehdit", "gizlilik", "yatirim"}

WINDOW_WORDS = 60  # yaklaşık 25 saniye; daha eski sözler yeni sözlerle birleşip risk biriktirmesin
MAX_SENTENCE = 30  # Whisper noktalama koymazsa uzun metni bu kadar kelimede böl

# Zararsız uyarılar: "Şifrenizi kimseyle paylaşmayın", "Onay kodu gerekmiyor"
SAFE = (r"(\bkod|şifre|parola|(doğrulama|onay) numara)\w*(\s+(asla|hiç|kimse\w*|bize|bizimle|telefonda|lütfen))*"
        r"\s+(gerekm\w*|istemi\w*|istemey\w*|istemez|paylaşmayın\w*|söylemeyin\w*|vermeyin\w*)"
        r"|(ücret|para|masraf)\w*[^.!?]{0,20}gerek yok\w*")


def tr_lower(text: str) -> str:
    return text.replace("I", "ı").replace("İ", "i").lower()


@lru_cache(maxsize=4096)  # canlı görüşmede aynı pencereler tekrar tekrar sorulur
def analyze_text(text: str, extra: frozenset = frozenset()) -> dict:
    """Metindeki kalıpları ve riski bulur. extra: anlam katmanının ayrıca bulduğu kalıp adları."""
    full = tr_lower(text)
    clean = re.sub(SAFE, " ", full)
    p_not = 1.0
    names, reasons = [], []
    for name, weight, reason, pattern in RULES:
        if name in extra or re.search(pattern, clean):
            names.append(name)
            reasons.append(reason)
            p_not *= 1 - weight
    p_fraud = 1 - p_not

    normal = []
    if names and not STRONG & set(names):
        for _, factor, reason, pattern in NORMAL:
            if re.search(pattern, full):
                normal.append(reason)
                p_fraud *= factor
    return {"p_fraud": p_fraud, "rules": names, "reasons": reasons, "normal": normal}


def sentences(text: str) -> list[str]:
    parts = []
    for sentence in re.split(r"(?<=[.!?])\s+", text.strip()):
        words = sentence.split()
        parts += [" ".join(words[i:i + MAX_SENTENCE]) for i in range(0, len(words), MAX_SENTENCE)]
    return parts


def last_window(parts: list[str]) -> list[str]:
    """Son cümleden geriye doğru, WINDOW_WORDS kelimeyi aşmayan bütün cümleler (en az bir cümle)."""
    start, count = len(parts) - 1, 0
    for i in range(len(parts) - 1, -1, -1):
        count += len(parts[i].split())
        if count > WINDOW_WORDS:
            break
        start = i
    return parts[start:]


def analyze_call(text: str, detect: Callable | None = None) -> dict:
    """Görüşmeyi kayan pencereyle tarar ve en riskli bölümün sonucunu verir."""
    parts = sentences(text)
    results = []
    for i in range(len(parts)):
        window = last_window(parts[:i + 1])
        extra = frozenset(filter(None, map(detect, window))) if detect else frozenset()
        results.append(analyze_text(" ".join(window), extra))
    return max(results, key=lambda r: r["p_fraud"], default=analyze_text(""))


def find_phrases(text: str, detect: Callable | None = None) -> list[tuple[int, int, str]]:
    """Kalıpların metindeki yerini (başlangıç, bitiş, gerekçe) olarak verir; ekranda işaretlemek için."""
    full = tr_lower(text)
    safe = [m.span() for m in re.finditer(SAFE, full)]
    found = [(*m.span(), reason) for _, _, reason, pattern in RULES for m in re.finditer(pattern, full)]
    if detect:  # kuralın işaretlemediği, anlamından bulunan cümlenin tamamı işaretlenir
        reasons, position = {name: reason for name, _, reason, _ in RULES}, 0
        for sentence in sentences(text):
            start = text.find(sentence, position)
            if start < 0:
                continue
            position = start + len(sentence)
            name = detect(sentence)
            if name and not any(f[0] < position and f[1] > start for f in found):
                found.append((start, position, reasons[name]))
    spans, end = [], 0
    for start, stop, reason in sorted(found, key=lambda f: (f[0], -f[1])):
        if start >= end and not any(start < b and stop > a for a, b in safe):
            while stop < len(text) and text[stop].isalnum():  # kelimenin ekini de al
                stop += 1
            while start > end and text[start - 1].isalnum():
                start -= 1
            spans.append((start, stop, reason))
            end = stop
    return spans


# Whisper'ın sessiz ya da bozuk seste uydurduğu, altyazı dosyalarından kalma cümleler
INVENTED = re.compile(r"(?:^|(?<=[.!?\s]))(altyaz[ıi]\s*:?\s*m\.?\s*k\b\.?|(videoyu )?izlediğiniz için teşekkür\w*( ederi[mz])?[.!]?"
                      r"|(kanal\w* )?abone ol(un|mayı unutmayın)[^.!?]{0,40}[.!]?)", re.IGNORECASE)
REPEAT = re.compile(r"(\b.{2,60}?)(?:[\s,.!?]+\1){3,}", re.IGNORECASE)  # aynı sözün dört ve daha fazla tekrarı
SILENCE = 0.002  # en yüksek sesli 50 ms bile bundan alçaksa konuşma yoktur


def clean_transcript(text: str) -> str:
    return " ".join(REPEAT.sub(r"\1", INVENTED.sub("", text)).split())


def is_silent(audio: np.ndarray) -> bool:
    frame = SR // 20
    frames = audio[:len(audio) // frame * frame].reshape(-1, frame)
    return len(frames) == 0 or np.sqrt((frames ** 2).mean(axis=1)).max() < SILENCE


def transcribe(audio: np.ndarray) -> str:
    global _asr
    if _asr is None:
        import torch
        from transformers import pipeline
        device = "cuda" if torch.cuda.is_available() else "cpu"
        _asr = pipeline("automatic-speech-recognition", model=ASR_MODEL, device=device)
    texts = []
    for chunk in split_chunks(audio, 30):
        if is_silent(chunk):
            continue
        out = _asr({"raw": chunk, "sampling_rate": SR},
                   generate_kwargs={"language": "turkish", "task": "transcribe"})
        texts.append(clean_transcript(out["text"]))
    return " ".join(t for t in texts if t)


if __name__ == "__main__":
    if len(sys.argv) > 1:
        text = transcribe(load_audio(sys.argv[1]))
        print("Metin:", text)
        print(analyze_text(text))
    else:
        samples = [
            "Merhaba anne, akşam yemeğe gelirim, ekmek alayım mı?",
            "Emniyetten arıyorum, hakkınızda soruşturma var. Paranızı hemen güvenli "
            "hesaba aktarın, bunu kimseye söylemeyin.",
            "Bankanızdan arıyoruz, telefonunuza gelen kodu bize söyler misiniz?",
            "Bankanızdan arıyoruz. Şifrenizi kimseyle paylaşmayın, onay kodu gerekmiyor.",
            "IBAN numarasını yazıyorum, parayı oraya yatır.",
        ]
        for s in samples:
            r = analyze_text(s)
            print(f"{r['p_fraud']:.2f}  {r['rules']}  <- {s[:45]}...")
