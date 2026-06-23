import ollama
from datetime import datetime

# ─── Model configuration ──────────────────────────────────────────────────
OLLAMA_MODEL   = "llama3.2"
OLLAMA_TIMEOUT = 60   # seconds


# ─── Evidence builder ─────────────────────────────────────────────────────

def build_evidence_dict(
    filename:   str,
    report:     dict,
    layers:     dict,
    memory:     dict = None,
    cdv_result: dict = None
) -> dict:
    """Extract all evidence into a structured dictionary."""
    layer_scores = report.get("layer_scores", {})
    doc_type     = report.get("document_type", "unknown")
    score        = report.get("combined_risk_score", 0)
    flags        = report.get("prioritised_flags", [])

    # Key flags
    high_flags = [
        f["flag"] for f in flags
        if f.get("severity") in ("high", "medium")
    ]

    # Layer findings
    benfords = layers.get("benfords", {})
    metadata = layers.get("metadata", {})
    ela      = layers.get("ela",      {})
    cnn      = layers.get("cnn",      {})
    nlp      = layers.get("nlp",      {})

    # Benford details
    obs_dist   = benfords.get("observed_distribution", {})
    digit1_pct = round(float(obs_dist.get("1", 0.301)) * 100, 1)
    benfords_findings = benfords.get("findings", [])

    # Metadata details
    meta_findings = [
        f for f in metadata.get("findings", [])
        if "⚠" in f
    ]

    # NLP entities
    entities = nlp.get("entities_found", {})

    # Fraud memory
    memory_info = ""
    if memory and memory.get("risk_elevated"):
        matches = memory.get("matches", [])
        memory_info = (
            f"{memory['matches_found']} fraud memory match(es) found. "
            f"Combined weight: {memory.get('total_weight', 0)}/115. "
            f"Match types: {', '.join(m['type'] for m in matches)}."
        )

    # Cross-doc validation
    cdv_info = ""
    if cdv_result and not cdv_result.get("skipped"):
        cdv_flags = [
            f for f in cdv_result.get("findings", [])
            if "⚠" in f or "CRITICAL" in f
        ]
        if cdv_flags:
            cdv_info = " | ".join(cdv_flags[:2])

    return {
        "filename":        filename,
        "doc_type":        doc_type.replace("_", " "),
        "risk_score":      score,
        "ela_score":       layer_scores.get("ela",      0),
        "benfords_score":  layer_scores.get("benfords", 0),
        "metadata_score":  layer_scores.get("metadata", 0),
        "nlp_score":       layer_scores.get("nlp",      0),
        "cnn_score":       layer_scores.get("cnn",      0),
        "gnn_score":       layer_scores.get("gnn",      0),
        "digit1_pct":      digit1_pct,
        "benfords_detail": " | ".join(benfords_findings[:2]),
        "metadata_flags":  " | ".join(meta_findings[:3]),
        "high_flags":      " | ".join(high_flags[:5]),
        "entities":        str(entities),
        "memory_info":     memory_info,
        "cdv_info":        cdv_info,
        "pages":           ela.get("pages_analyzed", 1),
    }


# ─── Prompt builder ───────────────────────────────────────────────────────

def build_investigation_prompt(evidence: dict) -> str:
    """
    Build a structured prompt for Llama to generate
    an intelligent fraud investigation report.
    """
    score = evidence["risk_score"]
    verdict = (
        "HIGH RISK — likely fraud"        if score >= 60 else
        "SUSPICIOUS — needs investigation" if score >= 30 else
        "CLEAN — no significant fraud indicators"
    )

    prompt = f"""You are TrustNet, an AI fraud investigator for an Indian bank. 
You have just analysed a financial document and must write a professional fraud investigation report.

DOCUMENT DETAILS:
- Filename: {evidence['filename']}
- Document Type: {evidence['doc_type']}
- Overall Risk Score: {evidence['risk_score']}/100
- Verdict: {verdict}

DETECTION LAYER SCORES (0-100, higher = more suspicious):
- Pixel Forensics (ELA): {evidence['ela_score']}/100
- Financial Figure Analysis (Benford's Law): {evidence['benfords_score']}/100
- Document Metadata: {evidence['metadata_score']}/100
- Semantic Text Analysis (NLP): {evidence['nlp_score']}/100
- CNN Visual Forgery: {evidence['cnn_score']}/100
- Cross-Document GNN: {evidence['gnn_score']}/100

KEY FINDINGS FROM DETECTION LAYERS:
{evidence['high_flags'] if evidence['high_flags'] else 'No high-severity flags'}

BENFORD'S LAW ANALYSIS:
{evidence['benfords_detail'] if evidence['benfords_detail'] else 'Insufficient data'}
Digit 1 frequency: {evidence['digit1_pct']}% (natural expectation: 30.1%)

METADATA FINDINGS:
{evidence['metadata_flags'] if evidence['metadata_flags'] else 'No metadata anomalies'}

FRAUD MEMORY DATABASE:
{evidence['memory_info'] if evidence['memory_info'] else 'No matches in fraud memory'}

CROSS-DOCUMENT VALIDATION:
{evidence['cdv_info'] if evidence['cdv_info'] else 'Single document — cross-validation not performed'}

ENTITIES FOUND IN DOCUMENT:
{evidence['entities']}

INSTRUCTIONS:
Write a professional fraud investigation report with these sections:
1. FRAUD ASSESSMENT - What type of fraud is this? What is your confidence level?
2. EVIDENCE ANALYSIS - Explain what each significant finding means in plain English for a bank officer
3. FRAUD PATTERN - Describe the likely fraud scenario (how the fraud was committed)
4. RISK FACTORS - List the 3 most critical risk factors
5. RECOMMENDED ACTION - Specific steps the bank officer should take

Be direct, specific, and professional. Reference the actual scores and findings.
Do not repeat the raw numbers — interpret what they mean.
Write in plain English that a non-technical bank officer can understand.
Maximum 400 words."""

    return prompt


# ─── Fallback template ────────────────────────────────────────────────────

def generate_fallback_report(evidence: dict) -> str:
    """Template-based fallback if Ollama is unavailable."""
    score = evidence["risk_score"]

    if score >= 60:
        verdict = "HIGH RISK — Immediate escalation required"
        action  = "HOLD AND ESCALATE to Fraud Investigation Unit immediately."
    elif score >= 30:
        verdict = "SUSPICIOUS — Senior review required"
        action  = "Place on hold. Senior officer review required before processing."
    else:
        verdict = "CLEAN — No significant fraud indicators"
        action  = "Application may proceed to standard credit assessment."

    return f"""TRUSTNET FRAUD INVESTIGATION REPORT (Offline Mode)
{'='*50}
Document: {evidence['filename']}
Risk Score: {score}/100 — {verdict}

KEY FINDINGS:
{evidence['high_flags'] or 'No high-severity flags detected'}

METADATA ANOMALIES:
{evidence['metadata_flags'] or 'None detected'}

FRAUD MEMORY:
{evidence['memory_info'] or 'No matches in fraud memory database'}

RECOMMENDED ACTION:
{action}

Note: Full AI analysis unavailable — Ollama not running.
Start Ollama to enable intelligent investigation reports.
{'='*50}"""


# ─── Main entry point ─────────────────────────────────────────────────────

def generate_investigation_narrative(
    filename:    str,
    report:      dict,
    layers:      dict,
    memory:      dict = None,
    cdv_result:  dict = None
) -> dict:
    """
    Generate an AI-powered fraud investigation report using
    Llama 3.2 running locally via Ollama. Fully offline.
    Falls back to template if Ollama unavailable.
    """
    evidence = build_evidence_dict(
        filename, report, layers, memory, cdv_result
    )

    # Try Ollama first
    ollama_available = False
    narrative        = ""

    try:
        prompt   = build_investigation_prompt(evidence)
        response = ollama.chat(
            model    = OLLAMA_MODEL,
            messages = [
                {
                    "role":    "system",
                    "content": (
                        "You are TrustNet AI Investigator, a professional "
                        "fraud analyst for an Indian bank. You write clear, "
                        "accurate, evidence-based investigation reports. "
                        "You never hallucinate — you only report what the "
                        "detection data shows."
                    )
                },
                {
                    "role":    "user",
                    "content": prompt
                }
            ],
            options = {
                "temperature": 0.3,   # low temp = factual, consistent
                "num_predict": 600,   # max tokens
            }
        )
        narrative        = response["message"]["content"]
        ollama_available = True

    except Exception as e:
        # Ollama not running — use fallback
        narrative = generate_fallback_report(evidence)
        print(f"[TrustNet] Ollama unavailable — using fallback: {e}")

    # Determine fraud patterns from scores
    patterns = []
    scores   = evidence
    if scores["benfords_score"] > 60:
        patterns.append("Financial Figure Fabrication")
    if scores["metadata_score"] >= 90:
        patterns.append("Document Metadata Tampering")
    if scores["ela_score"] > 30 and scores["cnn_score"] > 30:
        patterns.append("Visual Document Forgery")
    if memory and memory.get("risk_elevated"):
        patterns.append("Known Fraud Identity Match")
    if scores["cdv_info"]:
        patterns.append("Cross-Document Financial Inconsistency")
    if not patterns:
        patterns.append("No Fraud Pattern Detected")

    score = evidence["risk_score"]

    # Determine recommendation severity from score AND patterns AND memory —
    # not score alone, to avoid contradicting the other two signals
    has_real_patterns = any(p != "No Fraud Pattern Detected" for p in patterns)
    memory_flagged     = bool(memory and memory.get("risk_elevated"))

    if score >= 60 or (has_real_patterns and memory_flagged):
        rec = "HOLD AND ESCALATE — Do not process. Escalate to Fraud Investigation Unit immediately."
    elif score >= 30 or has_real_patterns:
        rec = "SENIOR REVIEW REQUIRED — Place on hold pending additional verification."
    else:
        rec = "PROCEED — No significant fraud indicators. Continue standard review."

    return {
        "investigation_narrative": narrative,
        "fraud_patterns_detected": patterns,
        "pattern_count":           len(patterns),
        "executive_summary":       narrative[:300] + "..." if len(narrative) > 300 else narrative,
        "final_recommendation":    rec,
        "generated_at":            datetime.now().isoformat(),
        "model":                   f"Llama 3.2 via Ollama (offline)" if ollama_available
                                   else "TrustNet Template Engine (fallback)",
        "ai_powered":              ollama_available
    }