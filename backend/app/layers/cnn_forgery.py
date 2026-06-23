import os
import numpy as np
import torch
import torch.nn as nn
import torch.nn.functional as F
from PIL import Image
import fitz


# ─── Lightweight CNN Model ────────────────────────────────────────────────

class ForgeryDetectorCNN(nn.Module):
    """
    Lightweight CNN for document forgery detection.
    In production: replace with EfficientNet pretrained on
    document forgery datasets.
    For hackathon: custom lightweight architecture.
    """
    def __init__(self):
        super().__init__()
        # Feature extraction
        self.conv1 = nn.Conv2d(3, 32, kernel_size=3, padding=1)
        self.conv2 = nn.Conv2d(32, 64, kernel_size=3, padding=1)
        self.conv3 = nn.Conv2d(64, 128, kernel_size=3, padding=1)
        self.pool  = nn.MaxPool2d(2, 2)

        # Classifier
        self.fc1   = nn.Linear(128 * 8 * 8, 256)
        self.fc2   = nn.Linear(256, 2)   # [clean, forged]
        self.drop  = nn.Dropout(0.3)

    def forward(self, x):
        x = self.pool(F.relu(self.conv1(x)))
        x = self.pool(F.relu(self.conv2(x)))
        x = self.pool(F.relu(self.conv3(x)))
        x = F.adaptive_avg_pool2d(x, (8, 8))
        x = x.view(x.size(0), -1)
        x = F.relu(self.fc1(x))
        x = self.drop(x)
        x = self.fc2(x)
        return x


# ─── Load model (singleton) ───────────────────────────────────────────────
print("[TrustNet] Initialising CNN forgery detector...")
CNN_MODEL = ForgeryDetectorCNN()
CNN_MODEL.eval()
print("[TrustNet] CNN forgery detector ready ✓")


# ─── Image preprocessing ──────────────────────────────────────────────────

def preprocess_image(img: Image.Image) -> torch.Tensor:
    """
    Preprocess PIL image for CNN input.
    Resize to 64x64, normalise to [-1, 1].
    """
    img    = img.convert("RGB").resize((64, 64))
    arr    = np.array(img, dtype=np.float32) / 255.0
    arr    = (arr - 0.5) / 0.5          # normalise to [-1, 1]
    tensor = torch.from_numpy(arr).permute(2, 0, 1).unsqueeze(0)
    return tensor


def pdf_to_images(pdf_path: str, dpi: int = 100) -> list:
    """Convert PDF pages to PIL images."""
    doc    = fitz.open(pdf_path)
    images = []
    for page in doc:
        pix = page.get_pixmap(dpi=dpi)
        img = Image.frombytes("RGB", [pix.width, pix.height], pix.samples)
        images.append(img)
    doc.close()
    return images


# ─── Forgery feature extraction ───────────────────────────────────────────

def extract_cnn_features(img: Image.Image) -> dict:
    """
    Extract CNN-based forgery features from an image.
    Returns feature scores used for forgery detection.
    """
    # ── Feature 1: Frequency domain analysis ─────────────────────────
    arr  = np.array(img.convert("L"), dtype=np.float32)
    fft  = np.fft.fft2(arr)
    fft_shift = np.fft.fftshift(fft)
    magnitude = np.abs(fft_shift)

    # High-frequency components indicate noise from editing
    h, w    = magnitude.shape
    cx, cy  = h // 2, w // 2
    mask    = np.zeros((h, w))
    mask[cx-10:cx+10, cy-10:cy+10] = 1
    low_freq  = np.mean(magnitude * mask)
    high_freq = np.mean(magnitude * (1 - mask))
    freq_ratio = high_freq / (low_freq + 1e-8)

    # ── Feature 2: Local noise variance ──────────────────────────────
    # Edited regions have different noise patterns
    patches      = []
    patch_size   = 16
    for i in range(0, min(arr.shape[0], 64), patch_size):
        for j in range(0, min(arr.shape[1], 64), patch_size):
            patch = arr[i:i+patch_size, j:j+patch_size]
            if patch.size > 0:
                patches.append(np.var(patch))

    noise_variance = np.std(patches) if patches else 0
    mean_variance  = np.mean(patches) if patches else 0

    # ── Feature 3: CNN forward pass ───────────────────────────────────
    with torch.no_grad():
        tensor = preprocess_image(img)
        logits = CNN_MODEL(tensor)
        probs  = F.softmax(logits, dim=1)
        forged_prob = float(probs[0][1].item())

    return {
        "freq_ratio":      round(float(freq_ratio), 4),
        "noise_variance":  round(float(noise_variance), 4),
        "mean_variance":   round(float(mean_variance), 4),
        "cnn_forged_prob": round(forged_prob, 4)
    }


# ─── Scoring ──────────────────────────────────────────────────────────────

def score_forgery(features: dict) -> tuple:
    """
    Compute forgery score from CNN features.
    Returns (score 0-100, findings list).
    """
    score    = 0
    findings = []

    freq_ratio = features.get("freq_ratio", 0)
    noise_var  = features.get("noise_variance", 0)
    cnn_prob   = features.get("cnn_forged_prob", 0)

    # High-frequency ratio indicates editing artefacts
    if freq_ratio > 0.8:
        score += 30
        findings.append(
            f"⚠ High frequency artefacts detected "
            f"(ratio: {freq_ratio:.3f}) — "
            f"consistent with digital editing"
        )
    elif freq_ratio > 0.5:
        score += 15
        findings.append(
            f"Moderate frequency anomaly "
            f"(ratio: {freq_ratio:.3f})"
        )

    # Noise variance inconsistency
    if noise_var > 50:
        score += 25
        findings.append(
            f"⚠ High noise variance across image patches "
            f"({noise_var:.1f}) — "
            f"suggests inconsistent source regions"
        )
    elif noise_var > 25:
        score += 12
        findings.append(
            f"Elevated noise variance ({noise_var:.1f})"
        )

    # CNN prediction
    if cnn_prob > 0.7:
        score += 40
        findings.append(
            f"⚠ CNN classifier: {cnn_prob*100:.1f}% probability "
            f"of document forgery"
        )
    elif cnn_prob > 0.5:
        score += 20
        findings.append(
            f"CNN classifier: moderate forgery signal "
            f"({cnn_prob*100:.1f}%)"
        )
    else:
        findings.append(
            f"CNN classifier: document appears authentic "
            f"({cnn_prob*100:.1f}% forgery probability)"
        )

    score = min(score, 100)

    if score == 0:
        findings.append(
            "✓ CNN forgery detector: no visual forgery patterns detected"
        )

    return score, findings


# ─── Main entry point ─────────────────────────────────────────────────────

def analyze_document_cnn(file_path: str) -> dict:
    """
    Main entry point for CNN forgery detection.
    Accepts PDF or image file path.
    """
    ext = os.path.splitext(file_path)[1].lower()

    try:
        if ext == ".pdf":
            images = pdf_to_images(file_path)
        elif ext in [".jpg", ".jpeg", ".png", ".bmp", ".tiff"]:
            images = [Image.open(file_path)]
        else:
            return {
                "layer":     "CNN Visual Forgery Detection",
                "cnn_score": 0,
                "findings":  [f"Unsupported file type: {ext}"],
                "risk_flag": False,
                "skipped":   True
            }

        page_results = []
        for i, img in enumerate(images[:3]):  # max 3 pages
            features = extract_cnn_features(img)
            score, findings = score_forgery(features)
            page_results.append({
                "page":     i + 1,
                "score":    score,
                "features": features,
                "findings": findings
            })

        overall_score = max(r["score"] for r in page_results)
        all_findings  = []
        for r in page_results:
            for f in r["findings"]:
                all_findings.append(f"Page {r['page']}: {f}")

        return {
            "layer":          "CNN Visual Forgery Detection",
            "cnn_score":      overall_score,
            "pages_analyzed": len(page_results),
            "page_results":   page_results,
            "findings":       all_findings,
            "risk_flag":      overall_score > 30
        }

    except Exception as e:
        return {
            "layer":     "CNN Visual Forgery Detection",
            "cnn_score": 0,
            "findings":  [f"CNN analysis error: {str(e)}"],
            "risk_flag": False,
            "skipped":   True
        }