"""turkish_check.py: iki akustik modeli gerçek ve yapay Türkçe seslerde karşılaştırır."""
from pathlib import Path

import numpy as np
import pandas as pd

from src.acoustic import fake_probability
from src.audio_utils import load_audio
from src.metrics import compute_eer
from src.telephone import simulate_phone

GROUPS = {"gercek": (Path("data/gercek_sesler"), 0), "yapay": (Path("data/sesler"), 1)}

if __name__ == "__main__":
    files = [(name, label, p) for name, (folder, label) in GROUPS.items()
             for p in sorted(folder.glob("*.wav"))]
    rows = []
    for i, (name, label, path) in enumerate(files):
        clean = load_audio(str(path))
        for condition, audio in (("temiz", clean), ("telefon", simulate_phone(clean, seed=i))):
            for choice in ("hazir", "kendi"):
                rows.append({"model": choice, "kosul": condition, "grup": name, "etiket": label,
                             "dosya": path.name, "p_sahte": fake_probability(audio, choice)})
    result = pd.DataFrame(rows)
    result.round(3).to_csv("results/turkce_akustik.csv", index=False, encoding="utf-8-sig")
    print("=== TURKCE AKUSTIK ===")
    for (choice, condition), g in result.groupby(["model", "kosul"], sort=False):
        real, fake = (g[g.etiket == k]["p_sahte"].to_numpy() for k in (0, 1))
        eer = compute_eer(g["etiket"], g["p_sahte"])[0] * 100
        print(f"{choice:6} {condition:8} gerçek ort {np.mean(real):.2f}, yanlış alarm {(real >= 0.5).sum()}/{len(real)} | "
              f"yapay ort {np.mean(fake):.2f}, yakalanan {(fake >= 0.5).sum()}/{len(fake)} | EER %{eer:.0f}")