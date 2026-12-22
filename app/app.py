"""app.py: SesKalkan web arayüzü. Çalıştırma: python -m app.app"""
from pathlib import Path

import gradio as gr
import numpy as np

from src.acoustic import fake_probability
from src.audio_utils import SR, load_audio
from src.fusion import fuse
from src.semantic import analyze_text, transcribe
from src.telephone import simulate_phone

SAMPLES = sorted(Path("data/demo").glob("*.wav"))
LABELS = {"1_gercek_normal": "Gerçek ses, normal", "2_gercek_dolandiricilik": "Gerçek ses, dolandırıcılık",
          "3_yapay_normal": "Yapay ses, normal", "4_yapay_dolandiricilik": "Yapay ses, dolandırıcılık"}
ICONS = {"Güvenli": "🟢", "Dikkat": "🟡", "Yüksek risk": "🔴"}


def analyze(path: str, phone: bool):
    if not path:
        raise gr.Error("Önce bir ses yükle ya da kaydet.")
    audio = load_audio(path)
    if phone:
        audio = simulate_phone(audio)
    p_fake = fake_probability(audio)
    text = transcribe(audio)
    content = analyze_text(text)
    result = fuse(p_fake, content["p_fraud"], content["reasons"])

    summary = f"## {ICONS[result['level']]} {result['level']} (risk: {result['risk']:.2f})"
    reasons = "\n".join(f"- {r}" for r in result["reasons"])
    heard = (SR, (np.clip(audio, -1, 1) * 32767).astype(np.int16))
    return summary, round(content["p_fraud"], 2), round(p_fake, 2), reasons, text, heard


def set_button(path: str):
    if path:
        return gr.Button("Analiz et", interactive=True)
    return gr.Button("Önce ses yükle ya da kaydı durdur", interactive=False)


with gr.Blocks(title="SesKalkan") as demo:
    gr.Markdown("# SesKalkan\nTelefon konuşmasında yapay ses ve dolandırıcılık analizi. "
                "Sonuç kesin hüküm değil, uyarıdır.")
    with gr.Row():
        with gr.Column():
            audio_in = gr.Audio(sources=["upload", "microphone"], type="filepath", label="Ses kaydı")
            phone_in = gr.Checkbox(label="Telefon koşulunu uygula")
            if SAMPLES:
                gr.Examples([[str(p)] for p in SAMPLES], inputs=audio_in, label="Örnek sesler (tıkla)",
                            example_labels=[LABELS.get(p.stem, p.stem) for p in SAMPLES])
            button = gr.Button("Önce ses yükle ya da kaydı durdur", variant="primary", interactive=False)
        with gr.Column():
            summary_out = gr.Markdown("## Sonuç burada görünecek")
            with gr.Row():
                fraud_out = gr.Number(label="Dolandırıcılık olasılığı")
                fake_out = gr.Number(label="Yapay ses olasılığı (deneysel)")
            gr.Markdown("### Gerekçe")
            reasons_out = gr.Markdown()
            text_out = gr.Textbox(label="Konuşma metni", lines=4)
            heard_out = gr.Audio(label="Analiz edilen ses", interactive=False)
    audio_in.change(set_button, audio_in, button)
    button.click(analyze, [audio_in, phone_in],
                 [summary_out, fraud_out, fake_out, reasons_out, text_out, heard_out])


if __name__ == "__main__":
    demo.launch(inbrowser=True)