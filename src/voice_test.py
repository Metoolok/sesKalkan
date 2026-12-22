"""voice_test.py: senaryoları yapay sesle okutur, sistemi temiz ve telefon sesinde baştan sona ölçer."""
import re
import tempfile
import time
from pathlib import Path

import edge_tts
import numpy as np
import pandas as pd
import soundfile as sf

from src.acoustic import fake_probability
from src.audio_utils import SR, load_audio
from src.semantic import analyze_text, transcribe, tr_lower
from src.telephone import simulate_phone

VOICES = ["tr-TR-AhmetNeural", "tr-TR-EmelNeural"]
SPEAKER = r"(?:^|\s)([A-ZÇĞİÖŞÜ][a-zçğıöşü]+):\s"
OUT = Path("data/sesler")
PER_CLASS = 10


def split_turns(text: str) -> list[tuple[str, str]]:
    parts = re.split(SPEAKER, text)
    turns = [(parts[i], parts[i + 1].strip()) for i in range(1, len(parts) - 1, 2)]
    return [t for t in turns if t[1]] or [("Arayan", text)]


def speak(text: str, voice: str) -> np.ndarray:
    with tempfile.TemporaryDirectory() as folder:
        path = str(Path(folder) / "a.mp3")
        for attempt in range(3):
            try:
                edge_tts.Communicate(text, voice).save_sync(path)
                return load_audio(path)
            except Exception:
                if attempt == 2:
                    raise
                time.sleep(3)


def make_audio(text: str, path: Path) -> np.ndarray:
    if not path.exists():
        turns = split_turns(text)
        names = list(dict.fromkeys(name for name, _ in turns))
        gap = np.zeros(int(0.3 * SR), dtype=np.float32)
        pieces = []
        for name, line in turns:
            pieces += [speak(line, VOICES[names.index(name) % 2]), gap]
        sf.write(path, np.concatenate(pieces), SR)
    return load_audio(str(path))


def words(text: str) -> list[str]:
    return re.sub(r"[^\w\s]", " ", tr_lower(text)).split()


def word_error_rate(truth: list[str], guess: list[str]) -> float:
    row = list(range(len(guess) + 1))
    for i, t in enumerate(truth, 1):
        previous, row[0] = row[0], i
        for j, g in enumerate(guess, 1):
            previous, row[j] = row[j], min(row[j] + 1, row[j - 1] + 1, previous + (t != g))
    return row[-1] / len(truth)


if __name__ == "__main__":
    OUT.mkdir(parents=True, exist_ok=True)
    sets = [pd.read_csv(f"scenarios/{n}.csv").assign(set=n) for n in ("senaryolar", "senaryolar_test")]
    df = pd.concat(sets, ignore_index=True)
    df = pd.concat([g.sample(PER_CLASS, random_state=42) for _, g in df.groupby("etiket")])
    rows = []
    for n, r in enumerate(df.itertuples(), 1):
        truth = " ".join(line for _, line in split_turns(r.metin))
        clean = make_audio(r.metin, OUT / f"{r.set}_{r.id}.wav")
        for condition, audio in (("temiz", clean), ("telefon", simulate_phone(clean, seed=n))):
            heard = transcribe(audio)
            rows.append({"set": r.set, "id": r.id, "etiket": r.etiket, "kosul": condition,
                         "WER": word_error_rate(words(truth), words(heard)),
                         "p_metin": analyze_text(truth)["p_fraud"],
                         "p_ses": analyze_text(heard)["p_fraud"],
                         "p_sahte": fake_probability(audio), "duyulan": heard})
        print(f"{n}/{len(df)} {r.set} {r.id}", flush=True)
    result = pd.DataFrame(rows).round(3)
    result.to_csv("results/sesli_test.csv", index=False, encoding="utf-8-sig")

    print("\n=== OZET ===")
    for condition, g in result.groupby("kosul", sort=False):
        fraud = g["etiket"] == 1
        alarm = g["p_ses"] >= 0.5
        print(f"{condition:8} kelime hatası %{g.WER.mean() * 100:.1f} | içerik doğru {(alarm == fraud).sum()}/{len(g)}, "
              f"yanlış alarm {(alarm & ~fraud).sum()}, kaçırma {(~alarm & fraud).sum()} | "
              f"yapay ses yakalandı {(g.p_sahte >= 0.5).sum()}/{len(g)}")
    changed = result[(result.p_ses >= 0.5) != (result.p_metin >= 0.5)]
    print("Yazıya çevirince kararı değişenler:")
    print(changed[["set", "id", "etiket", "kosul", "WER", "p_metin", "p_ses"]].to_string(index=False)
          if len(changed) else "yok")