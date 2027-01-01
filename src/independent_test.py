"""independent_test.py: başkalarının yazdığı senaryolarda sistemi bir kez ölçer.

1. python -m src.independent_test --dondur   kuralların o anki hâlini kaydeder (senaryolar gelmeden önce)
2. python -m src.independent_test            scenarios/bagimsiz.csv üzerinde tek seferlik ölçüm

Dondurmadan sonra kurallar değiştiyse ya da ölçüm daha önce yapıldıysa çalışmaz. Böylece sonuca
bakıp kural düzeltmek ve yeniden ölçmek mümkün olmaz.
"""
import hashlib
import json
import sys
from datetime import datetime
from pathlib import Path

import numpy as np
import pandas as pd

from src.early_warning import SETS
from src.fusion import T_DIKKAT, T_YUKSEK
from src.meaning import CHECK, load_detector
from src.semantic import analyze_call

INPUT = Path("scenarios/bagimsiz.csv")
FROZEN = Path("results/dondurma.json")
OUT, DETAIL = Path("results/bagimsiz.csv"), Path("results/bagimsiz_ayrinti.csv")
FILES = ("src/semantic.py", "src/fusion.py", "src/meaning.py", "scenarios/cumleler.csv", "models/anlam.json")
MIN_TOTAL, MIN_EACH = 40, 15


def fingerprint(files: tuple = FILES) -> dict:
    """Dosyaların özeti. Satır sonları eşitlenir; Windows ile Linux aynı sonucu versin."""
    return {f: hashlib.sha256(Path(f).read_bytes().replace(b"\r\n", b"\n")).hexdigest() if Path(f).exists() else None
            for f in files}


def interval(hits: int, n: int) -> tuple[float, float]:
    """Wilson %95 güven aralığı: küçük örneklemde oranın ne kadar oynayabileceğini gösterir."""
    z, p = 1.96, hits / n
    center = (p + z * z / (2 * n)) / (1 + z * z / n)
    half = z * np.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / (1 + z * z / n)
    return max(0.0, center - half), min(1.0, center + half)


def check(df: pd.DataFrame, known: set[str]) -> list[str]:
    problems = []
    missing = {"id", "yazar", "etiket", "metin"} - set(df.columns)
    if missing:
        return [f"Eksik sütun: {', '.join(sorted(missing))}"]
    if df[["yazar", "etiket", "metin"]].isna().any().any():
        problems.append("Boş bırakılmış yazar, etiket ya da metin var")
    if not set(df["etiket"].dropna()) <= {0, 1}:
        problems.append("Etiket yalnızca 1 (dolandırıcılık) ya da 0 (normal) olabilir")
    if len(df) < MIN_TOTAL or min((df["etiket"] == 1).sum(), (df["etiket"] == 0).sum()) < MIN_EACH:
        problems.append(f"En az {MIN_TOTAL} senaryo, her türden en az {MIN_EACH} tane gerekli")
    if df["metin"].duplicated().any() or set(df["metin"]) & known:
        problems.append("Tekrarlanan ya da geliştirmede kullanılmış senaryo var")
    return problems


def measure(df: pd.DataFrame, detect) -> tuple[pd.DataFrame, pd.DataFrame]:
    fraud, detail, rows = df["etiket"].to_numpy() == 1, df.copy(), []
    for name, d in [("Kurallar", None)] + ([("Kurallar + anlam", detect)] if detect else []):
        results = [analyze_call(t, d) for t in df["metin"]]
        risk = np.array([r["p_fraud"] for r in results])
        detail[f"risk ({name})"] = risk.round(2)
        detail[f"bulunan ({name})"] = [",".join(r["rules"]) for r in results]
        for level, threshold in (("Dikkat ve üstü", T_DIKKAT), ("Yüksek risk", T_YUKSEK)):
            row = {"yontem": name, "seviye": level}
            for column, group in (("yakalanan", fraud), ("yanlis_alarm", ~fraud)):
                hits, n = int((risk[group] >= threshold).sum()), int(group.sum())
                low, high = interval(hits, n)
                row |= {column: f"{hits}/{n}", f"{column}_aralik_%": f"{low * 100:.0f}-{high * 100:.0f}"}
            rows.append(row)
    return pd.DataFrame(rows), detail


def main() -> None:
    if "--dondur" in sys.argv:
        if OUT.exists():
            sys.exit("Ölçüm zaten yapılmış, yeniden dondurulamaz.")
        FROZEN.write_text(json.dumps({"tarih": f"{datetime.now():%Y-%m-%d %H:%M}", "dosyalar": fingerprint()}, indent=2),
                          encoding="utf-8")
        print("Kurallar donduruldu:", FROZEN)
        return
    if OUT.exists():
        sys.exit(f"Ölçüm daha önce yapılmış: {OUT}. Aynı set ikinci kez bağımsız sayılmaz.")
    if not FROZEN.exists():
        sys.exit("Önce: python -m src.independent_test --dondur")
    frozen, now = json.loads(FROZEN.read_text(encoding="utf-8"))["dosyalar"], fingerprint()
    changed = [f for f in FILES if frozen.get(f) != now[f]]
    if changed:
        sys.exit("Dondurmadan sonra değişen dosyalar: " + ", ".join(changed))
    if not INPUT.exists():
        sys.exit(f"Senaryo dosyası yok: {INPUT}. Biçimi docs/senaryo_formu.md içinde.")
    df = pd.read_csv(INPUT)
    known = {t for n in (*SETS, CHECK) for t in pd.read_csv(f"scenarios/{n}.csv")["metin"]}
    problems = check(df, known)
    if problems:
        sys.exit("\n".join(problems))
    table, detail = measure(df, load_detector())
    table.to_csv(OUT, index=False, encoding="utf-8-sig")
    detail.to_csv(DETAIL, index=False, encoding="utf-8-sig")
    print(f"=== BAĞIMSIZ TEST ({len(df)} senaryo, {df['yazar'].nunique()} yazar) ===")
    print(table.to_string(index=False))


if __name__ == "__main__":
    main()
