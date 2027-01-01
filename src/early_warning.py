"""early_warning.py: uyarının, para veya kod istenmeden önce gelip gelmediğini ölçer.

Metin cümle cümle verilir; sistem her cümlede yalnızca o ana kadar söylenenleri görür.
Talep cümleleri scenarios/talep_anlari.csv dosyasında elle işaretlidir (kurallar bulmaz).
Çalıştırma: python -m src.early_warning
"""
import re

import pandas as pd

from src.fusion import T_DIKKAT, T_YUKSEK
from src.semantic import analyze_text

WORDS_PER_SECOND = 2.5  # dakikada 150 kelime varsayımı; süreler bu yüzden yaklaşıktır
SETS = {"senaryolar": "Geliştirme (60)", "senaryolar_test": "Geliştirme (30)",
        "gorulmemis": "15 kısa senaryo"}


def sentences(text: str) -> list[str]:
    return [s for s in re.split(r"(?<=[.!?])\s+", text.strip()) if s]


def first_warning(parts: list[str], threshold: float) -> int | None:
    for i in range(len(parts)):
        if analyze_text(" ".join(parts[:i + 1]))["p_fraud"] >= threshold:
            return i
    return None


def demand_index(parts: list[str], cue: str) -> int:
    return next(i for i, s in enumerate(parts) if cue in s)


def seconds_between(parts: list[str], start: int, end: int) -> float:
    """start cümlesinin sonundan end cümlesinin başına kadar geçen tahmini süre."""
    return len(" ".join(parts[start + 1:end]).split()) / WORDS_PER_SECOND


def evaluate(name: str, demands: pd.DataFrame) -> list[dict]:
    df = pd.read_csv(f"scenarios/{name}.csv")
    cues = demands[demands["set"] == name].set_index("id")["talep_ifadesi"]
    rows = []
    for level, threshold in (("Dikkat", T_DIKKAT), ("Yüksek risk", T_YUKSEK)):
        before, during, late, missed, leads = 0, 0, 0, 0, []
        for r in df[df["etiket"] == 1].itertuples():
            parts = sentences(r.metin)
            demand, warning = demand_index(parts, cues[r.id]), first_warning(parts, threshold)
            if warning is None:
                missed += 1
            elif warning < demand:
                before += 1
                leads.append(seconds_between(parts, warning, demand))
            elif warning == demand:
                during += 1
            else:
                late += 1
        normal = df[df["etiket"] == 0]["metin"]
        alarms = sum(first_warning(sentences(t), threshold) is not None for t in normal)
        rows.append({"set": SETS[name], "seviye": level, "dolandiricilik": before + during + late + missed,
                     "talepten_once": before, "talep_cumlesinde": during, "sonra": late, "uyari_yok": missed,
                     "ortanca_sure_sn": round(pd.Series(leads).median(), 1) if leads else None,
                     "normalde_uyari": f"{alarms}/{len(normal)}"})
    return rows


if __name__ == "__main__":
    demands = pd.read_csv("scenarios/talep_anlari.csv")
    table = pd.DataFrame([row for name in SETS for row in evaluate(name, demands)])
    table.to_csv("results/erken_uyari.csv", index=False, encoding="utf-8-sig")
    print(table.to_string(index=False))
