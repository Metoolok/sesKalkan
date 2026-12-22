"""audio_utils.py: sesi okur, parçalar, sessizliği kırpar, uzunluğu sabitler."""
from pathlib import Path

import librosa
import numpy as np

SR = 16000
MIN_SECONDS = 0.5
CLIP_SECONDS = 4
TOP_DB = 30


def load_audio(path: str) -> np.ndarray:
    audio, _ = librosa.load(path, sr=SR, mono=True)
    if len(audio) == 0:
        raise ValueError(f"Ses dosyası boş: {path}")
    return audio


def split_chunks(audio: np.ndarray, seconds: float) -> list[np.ndarray]:
    size = int(seconds * SR)
    chunks = [audio[i:i + size] for i in range(0, len(audio), size)]
    if len(chunks) > 1 and len(chunks[-1]) < MIN_SECONDS * SR:
        chunks.pop()
    return chunks


def trim_silence(audio: np.ndarray) -> np.ndarray:
    trimmed, _ = librosa.effects.trim(audio, top_db=TOP_DB)
    return trimmed if len(trimmed) > 0 else audio


def fix_length(audio: np.ndarray, seconds: float = CLIP_SECONDS) -> np.ndarray:
    size = int(seconds * SR)
    if len(audio) < size:
        repeat = int(np.ceil(size / len(audio)))
        audio = np.tile(audio, repeat)
    return audio[:size]


if __name__ == "__main__":
    silence = np.zeros(SR, dtype=np.float32)
    tone = 0.5 * np.sin(2 * np.pi * 440 * np.arange(2 * SR) / SR).astype(np.float32)
    audio = np.concatenate([silence, tone, silence])
    trimmed = trim_silence(audio)
    print(f"Önce {len(audio) / SR:.2f} sn, kırpınca {len(trimmed) / SR:.2f} sn, "
          f"sabitlenince {len(fix_length(trimmed)) / SR:.2f} sn")

    if Path("data/train.csv").exists():
        import pandas as pd
        df = pd.read_csv("data/train.csv")
        for label, name in ((0, "gerçek"), (1, "sahte")):
            sounds = [load_audio(p) for p in df[df.label == label]["path"][:200]]
            before = np.mean([len(a) for a in sounds]) / SR
            after = np.mean([len(trim_silence(a)) for a in sounds]) / SR
            print(f"{name:6} ortalama süre {before:.2f} sn, kırpılan sessizlik {before - after:.2f} sn")