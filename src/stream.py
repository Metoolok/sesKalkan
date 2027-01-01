"""stream.py: görüşmeyi adım adım dinler, riski zaman içinde izler.

Her adımda sistem yalnızca o ana kadarki sesi görür. Aynı sınıf hem kayıt dosyasında hem canlı
mikrofonda kullanılır. Whisper en fazla 30 saniye işlediği için biten 30 saniyelik bölümlerin metni
saklanır, yalnızca süren bölüm yeniden yazıya çevrilir.
"""
from collections.abc import Callable, Iterator

import numpy as np

from src.audio_utils import MIN_SECONDS, SR
from src.fusion import fuse
from src.semantic import analyze_call, find_phrases

STEP_SECONDS = 10
BLOCK_SECONDS = 30


class Listener:
    def __init__(self, transcribe: Callable, fake_probability: Callable | None = None, detect: Callable | None = None):
        self.transcribe, self.fake_probability, self.detect = transcribe, fake_probability, detect
        self.done_text: list[str] = []
        self.block = np.zeros(0, dtype=np.float32)
        self.heard, self.fake_sum = 0, 0.0

    def hear(self, piece: np.ndarray) -> dict:
        """Yeni gelen sesi ekler; o ana kadarki metni, riski, seviyeyi ve gerekçeleri verir."""
        limit = BLOCK_SECONDS * SR
        self.block = np.concatenate([self.block, piece])
        while len(self.block) > limit:
            self.done_text.append(self.transcribe(self.block[:limit]))
            self.block = self.block[limit:]
        # yarım saniyeden kısa kuyrukta Whisper cümle uydurabilir
        enough = len(self.block) >= MIN_SECONDS * SR or not self.done_text
        tail = self.transcribe(self.block) if enough else ""
        text = " ".join(t for t in [*self.done_text, tail] if t).strip()
        if len(self.block) == limit:  # bölüm tamamlandı, metni sakla, bir daha çevirme
            self.done_text.append(tail)
            self.block = self.block[:0]

        if self.fake_probability:
            self.fake_sum += self.fake_probability(piece) * len(piece)
        self.heard += len(piece)
        content = analyze_call(text, self.detect)
        return {"second": self.heard / SR, "text": text, "p_fake": min(self.fake_sum / self.heard, 1.0),
                "rules": content["rules"], "normal": content["normal"],
                "phrases": find_phrases(text, self.detect), **fuse(content["p_fraud"], content["reasons"])}


def step_ends(n_samples: int, step: int = STEP_SECONDS) -> list[int]:
    size = step * SR
    ends = list(range(size, n_samples, size)) + [n_samples]
    if len(ends) > 1 and ends[-1] - ends[-2] < MIN_SECONDS * SR:
        ends.pop(-2)
    return ends


def listen(audio: np.ndarray, transcribe: Callable, fake_probability: Callable | None = None,
           detect: Callable | None = None) -> Iterator[dict]:
    """Kaydı canlı görüşme gibi adım adım dinler."""
    listener, start = Listener(transcribe, fake_probability, detect), 0
    for end in step_ends(len(audio)):
        yield listener.hear(audio[start:end])
        start = end


def first_alert(steps: list[dict]) -> dict | None:
    return next((s for s in steps if s["level"] != "Güvenli"), None)
