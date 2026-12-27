"""Model indirmeden çalışan parçaların testleri."""
import numpy as np
import pytest

from src.fusion import fuse
from src.metrics import compute_eer
from src.semantic import analyze_text
from src.telephone import high_share, simulate_phone


@pytest.mark.parametrize("p_fake, p_fraud, seviye", [
    (0.05, 0.00, "Güvenli"),
    (0.95, 0.00, "Güvenli"),  # ses tek başına riski yükseltmez
    (0.90, 0.50, "Dikkat"),
    (0.05, 0.90, "Yüksek risk"),  # gerçek insan da dolandırabilir
])
def test_risk_seviyesi(p_fake, p_fraud, seviye):
    assert fuse(p_fake, p_fraud, [])["level"] == seviye


def test_gecersiz_olasilik():
    with pytest.raises(ValueError):
        fuse(1.2, 0.1, [])


def test_dolandiricilik_metni():
    r = analyze_text("Emniyetten arıyorum, hakkınızda soruşturma var. Paranızı hemen "
                     "güvenli hesaba aktarın, bunu kimseye söylemeyin.")
    assert {"para_talebi", "otorite", "aciliyet", "tehdit", "gizlilik"} <= set(r["rules"])
    assert r["p_fraud"] > 0.65


def test_zararsiz_metinler():
    assert analyze_text("Merhaba anne, akşam yemeğe gelirim, ekmek alayım mı?")["p_fraud"] == 0
    r = analyze_text("Şifrenizi kimseyle paylaşmayın, onay kodu gerekmiyor.")
    assert "kod_sifre" not in r["rules"]


def test_buyuk_turkce_harfler():
    assert "para_talebi" in analyze_text("IBAN NUMARASINI YAZIYORUM")["rules"]


def test_telefon_simulasyonu():
    ses = np.random.default_rng(0).normal(0, 0.1, 16000).astype(np.float32)
    telefon = simulate_phone(ses)
    assert len(telefon) == len(ses)
    assert high_share(telefon) < 1 < high_share(ses)
    np.testing.assert_array_equal(telefon, simulate_phone(ses))  # aynı tohum, aynı sonuç


def test_eer():
    y = np.repeat([0, 1], 500)
    assert compute_eer(y, y + 0.0)[0] == 0
    assert compute_eer(y, np.random.default_rng(0).random(1000))[0] == pytest.approx(0.5, abs=0.05)
