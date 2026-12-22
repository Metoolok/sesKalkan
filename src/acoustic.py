"""acoustic.py: sesin yapay zekâyla üretilmiş olma olasılığını verir."""
import random
import sys
from pathlib import Path

import numpy as np

from src.audio_utils import SR, load_audio, split_chunks

MODEL_ID = "abhishtagatya/wav2vec2-base-960h-itw-deepfake"
FAKE_LABEL = "spoof"
CHUNK_SECONDS = 4
LA_ROOT = Path("C:/Veri/LA")
_clf = None


def get_model():
    global _clf
    if _clf is None:
        import torch
        from transformers import pipeline
        device = "cuda" if torch.cuda.is_available() else "cpu"
        _clf = pipeline("audio-classification", model=MODEL_ID, device=device)
        labels = _clf.model.config.id2label
        if FAKE_LABEL not in labels.values():
            raise ValueError(f"'{FAKE_LABEL}' etiketi modelde yok: {labels}")
    return _clf


def fake_probability(audio: np.ndarray) -> float:
    clf = get_model()
    scores = []
    for chunk in split_chunks(audio, CHUNK_SECONDS):
        result = clf({"raw": chunk, "sampling_rate": SR})
        scores.append(next(r["score"] for r in result if r["label"] == FAKE_LABEL))
    return float(np.mean(scores))


def check_on_asvspoof(n: int = 20) -> None:
    protocol = LA_ROOT / "ASVspoof2019_LA_cm_protocols" / "ASVspoof2019.LA.cm.train.trn.txt"
    rows = [line.split() for line in protocol.read_text().splitlines()]
    random.seed(42)
    for label in ("bonafide", "spoof"):
        names = random.sample([r[1] for r in rows if r[-1] == label], n)
        folder = LA_ROOT / "ASVspoof2019_LA_train" / "flac"
        p = np.array([fake_probability(load_audio(str(folder / f"{x}.flac"))) for x in names])
        print(f"{label:9} ortalama p_sahte={p.mean():.2f}  sahte denen: {(p >= 0.5).sum()}/{n}")


if __name__ == "__main__":
    print("Etiketler:", get_model().model.config.id2label)
    if len(sys.argv) > 1:
        print(f"p_sahte = {fake_probability(load_audio(sys.argv[1])):.2f}")
    else:
        check_on_asvspoof()