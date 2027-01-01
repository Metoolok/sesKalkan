"""stream.py: kaydı canlı görüşme gibi adım adım dinler, riski zaman içinde izler.

Her adımda sistem yalnızca o ana kadarki sesi görür. Whisper en fazla 30 saniye işlediği için
biten 30 saniyelik bölümlerin metni saklanır, yalnızca süren bölüm yeniden yazıya çevrilir.
"""
from collections.abc import Callable, Iterator

import numpy as np

from src.audio_utils import MIN_SECONDS, SR
from src.fusion import fuse
from src.semantic import analyze_text

STEP_SECONDS = 10
BLOCK_SECONDS = 30


def step_ends(n_samples: int, step: int = STEP_SECONDS) -> list[int]:
    size = step * SR
    ends = list(range(size, n_samples, size)) + [n_samples]
    if len(ends) > 1 and ends[-1] - ends[-2] < MIN_SECONDS * SR:
        ends.pop(-2)
    return ends


def listen(audio: np.ndarray, transcribe: Callable, fake_probability: Callable | None = None) -> Iterator[dict]:
    """Her adım için o ana kadarki metni, riski, seviyeyi ve gerekçeleri verir."""
    block = BLOCK_SECONDS * SR
    done_text, block_start, heard, fake_sum = [], 0, 0, 0.0
    for end in step_ends(len(audio)):
        while end - block_start > block:
            done_text.append(transcribe(audio[block_start:block_start + block]))
            block_start += block
        current = audio[block_start:end]  # yarım saniyeden kısa kuyrukta Whisper cümle uydurabilir
        tail = transcribe(current) if len(current) >= MIN_SECONDS * SR or not done_text else ""
        text = " ".join([*done_text, tail]).strip()
        if len(current) == block:  # bölüm tamamlandı, metni sakla, bir daha çevirme
            done_text.append(tail)
            block_start = end

        if fake_probability:
            fake_sum += fake_probability(audio[heard:end]) * (end - heard)
        heard = end
        p_fake = min(fake_sum / heard, 1.0)

        content = analyze_text(text)
        yield {"second": end / SR, "text": text, "p_fake": p_fake, "p_fraud": content["p_fraud"],
               "rules": content["rules"], "normal": content["normal"],
               **fuse(p_fake, content["p_fraud"], content["reasons"])}


def first_alert(steps: list[dict]) -> dict | None:
    return next((s for s in steps if s["level"] != "Güvenli"), None)
