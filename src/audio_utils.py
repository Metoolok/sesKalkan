"""audio_utils.py: sesi 16 kHz mono okur ve parçalara böler."""
import sys

import librosa
import numpy as np

SR = 16000
MIN_SECONDS = 0.5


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


if __name__ == "__main__":
    fake_audio = np.zeros(int(8.2 * SR), dtype=np.float32)
    lengths = [len(c) / SR for c in split_chunks(fake_audio, 4)]
    print("8.2 sn ses, 4 sn parçalar:", lengths)

    if len(sys.argv) > 1:
        audio = load_audio(sys.argv[1])
        print("Örnek sayısı:", len(audio))
        print(f"Süre: {len(audio) / SR:.2f} sn")
        print("Veri tipi:", audio.dtype, " Boyut:", audio.shape)
        print(f"En küçük / en büyük: {audio.min():.2f} / {audio.max():.2f}")
        print("Parça sayısı (4 sn):", len(split_chunks(audio, 4)))