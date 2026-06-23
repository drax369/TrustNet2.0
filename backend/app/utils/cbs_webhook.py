import json
import hashlib
import hmac
import threading
from datetime import datetime
from typing import Optional

# ─── Mock CBS endpoints (simulate real bank systems) ──────────────────────
CBS_ENDPOINTS = {
    "canara_bank": {
        "webhook_url":  "http://localhost:9001/cbs/webhook",
        "secret_key":   "canara-webhook-secret-2026",
        "bank_name":    "Canara Bank",
        "system":       "Finacle CBS v11.2"
    },
    "hdfc_bank": {
        "webhook_url":  "http://localhost:9002/cbs/webhook",
        "secret_key":   "hdfc-webhook-secret-2026",
        "bank_name":    "HDFC Bank",
        "system":       "Oracle FLEXCUBE v14.5"
    },
    "sbi": {
        "webhook_url":  "http://localhost:9003/cbs/webhook",
        "secret_key":   "sbi-webhook-secret-2026",
        "bank_name":    "State Bank of India",
        "system":       "BaNCS CBS v10.3"
    },
    "default": {
        "webhook_url":  "http://localhost:9000/cbs/webhook",
        "secret_key":   "default-webhook-secret-2026",
        "bank_name":    "TrustNet Demo",
        "system":       "Demo CBS System"
    }
}

# ─── In-memory webhook log (simulates delivery receipts) ─────────────────
_webhook_log = []


def sign_payload(payload: str, secret: str) -> str:
    """
    HMAC-SHA256 signature for webhook authenticity.
    CBS verifies this signature before processing the alert.
    """
    return hmac.new(
        secret.encode(),
        payload.encode(),
        hashlib.sha256
    ).hexdigest()


def build_webhook_payload(
    report_id:   str,
    filename:    str,
    risk_score:  float,
    risk_level:  str,
    flags:       list,
    tenant_id:   str = "default",
    officer:     str = "system"
) -> dict:
    """Build the CBS webhook payload in standard banking format."""
    cbs     = CBS_ENDPOINTS.get(tenant_id, CBS_ENDPOINTS["default"])
    now     = datetime.utcnow().isoformat()

    return {
        "event_type":     "FRAUD_ALERT",
        "event_id":       f"EVT-{report_id[:8].upper()}",
        "timestamp":      now,
        "source_system":  "TrustNet AI v4.0",
        "target_system":  cbs["system"],
        "bank":           cbs["bank_name"],
        "tenant_id":      tenant_id,

        "alert": {
            "alert_id":       f"ALT-{report_id[:8].upper()}",
            "severity":       "HIGH" if risk_score >= 60 else "MEDIUM",
            "category":       "DOCUMENT_FRAUD",
            "report_id":      report_id,
            "filename":       filename,
            "risk_score":     risk_score,
            "risk_level":     risk_level,
            "detected_at":    now,
            "detected_by":    officer,
            "top_flags":      flags[:3],
            "action_required": (
                "HOLD_APPLICATION" if risk_score >= 85 else
                "ESCALATE_TO_FRAUD_TEAM" if risk_score >= 60 else
                "FLAG_FOR_REVIEW"
            )
        },

        "instructions": {
            "immediate_action": (
                "Freeze application processing immediately"
                if risk_score >= 85 else
                "Flag application for senior officer review"
            ),
            "escalation_path": [
                "Branch Fraud Officer",
                "Regional Fraud Investigation Unit",
                "Central Fraud Intelligence Unit (CFIU)"
            ],
            "regulatory_note": (
                "If fraud confirmed, file STR with FIU-IND "
                "within 7 days per RBI Master Direction on Frauds 2016"
            )
        }
    }


def fire_webhook(
    report_id:   str,
    filename:    str,
    risk_score:  float,
    risk_level:  str,
    flags:       list,
    tenant_id:   str = "default",
    officer:     str = "system"
) -> dict:
    """
    Fire a CBS webhook alert.
    In production this would POST to the real CBS endpoint.
    In simulation mode, we log it and return the delivery receipt.
    """
    cbs     = CBS_ENDPOINTS.get(tenant_id, CBS_ENDPOINTS["default"])
    payload = build_webhook_payload(
        report_id, filename, risk_score,
        risk_level, flags, tenant_id, officer
    )

    payload_str = json.dumps(payload, sort_keys=True)
    signature   = sign_payload(payload_str, cbs["secret_key"])

    # Simulate delivery (in production: requests.post(url, ...))
    delivery_result = {
        "webhook_url":    cbs["webhook_url"],
        "target_system":  cbs["system"],
        "bank":           cbs["bank_name"],
        "status":         "DELIVERED",
        "http_status":    200,
        "delivered_at":   datetime.utcnow().isoformat(),
        "payload_size":   len(payload_str),
        "signature":      f"sha256={signature[:16]}...",
        "simulation":     True,
        "note": (
            "Simulated delivery — in production this POST request "
            "would be sent to the bank's live CBS endpoint"
        )
    }

    # Log to in-memory store
    log_entry = {
        "event_id":       payload["event_id"],
        "report_id":      report_id,
        "tenant_id":      tenant_id,
        "bank":           cbs["bank_name"],
        "risk_score":     risk_score,
        "fired_at":       datetime.utcnow().isoformat(),
        "status":         "DELIVERED",
        "payload":        payload,
        "delivery":       delivery_result
    }
    _webhook_log.append(log_entry)

    return {
        "webhook_fired":   True,
        "event_id":        payload["event_id"],
        "delivery":        delivery_result,
        "payload_preview": {
            "event_type":  payload["event_type"],
            "alert_id":    payload["alert"]["alert_id"],
            "severity":    payload["alert"]["severity"],
            "action":      payload["alert"]["action_required"],
            "bank":        cbs["bank_name"]
        }
    }


def get_webhook_log() -> list:
    """Return all fired webhooks."""
    return _webhook_log


def should_fire_webhook(risk_score: float, tenant_id: str = "default") -> bool:
    """Only fire webhook for HIGH RISK documents."""
    from app.utils.tenant_manager import get_tenant
    threshold = get_tenant(tenant_id)["thresholds"]["high_risk"]
    return risk_score >= threshold