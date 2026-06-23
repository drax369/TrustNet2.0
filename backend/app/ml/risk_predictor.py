import os
import numpy as np
import xgboost as xgb

MODEL_PATH = os.path.join(os.path.dirname(__file__), "models", "xgboost_risk_model.json")

FEATURE_NAMES = [
    "ela_score", "benfords_score", "metadata_score",
    "nlp_score", "cnn_score",
    "pages_analyzed", "warnings_found",
    "has_pan", "has_aadhaar", "is_anonymous_author",
    "recent_modification", "impossible_dates"
]

_model = None
_model_loaded = False


def load_model():
    global _model, _model_loaded
    if _model_loaded:
        return _model

    if os.path.exists(MODEL_PATH):
        try:
            _model = xgb.XGBClassifier()
            _model.load_model(MODEL_PATH)
            _model_loaded = True
            print("[TrustNet] XGBoost risk model loaded ✓")
        except Exception as e:
            print(f"[TrustNet] XGBoost model load failed: {e}")
            _model = None
    else:
        print("[TrustNet] XGBoost model not found — run training first")
        _model = None

    return _model


def extract_features_from_layers(layers: dict) -> list:
    """Same feature extraction as training — must match exactly."""
    ela      = layers.get("ela",      {})
    benfords = layers.get("benfords", {})
    metadata = layers.get("metadata", {})
    nlp      = layers.get("nlp",      {})
    cnn      = layers.get("cnn",      {})

    entities  = nlp.get("entities_found", {})
    raw_meta  = metadata.get("raw_metadata", {})
    findings  = metadata.get("findings", [])

    return [
        float(ela.get("overall_ela_score", 0)),
        float(0 if benfords.get("skipped") else benfords.get("benfords_score", 0)),
        float(metadata.get("metadata_score", 0)),
        float(nlp.get("nlp_score", 0)),
        float(0 if cnn.get("skipped") else cnn.get("cnn_score", 0)),
        float(ela.get("pages_analyzed", 1)),
        float(metadata.get("warnings_found", 0)),
        1.0 if entities.get("pan_numbers")     else 0.0,
        1.0 if entities.get("aadhaar_numbers") else 0.0,
        1.0 if "anonymous" in str(raw_meta.get("author", "")).lower() else 0.0,
        1.0 if any("modified within" in f for f in findings) else 0.0,
        1.0 if any("impossible date" in f.lower() for f in findings) else 0.0,
    ]


def predict_xgboost_risk(layers: dict) -> dict:
    """
    Predict fraud probability using the trained XGBoost model.
    Returns score 0-100 and fallback flag if model unavailable.
    """
    model = load_model()

    if model is None:
        return {
            "xgb_score": None,
            "available": False,
            "message":   "XGBoost model not trained yet — using rule-based scoring"
        }

    try:
        features = np.array(extract_features_from_layers(layers)).reshape(1, -1)
        proba    = model.predict_proba(features)[0]
        fraud_proba = float(proba[1])

        return {
            "xgb_score":  round(fraud_proba * 100, 2),
            "available":  True,
            "message":    f"XGBoost model predicts {fraud_proba*100:.1f}% fraud probability"
        }
    except Exception as e:
        return {
            "xgb_score": None,
            "available": False,
            "message":   f"XGBoost prediction failed: {e}"
        }