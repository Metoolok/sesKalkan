"""data_prep.py: ASVspoof 2019 LA'dan dengeli eğitim ve test listeleri hazırlar."""
from pathlib import Path

import pandas as pd

LA_ROOT = Path("C:/Veri/LA")
OUT_DIR = Path("data")
SEED = 42
EXCLUDED = {"A16", "A19"}  # eğitimdeki A04 ve A06 ile aynı algoritmalar


def read_protocol(split: str) -> pd.DataFrame:
    name = {"train": "train.trn", "eval": "eval.trl"}[split]
    path = LA_ROOT / "ASVspoof2019_LA_cm_protocols" / f"ASVspoof2019.LA.cm.{name}.txt"
    df = pd.read_csv(path, sep=" ", header=None,
                     names=["speaker", "file", "unused", "attack", "key"])
    folder = LA_ROOT / f"ASVspoof2019_LA_{split}" / "flac"
    df["path"] = [(folder / f"{f}.flac").as_posix() for f in df["file"]]
    df["label"] = (df["key"] == "spoof").astype(int)
    return df[["path", "label", "attack", "speaker"]]


def balanced_sample(df: pd.DataFrame, n: int) -> pd.DataFrame:
    parts = [df[df["label"] == 0].sample(n, random_state=SEED)]
    fake = df[(df["label"] == 1) & ~df["attack"].isin(EXCLUDED)]
    attacks = sorted(fake["attack"].unique())
    for i, attack in enumerate(attacks):
        k = n // len(attacks) + (1 if i < n % len(attacks) else 0)
        parts.append(fake[fake["attack"] == attack].sample(k, random_state=SEED))
    return pd.concat(parts).sample(frac=1, random_state=SEED).reset_index(drop=True)


if __name__ == "__main__":
    OUT_DIR.mkdir(exist_ok=True)
    train = balanced_sample(read_protocol("train"), 1000)
    test = balanced_sample(read_protocol("eval"), 500)
    for name, df in (("train", train), ("test", test)):
        df.to_csv(OUT_DIR / f"{name}.csv", index=False)
        missing = sum(not Path(p).exists() for p in df["path"])
        print(f"{name}: {len(df)} örnek, gerçek={(df.label == 0).sum()}, "
              f"sahte={(df.label == 1).sum()}, eksik dosya={missing}")
        print("  ", df[df.label == 1]["attack"].value_counts().sort_index().to_dict())
    print("Ortak konuşmacı:", len(set(train.speaker) & set(test.speaker)))