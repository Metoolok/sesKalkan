"""whisper_check.py: Whisper modellerini gerçek insan sesinde karşılaştırır."""
import time
from pathlib import Path

import numpy as np
import pandas as pd

from app.record import SENTENCES
from src import semantic
from src.audio_utils import SR, load_audio
from src.demo_samples import TEXT
from src.telephone import simulate_phone
from src.voice_test import word_error_rate, words

MODELS = ["openai/whisper-small", "openai/whisper-large-v3-turbo"]

if __name__ == "__main__":
    files = [(p, SENTENCES[int(p.stem[-2:]) - 1]) for folder in ("gercek_sesler", "mikrofon")
             for p in sorted(Path("data", folder).glob("*.wav"))]
    demo = load_audio("data/demo/2_gercek_dolandiricilik.wav")
    lines, rows = [], []
    for model in MODELS:
        semantic.ASR_MODEL, semantic._asr = model, None
        name = model.split("/")[1]
        semantic.transcribe(demo)
        start, seconds = time.time(), 0
        for condition in ("temiz", "telefon"):
            errors = []
            for i, (path, truth) in enumerate(files):
                audio = load_audio(str(path))
                seconds += len(audio) / SR
                audio = simulate_phone(audio, seed=i) if condition == "telefon" else audio
                errors.append(word_error_rate(words(truth), words(semantic.transcribe(audio))))
            rows.append({"model": name, "kosul": condition, "ses": len(files), "WER_%": round(np.mean(errors) * 100, 1)})
        speed = seconds / (time.time() - start)
        for condition, audio in (("temiz", demo), ("telefon", simulate_phone(demo))):
            heard = semantic.transcribe(audio)
            found = semantic.analyze_text(heard)
            lines.append(f"{name} | {condition} | dol: {found['p_fraud']:.2f} {found['rules']}\n   {heard}")
        lines.append(f"{name} hızı: sesin {speed:.0f} katı\n")
    table = pd.DataFrame(rows)
    table.to_csv("results/whisper_gercek_ses.csv", index=False, encoding="utf-8-sig")
    print("\n=== WHISPER TESTI ===")
    print("Okunan metin:\n  ", TEXT, "\n")
    print("\n".join(lines))
    print(table.to_string(index=False))