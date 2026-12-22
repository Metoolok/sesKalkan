"""metrics.py: EER (eşit hata oranı) hesabı. Etiket: 1 = sahte, 0 = gerçek."""
import numpy as np
from sklearn.metrics import roc_curve


def compute_eer(labels: np.ndarray, scores: np.ndarray) -> tuple[float, float]:
    fpr, tpr, thresholds = roc_curve(labels, scores, drop_intermediate=False)
    fnr = 1 - tpr
    i = np.argmin(np.abs(fpr - fnr))
    return float((fpr[i] + fnr[i]) / 2), float(thresholds[i])


if __name__ == "__main__":
    labels = np.array([0, 0, 0, 0, 1, 1, 1, 1])
    scores = np.array([0.1, 0.2, 0.3, 0.7, 0.4, 0.6, 0.8, 0.9])
    eer, threshold = compute_eer(labels, scores)
    print(f"Elle kontrol : EER=%{eer * 100:.1f}, eşik={threshold:.2f}")

    rng = np.random.default_rng(42)
    y = np.repeat([0, 1], 5000)
    cases = {
        "Mükemmel     ": y + 0.0,
        "İyi model    ": rng.normal(y * 2, 1),
        "Rastgele     ": rng.random(len(y)),
    }
    for name, s in cases.items():
        print(f"{name}: EER=%{compute_eer(y, s)[0] * 100:.1f}")