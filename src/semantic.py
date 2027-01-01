"""semantic.py: konuşmayı yazıya çevirir ve dolandırıcılık kalıplarını arar."""
import re
import sys

import numpy as np

from src.audio_utils import SR, load_audio, split_chunks

ASR_MODEL = "openai/whisper-large-v3-turbo"
_asr = None

# (kalıp adı, ağırlık, ekranda görünen gerekçe, regex)
RULES = [
    ("para_talebi", 0.40, "Para, havale veya değerli eşya isteniyor",
     r"\b[iı]ban|papara|havale|\beft\b|\bfast\b"
     r"|(para|lira|(?<![a-zçğıöşü])tl\b|birikim|bakiye|altın|ücret|borç|borc|tutar|bedel|masraf)\w*[^.!?]{0,40}"
     r"(gönder|aktar|yatır|çek|öde|at\b|atar|atabil|atın|teslim)"
     r"|(ziynet|nakit|nakd|altın)\w*[^.!?]{0,80}(teslim|poşet)"),
    ("kod_sifre", 0.55, "Onay kodu veya şifre isteniyor",
     r"(\bkod|şifre|parola|(doğrulama|onay) numara)\w*[^.!?]{0,40}"
     r"(söyle|oku|paylaş|ilet|verin|verir|gönderin|gönderir|yazın|tuşla|girin)"),
    ("uzak_erisim", 0.30, "Telefona veya bilgisayara uzaktan erişim isteniyor",
     r"anydesk|any desk|teamviewer|team viewer|uzaktan (bağlan|eriş|destek|kontrol)"
     r"|(program|uygulama)\w*[^.!?]{0,30}(indir|kur\b|kurun|kurar|yükle)"),
    ("otorite", 0.25, "Arayan kendini resmî bir kurum olarak tanıtıyor",
     r"emniyet|polis|komiser|savcı|jandarma|mahkeme|icra|banka\w*|masak|bddk|\bbtk\b|uyap"
     r"|gelir idaresi|gümrük|müşteri hizmet|teknik destek|güvenlik (birim|merkez)|operatörü"),
    ("sorun", 0.25, "Korkutucu bir sorun anlatılıyor",
     r"şüpheli (bir )?(işlem|harcama|giriş|transfer|döviz)|izinsiz giriş|tanımsız[^.!?]{0,20}cihaz"
     r"|kimli[kğ]\w*[^.!?]{0,60}(kullanıl|kopyalan|ele geçiril)|ele geçir|kopyalanma"
     r"|adınıza[^.!?]{0,50}(açılmış|kurulmuş|kullanıl|kayıtlı)|gümrük\w*[^.!?]{0,30}(takıl|bekle)"
     r"|(iptal|iade|imha) (edil|ol)[^.!?]{0,6}cek"),
    ("aciliyet", 0.15, "Acele ettiriliyor",
     r"\bhemen\b|\bacil|derhal|vakit kaybetme|vakit yok|son \w+ (dakika|saat)"
     r"|(dakika|saat) içinde|bugün son|saat \w+ kadar"),
    ("tehdit", 0.40, "Tehdit veya korkutma var",
     r"tutukla|gözaltı|hapis|nezaret|yakalama|bloke|haciz|haczi|terör|soruşturma|suça karış|suç örgüt"
     r"|dava\w* aç|tedbir kon|dondurul|boşaltıl|içeri al"),
    ("gizlilik", 0.45, "Görüşmenin gizli tutulması isteniyor",
     r"kimseye[^.!?]{0,20}(söyleme|anlatma|bahsetme|kelime etme)|gizli\b|aramızda kalsın|bahsetmey"
     r"|(anneme|babama|annemlere|aile\w*|eşin\w*)[^.!?]{0,25}(söyleme|haber verme|çıtlatma|duyurma)"
     r"|yanınızda kimse|şube\w* (arama|gitme)|(telefonu|hattı) (kesinlikle )?kapatma|meşgule alma"),
    ("yakin_acil", 0.30, "Bir yakının zor durumda olduğu söyleniyor",
     r"\bkaza(?!n|k|r)|yaralan|yaralı|çarptı|başım \w*\s?(dertte|belada)|hastaneye kaldır|ameliyat"
     r"|karakolda|hastanede\w*yim|mahsur|çaldırdım|kavgaya karış"),
    ("odul", 0.30, "Ödül, iade veya çekiliş vaadi var",
     r"kazandınız|çekiliş|ikramiye|hediye çeki|iadeniz|para puan|kredi\w* tanımlan"),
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
STRONG = {"para_talebi", "kod_sifre", "uzak_erisim", "tehdit", "gizlilik"}

# Zararsız uyarılar: "Şifrenizi kimseyle paylaşmayın", "Onay kodu gerekmiyor"
SAFE = (r"(\bkod|şifre|parola|(doğrulama|onay) numara)\w*(\s+(asla|hiç|kimse\w*|bize|bizimle|telefonda|lütfen))*"
        r"\s+(gerekm\w*|istemi\w*|istemey\w*|istemez|paylaşmayın\w*|söylemeyin\w*|vermeyin\w*)")


def tr_lower(text: str) -> str:
    return text.replace("I", "ı").replace("İ", "i").lower()


def analyze_text(text: str) -> dict:
    full = tr_lower(text)
    clean = re.sub(SAFE, " ", full)
    p_not = 1.0
    names, reasons = [], []
    for name, weight, reason, pattern in RULES:
        if re.search(pattern, clean):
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


def find_phrases(text: str) -> list[tuple[int, int, str]]:
    """Kalıpların metindeki yerini (başlangıç, bitiş, gerekçe) olarak verir; ekranda işaretlemek için."""
    full = tr_lower(text)
    safe = [m.span() for m in re.finditer(SAFE, full)]
    found = [(*m.span(), reason) for _, _, reason, pattern in RULES for m in re.finditer(pattern, full)]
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


def transcribe(audio: np.ndarray) -> str:
    global _asr
    if _asr is None:
        import torch
        from transformers import pipeline
        device = "cuda" if torch.cuda.is_available() else "cpu"
        _asr = pipeline("automatic-speech-recognition", model=ASR_MODEL, device=device)
    texts = []
    for chunk in split_chunks(audio, 30):
        out = _asr({"raw": chunk, "sampling_rate": SR},
                   generate_kwargs={"language": "turkish", "task": "transcribe"})
        texts.append(out["text"].strip())
    return " ".join(texts)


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
