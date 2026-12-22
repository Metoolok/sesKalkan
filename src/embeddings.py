"""embeddings.py: her sesin temiz ve telefon hâli için 13 katmanlık wav2vec 2.0 temsili çıkarır."""
import time
from pathlib import Path

import numpy as np
import pandas as pd
import torch
from transformers import Wav2Vec2Model

from src.audio_utils import fix_length, load_audio, trim_silence
from src.telephone import simulate_phone

MODEL_ID = "facebook/wav2vec2-base"
BATCH = 16
SEED_START = {"train": 0, "test": 100_000}
DATA = Path("data")


def normalize(audio: np.ndarray) -> np.ndarray:
    return (audio - audio.mean()) / (audio.std() + 1e-7)


def load_model():
    device = "cuda" if torch.cuda.is_available() else "cpu"
    model = Wav2Vec2Model.from_pretrained(MODEL_ID).to(device).eval()
    return model, device


@torch.inference_mode()
def embed(batch: list[np.ndarray], model, device: str) -> np.ndarray:
    x = torch.tensor(np.stack([normalize(a) for a in batch]), dtype=torch.float32, device=device)
    layers = model(x, output_hidden_states=True).hidden_states
    return torch.stack([h.mean(dim=1) for h in layers], dim=1).float().cpu().numpy()


def process(split: str, model, device: str) -> None:
    paths = pd.read_csv(DATA / f"{split}.csv")["path"].tolist()
    clean_all, phone_all = [], []
    start = time.time()
    for i in range(0, len(paths), BATCH):
        clean = [fix_length(trim_silence(load_audio(p))) for p in paths[i:i + BATCH]]
        phone = [simulate_phone(a, seed=SEED_START[split] + i + j) for j, a in enumerate(clean)]
        clean_all.append(embed(clean, model, device))
        phone_all.append(embed(phone, model, device))
        done = min(i + BATCH, len(paths))
        if (i // BATCH) % 10 == 0 or done == len(paths):
            print(f"  {split}: {done}/{len(paths)}  ({time.time() - start:.0f} sn)", flush=True)
    for name, parts in (("clean", clean_all), ("phone", phone_all)):
        emb = np.concatenate(parts)
        np.save(DATA / f"emb_{split}_{name}.npy", emb)
        print(f"  emb_{split}_{name}: {emb.shape}, bozuk değer: {(~np.isfinite(emb)).sum()}")


if __name__ == "__main__":
    model, device = load_model()
    print("Cihaz:", device)
    for split in ("train", "test"):
        process(split, model, device)