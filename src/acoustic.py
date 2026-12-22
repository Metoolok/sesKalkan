"""acoustic.py: sesin yapay zekâyla üretilmiş olma olasılığını verir."""
from pathlib import Path

import joblib
import numpy as np
import torch
from transformers import pipeline

from src import embeddings
from src.audio_utils import CLIP_SECONDS, SR, fix_length, load_audio, split_chunks, trim_silence

MODEL_CHOICE = "kendi"  # "hazir" ya da "kendi"
READY_ID = "abhishtagatya/wav2vec2-base-960h-itw-deepfake"
FAKE_LABEL = "spoof"
OWN_PATH = Path("models/acoustic_tr.joblib")
_ready = None
_own = None


def ready_scores(clips: list[np.ndarray]) -> np.ndarray:
    global _ready
    if _ready is None:
        device = "cuda" if torch.cuda.is_available() else "cpu"
        _ready = pipeline("audio-classification", model=READY_ID, device=device)
    results = _ready([{"raw": c, "sampling_rate": SR} for c in clips], batch_size=16)
    return np.array([next(r["score"] for r in res if r["label"] == FAKE_LABEL) for res in results])


def own_scores(clips: list[np.ndarray]) -> np.ndarray:
    global _own
    if _own is None:
        _own = (joblib.load(OWN_PATH), *embeddings.load_model())
    saved, model, device = _own
    x = np.concatenate([embeddings.embed(clips[i:i + 16], model, device)
                        for i in range(0, len(clips), 16)])
    return saved["model"].predict_proba(x[:, saved["layer"]])[:, 1]


def fake_probability(audio: np.ndarray, choice: str = MODEL_CHOICE) -> float:
    clips = [fix_length(c) for c in split_chunks(trim_silence(audio), CLIP_SECONDS)]
    scores = own_scores(clips) if choice == "kendi" else ready_scores(clips)
    return float(scores.mean())


if __name__ == "__main__":
    import pandas as pd
    from src.metrics import compute_eer
    from src.telephone import simulate_phone
    test = pd.read_csv("data/test.csv")
    y = test["label"].to_numpy()
    clean = [fix_length(trim_silence(load_audio(p))) for p in test["path"]]
    phone = [simulate_phone(a, seed=embeddings.SEED_START["test"] + i) for i, a in enumerate(clean)]
    print("model  kosul    EER    yanlış alarm  kaçırma (eşik 0,5)")
    for name, score in (("hazir", ready_scores), ("kendi", own_scores)):
        for condition, clips in (("temiz", clean), ("telefon", phone)):
            p = score(clips)
            print(f"{name:6} {condition:8} %{compute_eer(y, p)[0] * 100:<5.1f} "
                  f"%{(p[y == 0] >= 0.5).mean() * 100:<12.1f} %{(p[y == 1] < 0.5).mean() * 100:.1f}")
    sample = Path("data/deneme.mp3")
    if sample.exists():
        audio = load_audio(str(sample))
        for choice in ("hazir", "kendi"):
            print(f"Türkçe yapay ses, {choice}: {fake_probability(audio, choice):.2f}")