import json
import os
import numpy as np
from sklearn.metrics import (
    precision_score, recall_score, f1_score,
    roc_auc_score, confusion_matrix,
    classification_report
)
from app.layers.ela import analyze_document_ela
from app.layers.benfords import analyze_document_benfords
from app.layers.metadata_forensics import analyze_document_metadata
from app.layers.nlp_analysis import analyze_document_nlp
from app.utils.risk_aggregator import aggregate_results

THRESHOLD = 13   # risk score above this = predicted fraud


def run_evaluation(manifest_path: str = None) -> dict:
    """
    Run full evaluation on the test dataset.
    Returns precision, recall, F1, ROC-AUC, confusion matrix.
    """
    if manifest_path is None:
        manifest_path = os.path.join(
            os.path.dirname(__file__),
            "test_docs", "manifest.json"
        )

    if not os.path.exists(manifest_path):
        return {"error": "Test dataset not found. Run build_test_dataset() first."}

    with open(manifest_path) as f:
        dataset = json.load(f)

    print(f"[TrustNet] Evaluating {len(dataset)} documents...")

    y_true   = []
    y_pred   = []
    y_scores = []
    results  = []

    for i, item in enumerate(dataset):
        path  = item["path"]
        label = item["label"]

        if not os.path.exists(path):
            continue

        try:
            # Run all layers
            layers = {
                "ela":      analyze_document_ela(path),
                "benfords": analyze_document_benfords(path),
                "metadata": analyze_document_metadata(path),
                "nlp":      analyze_document_nlp(path),
                "gnn":      {"gnn_score": 0, "skipped": True,
                             "risk_flag": False, "findings": []}
            }
            report = aggregate_results(os.path.basename(path), layers)
            score  = report["combined_risk_score"]
            pred   = 1 if score >= THRESHOLD else 0

            y_true.append(label)
            y_pred.append(pred)
            y_scores.append(score / 100.0)

            results.append({
                "file":       os.path.basename(path),
                "true_label": label,
                "predicted":  pred,
                "score":      score,
                "correct":    pred == label
            })

            status = "✓" if pred == label else "✗"
            print(f"  [{i+1:03d}] {status} Score:{score:.1f} "
                  f"True:{label} Pred:{pred} — {os.path.basename(path)}")

        except Exception as e:
            print(f"  [ERR] {path}: {e}")
            continue

    if not y_true:
        return {"error": "No documents could be evaluated"}

    y_true   = np.array(y_true)
    y_pred   = np.array(y_pred)
    y_scores = np.array(y_scores)

    # Compute metrics
    precision  = precision_score(y_true, y_pred, zero_division=0)
    recall     = recall_score(y_true, y_pred, zero_division=0)
    f1         = f1_score(y_true, y_pred, zero_division=0)
    roc_auc    = roc_auc_score(y_true, y_scores) if len(np.unique(y_true)) > 1 else 0.0
    cm         = confusion_matrix(y_true, y_pred).tolist()
    report_str = classification_report(y_true, y_pred,
                                       target_names=["Clean", "Fraud"])

    tn, fp, fn, tp = confusion_matrix(y_true, y_pred).ravel()
    fpr = fp / (fp + tn) if (fp + tn) > 0 else 0.0
    fnr = fn / (fn + tp) if (fn + tp) > 0 else 0.0
    accuracy = np.mean(y_true == y_pred)

    metrics = {
        "total_documents":   len(y_true),
        "accuracy":          round(float(accuracy), 4),
        "precision":         round(float(precision), 4),
        "recall":            round(float(recall), 4),
        "f1_score":          round(float(f1), 4),
        "roc_auc":           round(float(roc_auc), 4),
        "false_positive_rate": round(float(fpr), 4),
        "false_negative_rate": round(float(fnr), 4),
        "confusion_matrix":  cm,
        "true_positives":    int(tp),
        "true_negatives":    int(tn),
        "false_positives":   int(fp),
        "false_negatives":   int(fn),
        "threshold_used":    THRESHOLD,
        "classification_report": report_str,
        "per_document":      results
    }

    print("\n" + "="*50)
    print(f"TRUSTNET EVALUATION RESULTS")
    print("="*50)
    print(f"Documents evaluated: {len(y_true)}")
    print(f"Accuracy:            {accuracy:.1%}")
    print(f"Precision:           {precision:.1%}")
    print(f"Recall:              {recall:.1%}")
    print(f"F1 Score:            {f1:.4f}")
    print(f"ROC-AUC:             {roc_auc:.4f}")
    print(f"False Positive Rate: {fpr:.1%}")
    print(f"False Negative Rate: {fnr:.1%}")
    print(f"\nConfusion Matrix:")
    print(f"  True Negatives:  {tn}  |  False Positives: {fp}")
    print(f"  False Negatives: {fn}  |  True Positives:  {tp}")
    print("="*50)

    return metrics


if __name__ == "__main__":
    from app.evaluation.test_dataset import build_test_dataset
    build_test_dataset()
    run_evaluation()