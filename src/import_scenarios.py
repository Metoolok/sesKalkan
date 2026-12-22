"""import_scenarios.py: düz metin senaryolardan yalnızca tırnak içindeki konuşmaları alıp CSV yapar."""
import re
from pathlib import Path

import pandas as pd

RAW, OUT = Path("scenarios/gorulmemis_ham.txt"), Path("scenarios/gorulmemis.csv")

if __name__ == "__main__":
    rows = []
    for line in RAW.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        label, story = line.split("—", 1)
        speech = [s.strip() for s in re.findall(r"“([^”]+)”", story)]
        text = " ".join(s if s[-1] in ".?!" else s + "." for s in speech)
        rows.append({"id": len(rows) + 1, "tur": label.strip(),
                     "etiket": int(label.strip() == "dolandırıcılık"), "metin": text})
    df = pd.DataFrame(rows)
    df.to_csv(OUT, index=False)
    print(f"{len(df)} senaryo: {df.etiket.sum()} dolandırıcılık, {(df.etiket == 0).sum()} normal")