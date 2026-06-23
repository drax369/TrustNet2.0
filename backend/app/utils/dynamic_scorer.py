# ─── Document-type-aware scoring weights ──────────────────────────────────
#
# Each document type has a custom weight profile.
# Weights must sum to 1.0 for each type.
# ─────────────────────────────────────────────────────────────────────────

DOCUMENT_TYPE_WEIGHTS = {

    "salary_slip": {
        "ela":      0.10,
        "benfords": 0.35,   # Salary figures — Benford's most important
        "metadata": 0.15,
        "nlp":      0.15,
        "gnn":      0.10,
        "cnn":      0.15,
    },

    "bank_statement": {
        "ela":      0.10,
        "benfords": 0.35,   # Transaction amounts — Benford's most important
        "metadata": 0.15,
        "nlp":      0.10,
        "gnn":      0.10,
        "cnn":      0.20,
    },

    "land_record": {
        "ela":      0.15,
        "benfords": 0.10,
        "metadata": 0.35,   # Land records — metadata most important
        "nlp":      0.15,
        "gnn":      0.10,
        "cnn":      0.15,
    },

    "legal_document": {
        "ela":      0.10,
        "benfords": 0.10,
        "metadata": 0.20,
        "nlp":      0.30,   # Legal docs — semantic consistency most important
        "gnn":      0.15,
        "cnn":      0.15,
    },

    "income_tax": {
        "ela":      0.10,
        "benfords": 0.30,   # Tax figures — Benford's important
        "metadata": 0.20,
        "nlp":      0.15,
        "gnn":      0.10,
        "cnn":      0.15,
    },

    "unknown": {
        "ela":      0.15,
        "benfords": 0.20,
        "metadata": 0.15,
        "nlp":      0.10,
        "gnn":      0.15,
        "cnn":      0.25,   # Unknown — CNN gets highest weight
    }
}

# Mapping from NLP classifier output to weight profile keys
NLP_TO_WEIGHT_MAP = {
    "salary_slip":    "salary_slip",
    "bank_statement": "bank_statement",
    "land_record":    "land_record",
    "legal_document": "legal_document",
    "income_tax":     "income_tax",
    "unknown":        "unknown"
}


def get_weights_for_document(doc_type: str) -> dict:
    """Return scoring weights for a given document type."""
    mapped = NLP_TO_WEIGHT_MAP.get(doc_type, "unknown")
    return DOCUMENT_TYPE_WEIGHTS.get(mapped, DOCUMENT_TYPE_WEIGHTS["unknown"])


def compute_dynamic_score(
    layer_scores: dict,
    doc_type:     str,
    skipped:      dict = None
) -> dict:
    """
    Compute weighted risk score using document-type-aware weights.
    Returns score, weights used, and per-layer contributions.

    Note: `skipped` is accepted for backward compatibility with
    callers but intentionally NOT used to redistribute weight —
    an earlier attempt to redistribute skipped-layer weight caused
    widespread false positives on clean documents in this dataset
    (Benford's Law rarely activates on short single-page synthetic
    fixtures, affecting both clean and fraud classes equally).
    Reverted to fixed weights pending a properly numeric-rich test
    dataset that would let redistribution be validated safely.
    """
    weights = get_weights_for_document(doc_type)
    total_score   = 0.0
    contributions = {}
    for layer, weight in weights.items():
        score = layer_scores.get(layer, 0)
        contribution = score * weight
        total_score += contribution
        contributions[layer] = {
            "score":        round(score, 2),
            "weight":       weight,
            "contribution": round(contribution, 2)
        }
    return {
        "dynamic_score":      round(min(total_score, 100), 2),
        "document_type":      doc_type,
        "weights_applied":    weights,
        "layer_contributions": contributions
    }