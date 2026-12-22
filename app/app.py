"""app.py: SesKalkan web arayüzü. Çalıştırma: python -m app.app"""
from pathlib import Path

import gradio as gr

from src.acoustic import fake_probability
from src.audio_utils import load_audio
from src.fusion import fuse
from src.semantic import analyze_text, transcribe

SAMPLE = Path("data/deneme.mp3")
ICONS = {"Güvenli": "🟢", "Dikkat": "🟡", "Yüksek risk": "🔴"}


def analyze(path: str):
    if not path:
        raise gr.Error("Önce bir ses yükle ya da kaydet.")
    audio = load_audio(path)
    p_fake = fake_probability(audio)
    text = transcribe(audio)
    content = analyze_text(text)
    result = fuse(p_fake, content["p_fraud"], content["reasons"])

    summary = f"## {ICONS[result['level']]} {result['level']} (risk: {result['risk']:.2f})"
    reasons = "\n".join(f"- {r}" for r in result["reasons"])
    return summary, round(p_fake, 2), round(content["p_fraud"], 2), reasons, text


def set_button(path: str):
    if path:
        return gr.Button("Analiz et", interactive=True)
    return gr.Button("Önce ses yükle ya da kaydı durdur", interactive=False)


with gr.Blocks(title="SesKalkan") as demo:
    gr.Markdown("# SesKalkan\nTelefon konuşmasında yapay ses ve dolandırıcılık analizi. "
                "Sonuç kesin hüküm değil, uyarıdır.")
    audio_in = gr.Audio(sources=["upload", "microphone"], type="filepath", label="Ses kaydı")
    if SAMPLE.exists():
        gr.Examples([[str(SAMPLE)]], inputs=audio_in, label="Örnek ses (tıkla)")
    button = gr.Button("Önce ses yükle ya da kaydı durdur", variant="primary", interactive=False)
    summary_out = gr.Markdown()
    with gr.Row():
        fake_out = gr.Number(label="Yapay ses olasılığı (deneysel)")
        fraud_out = gr.Number(label="Dolandırıcılık olasılığı")
    gr.Markdown("### Gerekçe")
    reasons_out = gr.Markdown()
    text_out = gr.Textbox(label="Konuşma metni", lines=4)
    audio_in.change(set_button, audio_in, button)
    button.click(analyze, audio_in,
                 [summary_out, fake_out, fraud_out, reasons_out, text_out])


if __name__ == "__main__":
    demo.launch(inbrowser=True)