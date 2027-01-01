"""meaning.py: kuralların kaçırdığı, başka kelimelerle söylenmiş dolandırıcılık cümlelerini anlamından bulur.

Her cümle, scenarios/cumleler.csv içindeki örneklerle karşılaştırılır. Bir kalıbın örneğine yeterince
benziyor ve masum örneklerden belirgin biçimde ona daha yakınsa o kalıp bulunmuş sayılır.

Eşikler elle yazılmaz. `python -m src.meaning` onları geliştirme verisinde seçer ve models/anlam.json
dosyasına yazar. Bu dosya yoksa ya da katman yanlış alarmı artırıyorsa katman kapalı kalır.
"""
import json
import re
from collections.abc import Callable
from functools import lru_cache
from pathlib import Path

import numpy as np
import pandas as pd

from src.early_warning import SETS
from src.fusion import T_DIKKAT, T_YUKSEK
from src.semantic import RULES, SAFE, analyze_call, analyze_text, sentences, tr_lower

MODEL_ID = "sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2"
EXAMPLES = Path("scenarios/cumleler.csv")
SETTINGS = Path("models/anlam.json")
SKIP = {"otorite", "aciliyet"}  # bunlar belirli kelimelere bağlı, kurallar yeterli
MIN_WORDS = 3  # "Tamam." gibi kısa sözlerde benzerlik anlamsızdır
MAX_FALSE = 0.01  # masum cümlelerin en çok %1'i yanlış işaretlenebilir
MIN_FOUND = 0.30  # bundan azını bulan katman açılmaya değmez
CHECK = "ek_yapay"  # eşik seçiminde kullanılmaz, yalnızca sonucu görmek içindir


@lru_cache(maxsize=1)
def _load():
    import torch
    from transformers import AutoModel, AutoTokenizer
    device = "cuda" if torch.cuda.is_available() else "cpu"
    return AutoTokenizer.from_pretrained(MODEL_ID), AutoModel.from_pretrained(MODEL_ID).to(device).eval(), device


def embed(texts: list[str]) -> np.ndarray:
    """Cümleleri, uzunluğu 1 olan anlam vektörlerine çevirir; iki vektörün çarpımı benzerliktir."""
    import torch
    tokenizer, model, device = _load()
    parts = []
    for i in range(0, len(texts), 32):
        batch = tokenizer(texts[i:i + 32], padding=True, truncation=True, max_length=128, return_tensors="pt").to(device)
        with torch.inference_mode():
            hidden = model(**batch).last_hidden_state
        mask = batch["attention_mask"].unsqueeze(-1).to(hidden.dtype)  # dolgu kelimeler ortalamaya girmesin
        mean = (hidden * mask).sum(dim=1) / mask.sum(dim=1)
        parts.append(torch.nn.functional.normalize(mean, dim=1).float().cpu().numpy())
    return np.concatenate(parts)


def examples() -> pd.DataFrame:
    df = pd.read_csv(EXAMPLES)
    return df[~df["kalip"].isin(SKIP)].reset_index(drop=True)


def compare(similarity: np.ndarray, labels: np.ndarray) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Her cümle için: en yakın dolandırıcılık örneği, ona benzerlik, masum örneklere göre fark."""
    fraud = np.where(labels != "normal", similarity, -1.0)
    normal = np.where(labels == "normal", similarity, -1.0)
    return fraud.argmax(axis=1), fraud.max(axis=1), fraud.max(axis=1) - normal.max(axis=1)


def make_detector(settings: dict, embedder: Callable = embed) -> Callable[[str], str | None]:
    df = examples()
    labels, vectors = df["kalip"].to_numpy(), embedder(df["cumle"].tolist())

    @lru_cache(maxsize=4096)
    def detect(sentence: str) -> str | None:
        if len(sentence.split()) < MIN_WORDS or re.search(SAFE, tr_lower(sentence)):
            return None
        nearest, score, gap = compare(embedder([sentence]) @ vectors.T, labels)
        if score[0] >= settings["esik"] and gap[0] >= settings["fark"]:
            return str(labels[nearest[0]])
        return None
    return detect


def load_detector() -> Callable[[str], str | None] | None:
    """Katman ayarlanmışsa dedektörü, değilse None verir. Model inemezse uygulama kurallarla çalışır."""
    if not SETTINGS.exists():
        return None
    settings = json.loads(SETTINGS.read_text(encoding="utf-8"))
    if not settings["aktif"]:
        return None
    try:
        return make_detector(settings)
    except OSError as error:
        print(f"Anlam modeli yüklenemedi, yalnızca kurallar kullanılacak: {error}")
        return None


def count_alarms(name: str, calls: pd.DataFrame, detect: Callable | None) -> dict:
    risk = np.array([analyze_call(t, detect)["p_fraud"] for t in calls["metin"]])
    fraud = calls["etiket"].to_numpy() == 1
    return {"set": name, "yontem": "Kurallar + anlam" if detect else "Kurallar", "dolandiricilik": int(fraud.sum()),
            "dikkat_ve_ustu": int((risk[fraud] >= T_DIKKAT).sum()), "yuksek_risk": int((risk[fraud] >= T_YUKSEK).sum()),
            "normal": int((~fraud).sum()), "normalde_dikkat": int((risk[~fraud] >= T_DIKKAT).sum()),
            "normalde_yuksek": int((risk[~fraud] >= T_YUKSEK).sum())}


def calibrate(embedder: Callable = embed) -> tuple[dict, pd.DataFrame]:
    """Eşikleri geliştirme verisinde seçer; katmanın açılıp açılmayacağına da yalnızca bu veriyle karar verir."""
    df = examples()
    labels, vectors = df["kalip"].to_numpy(), embedder(df["cumle"].tolist())
    similarity = vectors @ vectors.T
    np.fill_diagonal(similarity, -1.0)  # cümle kendisiyle karşılaştırılmasın
    _, score, gap = compare(similarity, labels)
    is_fraud = labels != "normal"

    calls = pd.concat([pd.read_csv(f"scenarios/{n}.csv") for n in SETS])
    lines = [s for t in calls[calls["etiket"] == 0]["metin"] for s in sentences(t)
             if len(s.split()) >= MIN_WORDS and not analyze_text(s)["rules"]]
    _, line_score, line_gap = compare(embedder(lines) @ vectors.T, labels)
    normal_score = np.concatenate([score[~is_fraud], line_score])
    normal_gap = np.concatenate([gap[~is_fraud], line_gap])

    best = {"esik": 1.01, "fark": 0.0, "yakalama": 0.0, "yanlis": 0.0}
    for threshold in np.arange(0.40, 0.91, 0.02):
        for margin in np.arange(0.0, 0.21, 0.05):
            false = float(((normal_score >= threshold) & (normal_gap >= margin)).mean())
            found = float(((score >= threshold) & (gap >= margin))[is_fraud].mean())
            if false <= MAX_FALSE and found > best["yakalama"]:
                best = {"esik": round(float(threshold), 2), "fark": round(float(margin), 2),
                        "yakalama": found, "yanlis": false}

    detect, check = make_detector(best, embedder), pd.read_csv(f"scenarios/{CHECK}.csv")
    table = pd.DataFrame([count_alarms(name, data, d) for name, data in (("Geliştirme", calls), ("Ek yapay", check))
                          for d in (None, detect)])
    rules, both = table.iloc[0], table.iloc[1]
    quiet = both["normalde_dikkat"] <= rules["normalde_dikkat"] + 1 and both["normalde_yuksek"] <= rules["normalde_yuksek"]
    settings = {"aktif": bool(quiet and best["yakalama"] >= MIN_FOUND), "model": MODEL_ID,
                "esik": best["esik"], "fark": best["fark"],
                "ornek_yakalama_%": round(best["yakalama"] * 100, 1),
                "masum_cumlede_yanlis_%": round(best["yanlis"] * 100, 1)}
    return settings, table


if __name__ == "__main__":
    assert set(pd.read_csv(EXAMPLES)["kalip"]) <= {r[0] for r in RULES} | {"normal"}, "Bilinmeyen kalıp adı var"
    settings, table = calibrate()
    SETTINGS.parent.mkdir(exist_ok=True)
    SETTINGS.write_text(json.dumps(settings, ensure_ascii=False, indent=2), encoding="utf-8")
    print("=== ANLAM KATMANI ===")
    print(json.dumps(settings, ensure_ascii=False, indent=2))
    table.to_csv("results/anlam.csv", index=False, encoding="utf-8-sig")
    print(table.to_string(index=False))
    print("Katman", "AÇIK" if settings["aktif"] else "KAPALI kalacak")
