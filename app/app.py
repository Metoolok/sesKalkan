"""app.py: SesKalkan web arayüzü. Çalıştırma: python -m app.app"""
import os
from html import escape
from pathlib import Path

os.environ.setdefault("GRADIO_ANALYTICS_ENABLED", "False")  # kullanım istatistiği gönderme

import gradio as gr

from src.acoustic import fake_probability
from src.audio_utils import SR, load_audio
from src.fusion import T_DIKKAT, T_YUKSEK
from src.report import ADVICE, COLORS, clock, save_report
from src.semantic import transcribe
from src.stream import first_alert, listen
from src.telephone import simulate_phone

SAMPLES = sorted(Path("data/demo").glob("*.wav"))
LABELS = {"1_gercek_normal": "Gerçek ses, normal", "2_gercek_dolandiricilik": "Gerçek ses, dolandırıcılık",
          "3_yapay_normal": "Yapay ses, normal", "4_yapay_dolandiricilik": "Yapay ses, dolandırıcılık"}
TITLES = {"Güvenli": "Belirgin bir risk yok", "Dikkat": "Dikkat: şüpheli işaretler var",
          "Yüksek risk": "Yüksek risk: telefonu kapat"}
CSS = """
.gradio-container{width:100%!important;max-width:1100px!important;margin:auto}
.sk{font-size:18px;line-height:1.5}
.sk-durum{color:#fff;border-radius:12px;padding:22px 26px}
.sk-durum b{display:block;color:#fff!important;font-size:30px;line-height:1.2;margin-bottom:6px}
.sk-durum span{color:#fff;font-size:18px}
.sk h3{font-size:20px;margin:22px 0 8px}
.sk ul{margin:0;padding-left:22px}
.sk li{margin:6px 0}
.sk svg{width:100%;height:auto}
"""
EMPTY = ("<div class='sk'><h3>Nasıl kullanılır?</h3><ul><li>Kaydı yükle ya da mikrofonla kaydet.</li>"
         "<li>Analizi başlat. Risk, görüşme ilerledikçe güncellenir.</li>"
         "<li>Uyarı çıkarsa nedenini ve ne yapman gerektiğini burada görürsün.</li></ul></div>")


def chart(steps: list[dict], total: float) -> str:
    width, height, left, top = 640, 210, 76, 16
    x = lambda s: left + s / total * (width - left - 16)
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


def panel(steps: list[dict], total: float, finished: bool) -> str:
    last, alert = steps[-1], first_alert(steps)
    status = "Analiz tamamlandı" if finished else f"Dinleniyor: {clock(last['second'])} / {clock(total)}"
    when = f" İlk uyarı {clock(alert['second'])} anında geldi." if alert else ""
    bullets = lambda lines: "".join(f"<li>{escape(t)}</li>" for t in lines)
    normal = f"<h3>Riski azaltan işaretler</h3><ul>{bullets(last['normal'])}</ul>" if last["normal"] else ""
    return (f"<div class='sk'><div class='sk-durum' role='status' style='background:{COLORS[last['level']]}'>"
            f"<b>{TITLES[last['level']]}</b><span>{status}.{when}</span></div>"
            f"<h3>Şimdi ne yapmalısın?</h3><ul>{bullets(ADVICE[last['level']])}</ul>"
            f"<h3>Neden?</h3><ul>{bullets(last['reasons'])}</ul>{normal}"
            f"<h3>Görüşme boyunca risk</h3>{chart(steps, total)}</div>")


def analyze(path: str, phone: bool):
    if not path:
        raise gr.Error("Önce bir ses yükle ya da kaydet.")
    audio = load_audio(path)
    if phone:
        audio = simulate_phone(audio)
    total = len(audio) / SR
    steps = []
    for step in listen(audio, transcribe, fake_probability):
        steps.append(step)
        yield panel(steps, total, False), step["text"], round(step["p_fraud"], 2), round(step["p_fake"], 2), gr.File(visible=False)
    last = steps[-1]
    yield (panel(steps, total, True), last["text"], round(last["p_fraud"], 2), round(last["p_fake"], 2),
           gr.File(save_report(steps), visible=True))


def set_button(path: str):
    if path:
        return gr.Button("Analizi başlat", interactive=True)
    return gr.Button("Önce ses yükle ya da kaydı durdur", interactive=False)


with gr.Blocks(title="SesKalkan") as demo:
    gr.Markdown("# SesKalkan\nTelefon görüşmesindeki dolandırıcılık işaretlerini bulur ve nedenini açıklar. "
                "Ses bu bilgisayarda işlenir, dışarı gönderilmez.")
    with gr.Row():
        with gr.Column(scale=2):
            audio_in = gr.Audio(sources=["upload", "microphone"], type="filepath", label="Görüşme kaydı",
                                buttons=["download"])
            phone_in = gr.Checkbox(label="Telefon hattı kalitesini uygula (test için)")
            button = gr.Button("Önce ses yükle ya da kaydı durdur", variant="primary", size="lg", interactive=False)
            if SAMPLES:
                gr.Examples([[str(p)] for p in SAMPLES], inputs=audio_in, label="Örnek sesler",
                            example_labels=[LABELS.get(p.stem, p.stem) for p in SAMPLES])
            report_out = gr.File(label="Raporu indir", interactive=False, visible=False)
            with gr.Accordion("Ayrıntılar", open=False):
                fraud_out = gr.Number(label="Dolandırıcılık olasılığı")
                fake_out = gr.Number(label="Yapay ses olasılığı (deneysel)")
        with gr.Column(scale=3):
            panel_out = gr.HTML(EMPTY)
            text_out = gr.Textbox(label="Konuşma metni", lines=5)
    audio_in.change(set_button, audio_in, button)
    button.click(analyze, [audio_in, phone_in], [panel_out, text_out, fraud_out, fake_out, report_out])


if __name__ == "__main__":
    demo.launch(css=CSS, inbrowser=not os.getenv("GRADIO_SERVER_NAME"))
