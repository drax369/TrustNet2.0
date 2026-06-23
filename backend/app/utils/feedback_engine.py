import json
import os
from sqlalchemy.orm import Session
from app.db.models import AnalysisReport, FraudMemory, AuditAction
from app.db.auth import log_audit
from app.utils.encryption import hash_identifier
from datetime import datetime
import uuid


# ─── Feedback processor ───────────────────────────────────────────────────

def process_officer_feedback(
    db:        Session,
    report_id: str,
    decision:  str,
    notes:     str,
    user_id:   str
) -> dict:
    """
    Process officer feedback on an analysis report.
    - confirmed_fraud → add to fraud memory
    - false_positive  → log for threshold tuning
    """
    report = db.query(AnalysisReport).filter(
        AnalysisReport.id == report_id
    ).first()

    if not report:
        return {"error": "Report not found"}

    # Update report decision
    report.officer_decision = decision
    report.officer_notes    = notes
    report.decided_at       = datetime.utcnow()
    db.commit()

    result = {
        "report_id": report_id,
        "decision":  decision,
        "processed": True
    }

    if decision == "confirmed_fraud":
        # Extract entities from layer results for fraud memory
        memory_entries = build_fraud_memory(db, report, user_id)
        result["fraud_memory_entries"] = len(memory_entries)
        result["message"] = (
            f"Fraud confirmed. {len(memory_entries)} entities "
            f"added to fraud memory."
        )

    elif decision == "false_positive":
        result["message"] = (
            "False positive recorded. This will be used to "
            "improve detection accuracy."
        )

    # Audit log
    action = (
        AuditAction.fraud_confirmed
        if decision == "confirmed_fraud"
        else AuditAction.false_positive
    )
    log_audit(
        db,
        action    = action,
        user_id   = user_id,
        report_id = report_id,
        details   = {"decision": decision, "notes": notes}
    )

    return result


def build_fraud_memory(
    db:      Session,
    report:  AnalysisReport,
    user_id: str
) -> list:
    """
    Extract identifiers from report and store hashed
    versions in the fraud_memory table.
    """
    entries  = []
    layers   = report.layer_results or {}
    nlp_data = layers.get("nlp", {})
    entities = nlp_data.get("entities_found", {})
    net_data = report.layer_results.get("device_fingerprint", {}) if report.layer_results else {}

    # Hash all found identifiers
    identifiers = {}

    pan_numbers = entities.get("pan_numbers", [])
    if pan_numbers:
        identifiers["pan_hash"] = hash_identifier(pan_numbers[0])

    aadhaar_numbers = entities.get("aadhaar_numbers", [])
    if aadhaar_numbers:
        identifiers["aadhaar_hash"] = hash_identifier(aadhaar_numbers[0])

    if report.file_hash:
        identifiers["document_hash"] = report.file_hash

    if report.ip_address:
        identifiers["ip_hash"] = hash_identifier(report.ip_address)

    # Create fraud memory entry
    if identifiers:
        entry = FraudMemory(
            id              = str(uuid.uuid4()),
            report_id       = report.id,
            pan_hash        = identifiers.get("pan_hash"),
            aadhaar_hash    = identifiers.get("aadhaar_hash"),
            document_hash   = identifiers.get("document_hash"),
            ip_hash         = identifiers.get("ip_hash"),
            fraud_type      = "document_fraud",
            risk_score      = report.combined_risk_score,
            confirmed_by    = user_id,
            confirmed_at    = datetime.utcnow(),
            notes           = report.officer_notes
        )
        db.add(entry)
        db.commit()
        entries.append(entry)

    return entries


# ─── Fraud memory checker ─────────────────────────────────────────────────
from rapidfuzz import fuzz

# ─── Entity weights ───────────────────────────────────────────────────────
FRAUD_MEMORY_WEIGHTS = {
    "pan":          40,
    "aadhaar":      40,
    "document":     35,
    "device":       30,
    "ip":           20,
    "employer":     15,
}

def check_fraud_memory(
    db:          Session,
    pan:         str = None,
    aadhaar:     str = None,
    doc_hash:    str = None,
    ip:          str = None,
    device_fp:   str = None,
    employer:    str = None
) -> dict:
    """
    Check identifiers against fraud memory.
    Uses weighted scoring — not all matches are equal.
    PAN/Aadhaar matches are most serious (weight 40 each).
    """
    matches      = []
    total_weight = 0

    # ── Exact hash matches ────────────────────────────────────────────
    if pan:
        pan_hash = hash_identifier(pan)
        hits = db.query(FraudMemory).filter(
            FraudMemory.pan_hash == pan_hash
        ).all()
        if hits:
            weight = FRAUD_MEMORY_WEIGHTS["pan"]
            total_weight += weight
            matches.append({
                "type":       "PAN number",
                "weight":     weight,
                "report_id":  hits[0].report_id,
                "fraud_type": hits[0].fraud_type,
                "risk_score": hits[0].risk_score,
                "message":    f"PAN matches {len(hits)} confirmed fraud case(s) — weight: {weight}"
            })

    if aadhaar:
        aadh_hash = hash_identifier(aadhaar)
        hits = db.query(FraudMemory).filter(
            FraudMemory.aadhaar_hash == aadh_hash
        ).all()
        if hits:
            weight = FRAUD_MEMORY_WEIGHTS["aadhaar"]
            total_weight += weight
            matches.append({
                "type":       "Aadhaar number",
                "weight":     weight,
                "report_id":  hits[0].report_id,
                "fraud_type": hits[0].fraud_type,
                "risk_score": hits[0].risk_score,
                "message":    f"Aadhaar matches {len(hits)} confirmed fraud case(s) — weight: {weight}"
            })

    if doc_hash:
        hits = db.query(FraudMemory).filter(
            FraudMemory.document_hash == doc_hash
        ).all()
        if hits:
            weight = FRAUD_MEMORY_WEIGHTS["document"]
            total_weight += weight
            matches.append({
                "type":       "Document hash",
                "weight":     weight,
                "report_id":  hits[0].report_id,
                "fraud_type": hits[0].fraud_type,
                "risk_score": hits[0].risk_score,
                "message":    f"Exact copy of confirmed fraud document — weight: {weight}"
            })

    if ip:
        ip_hash = hash_identifier(ip)
        hits = db.query(FraudMemory).filter(
            FraudMemory.ip_hash == ip_hash
        ).all()
        if hits:
            weight = FRAUD_MEMORY_WEIGHTS["ip"]
            total_weight += weight
            matches.append({
                "type":    "IP address",
                "weight":  weight,
                "count":   len(hits),
                "message": f"IP linked to {len(hits)} fraud case(s) — weight: {weight}"
            })

    if device_fp:
        device_hash = hash_identifier(device_fp)
        hits = db.query(FraudMemory).filter(
            FraudMemory.device_fingerprint == device_hash
        ).all()
        if hits:
            weight = FRAUD_MEMORY_WEIGHTS["device"]
            total_weight += weight
            matches.append({
                "type":    "Device fingerprint",
                "weight":  weight,
                "count":   len(hits),
                "message": f"Device linked to {len(hits)} fraud case(s) — weight: {weight}"
            })

    # ── Fuzzy employer matching ───────────────────────────────────────
    if employer and employer.strip():
        all_memory = db.query(FraudMemory).filter(
            FraudMemory.notes.isnot(None)
        ).all()

        for entry in all_memory:
            if not entry.notes:
                continue
            # Extract employer from notes if stored
            if "employer:" in entry.notes.lower():
                stored_employer = entry.notes.split("employer:")[-1].strip()
                similarity = fuzz.ratio(
                    employer.lower(),
                    stored_employer.lower()
                )
                if similarity >= 80:
                    weight = FRAUD_MEMORY_WEIGHTS["employer"]
                    total_weight += weight
                    matches.append({
                        "type":       "Employer name (fuzzy)",
                        "weight":     weight,
                        "similarity": similarity,
                        "matched":    stored_employer,
                        "message":    f"Employer '{employer}' matches fraud case employer "
                                      f"'{stored_employer}' ({similarity}% similarity) — weight: {weight}"
                    })
                    break

    # ── Compute weighted confidence score ─────────────────────────────
    # Normalise to 0-100 scale
    # Max possible weight = PAN(40) + Aadhaar(40) + Doc(35) = 115
    max_possible  = 115
    memory_score  = min(100, round(total_weight / max_possible * 100, 2))
    risk_elevated = total_weight > 0

    # Risk boost is now proportional to weighted score
    if total_weight >= 75:
        risk_boost = 40      # PAN + Aadhaar match = very serious
    elif total_weight >= 40:
        risk_boost = 30      # Single critical match
    elif total_weight >= 20:
        risk_boost = 20      # Moderate match
    else:
        risk_boost = 10      # Low-weight match (IP only)

    return {
        "matches_found":  len(matches),
        "matches":        matches,
        "total_weight":   total_weight,
        "memory_score":   memory_score,
        "risk_boost":     risk_boost,
        "risk_elevated":  risk_elevated
    }

# ─── Feedback statistics ──────────────────────────────────────────────────

def get_feedback_stats(db: Session) -> dict:
    """Get overall feedback statistics for the metrics dashboard."""
    from sqlalchemy import func
    from app.db.models import AnalysisReport

    total     = db.query(AnalysisReport).count()
    confirmed = db.query(AnalysisReport).filter(
        AnalysisReport.officer_decision == "confirmed_fraud"
    ).count()
    false_pos = db.query(AnalysisReport).filter(
        AnalysisReport.officer_decision == "false_positive"
    ).count()
    pending   = db.query(AnalysisReport).filter(
        AnalysisReport.officer_decision == "pending"
    ).count()

    fraud_memory_count = db.query(FraudMemory).count()

    fp_rate = round(false_pos / total, 4) if total > 0 else 0
    detection_rate = round(confirmed / total, 4) if total > 0 else 0

    return {
        "total_analyses":      total,
        "confirmed_fraud":     confirmed,
        "false_positives":     false_pos,
        "pending_review":      pending,
        "fraud_memory_entries": fraud_memory_count,
        "false_positive_rate": fp_rate,
        "detection_rate":      detection_rate
    }