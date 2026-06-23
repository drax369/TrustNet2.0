import json
import os
from rapidfuzz import fuzz

REGISTRY_PATH = os.path.join(
    os.path.dirname(__file__), "..", "data", "mca_registry.json"
)

_registry_cache = None


def load_registry() -> dict:
    global _registry_cache
    if _registry_cache is None:
        with open(REGISTRY_PATH) as f:
            _registry_cache = json.load(f)
    return _registry_cache


def verify_employer(employer_name: str) -> dict:
    """
    Verify an employer name against the local MCA/GST mock registry.
    Uses exact + fuzzy matching since real-world names have
    spacing/punctuation/abbreviation variations.

    In production this would call:
    - MCA Company Master Data API
    - GST Public Search API
    Both require internet, so this is an offline-equivalent simulation
    demonstrating the verification logic and decision pipeline.
    """
    if not employer_name or not employer_name.strip():
        return {
            "layer":              "Employer Verification (MCA/GST)",
            "verification_score": 0,
            "findings":           ["No employer name extracted — cannot verify"],
            "risk_flag":          False,
            "skipped":            True
        }

    registry  = load_registry()
    employer  = employer_name.strip()

    best_match     = None
    best_score     = 0
    matched_source = None

    # Check against registered (legitimate) companies
    for company in registry["registered_companies"]:
        score = fuzz.ratio(employer.lower(), company["name"].lower())
        if score > best_score:
            best_score     = score
            best_match     = company
            matched_source = "registered"

    # Check against dissolved/struck-off companies
    for company in registry["dissolved_companies"]:
        score = fuzz.ratio(employer.lower(), company["name"].lower())
        if score > best_score:
            best_score     = score
            best_match     = company
            matched_source = "dissolved"

    findings = []
    verification_score = 0

    if matched_source == "registered" and best_score >= 85:
        findings.append(
            f"✓ Employer '{employer}' matches registered company "
            f"'{best_match['name']}' ({best_score}% match) — "
            f"CIN: {best_match['cin']}, Status: {best_match['status']}"
        )
        verification_score = 0

    elif matched_source == "dissolved" and best_score >= 75:
        findings.append(
            f"⚠ CRITICAL: Employer '{employer}' matches a STRUCK OFF / "
            f"DISSOLVED company '{best_match['name']}' "
            f"({best_score}% match) — this company no longer legally exists"
        )
        verification_score = 95

    else:
        if best_score >= 50:
            findings.append(
                f"⚠ Employer '{employer}' not found in MCA/GST registry "
                f"(closest match: '{best_match['name']}' at {best_score:.1f}% — "
                f"likely coincidental string similarity, not a real match). "
                f"Could not verify company legitimacy — "
                f"may indicate a shell company or unregistered entity"
            )
        else:
            best_match = None
            findings.append(
                f"⚠ Employer '{employer}' not found in MCA/GST registry — "
                f"could not verify company legitimacy. "
                f"May indicate a shell company or unregistered entity"
            )
        verification_score = 70

    return {
        "layer":              "Employer Verification (MCA/GST)",
        "verification_score": verification_score,
        "employer_searched":  employer,
        "best_match":         best_match["name"] if best_match else None,
        "match_confidence":   best_score,
        "findings":           findings,
        "risk_flag":          verification_score > 30,
        "skipped":            False
    }