"""fusion.py: metin riskini seviyeye çevirir.

Yapay ses skoru burada bilerek kullanılmaz: model gerçek seslere de sahte diyebiliyor (docs/sonuclar.md).
Skor yalnızca bilgi olarak gösterilir, uyarıyı etkilemez.
"""

T_DIKKAT = 0.35
T_YUKSEK = 0.65


def risk_level(risk: float) -> str:
    if risk >= T_YUKSEK:
        return "Yüksek risk"
    if risk >= T_DIKKAT:
        return "Dikkat"
    return "Güvenli"


def fuse(p_fraud: float, reasons: list[str]) -> dict:
    if not 0 <= p_fraud <= 1:
        raise ValueError(f"Olasılık 0 ile 1 arasında olmalı: {p_fraud}")
    return {"risk": p_fraud, "level": risk_level(p_fraud),
            "reasons": list(reasons) or ["Belirgin bir risk işareti bulunmadı"]}
