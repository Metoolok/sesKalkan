"""turkish_data.py: akustik model için Türkçe gerçek ve yapay ses hazırlar."""
import csv
import io
import tarfile
import urllib.request
from pathlib import Path

import pandas as pd
import soundfile as sf

from src.audio_utils import SR
from src.voice_test import VOICES, speak

BASE = "https://huggingface.co/datasets/google/fleurs/resolve/main/data/tr_tr"
MMS_ID = "facebook/mms-tts-tur"
OUT = Path("data/tr")
PLAN = {"train": ("train", 300), "test": ("dev", 100)}


def read_sentences(split: str) -> dict:
    with urllib.request.urlopen(f"{BASE}/{split}.tsv") as r:
        table = pd.read_csv(io.BytesIO(r.read()), sep="\t", header=None, quoting=csv.QUOTE_NONE)
    return {row[1]: (row[0], row[2], row[3]) for row in table.itertuples(index=False, name=None)}


def fetch_real(name: str, split: str, count: int) -> pd.DataFrame:
    listing = OUT / f"{name}_liste.csv"
    if listing.exists():
        return pd.read_csv(listing)
    folder = OUT / f"{name}_gercek"
    folder.mkdir(parents=True, exist_ok=True)
    sentences, used, rows = read_sentences(split), set(), []
    with urllib.request.urlopen(f"{BASE}/audio/{split}.tar.gz") as r:
        with tarfile.open(fileobj=r, mode="r|gz") as tar:
            for member in tar:
                info = sentences.get(Path(member.name).name)
                if not member.isfile() or info is None or info[0] in used:
                    continue
                used.add(info[0])
                path = folder / f"{len(rows):03}.wav"
                path.write_bytes(tar.extractfile(member).read())
                rows.append({"no": len(rows), "path": path.as_posix(), "metin": info[1], "sade": info[2]})
                if len(rows) % 50 == 0:
                    print(f"  {name} gerçek: {len(rows)}/{count}", flush=True)
                if len(rows) == count:
                    break
    df = pd.DataFrame(rows)
    df.to_csv(listing, index=False)
    return df


def mms_speaker():
    import torch
    from transformers import AutoTokenizer, VitsModel
    tokenizer, model = AutoTokenizer.from_pretrained(MMS_ID), VitsModel.from_pretrained(MMS_ID).eval()
    torch.manual_seed(42)

    def run(text: str):
        with torch.inference_mode():
            wave = model(**tokenizer(text, return_tensors="pt")).waveform[0].numpy()
        return wave, model.config.sampling_rate
    return run


def make_fake(name: str, df: pd.DataFrame) -> list[str]:
    folder = OUT / f"{name}_sahte"
    folder.mkdir(parents=True, exist_ok=True)
    mms, paths = None, []
    for row in df.itertuples():
        path = folder / f"{row.no:03}.wav"
        if not path.exists():
            if name == "train":
                wave, rate = speak(row.metin, VOICES[row.no % 2]), SR
            else:
                mms = mms or mms_speaker()
                wave, rate = mms(row.sade)
            sf.write(path, wave, rate)
        paths.append(path.as_posix())
        if len(paths) % 25 == 0:
            print(f"  {name} yapay: {len(paths)}/{len(df)}", flush=True)
    return paths


if __name__ == "__main__":
    for name, (split, count) in PLAN.items():
        real = fetch_real(name, split, count)
        fake = make_fake(name, real)
        table = pd.DataFrame({"path": real["path"].tolist() + fake,
                              "label": [0] * len(real) + [1] * len(fake)})
        table.to_csv(f"data/tr_{name}.csv", index=False)
        print(f"tr_{name}: gerçek={len(real)}, yapay={len(fake)}")