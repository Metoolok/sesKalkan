"""demo_samples.py: demodaki dört örnek sesi hazırlar (gerçek/yapay x normal/dolandırıcılık)."""
import shutil
from pathlib import Path

import pandas as pd
import soundfile as sf

from src.audio_utils import SR

OUT = Path("data/demo")
SECONDS = 15
TEXT = ("İyi günler, bankanızın güvenlik biriminden arıyorum. Hesabınızdan şüpheli bir işlem yapılmış. "
        "İptal etmek için telefonunuza gelen kodu hemen bana söyleyin, bunu kimseye anlatmayın.")

if __name__ == "__main__":
    OUT.mkdir(parents=True, exist_ok=True)
    shutil.copy("data/gercek_sesler/ben_01.wav", OUT / "1_gercek_normal.wav")

    table = pd.read_csv("results/sesli_test.csv").query("kosul == 'telefon'").sort_values("p_ses")
    normal, fraud = table[table.etiket == 0].iloc[0], table[table.etiket == 1].iloc[-1]
    shutil.copy(f"data/sesler/{normal['set']}_{normal['id']}.wav", OUT / "3_yapay_normal.wav")
    shutil.copy(f"data/sesler/{fraud['set']}_{fraud['id']}.wav", OUT / "4_yapay_dolandiricilik.wav")

    path = OUT / "2_gercek_dolandiricilik.wav"
    if not path.exists():
        import sounddevice as sd
        print(f"\nBunu kendi sesinle oku:\n\n{TEXT}\n")
        input(f"Enter'a bas ve oku ({SECONDS} saniye)... ")
        audio = sd.rec(SECONDS * SR, samplerate=SR, channels=1, dtype="float32")
        sd.wait()
        sf.write(path, audio[:, 0], SR)
    for p in sorted(OUT.glob("*.wav")):
        print(f"{p.name:30} {sf.info(p).duration:.1f} sn")