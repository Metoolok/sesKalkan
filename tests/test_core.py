"""Model indirmeden çalışan parçaların testleri."""
import re
from html import unescape

import numpy as np
import pytest

from src.audio_utils import SR
from src.early_warning import demand_index, first_warning, sentences
from src.fusion import fuse
from src.metrics import compute_eer
from src.report import build_html, mark_phrases
from src.semantic import analyze_text
from src.stream import first_alert, listen, step_ends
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


def test_normal_isaretler_riski_dusurur_ama_guclu_kaliplari_gizleyemez():
    banka = "Bankanızdan arıyoruz, şüpheli bir işlem var."
    sakin = analyze_text(banka + " Dilediğiniz zaman şubemize gelebilirsiniz.")
    assert sakin["normal"] and sakin["p_fraud"] < analyze_text(banka)["p_fraud"]
    kod = "Bankanızdan arıyoruz, gelen kodu bana okuyun."
    kandirma = analyze_text(kod + " Dilediğiniz zaman şubemize gelebilirsiniz.")
    assert kandirma["p_fraud"] >= analyze_text(kod)["p_fraud"]


def test_uzaktan_erisim_ve_tl():
    assert "uzak_erisim" in analyze_text("Bilgisayarınıza AnyDesk kurun")["rules"]
    assert "para_talebi" in analyze_text("Bana 500 TL gönder")["rules"]


def test_akis_yalnizca_o_ana_kadarki_sesi_gorur():
    ses = np.zeros(75 * SR, dtype=np.float32)
    boylar = []

    def sahte_yazi(parca):
        boylar.append(len(parca) / SR)
        return "Gelen kodu bana okuyun." if sum(boylar[-1:]) >= 20 else "Merhaba."

    adimlar = list(listen(ses, sahte_yazi))
    assert [a["second"] for a in adimlar] == [10, 20, 30, 40, 50, 60, 70, 75]
    assert max(boylar) <= 30
    assert first_alert(adimlar)["second"] == 20


def test_kisa_ses_tek_adim():
    assert step_ends(3 * SR) == [3 * SR]
    assert step_ends(int(10.2 * SR)) == [int(10.2 * SR)]


def test_rapor_metni_kacirir():
    ses = np.zeros(12 * SR, dtype=np.float32)
    html = build_html(list(listen(ses, lambda _: "<script>x</script> Gelen kodu bana okuyun.")))
    assert "<script>" not in html
    assert "Onay kodu veya şifre isteniyor" in html


def test_erken_uyari_sirasi():
    parcalar = sentences("Emniyetten arıyorum. Hakkınızda soruşturma var. Parayı hesaba aktarın.")
    assert first_warning(parcalar, 0.35) == 1 < demand_index(parcalar, "Parayı hesaba")


def test_isaretleme_metni_bozmaz():
    metin = "İyi günler, IBAN'a <hemen> 500 TL gönderin. Şifrenizi kimseyle paylaşmayın."
    html = mark_phrases(metin)
    assert "<hemen>" not in html and "gönderin</mark>" in html
    assert "Şifrenizi kimseyle paylaşmayın" in html  # zararsız uyarı işaretlenmez
    assert unescape(re.sub(r"</?mark[^>]*>", "", html)) == metin
