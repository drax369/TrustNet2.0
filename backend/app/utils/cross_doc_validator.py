import re
import fitz
import numpy as np
from rapidfuzz import fuzz
from itertools import combinations


# ─── Text extraction ──────────────────────────────────────────────────────

def extract_text(file_path: str) -> str:
    if not file_path.lower().endswith(".pdf"):
        return ""
    doc  = fitz.open(file_path)
    text = "".join(p.get_text() for p in doc)
    doc.close()
    return text


# ─── Amount extraction ────────────────────────────────────────────────────

def extract_amounts(text: str) -> list:
    """Extract all monetary amounts from document text."""
    patterns = [
        r'(?:₹|Rs\.?)\s?([\d,]+(?:\.\d{1,2})?)',
        r'\b([\d]{1,3}(?:,[\d]{3})+(?:\.\d{1,2})?)\b',
        r'\b([\d]{4,}(?:\.\d{1,2})?)\b'
    ]
    amounts = []
    for p in patterns:
        for m in re.findall(p, text):
            try:
                val = float(m.replace(",", ""))
                if val >= 1000:  # ignore small numbers
                    amounts.append(val)
            except ValueError:
                continue
    return list(set(amounts))


def extract_salary_amount(text: str) -> float:
    """Extract salary/net pay amount from salary slip."""
    patterns = [
        r'(?:net\s*pay|net\s*salary|take\s*home|in\s*hand)'
        r'\s*[:\-]?\s*(?:₹|Rs\.?)?\s*([\d,]+(?:\.\d{1,2})?)',
        r'(?:gross\s*salary|gross\s*pay)'
        r'\s*[:\-]?\s*(?:₹|Rs\.?)?\s*([\d,]+(?:\.\d{1,2})?)',
        r'(?:basic\s*salary|basic\s*pay)'
        r'\s*[:\-]?\s*(?:₹|Rs\.?)?\s*([\d,]+(?:\.\d{1,2})?)',
    ]
    for p in patterns:
        m = re.search(p, text, re.IGNORECASE)
        if m:
            try:
                return float(m.group(1).replace(",", ""))
            except ValueError:
                continue
    # Fallback — return largest amount found
    amounts = extract_amounts(text)
    return max(amounts) if amounts else 0.0


def extract_monthly_credits(text: str) -> list:
    """Extract credit/deposit amounts from bank statement."""
    patterns = [
        r'(?:credit|deposit|cr\.?)\s*[:\-]?\s*'
        r'(?:₹|Rs\.?)?\s*([\d,]+(?:\.\d{1,2})?)',
        r'([\d,]+(?:\.\d{1,2})?)\s*(?:cr|credit)',
    ]
    credits = []
    for p in patterns:
        for m in re.findall(p, text, re.IGNORECASE):
            try:
                val = float(m.replace(",", ""))
                if val >= 1000:
                    credits.append(val)
            except ValueError:
                continue
    return credits


def extract_employer(text: str) -> str:
    """Extract employer name from document."""
    patterns = [
        r'(?:employer|company|organisation|organization|firm)'
        r'\s*[:\-]\s*([A-Za-z\s\.\&]+?)(?:\n|,|\.|PAN|Aadhaar)',
        r'([A-Z][A-Za-z\s]+(?:Pvt\.?\s*Ltd\.?|Ltd\.?|Inc\.?|LLP))',
    ]
    for p in patterns:
        m = re.search(p, text, re.IGNORECASE)
        if m:
            return m.group(1).strip()
    return ""


def extract_pan(text: str) -> list:
    return list(set(re.findall(r'\b[A-Z]{5}[0-9]{4}[A-Z]\b', text)))


def extract_aadhaar(text: str) -> list:
    return list(set(re.findall(r'\b\d{4}\s\d{4}\s\d{4}\b', text)))


def classify_doc_type(text: str) -> str:
    """Classify document type from text content."""
    text_lower = text.lower()
    scores = {
        "salary_slip":    sum(1 for k in [
            "salary", "basic pay", "hra", "net pay",
            "gross", "epf", "tds", "deduction"
        ] if k in text_lower),
        "bank_statement": sum(1 for k in [
            "balance", "credit", "debit", "transaction",
            "account", "ifsc", "statement"
        ] if k in text_lower),
        "land_record":    sum(1 for k in [
            "plot", "survey", "khata", "patta",
            "registration", "land", "property"
        ] if k in text_lower),
    }
    best = max(scores, key=scores.get)
    return best if scores[best] > 0 else "unknown"


# ─── Validation checks ────────────────────────────────────────────────────

def check_salary_vs_bank(
    salary_text: str,
    bank_text:   str
) -> list:
    """
    Compare salary slip declared amount vs
    actual bank credits — the most common fraud pattern.
    """
    flags = []

    declared_salary = extract_salary_amount(salary_text)
    bank_credits    = extract_monthly_credits(bank_text)

    if not declared_salary or not bank_credits:
        return flags

    max_credit  = max(bank_credits)
    avg_credit  = np.mean(bank_credits)

    # Salary should roughly match bank credits
    # Allow 30% tolerance for deductions
    tolerance   = 0.30
    min_expected = declared_salary * (1 - tolerance)

    if max_credit < min_expected * 0.5:
        ratio = declared_salary / max_credit if max_credit > 0 else 999
        flags.append(
            f"⚠ CRITICAL: Declared salary ₹{declared_salary:,.0f} is "
            f"{ratio:.1f}x higher than maximum bank credit "
            f"₹{max_credit:,.0f} — classic salary inflation fraud"
        )
    elif max_credit < min_expected:
        flags.append(
            f"⚠ Salary mismatch: Declared ₹{declared_salary:,.0f} "
            f"but bank shows max credit of ₹{max_credit:,.0f} "
            f"({(1 - max_credit/declared_salary)*100:.1f}% discrepancy)"
        )
    else:
        flags.append(
            f"✓ Salary-bank consistency check passed: "
            f"Declared ₹{declared_salary:,.0f} "
            f"matches bank credits ₹{max_credit:,.0f}"
        )

    return flags


def check_identity_consistency(profiles: list) -> list:
    """Check PAN and Aadhaar consistency across all documents."""
    flags = []

    all_pans     = {}
    all_aadhaar  = {}

    for p in profiles:
        for pan in p["pan"]:
            if pan not in all_pans:
                all_pans[pan] = []
            all_pans[pan].append(p["doc_type"])

        for aadh in p["aadhaar"]:
            if aadh not in all_aadhaar:
                all_aadhaar[aadh] = []
            all_aadhaar[aadh].append(p["doc_type"])

    # Multiple different PANs = suspicious
    if len(all_pans) > 1:
        flags.append(
            f"⚠ Multiple PAN numbers across documents: "
            f"{list(all_pans.keys())} — "
            f"same applicant should have one PAN"
        )

    # Multiple different Aadhaar = suspicious
    if len(all_aadhaar) > 1:
        flags.append(
            f"⚠ Multiple Aadhaar numbers across documents: "
            f"{list(all_aadhaar.keys())} — "
            f"identity mismatch detected"
        )

    if not flags:
        if all_pans or all_aadhaar:
            flags.append(
                "✓ Identity numbers consistent across all documents"
            )

    return flags


def check_employer_consistency(profiles: list) -> list:
    """
    Check employer name consistency across documents
    using fuzzy matching — catches name variations.
    """
    flags    = []
    employers = [
        p["employer"] for p in profiles
        if p["employer"]
    ]

    if len(employers) < 2:
        return flags

    for i, j in combinations(range(len(employers)), 2):
        e1 = employers[i]
        e2 = employers[j]
        similarity = fuzz.ratio(e1.lower(), e2.lower())

        if similarity < 60:
            flags.append(
                f"⚠ Employer mismatch: '{e1}' vs '{e2}' "
                f"(similarity: {similarity}%) — "
                f"different employers across documents"
            )
        elif similarity < 85:
            flags.append(
                f"⚠ Possible employer name variation: "
                f"'{e1}' vs '{e2}' (similarity: {similarity}%) — "
                f"verify if same company"
            )
        else:
            flags.append(
                f"✓ Employer name consistent: '{e1}' matches '{e2}' "
                f"({similarity}% similarity)"
            )

    return flags


def check_amount_plausibility(profiles: list) -> list:
    """Check if declared amounts are plausible across documents."""
    flags   = []
    all_max = []

    for p in profiles:
        if p["amounts"]:
            all_max.append({
                "doc":    p["doc_type"],
                "max":    max(p["amounts"]),
                "all":    p["amounts"]
            })

    if len(all_max) < 2:
        return flags

    # Check for extreme discrepancies
    values = [x["max"] for x in all_max]
    ratio  = max(values) / min(values) if min(values) > 0 else 999

    if ratio > 5:
        flags.append(
            f"⚠ Large amount discrepancy across documents: "
            f"max ₹{max(values):,.0f} vs min ₹{min(values):,.0f} "
            f"({ratio:.1f}x difference) — "
            f"figures may be inconsistent"
        )

    return flags


# ─── Main entry point ─────────────────────────────────────────────────────

def validate_documents_cross(file_paths: list) -> dict:
    """
    Main entry point — cross-validate multiple documents.
    Returns flags, scores, and per-document profiles.
    """
    if len(file_paths) < 2:
        return {
            "layer":       "Cross-Document Financial Validator",
            "cdv_score":   0,
            "findings":    [
                "Only 1 document — "
                "cross-validation requires at least 2"
            ],
            "risk_flag":   False,
            "skipped":     True
        }

    # Build profiles for each document
    profiles = []
    for path in file_paths:
        text = extract_text(path)
        profiles.append({
            "path":       path,
            "text":       text,
            "doc_type":   classify_doc_type(text),
            "employer":   extract_employer(text),
            "pan":        extract_pan(text),
            "aadhaar":    extract_aadhaar(text),
            "amounts":    extract_amounts(text),
            "salary":     extract_salary_amount(text),
            "credits":    extract_monthly_credits(text),
        })

    all_flags = []

    # ── Check 1: Salary vs bank statement ────────────────────────────
    salary_docs = [p for p in profiles
                   if p["doc_type"] == "salary_slip"]
    bank_docs   = [p for p in profiles
                   if p["doc_type"] == "bank_statement"]

    if salary_docs and bank_docs:
        for s in salary_docs:
            for b in bank_docs:
                flags = check_salary_vs_bank(s["text"], b["text"])
                all_flags.extend(flags)

    # ── Check 2: Identity consistency ────────────────────────────────
    all_flags.extend(check_identity_consistency(profiles))

    # ── Check 3: Employer consistency (fuzzy) ─────────────────────────
    all_flags.extend(check_employer_consistency(profiles))

    # ── Check 4: Amount plausibility ─────────────────────────────────
    all_flags.extend(check_amount_plausibility(profiles))

    # Score
    warning_count = sum(1 for f in all_flags if "⚠" in f)
    critical      = sum(1 for f in all_flags if "CRITICAL" in f)

    if critical > 0:
        cdv_score = 95
    elif warning_count >= 3:
        cdv_score = 80
    elif warning_count == 2:
        cdv_score = 60
    elif warning_count == 1:
        cdv_score = 35
    else:
        cdv_score = 0

    # Document summaries
    doc_summaries = []
    for p in profiles:
        doc_summaries.append({
            "doc_type":  p["doc_type"],
            "employer":  p["employer"],
            "pan":       p["pan"],
            "aadhaar":   p["aadhaar"],
            "max_amount": max(p["amounts"]) if p["amounts"] else 0,
            "salary":    p["salary"],
        })

    return {
        "layer":            "Cross-Document Financial Validator",
        "cdv_score":        cdv_score,
        "documents_checked": len(file_paths),
        "document_profiles": doc_summaries,
        "warnings_found":   warning_count,
        "critical_found":   critical,
        "findings":         all_flags,
        "risk_flag":        cdv_score > 30
    }