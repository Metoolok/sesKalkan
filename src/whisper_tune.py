"""whisper_tune.py: büyük Whisper modeli için ses hazırlama ve arama ayarlarını karşılaştırır."""
from pathlib import Path

import numpy as np
import pandas as pd

from app.record import SENTENCES
from src import semantic
from src.audio_utils import SR, load_audio, split_chunks, trim_silence
from src.demo_samples import TEXT
from src.telephone import add_noise, simulate_phone
from src.voice_test import word_error_rate, words

MODEL = "openai/whisper-large-v3-turbo"


def louder(audio: np.ndarray) -> np.ndarray:
    audio = trim_silence(audio)
    return (audio * 0.9 / (np.abs(audio).max() + 1e-9)).astype(np.float32)


def louder_noise(audio: np.ndarray) -> np.ndarray:
    return add_noise(louder(audio), 30, np.random.default_rng(0)).astype(np.float32)


SETTINGS = {"sade": (lambda a: a, 1), "yükselt": (louder, 1), "yükselt + beam": (louder, 5),
            "yükselt + gürültü": (louder_noise, 1), "yükselt + gürültü + beam": (louder_noise, 5)}


def hear(audio: np.ndarray, beams: int) -> str:
    texts = [semantic._asr({"raw": c, "sampling_rate": SR},
                           generate_kwargs={"language": "turkish", "task": "transcribe", "num_beams": beams})["text"]
             for c in split_chunks(audio, 30)]
    return " ".join(t.strip() for t in texts)


if __name__ == "__main__":
    semantic.ASR_MODEL = MODEL
    demo = load_audio("data/demo/2_gercek_dolandiricilik.wav")
    semantic.transcribe(demo)
    files = [(p, SENTENCES[int(p.stem[-2:]) - 1]) for folder in ("gercek_sesler", "mikrofon")
             for p in sorted(Path("data", folder).glob("*.wav"))]
    rows, heard_demo = [], []
    for name, (prepare, beams) in SETTINGS.items():
        row, alarms = {"ayar": name}, 0
        for condition in ("temiz", "telefon"):
            errors = []
            for i, (path, truth) in enumerate(files):
                audio = load_audio(str(path))
                audio = simulate_phone(audio, seed=i) if condition == "telefon" else audio
                text = hear(prepare(audio), beams)
                errors.append(word_error_rate(words(truth), words(text)))
                alarms += semantic.analyze_text(text)["p_fraud"] >= 0.5
            text = hear(prepare(simulate_phone(demo) if condition == "telefon" else demo), beams)
            row[f"WER_{condition}"] = round(np.mean(errors) * 100, 1)
            row[f"dol_{condition}"] = round(semantic.analyze_text(text)["p_fraud"], 2)
            heard_demo.append(f"{name} | {condition}: {text}")
        row["yanlis_alarm"] = f"{alarms}/{2 * len(files)}"
        rows.append(row)
        print("bitti:", name, flush=True)
    table = pd.DataFrame(rows)
    table.to_csv("results/whisper_ayar.csv", index=False, encoding="utf-8-sig")
    print("\n=== WHISPER AYAR ===")
    print("\n".join(heard_demo), "\n")
    print(table.to_string(index=False))