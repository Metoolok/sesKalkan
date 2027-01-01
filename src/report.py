"""report.py: analiz sonucunu indirilebilir, tek dosyalık bir HTML raporuna çevirir."""
import os
import tempfile
from datetime import datetime
from html import escape
from pathlib import Path

from src.semantic import find_phrases
from src.stream import first_alert

COLORS = {"Güvenli": "#1a7f4b", "Dikkat": "#9a6700", "Yüksek risk": "#c0262d"}
ADVICE = {
    "Yüksek risk": ["Telefonu kapat. Gerçek bir kurum bunu sorun etmez.",
                    "Para gönderme, kod ya da şifre söyleme, program kurma.",
                    "Kurumu, kartının arkasındaki ya da resmî sitesindeki numaradan kendin ara.",
                    "Para veya bilgi verdiysen hemen bankanı, ardından 112'yi ara."],
    "Dikkat": ["Kod, şifre ve para paylaşmadan önce dur.",
               "Görüşmeyi kapatıp kurumu ya da yakınını bildiğin numaradan ara.",
               "Karar vermeden önce güvendiğin birine anlat."],
    "Güvenli": ["Belirgin bir işaret bulunmadı. Bu, görüşmenin güvenli olduğunu garanti etmez.",
                "Kod, şifre veya para istenirse yine de kurumu kendin ara."],
}


def clock(seconds: float) -> str:
    return f"{int(seconds) // 60}:{int(seconds) % 60:02d}"


def items(lines: list[str]) -> str:
    return "".join(f"<li>{escape(x)}</li>" for x in lines)


def mark_phrases(text: str, phrases: list | None = None) -> str:
    """Metni HTML'e çevirir, şüpheli ifadeleri gerekçesiyle işaretler."""
    parts, last = [], 0
    for start, stop, reason in find_phrases(text) if phrases is None else phrases:
        parts += [escape(text[last:start]), f"<mark title='{escape(reason)}'>{escape(text[start:stop])}</mark>"]
        last = stop
    return "".join([*parts, escape(text[last:])])


def build_html(steps: list[dict]) -> str:
    last, alert = steps[-1], first_alert(steps)
    rows = "".join(f"<tr><td>{clock(s['second'])}</td><td style='color:{COLORS[s['level']]}'><b>{s['level']}</b></td>"
                   f"<td>{s['risk']:.2f}</td><td>{escape(', '.join(s['reasons']))}</td></tr>" for s in steps)
    first = f"İlk uyarı: {clock(alert['second'])} ({alert['level']})" if alert else "Görüşme boyunca uyarı çıkmadı"
    normal = f"<h2>Riski azaltan işaretler</h2><ul>{items(last['normal'])}</ul>" if last["normal"] else ""
    return f"""<!doctype html><html lang="tr"><meta charset="utf-8"><title>SesKalkan raporu</title>
<style>body{{font:17px/1.55 system-ui,sans-serif;max-width:760px;margin:40px auto;padding:0 20px;color:#17202a}}
h1{{font-size:24px}}h2{{font-size:19px;margin-top:28px}}.seviye{{color:#fff;background:{COLORS[last['level']]};
padding:18px 22px;border-radius:10px;font-size:26px;font-weight:700}}table{{border-collapse:collapse;width:100%}}
td,th{{text-align:left;padding:8px;border-bottom:1px solid #d5dbe1;vertical-align:top}}small{{color:#55606b}}mark{{background:#ffe2a8;padding:1px 3px;border-radius:3px}}</style>
<h1>SesKalkan görüşme raporu</h1><p class="seviye">{last['level']} · risk {last['risk']:.2f}</p>
<p>{first}. Kayıt süresi {clock(last['second'])}. Rapor: {datetime.now():%d.%m.%Y %H:%M}</p>
<h2>Gerekçe</h2><ul>{items(last['reasons'])}</ul>{normal}
<h2>Şimdi ne yapmalı?</h2><ul>{items(ADVICE[last['level']])}</ul>
<h2>Riskin zaman içindeki değişimi</h2>
<table><tr><th>Süre</th><th>Seviye</th><th>Risk</th><th>Bulunan işaretler</th></tr>{rows}</table>
<h2>Konuşma metni</h2><p>{mark_phrases(last['text'], last['phrases']) or 'Konuşma algılanmadı.'}</p>
<p><small>Metin yazılımla çıkarılmıştır ve hata içerebilir. Sonuç kesin hüküm değil, uyarıdır.
Yapay ses olasılığı (deneysel, riske katılmaz): {last['p_fake']:.2f}</small></p></html>"""


def save_report(steps: list[dict]) -> str:
    path = Path(tempfile.mkdtemp(dir=os.getenv("GRADIO_TEMP_DIR"))) / f"seskalkan-rapor-{datetime.now():%Y%m%d-%H%M}.html"
    path.write_text(build_html(steps), encoding="utf-8")
    return str(path)
