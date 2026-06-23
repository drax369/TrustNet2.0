import json
import os
from rapidfuzz import fuzz

DB_PATH = os.path.join(
    os.path.dirname(__file__), "..", "data", "customer_database.json"
)

_db_cache = None


def load_customer_db() -> list:
    global _db_cache
    if _db_cache is None:
        with open(DB_PATH) as f:
            _db_cache = json.load(f)["customers"]
    return _db_cache


def normalise(val: str) -> str:
    return "".join(val.strip().upper().split())


def _confirmed_match(customer: dict, matched_on: str) -> dict:
    return {
        "layer": "Existing Customer Verification",
        "customer_found": True,
        "customer_id": customer["customer_id"],
        "matched_on": matched_on,
        "verification_score": 0,
        "severity_bucket": None,
        "findings": [
            f"✓ Existing customer confirmed: {customer['customer_id']} "
            f"({customer['full_name']}, {customer['branch']}). "
            f"Proceeding to face verification against stored KYC photo."
        ],
        "risk_flag": False,
        "skipped": False,
        "kyc_photo_path": customer["kyc_photo_path"],
    }


def verify_existing_customer(
    pan:              str = None,
    aadhaar:          str = None,
    declared_name:    str = None,
    declared_dob:     str = None,
    declared_address: str = None,
    document_pan:     list = None,
    document_aadhaar: list = None,
) -> dict:
    """
    Decision table:
    - PAN matches a record, but Aadhaar or Name on that SAME record
      contradicts what was submitted -> FRAUD.
    - Aadhaar matches a record, but PAN or Name on that SAME record
      contradicts what was submitted -> FRAUD.
    - PAN/Aadhaar don't match anything, but Name matches some record
      -> proceed to face verification (deferred, not a fraud flag yet).
    - All identifiers match the same record -> proceed to face verification.
    - Nothing matches anything -> NEW APPLICANT.
    """
    if not pan and not aadhaar and not declared_name:
        return {
            "layer": "Existing Customer Verification",
            "customer_found": None,
            "verification_score": 0,
            "severity_bucket": None,
            "findings": ["No PAN, Aadhaar, or name provided — cannot perform customer lookup"],
            "risk_flag": False,
            "skipped": True
        }

    customers = load_customer_db()

    customer_by_pan     = None
    customer_by_aadhaar  = None
    customer_by_name     = None

    if pan:
        for c in customers:
            if normalise(c["pan"]) == normalise(pan):
                customer_by_pan = c
                break

    if aadhaar:
        for c in customers:
            if normalise(c["aadhaar"]) == normalise(aadhaar):
                customer_by_aadhaar = c
                break

    if declared_name:
        for c in customers:
            if fuzz.ratio(declared_name.lower().strip(), c["full_name"].lower().strip()) >= 90:
                customer_by_name = c
                break

    # ── Rule 1: PAN matched a record — check Aadhaar/Name against IT ───
    if customer_by_pan:
        c = customer_by_pan
        contradictions = []
        if aadhaar and normalise(aadhaar) != normalise(c["aadhaar"]):
            contradictions.append("Aadhaar number")
        if declared_name and fuzz.ratio(declared_name.lower(), c["full_name"].lower()) < 80:
            contradictions.append("Name")

        # Also check documents printed inside uploaded files, if provided
        if document_aadhaar:
            for da in document_aadhaar:
                if normalise(da) != normalise(c["aadhaar"]):
                    contradictions.append("Aadhaar in document")
                    break

        if contradictions:
            return {
                "layer": "Existing Customer Verification",
                "customer_found": True,
                "customer_id": c["customer_id"],
                "matched_on": "PAN",
                "verification_score": 90,
                "severity_bucket": "likely_fraud",
                "findings": [
                    f"⚠ CRITICAL: PAN matches customer {c['customer_id']} "
                    f"({c['full_name']}), but submitted {' and '.join(contradictions)} "
                    f"does NOT match this customer's record. The correct PAN "
                    f"is being used with incorrect supporting details."
                ],
                "risk_flag": True,
                "skipped": False,
                "kyc_photo_path": c["kyc_photo_path"],
            }
        return _confirmed_match(c, "PAN")

    # ── Rule 2: Aadhaar matched a record — check PAN/Name against IT ──
    if customer_by_aadhaar:
        c = customer_by_aadhaar
        contradictions = []
        if pan and normalise(pan) != normalise(c["pan"]):
            contradictions.append("PAN number")
        if declared_name and fuzz.ratio(declared_name.lower(), c["full_name"].lower()) < 80:
            contradictions.append("Name")

        if document_pan:
            for dp in document_pan:
                if normalise(dp) != normalise(c["pan"]):
                    contradictions.append("PAN in document")
                    break

        if contradictions:
            return {
                "layer": "Existing Customer Verification",
                "customer_found": True,
                "customer_id": c["customer_id"],
                "matched_on": "Aadhaar",
                "verification_score": 90,
                "severity_bucket": "likely_fraud",
                "findings": [
                    f"⚠ CRITICAL: Aadhaar matches customer {c['customer_id']} "
                    f"({c['full_name']}), but submitted {' and '.join(contradictions)} "
                    f"does NOT match this customer's record. The correct Aadhaar "
                    f"is being used with incorrect supporting details."
                ],
                "risk_flag": True,
                "skipped": False,
                "kyc_photo_path": c["kyc_photo_path"],
            }
        return _confirmed_match(c, "Aadhaar")

    # ── Rule 3: Neither PAN nor Aadhaar matched, but Name did ──────────
    if customer_by_name:
        c = customer_by_name
        return {
            "layer": "Existing Customer Verification",
            "customer_found": True,
            "customer_id": c["customer_id"],
            "matched_on": "Name only",
            "verification_score": 20,
            "severity_bucket": "needs_review",
            "findings": [
                f"⚠ Name matches customer {c['customer_id']} ({c['full_name']}), "
                f"but the submitted PAN/Aadhaar do not match our records for "
                f"this customer. Proceeding to face verification — a confirmed "
                f"photo match will determine the outcome, since name alone "
                f"is not a reliable identifier."
            ],
            "risk_flag": False,
            "skipped": False,
            "kyc_photo_path": c["kyc_photo_path"],
        }

    # ── Rule 4: Nothing matched anything ───────────────────────────────
    return {
        "layer": "Existing Customer Verification",
        "customer_found": False,
        "customer_id": None,
        "verification_score": 40,
        "severity_bucket": "new_applicant",
        "findings": [
            "ℹ No existing customer record found for the submitted "
            "PAN, Aadhaar, or name. Treating as a new-to-bank applicant; "
            "standard new-customer KYC and document checks apply."
        ],
        "risk_flag": False,
        "skipped": False,
    }