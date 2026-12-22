"""evaluate_rules.py: kuralların senaryolardaki doğruluğunu ölçer."""
import sys
from pathlib import Path

import pandas as pd

from src.semantic import analyze_text

THRESHOLD = 0.5


def evaluate(path: str) -> dict:
    df = pd.read_csv(path)
    results = [analyze_text(t) for t in df["metin"]]
    df["p"] = [round(r["p_fraud"], 2) for r in results]
    df["bulunan"] = [",".join(r["rules"]) for r in results]
    guess = df["p"] >= THRESHOLD
    fraud = df["etiket"] == 1
    row = {"set": Path(path).stem, "senaryo": len(df),
           "dogru": int((guess == fraud).sum()),
           "yanlis_alarm": f"{(guess & ~fraud).sum()}/{(~fraud).sum()}",
           "kacirma": f"{(~guess & fraud).sum()}/{fraud.sum()}"}
    print(row)
    wrong = df[guess != fraud]
    if len(wrong):
        print(wrong[["id", "tur", "etiket", "p", "bulunan"]].to_string(index=False))
    return row


if __name__ == "__main__":
    files = sys.argv[1:] or ["scenarios/senaryolar.csv", "scenarios/senaryolar_test.csv"]
    rows = [evaluate(f) for f in files]
    pd.DataFrame(rows).to_csv("results/kurallar.csv", index=False, encoding="utf-8-sig")