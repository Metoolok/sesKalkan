"""fusion.py: iki modülün olasılığını tek risk skorunda birleştirir."""

W_FAKE = 0.3
W_FRAUD = 0.7
T_DIKKAT = 0.35
T_YUKSEK = 0.65


def risk_score(p_fake: float, p_fraud: float) -> float:
    weighted = W_FAKE * p_fake + W_FRAUD * p_fraud
    return max(p_fraud, weighted)


def risk_level(risk: float) -> str:
    if risk >= T_YUKSEK:
        return "Yüksek risk"
    if risk >= T_DIKKAT:
        return "Dikkat"
    return "Güvenli"


def fuse(p_fake: float, p_fraud: float, reasons: list[str]) -> dict:
    for p in (p_fake, p_fraud):
        if not 0 <= p <= 1:
            raise ValueError(f"Olasılık 0 ile 1 arasında olmalı: {p}")

    risk = risk_score(p_fake, p_fraud)
    all_reasons = list(reasons)
    if p_fake >= 0.5:
        all_reasons.insert(0, f"Ses yapay üretilmiş olabilir (%{p_fake * 100:.0f}, deneysel)")
    if not all_reasons:
        all_reasons.append("Belirgin bir risk işareti bulunmadı")

    return {"risk": risk, "level": risk_level(risk), "reasons": all_reasons}


if __name__ == "__main__":
    tests = [
        ("gerçek ses, normal konuşma", 0.05, 0.00, []),
        ("sahte ses, normal konuşma", 0.95, 0.00, []),
        ("gerçek ses, dolandırıcılık", 0.05, 0.90, ["Para talebi"]),
        ("sahte ses, dolandırıcılık", 0.95, 0.90, ["Para talebi"]),
        ("sahte ses, şüpheli içerik", 0.90, 0.50, ["Aciliyet"]),
    ]
    for name, p_fake, p_fraud, reasons in tests:
        r = fuse(p_fake, p_fraud, reasons)
        print(f"{name:28} risk={r['risk']:.2f}  {r['level']:12} {r['reasons']}")