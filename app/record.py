"""record.py: Türkçe cümleleri kendi sesinle kaydetme sayfası. Çalıştırma: python -m app.record"""
from pathlib import Path

import gradio as gr
import soundfile as sf

from src.audio_utils import load_audio

OUT = Path("data/gercek_sesler")
SENTENCES = [
    "Merhaba, bugün hava çok güzel. Akşam işten çıkınca sahilde biraz yürüyelim mi, sonra da bir çay içeriz.",
    "Anne ben markete uğruyorum. Ekmek ve süt alacağım, evde başka eksik bir şey varsa bana mesaj at.",
    "Yarınki toplantı saat ondan on bire alındı. Sunumu bu gece bitirip sana göndereceğim, bir göz atarsın.",
    "Dün akşam izlediğimiz film gerçekten güzeldi. Özellikle son sahnesi beni çok şaşırttı, hiç beklemiyordum.",
    "Otobüs on dakika gecikti, o yüzden derse biraz geç kalacağım. Hoca yoklama alırsa bana haber verir misin?",
    "Hafta sonu kuzenimin düğünü var. Cumartesi sabahı yola çıkıp pazar akşamı döneceğiz, pazartesi görüşürüz.",
    "Bilgisayarım yine yavaşladı. Sanırım gereksiz programları silip güncellemeleri yapmam gerekiyor, akşam bakacağım.",
    "Doktor randevum perşembe günü öğleden sonra. İşim erken biterse kütüphaneye geçer, orada ders çalışırım.",
    "Yemeği fırına koydum, yarım saate hazır olur. Sen de gelirken yoğurt ve biraz da maydanoz alır mısın?",
    "Sınavlar bitince birkaç gün köye gideceğim. Dedemle bahçede çalışmayı ve sessizliği gerçekten çok özledim.",
    "İyi günler, bankanızın güvenlik biriminden arıyorum. Hesabınızdan şüpheli bir işlem yapılmış. "
    "İptal etmek için telefonunuza gelen kodu hemen bana söyleyin, bunu kimseye anlatmayın.",
]


def next_view():
    OUT.mkdir(parents=True, exist_ok=True)
    left = [i for i in range(1, len(SENTENCES) + 1) if not (OUT / f"ben_{i:02}.wav").exists()]
    if not left:
        return 0, "## Bitti, kayıtların hepsi hazır. Bu sayfayı kapatabilirsin.", None
    return left[0], f"## Cümle {left[0]} / {len(SENTENCES)}\n### {SENTENCES[left[0] - 1]}", None


def save(path: str, number: int):
    if path and number:
        sf.write(OUT / f"ben_{number:02}.wav", load_audio(path), 16000)
    return next_view()


with gr.Blocks(title="Ses kaydı") as demo:
    gr.Markdown("Cümleyi doğal bir şekilde oku, **Stop**'a bas, dinle, sonra **Kaydet**'e bas.")
    number = gr.State(0)
    sentence = gr.Markdown()
    audio = gr.Audio(sources=["microphone"], type="filepath", label="Kayıt")
    button = gr.Button("Kaydet ve sonrakine geç", variant="primary")
    demo.load(next_view, None, [number, sentence, audio])
    button.click(save, [audio, number], [number, sentence, audio])


if __name__ == "__main__":
    demo.launch(inbrowser=True)