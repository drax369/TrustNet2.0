import numpy as np
import shap
from sklearn.ensemble import RandomForestClassifier
from sklearn.preprocessing import StandardScaler
import warnings
warnings.filterwarnings("ignore")

# ─── Feature names ────────────────────────────────────────────────────────
FEATURE_NAMES = [
    "ela_score",
    "benfords_score",
    "metadata_score",
    "nlp_score",
    "gnn_score",
    "network_score",
    "pages_analyzed",
    "warnings_found",
    "entities_found",
    "has_pan",
    "has_aadhaar",
    "is_anonymous_author",
    "recent_modification",
    "consumer_tool_used"
]


def extract_features(layers: dict, report: dict) -> np.ndarray:
    """Extract numerical features from layer results."""
    ela      = layers.get("ela",      {})
    benfords = layers.get("benfords", {})
    metadata = layers.get("metadata", {})
    nlp      = layers.get("nlp",      {})
    gnn      = layers.get("gnn",      {})

    layer_scores = report.get("layer_scores", {})
    entities     = nlp.get("entities_found", {})
    raw_meta     = metadata.get("raw_metadata", {})
    findings     = metadata.get("findings", [])

    features = [
        float(layer_scores.get("ela",      0)),
        float(layer_scores.get("benfords", 0)),
        float(layer_scores.get("metadata", 0)),
        float(layer_scores.get("nlp",      0)),
        float(layer_scores.get("gnn",      0)),
        0.0,  # network score placeholder
        float(ela.get("pages_analyzed", 1)),
        float(metadata.get("warnings_found", 0)),
        float(len(entities)),
        1.0 if entities.get("pan_numbers")     else 0.0,
        1.0 if entities.get("aadhaar_numbers") else 0.0,
        1.0 if "(anonymous)" in str(
            raw_meta.get("author", "")).lower()     else 0.0,
        1.0 if any("modified within" in f
                   for f in findings)               else 0.0,
        1.0 if any("consumer tool" in f.lower()
                   for f in findings)               else 0.0,
    ]
    return np.array(features).reshape(1, -1)


def generate_shap_explanation(
    layers: dict,
    report: dict
) -> dict:
    """
    Generate SHAP-based feature importance explanation.
    Uses a lightweight surrogate model trained on synthetic data.
    """
    try:
        # Build synthetic training data (in production: use real labelled data)
        np.random.seed(42)
        n = 200

        # Simulate clean documents (label 0)
        clean = np.random.normal(
            [10, 5,  15, 5,  0, 10, 1.5, 0, 0.5, 0.3, 0.3, 0.1, 0.1, 0.0],
            [5,  3,  8,  3,  2,  8, 0.5, 0, 0.5, 0.4, 0.4, 0.3, 0.3, 0.1],
            (n // 2, len(FEATURE_NAMES))
        ).clip(0, 100)

        # Simulate fraud documents (label 1)
        fraud = np.random.normal(
            [40, 75, 50, 40, 30, 55, 1.5, 2, 1.5, 0.7, 0.7, 0.8, 0.8, 0.6],
            [12, 10, 15, 15, 15, 15, 0.5, 1, 0.5, 0.4, 0.4, 0.3, 0.3, 0.4],
            (n // 2, len(FEATURE_NAMES))
        ).clip(0, 100)

        X_train = np.vstack([clean, fraud])
        y_train = np.array([0] * (n // 2) + [1] * (n // 2))

        # Train surrogate model
        clf     = RandomForestClassifier(
            n_estimators=50, random_state=42, max_depth=5
        )
        clf.fit(X_train, y_train)

        # Extract features for current document
        X_doc = extract_features(layers, report)

        # Get SHAP values
        explainer  = shap.TreeExplainer(clf)
        shap_vals  = explainer.shap_values(X_doc)

        # Handle different SHAP output formats
        if isinstance(shap_vals, list):
            sv = np.array(shap_vals[1][0], dtype=float).flatten()
        elif hasattr(shap_vals, 'values'):
            sv = np.array(shap_vals.values[0], dtype=float).flatten()
        else:
            sv = np.array(shap_vals[0], dtype=float).flatten()

        # Handle base value
        ev = explainer.expected_value
        if isinstance(ev, (list, np.ndarray)):
            base_val = float(np.array(ev).flatten()[1]
                            if len(np.array(ev).flatten()) > 1
                            else np.array(ev).flatten()[0])
        else:
            base_val = float(ev)

        # Build explanation
        feature_contributions = []
        for i, (name, val, shap_v) in enumerate(
            zip(FEATURE_NAMES, X_doc[0], sv)
        ):
            feature_contributions.append({
                "feature":      name,
                "value":        round(float(val), 2),
                "shap_value":   round(float(shap_v), 4),
                "impact":       "increases_risk" if shap_v > 0 else "decreases_risk",
                "magnitude":    abs(round(float(shap_v), 4))
            })

        # Sort by absolute SHAP value
        feature_contributions.sort(
            key=lambda x: x["magnitude"], reverse=True
        )

        # Get prediction
        pred_proba = clf.predict_proba(X_doc)[0]
        fraud_prob = round(float(pred_proba[1]), 4)

        # Top 3 risk drivers in plain English
        top_drivers = []
        for fc in feature_contributions[:3]:
            if fc["shap_value"] > 0.01:
                readable = fc["feature"].replace("_", " ").title()
                top_drivers.append(
                    f"{readable} contributing "
                    f"{fc['shap_value']*100:.1f}% to fraud probability"
                )

        return {
            "fraud_probability":      fraud_prob,
            "feature_contributions":  feature_contributions,
            "top_risk_drivers":       top_drivers,
            "explanation_method":     "SHAP TreeExplainer",
            "base_value": round(base_val, 4)
            
        }

    except Exception as e:
        return {
            "error":   str(e),
            "message": "SHAP explanation unavailable"
        }