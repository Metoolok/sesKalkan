"""mic_check.py: aynı cümleleri tarayıcısız kaydeder, tarayıcı kaydıyla karşılaştırır."""
from pathlib import Path

import joblib
import librosa
import numpy as np
import sounddevice as sd
import soundfile as sf

from app.record import SENTENCES
from src import embeddings
from src.audio_utils import SR, load_audio
from src.turkish_train import NEW, embed_files, file_scores

OUT = Path("data/mikrofon")
COUNT, SECONDS = 5, 9


def record() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    for i in range(COUNT):
        path = OUT / f"dogrudan_{i + 1:02}.wav"
        if path.exists():
            continue
        print(f"\n{i + 1}/{COUNT}: {SENTENCES[i]}")
        input("Enter'a bas ve oku (9 saniye)... ")
        audio = sd.rec(SECONDS * SR, samplerate=SR, channels=1, dtype="float32")
        sd.wait()
        sf.write(path, audio[:, 0], SR)
        print(f"  kaydedildi, en yüksek ses: {np.abs(audio).max():.2f}")


def describe(paths: list[str]) -> str:
    floor, high = [], []
    for path in paths:
        audio = load_audio(path)
        level = librosa.feature.rms(y=audio, frame_length=512, hop_length=256)[0]
        floor.append(20 * np.log10((np.percentile(level, 10) + 1e-6) / (np.percentile(level, 95) + 1e-6)))
        power = np.abs(np.fft.rfft(audio)) ** 2
        high.append(100 * power[np.fft.rfftfreq(len(audio), 1 / SR) > 4000].sum() / power.sum())
    return f"sessiz kısım {np.mean(floor):.0f} dB, 4 kHz üstü %{np.mean(high):.2f}"


if __name__ == "__main__":
    record()
    saved, net = joblib.load(NEW), embeddings.load_model()
    groups = {"Tarayıcı kaydı": sorted(Path("data/gercek_sesler").glob("*.wav"))[:COUNT],
              "Doğrudan kayıt": sorted(OUT.glob("*.wav")),
              "FLEURS gerçek": sorted(Path("data/tr/test_gercek").glob("*.wav"))[:50],
              "Yapay (MMS)": sorted(Path("data/tr/test_sahte").glob("*.wav"))[:50]}
    print("\n=== MIKROFON TESTI ===")
    for name, files in groups.items():
        paths = [p.as_posix() for p in files]
        scores = [file_scores(saved["model"], *embed_files(paths, phone, saved["layer"], net))
                  for phone in (False, True)]
        print(f"{name:15} p_sahte temiz {scores[0].mean():.2f}, telefon {scores[1].mean():.2f} | {describe(paths)}")