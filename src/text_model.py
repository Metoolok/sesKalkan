"""text_model.py: TF-IDF + lojistik regresyonu çapraz doğrulamayla ölçer, kurallarla karşılaştırır."""
import sys
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.model_selection import StratifiedKFold, cross_val_predict
from sklearn.pipeline import make_pipeline

from src.semantic import analyze_text, tr_lower
from src.voice_test import split_turns

MODEL = Path("models/text.joblib")
REPEATS = 10


def clean(text: str) -> str:
    return tr_lower(" ".join(line for _, line in split_turns(text)))


def new_model(kind: str):
    options = {"kelime": dict(analyzer="word", ngram_range=(1, 2)),
               "harf": dict(analyzer="char_wb", ngram_range=(3, 5))}[kind]
    return make_pipeline(TfidfVectorizer(lowercase=False, sublinear_tf=True, **options),
                         LogisticRegression(C=10, max_iter=2000))


def report(name: str, y: np.ndarray, guess: np.ndarray) -> dict:
    return {"yontem": name, "dogruluk_%": round((guess == y).mean() * 100, 1),
            "yanlis_alarm_%": round(guess[y == 0].mean() * 100, 1),
            "kacirma_%": round((1 - guess[y == 1]).mean() * 100, 1)}


def rules(texts: pd.Series) -> np.ndarray:
    return np.array([int(analyze_text(t)["p_fraud"] >= 0.5) for t in texts])


def develop() -> None:
    df = pd.concat([pd.read_csv(f"scenarios/{n}.csv") for n in ("senaryolar", "senaryolar_test")])
    x, y = df["metin"].map(clean).to_numpy(), df["etiket"].to_numpy()
    rows = []
    for kind in ("kelime", "harf"):
        runs = []
        for seed in range(REPEATS):
            folds = StratifiedKFold(5, shuffle=True, random_state=seed)
            runs.append(report(f"TF-IDF ({kind})", y, cross_val_predict(new_model(kind), x, y, cv=folds)))
        mean = pd.DataFrame(runs).mean(numeric_only=True).round(1).to_dict()
        spread = np.std([r["dogruluk_%"] for r in runs])
        rows.append({"yontem": f"TF-IDF ({kind})", **mean, "oynama": round(spread, 1)})
    best = max(rows, key=lambda r: r["dogruluk_%"])["yontem"].split("(")[1][:-1]
    rows.append({**report("Kurallar (bu veriye bakılarak yazıldı)", y, rules(df["metin"])), "oynama": 0.0})
    table = pd.DataFrame(rows)
    table.to_csv("results/metin_modeli.csv", index=False, encoding="utf-8-sig")
    print("=== TF-IDF VE KURALLAR ===")
    print(table.to_string(index=False))

    word = new_model("kelime").fit(x, y)
    names, weights = word[0].get_feature_names_out(), word[1].coef_[0]
    order = np.argsort(weights)
    print("Dolandırıcılık diyen kelimeler:", ", ".join(names[order[::-1][:12]]))
    print("Normal diyen kelimeler        :", ", ".join(names[order[:12]]))
    joblib.dump(new_model(best).fit(x, y), MODEL)
    print("Kaydedilen model:", best)


def test_once(path: str) -> None:
    df = pd.read_csv(path)
    y = df["etiket"].to_numpy()
    guess = {"Kurallar": rules(df["metin"]), "TF-IDF": joblib.load(MODEL).predict(df["metin"].map(clean))}
    table = pd.DataFrame([report(name, y, g) for name, g in guess.items()])
    table.to_csv("results/gorulmemis_test.csv", index=False, encoding="utf-8-sig")
    print(f"=== GORULMEMIS SENARYOLAR ({len(df)}) ===")
    print(table.to_string(index=False))


if __name__ == "__main__":
    test_once(sys.argv[1]) if len(sys.argv) > 1 else develop()