"""telephone.py: temiz sesi telefon hattından geçmiş gibi bozar."""
from pathlib import Path

import numpy as np
from scipy.signal import butter, resample_poly, sosfilt

from src.audio_utils import SR, fix_length, load_audio, trim_silence

PHONE_SR = 8000
LOW_HZ, HIGH_HZ = 300, 3400
MU = 255
SNR_RANGE = (10, 25)


def band_filter(audio: np.ndarray) -> np.ndarray:
    sos = butter(4, [LOW_HZ, HIGH_HZ], btype="bandpass", fs=PHONE_SR, output="sos")
    return sosfilt(sos, audio)


def mu_law(audio: np.ndarray) -> np.ndarray:
    x = np.clip(audio, -1, 1)
    compressed = np.sign(x) * np.log1p(MU * np.abs(x)) / np.log1p(MU)
    code = np.round((compressed + 1) / 2 * MU)
    y = code / MU * 2 - 1
    return np.sign(y) * ((1 + MU) ** np.abs(y) - 1) / MU


def add_noise(audio: np.ndarray, snr_db: float, rng: np.random.Generator) -> np.ndarray:
    signal_power = np.mean(audio ** 2)
    noise_power = signal_power / 10 ** (snr_db / 10)
    return audio + rng.normal(0, np.sqrt(noise_power), len(audio))


def simulate_phone(audio: np.ndarray, seed: int = 0) -> np.ndarray:
    rng = np.random.default_rng(seed)
    x = resample_poly(audio, PHONE_SR, SR)
    x = band_filter(x)
    x = mu_law(x)
    x = add_noise(x, rng.uniform(*SNR_RANGE), rng)
    x = resample_poly(x, SR, PHONE_SR)
    return np.clip(x[:len(audio)], -1, 1).astype(np.float32)


def high_share(audio: np.ndarray) -> float:
    power = np.abs(np.fft.rfft(audio)) ** 2
    freqs = np.fft.rfftfreq(len(audio), 1 / SR)
    return 100 * power[freqs > 4000].sum() / power.sum()


def plot(clean: np.ndarray, phone: np.ndarray, path: Path) -> None:
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    fig, axes = plt.subplots(1, 2, figsize=(12, 4), sharey=True, layout="constrained")
    for ax, audio, title in zip(axes, (clean, phone), ("Temiz ses", "Telefon simülasyonu")):
        *_, image = ax.specgram(audio + 1e-6, NFFT=512, noverlap=384, Fs=SR,
                                cmap="magma", vmin=-120, vmax=-30)
        ax.axhline(4000, color="white", linestyle="--", linewidth=1)
        ax.set(title=title, xlabel="Zaman (sn)")
    axes[0].set_ylabel("Frekans (Hz)")
    fig.colorbar(image, ax=axes, label="Güç (dB)")
    fig.savefig(path, dpi=150)


if __name__ == "__main__":
    import pandas as pd
    import soundfile as sf
    out = Path("data/ornekler")
    out.mkdir(parents=True, exist_ok=True)
    df = pd.read_csv("data/train.csv")
    for label, name in ((0, "gercek"), (1, "sahte")):
        clean = fix_length(trim_silence(load_audio(df[df.label == label]["path"].iloc[0])))
        phone = simulate_phone(clean)
        sf.write(out / f"{name}_temiz.wav", clean, SR)
        sf.write(out / f"{name}_telefon.wav", phone, SR)
        print(f"{name:6} süre {len(clean) / SR:.1f} / {len(phone) / SR:.1f} sn, "
              f"4 kHz üstü enerji: temiz %{high_share(clean):.2f}, telefon %{high_share(phone):.2f}")
        if label == 0:
            plot(clean, phone, Path("docs/spektrogram.png"))
    print("Kaydedildi: data/ornekler ve docs/spektrogram.png")