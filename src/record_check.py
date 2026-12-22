"""record_check.py: her kaydın ses seviyesini, Whisper metnini ve yapay ses skorunu tek tek gösterir."""
from pathlib import Path

import librosa
import numpy as np

from app.record import SENTENCES
from src import semantic
from src.acoustic import fake_probability
from src.audio_utils import SR, load_audio
from src.voice_test import word_error_rate, words

semantic.ASR_MODEL = "openai/whisper-large-v3-turbo"

if __name__ == "__main__":
    lines = []
    for folder, title in (("gercek_sesler", "YENI"), ("gercek_sesler_uzak", "ESKI")):
        lines.append(f"\n--- {title} KAYITLAR ---")
        for path in sorted(Path("data", folder).glob("ben_*.wav")):
            audio = load_audio(str(path))
            level = 20 * np.log10(librosa.feature.rms(y=audio, frame_length=800, hop_length=160)[0] + 1e-6)
            low, high = np.percentile(level, [10, 95])
            truth = SENTENCES[int(path.stem[-2:]) - 1]
            heard = semantic.transcribe(audio)
            error = word_error_rate(words(truth), words(heard)) * 100
            lines.append(f"{path.stem} {len(audio) / SR:.1f} sn | en yüksek {np.abs(audio).max():.2f} | konuşma {high:.0f} dB, "
                         f"fon {low:.0f} dB | yapay {fake_probability(audio):.2f} | WER %{error:.0f}\n   {heard[:160]}")
    print("\n=== KAYIT KONTROLU ===")
    print("\n".join(lines))