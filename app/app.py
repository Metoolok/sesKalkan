"""app.py: SesKalkan web arayüzü. Çalıştırma: python -m app.app"""
import atexit
import os
import shutil
import tempfile
from html import escape
from pathlib import Path

# Gradio gelen sesleri geçici klasöre yazar. Klasör her açılışta ve kapanışta silinir, ses diskte kalmaz.
TEMP = Path(tempfile.gettempdir()) / "seskalkan"
shutil.rmtree(TEMP, ignore_errors=True)
TEMP.mkdir(parents=True, exist_ok=True)
atexit.register(shutil.rmtree, TEMP, ignore_errors=True)
os.environ["GRADIO_TEMP_DIR"] = str(TEMP)
os.environ.setdefault("GRADIO_ANALYTICS_ENABLED", "False")  # kullanım istatistiği gönderme

import gradio as gr
import numpy as np
from scipy.signal import resample_poly

from src.acoustic import fake_probability
from src.audio_utils import MIN_SECONDS, SR, load_audio
from src.fusion import T_DIKKAT, T_YUKSEK
from src.meaning import load_detector
from src.report import ADVICE, COLORS, clock, mark_phrases, save_report
from src.semantic import transcribe
from src.stream import STEP_SECONDS, Listener, first_alert, listen
from src.telephone import simulate_phone

DETECT = load_detector()  # anlam katmanı; ayarlanmadıysa None, o zaman yalnızca kurallar çalışır
SAMPLES = sorted(Path("data/demo").glob("*.wav"))
LABELS = {"1_gercek_normal": "Gerçek ses, normal", "2_gercek_dolandiricilik": "Gerçek ses, dolandırıcılık",
          "3_yapay_normal": "Yapay ses, normal", "4_yapay_dolandiricilik": "Yapay ses, dolandırıcılık"}
TITLES = {"Güvenli": "Belirgin bir risk yok", "Dikkat": "Dikkat: şüpheli işaretler var",
          "Yüksek risk": "Yüksek risk: telefonu kapat"}
CSS = (Path(__file__).parent / "style.css").read_text(encoding="utf-8")
FONTS = ["Segoe UI", "system-ui", "sans-serif"]  # internetten yazı tipi indirilmez
THEME = gr.themes.Base(font=FONTS, primary_hue="green").set(
    button_primary_background_fill="#17573f", button_primary_background_fill_hover="#0f4230",
    button_primary_text_color="#ffffff", block_background_fill="#ffffff", block_border_color="#cfd9d3",
    block_label_text_color="#14211c", body_text_color="#14211c")
LIGHT = "() => document.body.classList.remove('dark')"  # uyarı renkleri tek, yüksek karşıtlıklı temada

HEADER = """<div class='sk ust'><h1>SesKalkan</h1>
<p>Telefon görüşmesindeki dolandırıcılık işaretlerini bulur, nedenini söyler.
Ses bu bilgisayarda işlenir, dışarı gönderilmez.</p></div>"""
LIVE_NOTE = """<div class='sk'><p class='ipucu'>Telefonu hoparlöre al, bilgisayarın yanına koy ve kaydı başlat.
Risk her 10 saniyede güncellenir. Görüşmedeki diğer kişinin sesi de işlenir; denemeyi onun haberi varken yap.</p></div>"""
LIVE_EMPTY = """<div class='sk'><div class='bolum' style='margin-top:0'><h2>{}</h2><p>{}</p></div></div>"""
EMPTY = f"""<div class='sk'><div class='bolum' style='margin-top:0'><h2>Görüşme kaydını ekle, gerisini SesKalkan dinlesin</h2>
<ol><li>Kaydı yükle ya da mikrofonla kaydet.</li><li><b>Analizi başlat</b> düğmesine bas.</li>
<li>Uyarıyı, nedenini ve ne yapman gerektiğini burada oku.</li></ol></div>
<div class='bolum'><h2>Uyarılar ne demek?</h2><div class='seviye'>
<b style='background:{COLORS["Güvenli"]}'>Güvenli</b><span>Belirgin bir işaret yok. Yine de garanti değildir.</span>
<b style='background:{COLORS["Dikkat"]}'>Dikkat</b><span>Şüpheli işaretler var. Kod, şifre ve para paylaşmadan önce dur.</span>
<b style='background:{COLORS["Yüksek risk"]}'>Yüksek risk</b><span>Dolandırıcılık kalıbına çok benziyor. Telefonu kapat.</span>
</div></div></div>"""


def chart(steps: list[dict], total: float) -> str:
    width, height, left, top = 640, 210, 96, 16
    x = lambda s: left + s / total * (width - left - 34)
    y = lambda r: top + (1 - r) * (height - top - 34)
    points = [(0, 0.0)] + [(s["second"], s["risk"]) for s in steps]
    line = " ".join(f"{x(s):.1f},{y(r):.1f}" for s, r in points)
    guides = "".join(
        f"<line x1='{left}' x2='{width - 16}' y1='{y(t):.1f}' y2='{y(t):.1f}' stroke='{COLORS[name]}' "
        f"stroke-dasharray='5 5'/><text x='{left - 8}' y='{y(t) + 5:.1f}' text-anchor='end' font-size='14' "
        f"fill='currentColor'>{label}</text>"
        for name, label, t in (("Dikkat", "Dikkat", T_DIKKAT), ("Yüksek risk", "Yüksek", T_YUKSEK)))
    dots = "".join(f"<circle cx='{x(s['second']):.1f}' cy='{y(s['risk']):.1f}' r='6' fill='{COLORS[s['level']]}'/>"
                   for s in steps)
    ticks = "".join(f"<text x='{x(s['second']):.1f}' y='{height - 8}' text-anchor='middle' font-size='14' "
                    f"fill='currentColor'>{clock(s['second'])}</text>"
                    for i, s in enumerate(steps) if i % (len(steps) // 8 + 1) == 0)
    return (f"<svg viewBox='0 0 {width} {height}' role='img' aria-label='Riskin zaman içindeki değişimi'>{guides}"
            f"<polyline points='{line}' fill='none' stroke='currentColor' stroke-width='3'/>{dots}{ticks}</svg>")


def panel(steps: list[dict], total: float, finished: bool, live: bool = False) -> str:
    last, alert = steps[-1], first_alert(steps)
    status = "Analiz tamamlandı" if finished else f"Dinleniyor: {clock(last['second'])}"
    status += "" if finished or live else f" / {clock(total)}"
    when = f" İlk uyarı {clock(alert['second'])} anında geldi." if alert else ""
    bullets = lambda lines: "".join(f"<li>{escape(t)}</li>" for t in lines)
    normal = (f"<h2 style='margin-top:18px'>Riski azaltan işaretler</h2><ul>{bullets(last['normal'])}</ul>"
              if last["normal"] else "")
    hint = "<p class='ipucu'>İşaretli yerler uyarıya yol açan ifadelerdir.</p>" if last["rules"] else ""
    return f"""<div class='sk'><div class='durum' role='status' style='background:{COLORS[last['level']]}'>
<span class='ad'>{TITLES[last['level']]}</span><span class='alt'>{status}.{when}</span></div>
<div class='ikili'><div class='bolum'><h2>Şimdi ne yapmalısın?</h2><ul>{bullets(ADVICE[last['level']])}</ul></div>
<div class='bolum'><h2>Neden?</h2><ul>{bullets(last['reasons'])}</ul>{normal}</div></div>
<div class='bolum'><h2>Görüşme boyunca risk</h2>{chart(steps, total)}</div>
<div class='bolum'><h2>Konuşma metni</h2><p class='metin'>{mark_phrases(last['text'], last['phrases']) or 'Konuşma algılanmadı.'}</p>{hint}</div></div>"""


def analyze(path: str, phone: bool):
    if not path:
        raise gr.Error("Önce bir ses yükle ya da kaydet.")
    audio = load_audio(path)
    if phone:
        audio = simulate_phone(audio)
    total = len(audio) / SR
    steps = []
    for step in listen(audio, transcribe, fake_probability, DETECT):
        steps.append(step)
        yield panel(steps, total, False), round(step["risk"], 2), round(step["p_fake"], 2), gr.File(visible=False)
    last = steps[-1]
    yield (panel(steps, total, True), round(last["risk"], 2), round(last["p_fake"], 2),
           gr.File(save_report(steps), visible=True))


def warm_up():
    """Canlı dinlemeden önce modelleri yükler; ilk 10 saniye model beklemesin."""
    yield LIVE_EMPTY.format("Modeller hazırlanıyor", "İlk açılışta model iner, birkaç dakika sürebilir.")
    noise = np.random.default_rng(0).normal(0, 0.01, SR).astype(np.float32)
    transcribe(noise), fake_probability(noise)
    yield LIVE_EMPTY.format("Hazır", "Mikrofon kaydını başlat. İlk sonuç 10 saniye sonra gelir.")


def to_mono(rate: int, chunks: list[np.ndarray]) -> np.ndarray:
    """Tarayıcıdan gelen parçaları birleştirir, 16 kHz tek kanala çevirir."""
    audio = np.concatenate([c.mean(axis=1) if c.ndim > 1 else c for c in chunks]).astype(np.float32) / 32768
    return resample_poly(audio, SR, rate).astype(np.float32)


def new_call() -> dict:
    return {"listener": Listener(transcribe, fake_probability, DETECT), "rate": SR, "chunks": [], "steps": []}


def hear_live(chunk, call: dict | None):
    """Mikrofondan gelen küçük parçaları biriktirir, her 10 saniyede bir riski yeniler."""
    call = call or new_call()
    if chunk is None:
        return call, gr.skip()
    call["rate"] = chunk[0]
    call["chunks"].append(chunk[1])
    if sum(len(c) for c in call["chunks"]) < STEP_SECONDS * call["rate"]:
        return call, gr.skip()
    return call, live_step(call, False)


def live_step(call: dict, finished: bool) -> str:
    call["steps"].append(call["listener"].hear(to_mono(call["rate"], call["chunks"])))
    call["chunks"] = []
    return panel(call["steps"], call["steps"][-1]["second"], finished, live=True)


def stop_live(call: dict | None):
    """Kayıt durunca kalan sesi işler ve raporu hazırlar."""
    if not call or not (call["steps"] or call["chunks"]):
        return None, LIVE_EMPTY.format("Ses gelmedi", "Mikrofon iznini kontrol edip yeniden dene."), gr.File(visible=False)
    if sum(len(c) for c in call["chunks"]) >= MIN_SECONDS * call["rate"] or not call["steps"]:
        html = live_step(call, True)
    else:
        html = panel(call["steps"], call["steps"][-1]["second"], True, live=True)
    return None, html, gr.File(save_report(call["steps"]), visible=True)


def set_button(path: str):
    if path:
        return gr.Button("Analizi başlat", interactive=True)
    return gr.Button("Önce ses yükle ya da kaydı durdur", interactive=False)


with gr.Blocks(title="SesKalkan", delete_cache=(60, 1800)) as demo:
    gr.HTML(HEADER, padding=False)
    with gr.Tab("Kayıttan analiz"):
        with gr.Row():
            with gr.Column(scale=4, min_width=320, elem_classes="sol"):
                audio_in = gr.Audio(sources=["upload", "microphone"], type="filepath", label="Görüşme kaydı",
                                    buttons=["download"])
                button = gr.Button("Önce ses yükle ya da kaydı durdur", variant="primary", size="lg",
                                   interactive=False, elem_id="baslat")
                report_out = gr.File(label="Raporu indir", interactive=False, visible=False)
                if SAMPLES:
                    gr.Examples([[str(p)] for p in SAMPLES], inputs=audio_in, label="Örnek sesler",
                                example_labels=[LABELS.get(p.stem, p.stem) for p in SAMPLES])
                with gr.Accordion("Gelişmiş", open=False):
                    phone_in = gr.Checkbox(label="Telefon hattı kalitesini uygula (test için)")
                    fraud_out = gr.Number(label="Dolandırıcılık riski", interactive=False)
                    fake_out = gr.Number(label="Yapay ses olasılığı (deneysel, riske katılmaz)", interactive=False)
                    gr.Markdown(f"Anlam katmanı: {'açık' if DETECT else 'kapalı'}")
            with gr.Column(scale=7, min_width=320):
                panel_out = gr.HTML(EMPTY, padding=False)
    with gr.Tab("Canlı dinleme") as live_tab:
        with gr.Row():
            with gr.Column(scale=4, min_width=320, elem_classes="sol"):
                live_in = gr.Audio(sources=["microphone"], type="numpy", streaming=True, label="Mikrofon")
                gr.HTML(LIVE_NOTE, padding=False)
                live_report = gr.File(label="Raporu indir", interactive=False, visible=False)
            with gr.Column(scale=7, min_width=320):
                live_out = gr.HTML(LIVE_EMPTY.format("Canlı dinleme", ""), padding=False)
    call = gr.State()
    audio_in.change(set_button, audio_in, button)
    button.click(analyze, [audio_in, phone_in], [panel_out, fraud_out, fake_out, report_out])
    live_tab.select(warm_up, None, live_out)
    live_in.stream(hear_live, [live_in, call], [call, live_out], stream_every=1, time_limit=None, show_progress="hidden")
    live_in.stop_recording(stop_live, call, [call, live_out, live_report])


if __name__ == "__main__":
    demo.launch(css=CSS, theme=THEME, js=LIGHT, inbrowser=not os.getenv("GRADIO_SERVER_NAME"))
