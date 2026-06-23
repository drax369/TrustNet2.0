import cv2
import numpy as np
import insightface
from insightface.app import FaceAnalysis
import os

# ─── Load model (singleton) ───────────────────────────────────────────────
print("[TrustNet] Loading Face Verification model...")
try:
    FACE_APP = FaceAnalysis(
        name="buffalo_sc",   # small/fast model — offline after first download
        providers=["CPUExecutionProvider"]
    )
    FACE_APP.prepare(ctx_id=0, det_size=(320, 320))
    FACE_MODEL_LOADED = True
    print("[TrustNet] Face Verification model ready ✓")
except Exception as e:
    print(f"[TrustNet] Face model unavailable: {e}")
    FACE_MODEL_LOADED = False


# ─── Liveness detection (basic, offline) ──────────────────────────────────

def check_liveness(image: np.ndarray) -> dict:
    """
    Basic liveness checks without requiring video:
    - Image quality (blur detection)
    - Face size/positioning
    - Colour variance (printed photos often have unnatural colour banding)
    """
    flags = []
    score = 0  # 0 = likely live, 100 = likely spoofed

    gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)

    # Check 1: Blur detection (Laplacian variance)
    laplacian_var = cv2.Laplacian(gray, cv2.CV_64F).var()
    if laplacian_var < 50:
        flags.append(
            f"⚠ Low image sharpness detected (variance: {laplacian_var:.1f}) "
            f"— may indicate a photo of a photo or screen capture"
        )
        score += 30

    # Check 2: Colour distribution analysis
    # Printed/screen photos often have compressed colour range
    b, g, r = cv2.split(image)
    colour_range = max(
        b.max() - b.min(),
        g.max() - g.min(),
        r.max() - r.min()
    )
    if colour_range < 100:
        flags.append(
            f"⚠ Compressed colour range detected ({colour_range}) "
            f"— consistent with photo-of-screen or low-quality print"
        )
        score += 25

    # Check 3: Edge density (moire patterns from screen photos)
    edges = cv2.Canny(gray, 100, 200)
    edge_density = np.sum(edges > 0) / edges.size
    if edge_density > 0.15:
        flags.append(
            f"⚠ High edge density ({edge_density:.3f}) "
            f"— may indicate moire pattern from photographing a screen"
        )
        score += 20

    if not flags:
        flags.append("✓ No spoofing indicators detected in image quality")

    return {
        "liveness_score": min(score, 100),
        "findings":        flags,
        "likely_live":     score < 40
    }


# ─── Face comparison ───────────────────────────────────────────────────────

def extract_face_embedding(image_path: str):
    """Extract face embedding from an image."""
    if not FACE_MODEL_LOADED:
        return None, "Face model not loaded"

    img = cv2.imread(image_path)
    if img is None:
        return None, "Could not read image file"

    faces = FACE_APP.get(img)
    if len(faces) == 0:
        return None, "No face detected in image"
    if len(faces) > 1:
        return faces[0], f"Multiple faces detected ({len(faces)}) — using largest"

    return faces[0], None


def compare_faces(id_photo_path: str, selfie_path: str) -> dict:
    """
    Compare ID document photo against live selfie.
    Returns similarity score and verdict.
    """
    if not FACE_MODEL_LOADED:
        return {
            "layer":           "Face Verification",
            "face_score":       0,
            "findings":         ["Face verification model not available"],
            "risk_flag":        False,
            "skipped":          True
        }

    id_face, id_error = extract_face_embedding(id_photo_path)
    selfie_face, selfie_error = extract_face_embedding(selfie_path)

    if id_error and "No face" in str(id_error):
        return {
            "layer":     "Face Verification",
            "face_score": 80,
            "findings":  [f"⚠ ID photo issue: {id_error}"],
            "risk_flag": True,
            "skipped":   False
        }

    if selfie_error and "No face" in str(selfie_error):
        return {
            "layer":     "Face Verification",
            "face_score": 80,
            "findings":  [f"⚠ Selfie issue: {selfie_error}"],
            "risk_flag": True,
            "skipped":   False
        }

    # Cosine similarity between embeddings
    emb1 = id_face.embedding / np.linalg.norm(id_face.embedding)
    emb2 = selfie_face.embedding / np.linalg.norm(selfie_face.embedding)
    similarity = float(np.dot(emb1, emb2))

    # Liveness check on selfie
    selfie_img = cv2.imread(selfie_path)
    liveness   = check_liveness(selfie_img)

    findings = []
    face_score = 0

    if similarity < 0.3:
        face_score = 90
        findings.append(
            f"⚠ CRITICAL: Face similarity {similarity:.3f} — "
            f"very low match. ID photo and selfie likely show "
            f"different people"
        )
    elif similarity < 0.5:
        face_score = 60
        findings.append(
            f"⚠ Low face similarity ({similarity:.3f}) — "
            f"identity verification failed, requires manual review"
        )
    elif similarity < 0.65:
        face_score = 30
        findings.append(
            f"Moderate face similarity ({similarity:.3f}) — "
            f"borderline match, consider manual verification"
        )
    else:
        face_score = 0
        findings.append(
            f"✓ Strong face match ({similarity:.3f}) — "
            f"same person confirmed"
        )

    findings.extend(liveness["findings"])
    if not liveness["likely_live"]:
        face_score = max(face_score, liveness["liveness_score"])

    return {
        "layer":            "Face Verification",
        "face_score":       min(face_score, 100),
        "similarity_score": round(similarity, 4),
        "liveness_check":   liveness,
        "findings":         findings,
        "risk_flag":        face_score > 30,
        "skipped":          False
    }