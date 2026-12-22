"""robust_train.py: modeli farklı mikrofon ve ortam koşullarına dayanıklı olacak biçimde eğitir."""
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
from scipy.signal import butter, fftconvolve, firwin2, sosfilt

from src import embeddings
from src.audio_utils import CLIP_SECONDS, SR, fix_length, load_audio, split_chunks, trim_silence
from src.experiments import new_model
from src.metrics import compute_eer
from src.telephone import add_noise, simulate_phone

DATA = Path("data")
OUT = Path("models/acoustic_robust.joblib")
SEED = 42


def change_mic(audio: np.ndarray, rng: np.random.Generator) -> np.ndarray:
    x = audio.astype(np.float64)
    freqs = [0, 200, 500, 1000, 2000, 4000, 6000, 8000]
    gains = 10 ** (rng.uniform(-8, 8, len(freqs)) / 20)
    x = fftconvolve(x, firwin2(257, freqs, gains, fs=SR), mode="same")
    if rng.random() < 0.4:
        length = int(rng.uniform(0.1, 0.4) * SR)
        echo = rng.normal(size=length) * np.exp(-6.9 * np.arange(length) / length)
        echo *= rng.uniform(0.1, 0.5) / np.sqrt(np.sum(echo ** 2))
        echo[0] = 1
        x = fftconvolve(x, echo)[:len(x)]
    if rng.random() < 0.3:
        x = sosfilt(butter(6, rng.uniform(4000, 7500), fs=SR, output="sos"), x)
    if rng.random() < 0.6:
        x = add_noise(x, rng.uniform(10, 40), rng)
    if rng.random() < 0.4:
        level = np.sqrt(np.convolve(x ** 2, np.ones(400) / 400, mode="same"))
        x = np.where(level < level.max() * 10 ** (rng.uniform(-40, -25) / 20), x * 0.01, x)
    return (x / (np.abs(x).max() + 1e-9) * rng.uniform(0.1, 0.9)).astype(np.float32)


def plain(audio, rng):
    return audio


def phone(audio, rng):
    return simulate_phone(audio, seed=int(rng.integers(1 << 31)))


def mic_phone(audio, rng):
    return phone(change_mic(audio, rng), rng)


def embed_all(paths: list[str], variants: list, net, name: str = "") -> tuple[np.ndarray, np.ndarray]:
    rng, clips, owner, parts = np.random.default_rng(SEED), [], [], []
    for i, path in enumerate(paths):
        audio = load_audio(path)
        for variant in variants:
            new = [fix_length(c) for c in split_chunks(trim_silence(variant(audio, rng)), CLIP_SECONDS)]
            clips += new
            owner += [i] * len(new)
        while len(clips) >= 16 or (clips and i == len(paths) - 1):
            parts.append(embeddings.embed(clips[:16], *net))
            clips = clips[16:]
        if name and (i + 1) % 200 == 0:
            print(f"  {name}: {i + 1}/{len(paths)}", flush=True)
    return np.concatenate(parts), np.array(owner)


def scores(model, x: np.ndarray, owner: np.ndarray) -> np.ndarray:
    return pd.Series(model.predict_proba(x)[:, 1]).groupby(owner).mean().to_numpy()


def wavs(folder: str) -> list[str]:
    return sorted(p.as_posix() for p in (DATA / folder).glob("*.wav"))


if __name__ == "__main__":
    net = embeddings.load_model()
    english, turkish = pd.read_csv(DATA / "train.csv"), pd.read_csv(DATA / "tr_train.csv")
    is_val = (np.arange(len(turkish)) % (len(turkish) // 2)) % 5 == 0
    val, turkish = turkish[is_val], turkish[~is_val]

    x_all, y_all, w_all = [], [], []
    for name, df in (("İngilizce", english), ("Türkçe", turkish)):
        x, owner = embed_all(df["path"].tolist(), [plain, change_mic, mic_phone], net, name)
        x_all.append(x)
        y_all.append(df["label"].to_numpy()[owner])
        w_all.append(np.full(len(x), 5000 / len(x)))
    x_all, y_all, w_all = np.concatenate(x_all), np.concatenate(y_all), np.concatenate(w_all)

    mine = wavs("gercek_sesler") + wavs("mikrofon")
    dev = [(embed_all(mine, [v], net), np.zeros(len(mine), int)) for v in (plain, phone)]
    dev += [(embed_all(val["path"].tolist(), [v], net), val["label"].to_numpy()) for v in (plain, phone)]

    print("Katman seçimi (geliştirme sesleri):")
    models, totals = [], []
    for layer in range(x_all.shape[1]):
        model = new_model().fit(x_all[:, layer], y_all, logisticregression__sample_weight=w_all)
        p = [scores(model, x[:, layer], owner) for (x, owner), _ in dev]
        alarm = np.mean(np.concatenate(p[:2]) >= 0.5)
        val_error = np.mean([((q >= 0.5) != (y == 1)).mean() for q, (_, y) in zip(p[2:], dev[2:])])
        models.append(model)
        totals.append(alarm + val_error)
        print(f"  katman {layer:2}: benim sesimde yanlış alarm %{alarm * 100:.0f}, doğrulama hatası %{val_error * 100:.1f}")
    best = int(np.argmin(totals))
    print("Seçilen katman:", best)
    joblib.dump({"model": models[best], "layer": best}, OUT)

    test_en, test_tr = pd.read_csv(DATA / "test.csv"), pd.read_csv(DATA / "tr_test.csv")
    sets = [("İngilizce test", test_en["path"].tolist(), test_en["label"].to_numpy()),
            ("Türkçe test", test_tr["path"].tolist(), test_tr["label"].to_numpy()),
            ("Kendi sesim", mine, np.zeros(len(mine), int)),
            ("Senaryolar", wavs("sesler"), np.ones(len(wavs("sesler")), int))]
    rows = []
    for name, paths, y in sets:
        for condition, variant in (("temiz", plain), ("telefon", phone)):
            x, owner = embed_all(paths, [variant], net)
            p = scores(models[best], x[:, best], owner)
            real, fake = p[y == 0], p[y == 1]
            rows.append({"set": name, "kosul": condition,
                         "yanlis_alarm": f"{(real >= 0.5).sum()}/{len(real)}" if len(real) else "-",
                         "yakalanan": f"{(fake >= 0.5).sum()}/{len(fake)}" if len(fake) else "-",
                         "EER_%": f"{compute_eer(y, p)[0] * 100:.1f}" if len(real) and len(fake) else "-"})
    table = pd.DataFrame(rows)
    table.to_csv("results/dayanikli_model.csv", index=False, encoding="utf-8-sig")
    print("=== DAYANIKLI MODEL ===")
    print(table.to_string(index=False))