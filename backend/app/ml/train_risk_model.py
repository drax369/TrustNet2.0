import os
import json
import numpy as np
import xgboost as xgb
from sklearn.model_selection import train_test_split
from sklearn.metrics import classification_report, roc_auc_score
import joblib

from app.layers.ela import analyze_document_ela
from app.layers.benfords import analyze_document_benfords
from app.layers.metadata_forensics import analyze_document_metadata
from app.layers.nlp_analysis import analyze_document_nlp
from app.layers.cnn_forgery import analyze_document_cnn


MODEL_DIR  = os.path.join(os.path.dirname(__file__), "models")
MODEL_PATH = os.path.join(MODEL_DIR, "xgboost_risk_model.json")
os.makedirs(MODEL_DIR, exist_ok=True)

FEATURE_NAMES = [
    "ela_score", "benfords_score", "metadata_score",
    "nlp_score", "cnn_score",
    "pages_analyzed", "warnings_found",
    "has_pan", "has_aadhaar", "is_anonymous_author",
    "recent_modification", "impossible_dates"
]


def extract_features_from_layers(layers: dict) -> list:
    """Convert layer results into a feature vector for XGBoost."""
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


def build_training_data():
    """Run all documents in the evaluation dataset through all layers
    to build a feature matrix for XGBoost training."""
    manifest_path = os.path.join(
        os.path.dirname(__file__),
        "..", "evaluation", "test_docs", "manifest.json"
    )

    if not os.path.exists(manifest_path):
        from app.evaluation.test_dataset import build_test_dataset
        build_test_dataset()

    with open(manifest_path) as f:
        dataset = json.load(f)

    X, y = [], []
    print(f"[TrustNet] Extracting features from {len(dataset)} documents...")

    for i, item in enumerate(dataset):
        path  = item["path"]
        label = item["label"]
        if not os.path.exists(path):
            continue

        try:
            layers = {
                "ela":      analyze_document_ela(path),
                "benfords": analyze_document_benfords(path),
                "metadata": analyze_document_metadata(path),
                "nlp":      analyze_document_nlp(path),
                "cnn":      analyze_document_cnn(path),
            }
            features = extract_features_from_layers(layers)
            X.append(features)
            y.append(label)
            print(f"  [{i+1:03d}/{len(dataset)}] processed")
        except Exception as e:
            print(f"  [ERR] {path}: {e}")
            continue

    return np.array(X), np.array(y)


def train_xgboost_model():
    """Train and save an XGBoost classifier for fraud risk scoring."""
    X, y = build_training_data()

    if len(X) < 10:
        print("[TrustNet] Not enough data to train. Need at least 10 documents.")
        return None

    X_train, X_test, y_train, y_test = train_test_split(
        X, y, test_size=0.25, random_state=42, stratify=y
    )

    model = xgb.XGBClassifier(
        n_estimators=100,
        max_depth=4,
        learning_rate=0.1,
        subsample=0.8,
        colsample_bytree=0.8,
        eval_metric="logloss",
        random_state=42
    )

    print("[TrustNet] Training XGBoost model...")
    model.fit(X_train, y_train)

    # Evaluate
    y_pred  = model.predict(X_test)
    y_proba = model.predict_proba(X_test)[:, 1]

    print("\n" + "="*50)
    print("XGBOOST RISK ENGINE — TRAINING RESULTS")
    print("="*50)
    print(classification_report(y_test, y_pred, target_names=["Clean", "Fraud"]))
    if len(np.unique(y_test)) > 1:
        print(f"ROC-AUC: {roc_auc_score(y_test, y_proba):.4f}")
    print("="*50)

    # Feature importance
    importance = dict(zip(FEATURE_NAMES, model.feature_importances_.tolist()))
    importance = dict(sorted(importance.items(), key=lambda x: -x[1]))
    print("\nFeature Importance:")
    for name, imp in importance.items():
        print(f"  {name}: {imp:.4f}")

    # Save model
    model.save_model(MODEL_PATH)
    joblib.dump(importance, os.path.join(MODEL_DIR, "feature_importance.pkl"))
    print(f"\n[TrustNet] Model saved to {MODEL_PATH}")

    return model


if __name__ == "__main__":
    train_xgboost_model()