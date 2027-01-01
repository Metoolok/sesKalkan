"""Model indirmeden çalışan parçaların testleri."""
import re
from html import unescape

import numpy as np
import pandas as pd
import pytest

from src.audio_utils import SR
from src.early_warning import demand_index, first_warning
from src.fusion import fuse
from src.independent_test import check, fingerprint, interval
from src.meaning import calibrate, make_detector
from src.metrics import compute_eer
from src.report import build_html, mark_phrases
from src.semantic import (WINDOW_WORDS, analyze_call, analyze_text, clean_transcript, find_phrases, is_silent,
                          last_window, sentences)
from src.stream import Listener, first_alert, listen, step_ends
from src.telephone import high_share, simulate_phone


@pytest.mark.parametrize("p_fraud, seviye", [(0.0, "Güvenli"), (0.34, "Güvenli"), (0.35, "Dikkat"),
                                             (0.64, "Dikkat"), (0.65, "Yüksek risk")])
def test_risk_seviyesi(p_fraud, seviye):
    assert fuse(p_fraud, [])["level"] == seviye


def test_gecersiz_olasilik():
    with pytest.raises(ValueError):
        fuse(1.2, [])


def test_yapay_ses_skoru_riski_degistirmez():
    ses = np.zeros(12 * SR, dtype=np.float32)
    yazi = lambda _: "Bankanızın güvenlik biriminden arıyorum."
    gercek, yapay = (list(listen(ses, yazi, lambda _: p))[-1] for p in (0.0, 1.0))
    assert yapay["p_fake"] == 1 and yapay["risk"] == gercek["risk"]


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
    assert "Onay kodu, şifre veya kart bilgisi isteniyor" in html


def test_erken_uyari_sirasi():
    parcalar = sentences("Emniyetten arıyorum. Hakkınızda soruşturma var. Parayı hesaba aktarın.")
    assert first_warning(parcalar, 0.35) == 1 < demand_index(parcalar, "Parayı hesaba")


def test_isaretleme_metni_bozmaz():
    metin = "İyi günler, IBAN'a <hemen> 500 TL gönderin. Şifrenizi kimseyle paylaşmayın."
    html = mark_phrases(metin)
    assert "<hemen>" not in html and "gönderin</mark>" in html
    assert "Şifrenizi kimseyle paylaşmayın" in html  # zararsız uyarı işaretlenmez
    assert unescape(re.sub(r"</?mark[^>]*>", "", html)) == metin


@pytest.mark.parametrize("cumle", ["Bankaya uğradım, hemen geliyorum.", "Para göndermem, polisi arayacağım.",
                                   "Bloke olmuş kartım, bankaya gidip açtıracağım.", "Emniyet kemerini tak."])
def test_gunluk_cumleler_uyari_vermez(cumle):
    assert fuse(analyze_call(cumle)["p_fraud"], [])["level"] == "Güvenli"


def test_eski_sozler_yeni_sozlerle_birlesmez():
    dolgu = " Hava bugün çok güzel, çarşıda biraz dolaştık." * 20
    ayri = analyze_call("Ödül kazandınız." + dolgu + " Kaza yaptım.")
    birlikte = analyze_call("Ödül kazandınız. Kaza yaptım.")
    assert ayri["p_fraud"] < birlikte["p_fraud"]


def test_yuksek_uyari_gorusme_uzayinca_kaybolmaz():
    dolandiricilik = "Gelen kodu hemen bana okuyun, kimseye söylemeyin."
    dolgu = " Hava bugün çok güzel, çarşıda biraz dolaştık." * 20
    assert analyze_call(dolandiricilik + dolgu)["p_fraud"] == analyze_call(dolandiricilik)["p_fraud"]


def test_noktalamasiz_metin_bolunur():
    parcalar = sentences("kelime " * 200)
    assert max(len(p.split()) for p in parcalar) <= 30
    assert len(" ".join(last_window(parcalar)).split()) <= WINDOW_WORDS


def test_whisper_uydurmalari_silinir():
    assert clean_transcript("Kod gelmedi. Altyazı M.K.") == "Kod gelmedi."
    assert clean_transcript("bu bir şey " * 20) == "bu bir şey"
    assert clean_transcript("Dün kanala abone oldum, çok güldüm.") == "Dün kanala abone oldum, çok güldüm."


def test_sessizlik():
    assert is_silent(np.zeros(SR)) and not is_silent(np.random.default_rng(0).normal(0, 0.01, SR))


def test_canli_ve_kayit_ayni_sonucu_verir():
    ses = np.random.default_rng(0).normal(0, 0.1, 35 * SR).astype(np.float32)
    yazi = lambda parca: f"Gelen kodu okuyun {len(parca)}."
    dinleyici = Listener(yazi)
    canli = [dinleyici.hear(ses[i:i + 10 * SR]) for i in range(0, len(ses), 10 * SR)]
    assert canli == list(listen(ses, yazi))


def harf_vektoru(cumleler):
    """Model yerine: harf üçlülerinden vektör. Yalnızca akışı sınamak için."""
    x = np.zeros((len(cumleler), 512))
    for i, c in enumerate(cumleler):
        for j in range(len(c) - 2):
            x[i, sum(ord(h) * 31 ** k for k, h in enumerate(c[j:j + 3])) % 512] += 1
    return x / (np.linalg.norm(x, axis=1, keepdims=True) + 1e-9)


def test_anlam_katmani_kalip_ekler_ve_cumleyi_isaretler():
    bul = make_detector({"esik": 0.8, "fark": 0.05}, harf_vektoru)
    metin = "Merhaba. Ay sonunda paranızı ikiye katlayacaksınız bence."
    assert "yatirim" in analyze_call(metin, bul)["rules"]
    sahte = lambda c: "yatirim" if "katmerli" in c else None
    spans = find_phrases("Merhaba. Paran katmerli olur.", sahte)
    assert [("Merhaba. Paran katmerli olur.")[a:b] for a, b, _ in spans] == ["Paran katmerli olur."]


def test_anlam_katmani_guvenli_uyariyi_isaretlemez():
    bul = make_detector({"esik": 0.0, "fark": -2.0}, harf_vektoru)
    assert bul("Şifrenizi kimseyle paylaşmayın lütfen.") is None


def test_anlam_ayari_yanlis_alarm_sinirini_asmaz():
    ayar, tablo = calibrate(harf_vektoru)
    assert ayar["masum_cumlede_yanlis_%"] <= 1 and len(tablo) == 4


def test_bagimsiz_test_denetimleri():
    iyi = pd.DataFrame({"id": range(40), "yazar": "Y1", "etiket": [0, 1] * 20, "metin": [f"metin {i}" for i in range(40)]})
    assert check(iyi, set()) == []
    assert check(iyi, {"metin 3"}) and check(iyi.head(20), set()) and check(iyi.drop(columns="yazar"), set())
    alt, ust = interval(10, 20)
    assert 0.25 < alt < 0.5 < ust < 0.75


def test_dondurma_satir_sonundan_etkilenmez(tmp_path):
    a, b = tmp_path / "a", tmp_path / "b"
    a.write_bytes(b"bir\niki\n"), b.write_bytes(b"bir\r\niki\r\n")
    assert len(set(fingerprint((str(a), str(b))).values())) == 1
