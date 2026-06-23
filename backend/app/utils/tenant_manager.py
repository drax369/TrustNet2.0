import json
import os
from datetime import datetime

# ─── Tenant registry (in production this would be in PostgreSQL) ──────────
# For hackathon: file-based tenant config — no schema changes needed

TENANT_REGISTRY = {
    "canara_bank": {
        "tenant_id":      "canara_bank",
        "name":           "Canara Bank",
        "short_name":     "CB",
        "api_key":        "cb-trustnet-2026",
        "active":         True,
        "plan":           "enterprise",
        "created_at":     "2026-01-01",
        "thresholds": {
            "high_risk":    60,    # flag as HIGH RISK above this score
            "review":       35,    # flag for REVIEW above this score
            "auto_reject":  85,    # auto-reject above this score
        },
        "enabled_layers": [
            "ela", "benfords", "metadata", "nlp",
            "gnn", "cnn", "employer", "face"
        ],
        "branding": {
            "primary_colour": "#003366",
            "logo":           "canara_bank_logo",
            "report_header":  "Canara Bank — TrustNet Fraud Analysis"
        },
        "contact": {
            "fraud_team_email": "fraud@canarabank.com",
            "escalation_phone": "1800-425-0018"
        }
    },
    "hdfc_bank": {
        "tenant_id":      "hdfc_bank",
        "name":           "HDFC Bank",
        "short_name":     "HDFC",
        "api_key":        "hdfc-trustnet-2026",
        "active":         True,
        "plan":           "enterprise",
        "created_at":     "2026-01-01",
        "thresholds": {
            "high_risk":    65,
            "review":       40,
            "auto_reject":  90,
        },
        "enabled_layers": [
            "ela", "benfords", "metadata", "nlp",
            "gnn", "cnn", "employer"
        ],
        "branding": {
            "primary_colour": "#004C8F",
            "logo":           "hdfc_bank_logo",
            "report_header":  "HDFC Bank — TrustNet Fraud Analysis"
        },
        "contact": {
            "fraud_team_email": "fraud@hdfcbank.com",
            "escalation_phone": "1800-202-6161"
        }
    },
    "sbi": {
        "tenant_id":      "sbi",
        "name":           "State Bank of India",
        "short_name":     "SBI",
        "api_key":        "sbi-trustnet-2026",
        "active":         True,
        "plan":           "enterprise",
        "created_at":     "2026-01-01",
        "thresholds": {
            "high_risk":    55,    # SBI is more conservative
            "review":       30,
            "auto_reject":  80,
        },
        "enabled_layers": [
            "ela", "benfords", "metadata", "nlp",
            "gnn", "cnn", "employer", "face"
        ],
        "branding": {
            "primary_colour": "#2E4CA6",
            "logo":           "sbi_logo",
            "report_header":  "State Bank of India — TrustNet Fraud Analysis"
        },
        "contact": {
            "fraud_team_email": "fraud@sbi.co.in",
            "escalation_phone": "1800-11-2211"
        }
    },
    "default": {
        "tenant_id":      "default",
        "name":           "TrustNet Demo",
        "short_name":     "DEMO",
        "api_key":        "demo-trustnet-2026",
        "active":         True,
        "plan":           "demo",
        "created_at":     "2026-01-01",
        "thresholds": {
            "high_risk":    60,
            "review":       35,
            "auto_reject":  85,
        },
        "enabled_layers": [
            "ela", "benfords", "metadata", "nlp",
            "gnn", "cnn", "employer"
        ],
        "branding": {
            "primary_colour": "#6366f1",
            "logo":           "trustnet_logo",
            "report_header":  "TrustNet AI Fraud Detection"
        },
        "contact": {
            "fraud_team_email": "admin@trustnet.ai",
            "escalation_phone": "N/A"
        }
    }
}


def get_tenant(tenant_id: str) -> dict:
    """Get tenant config by ID. Falls back to default."""
    return TENANT_REGISTRY.get(tenant_id, TENANT_REGISTRY["default"])


def get_tenant_by_api_key(api_key: str) -> dict:
    """Get tenant config by API key."""
    for tenant in TENANT_REGISTRY.values():
        if tenant.get("api_key") == api_key:
            return tenant
    return None


def apply_tenant_thresholds(
    score:     float,
    tenant_id: str = "default"
) -> dict:
    """
    Apply tenant-specific risk thresholds.
    Different banks have different risk tolerances.
    """
    tenant     = get_tenant(tenant_id)
    thresholds = tenant["thresholds"]

    if score >= thresholds["auto_reject"]:
        level  = "HIGH RISK 🔴"
        action = "AUTO-REJECT — Score exceeds auto-rejection threshold. Do not process."
        colour = "red"
        urgency = "Immediate action required"
    elif score >= thresholds["high_risk"]:
        level  = "HIGH RISK 🔴"
        action = "HOLD AND ESCALATE — Escalate to fraud investigation team immediately."
        colour = "amber"
        urgency = "Review within 24 hours"
    elif score >= thresholds["review"]:
        level  = "SUSPICIOUS 🟡"
        action = "REVIEW — Flag for senior officer review before proceeding."
        colour = "yellow"
        urgency = "Review within 48 hours"
    else:
        level  = "CLEAN 🟢"
        action = "PROCEED — No significant anomalies detected."
        colour = "green"
        urgency = "No action required"

    return {
        "risk_level":         level,
        "recommended_action": action,
        "risk_colour":        colour,
        "urgency":            urgency,
        "tenant_id":          tenant_id,
        "tenant_name":        tenant["name"],
        "thresholds_applied": thresholds,
        "report_header":      tenant["branding"]["report_header"]
    }


def list_tenants() -> list:
    """List all registered tenants (admin only)."""
    return [
        {
            "tenant_id":  t["tenant_id"],
            "name":       t["name"],
            "plan":       t["plan"],
            "active":     t["active"],
            "created_at": t["created_at"]
        }
        for t in TENANT_REGISTRY.values()
    ]


def get_tenant_stats(tenant_id: str, db) -> dict:
    """Get usage statistics for a tenant."""
    from sqlalchemy import text
    tenant = get_tenant(tenant_id)

    try:
        # In production, reports would have tenant_id column
        # For now return system-wide stats per tenant config
        total = db.execute(
            text("SELECT COUNT(*) FROM analysis_reports")
        ).scalar()

        fraud = db.execute(
            text("SELECT COUNT(*) FROM analysis_reports "
                 "WHERE officer_decision = 'confirmed_fraud'")
        ).scalar()

        high_risk = db.execute(
            text(f"SELECT COUNT(*) FROM analysis_reports "
                 f"WHERE combined_risk_score >= "
                 f"{tenant['thresholds']['high_risk']}")
        ).scalar()

    except Exception:
        total = high_risk = fraud = 0

    return {
        "tenant_id":           tenant_id,
        "tenant_name":         tenant["name"],
        "plan":                tenant["plan"],
        "total_analyses":      total,
        "confirmed_fraud":     fraud,
        "high_risk_flagged":   high_risk,
        "thresholds":          tenant["thresholds"],
        "enabled_layers":      tenant["enabled_layers"],
        "generated_at":        datetime.utcnow().isoformat()
    }