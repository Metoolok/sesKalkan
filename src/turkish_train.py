"""turkish_train.py: akustik modeli Türkçe seslerle yeniden eğitir, eski ve yeni modeli karşılaştırır."""
from pathlib import Path

import joblib
import numpy as np
import pandas as pd

from src import embeddings
from src.audio_utils import CLIP_SECONDS, fix_length, load_audio, split_chunks, trim_silence
from src.experiments import mix_half, new_model
from src.metrics import compute_eer
from src.telephone import simulate_phone

DATA = Path("data")
OLD, NEW = Path("models/acoustic.joblib"), Path("models/acoustic_tr.joblib")
SEED = 42


def embed_files(paths: list[str], phone: bool, layer: int, net) -> tuple[np.ndarray, np.ndarray]:
    clips, owner = [], []
    for i, path in enumerate(paths):
        audio = load_audio(path)
        if phone:
            audio = simulate_phone(audio, seed=200_000 + i)
        parts = [fix_length(c) for c in split_chunks(trim_silence(audio), CLIP_SECONDS)]
        clips += parts
        owner += [i] * len(parts)
    x = np.concatenate([embeddings.embed(clips[i:i + 16], *net)[:, layer]
                        for i in range(0, len(clips), 16)])
    return x, np.array(owner)


def file_scores(model, x: np.ndarray, owner: np.ndarray) -> np.ndarray:
    return pd.Series(model.predict_proba(x)[:, 1]).groupby(owner).mean().to_numpy()


if __name__ == "__main__":
    old = joblib.load(OLD)
    layer, net = old["layer"], embeddings.load_model()

    y_en = pd.read_csv(DATA / "train.csv")["label"].to_numpy()
    x_en = mix_half(np.load(DATA / "emb_train_clean.npy")[:, layer],
                    np.load(DATA / "emb_train_phone.npy")[:, layer], y_en)

    train = pd.read_csv(DATA / "tr_train.csv")
    rng = np.random.default_rng(SEED)
    is_phone = rng.random(len(train)) < 0.5
    x_tr, y_tr = [], []
    for phone in (False, True):
        part = train[is_phone == phone].reset_index(drop=True)
        x, owner = embed_files(part["path"].tolist(), phone, layer, net)
        x_tr.append(x)
        y_tr.append(part["label"].to_numpy()[owner])
    x_tr, y_tr = np.concatenate(x_tr), np.concatenate(y_tr)
    print(f"Eğitim: {len(y_en)} İngilizce + {len(y_tr)} Türkçe parça")

    weights = np.concatenate([np.full(len(y_en), 1.0), np.full(len(y_tr), len(y_en) / len(y_tr))])
    new = new_model().fit(np.concatenate([x_en, x_tr]), np.concatenate([y_en, y_tr]),
                          logisticregression__sample_weight=weights)
    joblib.dump({"model": new, "layer": layer}, NEW)

    test = pd.read_csv(DATA / "tr_test.csv")
    own = sorted(p.as_posix() for p in (DATA / "gercek_sesler").glob("*.wav"))
    scenes = sorted(p.as_posix() for p in (DATA / "sesler").glob("*.wav"))
    groups = [("Türkçe test", test["path"].tolist(), test["label"].to_numpy()),
              ("Kendi sesim", own, np.zeros(len(own), int)),
              ("Senaryolar", scenes, np.ones(len(scenes), int))]
    sets = [("İngilizce test", c, np.load(DATA / f"emb_test_{k}.npy")[:, layer], np.arange(1000),
             pd.read_csv(DATA / "test.csv")["label"].to_numpy())
            for c, k in (("temiz", "clean"), ("telefon", "phone"))]
    for name, paths, y in groups:
        for condition in ("temiz", "telefon"):
            x, owner = embed_files(paths, condition == "telefon", layer, net)
            sets.append((name, condition, x, owner, y))

    rows = []
    for name, condition, x, owner, y in sets:
        for title, model in (("eski", old["model"]), ("yeni", new)):
            p = file_scores(model, x, owner)
            real, fake = p[y == 0], p[y == 1]
            rows.append({"set": name, "kosul": condition, "model": title,
                         "yanlis_alarm": f"{(real >= 0.5).sum()}/{len(real)}" if len(real) else "-",
                         "yakalanan": f"{(fake >= 0.5).sum()}/{len(fake)}" if len(fake) else "-",
                         "EER_%": f"{compute_eer(y, p)[0] * 100:.1f}" if len(real) and len(fake) else "-"})
    table = pd.DataFrame(rows)
    table.to_csv("results/turkce_egitim.csv", index=False, encoding="utf-8-sig")
    print("=== ESKI VE YENI MODEL ===")
    print(table.to_string(index=False))