"""semantic.py: konuşmayı yazıya çevirir ve dolandırıcılık kalıplarını arar."""
import re
import sys

import numpy as np

from src.audio_utils import SR, load_audio, split_chunks

ASR_MODEL = "openai/whisper-large-v3-turbo"
_asr = None

# (kalıp adı, ağırlık, ekranda görünen gerekçe, regex)
RULES = [
    ("para_talebi", 0.40, "Para veya havale isteniyor",
     r"\b[iı]ban|papara|havale|\beft\b"
     r"|(para|lira|birikim|bakiye|altın|ücret|borç|borc|tutar)\w*[^.!?]{0,40}"
     r"(gönder|aktar|yatır|çek|öde|at\b|atar|atabil|atın|teslim)"
     r"|(ziynet|nakit|nakd|altın)\w*[^.!?]{0,80}(teslim|poşet)"),
    ("kod_sifre", 0.55, "Onay kodu veya şifre isteniyor",
     r"(\bkod|şifre|parola|(doğrulama|onay) numara)\w*[^.!?]{0,40}"
     r"(söyle|oku|paylaş|ilet|verin|verir|gönderin|gönderir|yazın|tuşla|girin)"),
    ("otorite", 0.25, "Arayan kendini resmî bir kurum olarak tanıtıyor",
     r"emniyet|polis|komiser|savcı|jandarma|mahkeme|icra|banka\w*"
     r"|müşteri hizmet|teknik destek|güvenlik birim"),
    ("aciliyet", 0.15, "Acele ettiriliyor",
     r"\bhemen\b|\bacil|derhal|vakit kaybetme|son \w+ (dakika|saat)"
     r"|(dakika|saat) içinde|telefonu kapatma"),
    ("tehdit", 0.40, "Tehdit veya korkutma var",
     r"tutukla|gözaltı|hapis|bloke|haciz|terör|soruşturma|suça karış|dava açıl"),
    ("gizlilik", 0.45, "Görüşmenin gizli tutulması isteniyor",
     r"kimseye[^.!?]{0,20}(söyleme|anlatma|bahsetme|kelime etme)|gizli\b|aramızda kalsın"),
    ("yakin_acil", 0.30, "Bir yakının zor durumda olduğu söyleniyor",
     r"\bkaza(?!n|k|r)|yaralan|yaralı|çarptı|başım \w*\s?(dertte|belada)|hastaneye kaldır|ameliyat|karakolda"),
    ("odul", 0.30, "Ödül veya çekiliş vaadi var",
     r"kazandınız|çekiliş|ikramiye|hediye çeki"),
]

# Zararsız uyarılar: "Şifrenizi kimseyle paylaşmayın", "Onay kodu gerekmiyor"
SAFE = (r"(\bkod|şifre|parola|(doğrulama|onay) numara)\w*(\s+(asla|hiç|kimse\w*|bize|bizimle|telefonda|lütfen))*"
        r"\s+(gerekm\w*|istemi\w*|istemey\w*|istemez|paylaşmayın\w*|söylemeyin\w*|vermeyin\w*)")


def tr_lower(text: str) -> str:
    return text.replace("I", "ı").replace("İ", "i").lower()


def analyze_text(text: str) -> dict:
    clean = re.sub(SAFE, " ", tr_lower(text))
    p_not = 1.0
    names, reasons = [], []
    for name, weight, reason, pattern in RULES:
        if re.search(pattern, clean):
            names.append(name)
            reasons.append(reason)
            p_not *= 1 - weight
    return {"p_fraud": 1 - p_not, "rules": names, "reasons": reasons}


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