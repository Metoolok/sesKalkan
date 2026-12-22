"""experiments.py: A, B, C deneylerini çalıştırır, EER tablosunu ve eğitilen modeli kaydeder."""
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
from sklearn.linear_model import LogisticRegression
from sklearn.model_selection import StratifiedGroupKFold, cross_val_predict
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

from src.metrics import compute_eer

SEED = 42
DATA = Path("data")


def new_model():
    return make_pipeline(StandardScaler(), LogisticRegression(C=0.1, max_iter=2000))


def pick_layer(x: np.ndarray, y: np.ndarray, speakers: np.ndarray) -> int:
    folds = StratifiedGroupKFold(n_splits=5, shuffle=True, random_state=SEED)
    eers = []
    for layer in range(x.shape[1]):
        p = cross_val_predict(new_model(), x[:, layer], y, groups=speakers,
                              cv=folds, method="predict_proba")[:, 1]
        eers.append(compute_eer(y, p)[0])
        print(f"  katman {layer:2}: EER=%{eers[-1] * 100:.2f}")
    return int(np.argmin(eers))


def mix_half(clean: np.ndarray, phone: np.ndarray, y: np.ndarray) -> np.ndarray:
    rng = np.random.default_rng(SEED)
    mixed = clean.copy()
    for label in (0, 1):
        idx = np.flatnonzero(y == label)
        chosen = rng.choice(idx, len(idx) // 2, replace=False)
        mixed[chosen] = phone[chosen]
    return mixed


def interval(y: np.ndarray, p: np.ndarray, rounds: int = 1000) -> tuple[float, float]:
    rng = np.random.default_rng(SEED)
    real, fake = np.flatnonzero(y == 0), np.flatnonzero(y == 1)
    eers = []
    for _ in range(rounds):
        i = np.concatenate([rng.choice(real, len(real)), rng.choice(fake, len(fake))])
        eers.append(compute_eer(y[i], p[i])[0])
    return tuple(np.percentile(eers, [2.5, 97.5]))


if __name__ == "__main__":
    train, test = pd.read_csv(DATA / "train.csv"), pd.read_csv(DATA / "test.csv")
    y_train, y_test = train["label"].to_numpy(), test["label"].to_numpy()
    emb = {f"{s}_{k}": np.load(DATA / f"emb_{s}_{k}.npy")
           for s in ("train", "test") for k in ("clean", "phone")}

    print("Katman seçimi (yalnızca temiz eğitim verisi):")
    layer = pick_layer(emb["train_clean"], y_train, train["speaker"].to_numpy())
    print("Seçilen katman:", layer)

    x = {k: v[:, layer] for k, v in emb.items()}
    clean_model = new_model().fit(x["train_clean"], y_train)
    mixed_model = new_model().fit(mix_half(x["train_clean"], x["train_phone"], y_train), y_train)

    plan = [("A", "Temiz", "Temiz", clean_model, "test_clean"),
            ("B", "Temiz", "Telefon", clean_model, "test_phone"),
            ("C", "Yarısı telefon", "Telefon", mixed_model, "test_phone"),
            ("Ek", "Yarısı telefon", "Temiz", mixed_model, "test_clean")]
    rows = []
    for name, trained, tested, model, key in plan:
        p = model.predict_proba(x[key])[:, 1]
        low, high = interval(y_test, p)
        rows.append({"deney": name, "egitim": trained, "test": tested,
                     "EER_%": round(compute_eer(y_test, p)[0] * 100, 2),
                     "alt_%": round(low * 100, 2), "ust_%": round(high * 100, 2)})
    table = pd.DataFrame(rows)
    print(table.to_string(index=False))

    Path("results").mkdir(exist_ok=True)
    Path("models").mkdir(exist_ok=True)
    table.to_csv("results/eer.csv", index=False, encoding="utf-8-sig")
    joblib.dump({"model": mixed_model, "layer": layer}, "models/acoustic.joblib")
    print("Kaydedildi: results/eer.csv ve models/acoustic.joblib")