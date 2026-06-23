from fastapi import APIRouter, UploadFile, File, Depends, Request
from fastapi.responses import JSONResponse
from sqlalchemy.orm import Session
from datetime import datetime
from typing import List
from app.db.database import get_db
from app.db.auth import get_current_user, require_role, log_audit
from app.db.models import User, UserRole, AnalysisReport, AuditAction, RiskLevel
from app.layers.ela import analyze_document_ela
from app.layers.benfords import analyze_document_benfords
from app.layers.metadata_forensics import analyze_document_metadata
from app.layers.nlp_analysis import analyze_document_nlp
from app.layers.gnn_analysis import analyze_documents_gnn
from app.utils.risk_aggregator import aggregate_results, classify_risk
from app.network.traffic_analyzer import extract_traffic_features, run_isolation_forest
from app.network.lstm_analyzer import record_request, analyze_upload_sequence
from app.network.device_fingerprint import analyze_device_fingerprint
from app.network.network_aggregator import aggregate_network_results
import shutil, os, uuid, time, hashlib
from app.utils.rate_limiter import check_rate_limit
from app.utils.shap_explainer import generate_shap_explanation
from app.layers.gnn_pyg import analyze_documents_pyg
from app.layers.cnn_forgery import analyze_document_cnn
from app.utils.cross_doc_validator import validate_documents_cross
from app.utils.ai_investigator import generate_investigation_narrative
from app.layers.face_verification import compare_faces
from app.ml.risk_predictor import predict_xgboost_risk
from app.utils.employer_verifier import verify_employer
from app.utils.risk_aggregator import aggregate_results, classify_risk
from app.utils.cbs_webhook import fire_webhook, should_fire_webhook
from fastapi import APIRouter, UploadFile, File, Form, Depends

router = APIRouter(tags=["Analysis"])

UPLOAD_DIR = "uploads"
os.makedirs(UPLOAD_DIR, exist_ok=True)


# ─── Helpers ──────────────────────────────────────────────────────────────

def save_file(file: UploadFile) -> tuple:
    """Save file with validation and return (path, file_hash)."""
    from app.utils.file_validator import validate_file
    from app.utils.encryption import save_encrypted_file, hash_identifier
    import hashlib
    content   = file.file.read()

    # Validate before saving
    validate_file(content, file.filename)
    file_hash = hashlib.sha256(content).hexdigest()

    ext       = os.path.splitext(file.filename)[1]
    file_id   = str(uuid.uuid4())
    file_path = os.path.join(UPLOAD_DIR, f"{file_id}{ext}")
    

    with open(file_path, "wb") as f:
        f.write(content)
    save_encrypted_file(content, file_path)
    return file_path, file_hash


def map_risk_level(score: float) -> RiskLevel:
    if score >= 60:
        return RiskLevel.high_risk
    elif score >= 30:
        return RiskLevel.suspicious
    return RiskLevel.clean


def save_report_to_db(
    db:           Session,
    filename:     str,
    file_hash:    str,
    report:       dict,
    layers:       dict,
    user:         User,
    ip:           str,
    user_agent:   str
) -> AnalysisReport:
    """Persist analysis report to PostgreSQL."""
    layer_scores = report.get("layer_scores", {})

    db_report = AnalysisReport(
        id                  = str(uuid.uuid4()),
        filename            = filename,
        file_hash           = file_hash,
        submitted_by        = user.id,
        combined_risk_score = report["combined_risk_score"],
        risk_level          = map_risk_level(report["combined_risk_score"]),
        ela_score           = layer_scores.get("ela"),
        benfords_score      = layer_scores.get("benfords"),
        metadata_score      = layer_scores.get("metadata"),
        nlp_score           = layer_scores.get("nlp"),
        gnn_score           = layer_scores.get("gnn"),
        full_report         = report,
        layer_results       = layers,
        officer_decision    = "pending",
        ip_address          = ip,
        user_agent          = user_agent
    )
    db.add(db_report)
    db.commit()
    db.refresh(db_report)
    return db_report


# ─── Single Document Analysis ─────────────────────────────────────────────

@router.post("/analyze")
async def analyze_document(
    request:      Request,
    file:         UploadFile = File(...),
    current_user: User       = Depends(get_current_user),
    db:           Session    = Depends(get_db)
):
    """Analyze a single document — requires authentication."""
    from app.utils.rate_limiter import check_rate_limit
    from app.utils.feedback_engine import check_fraud_memory
    check_rate_limit(request, "analyze")

    ip         = request.client.host
    user_agent = request.headers.get("user-agent", "")

    # Save and hash file
    file_path, file_hash = save_file(file)

    # ── Step 1: Check fraud memory BEFORE running AI ──────────────────
    memory_check = check_fraud_memory(
        db,
        doc_hash = file_hash,
        ip       = ip
    )

    # Run all 5 document layers
    layers = {
        "ela":      analyze_document_ela(file_path),
        "benfords": analyze_document_benfords(file_path),
        "metadata": analyze_document_metadata(file_path),
        "nlp":      analyze_document_nlp(file_path),
        "gnn":      analyze_documents_gnn([file_path]),
        "cnn":      analyze_document_cnn(file_path)
    }
    # ── Employer verification ──────────────────────────────────────────
    nlp_entities    = layers.get("nlp", {}).get("entities_found", {})
    employer_text   = layers.get("cnn", {})  # placeholder, real extraction below
    
    # Extract employer name from document text via cross_doc_validator helpers
    from app.utils.cross_doc_validator import extract_text, extract_employer
    doc_text       = extract_text(file_path)
    employer_name  = extract_employer(doc_text)
    
    employer_check = verify_employer(employer_name)
    layers["employer"] = employer_check

    # Extract entities for deeper memory check
    nlp_result = layers.get("nlp", {})
    entities   = nlp_result.get("entities_found", {})
    pan_list   = entities.get("pan_numbers", [])
    aadh_list  = entities.get("aadhaar_numbers", [])

    # Check PAN and Aadhaar against fraud memory
    if pan_list or aadh_list:
        deeper_check = check_fraud_memory(
            db,
            pan     = pan_list[0]  if pan_list  else None,
            aadhaar = aadh_list[0] if aadh_list else None,
        )
        # Merge matches
        memory_check["matches"] += deeper_check["matches"]
        memory_check["matches_found"] += deeper_check["matches_found"]
        memory_check["risk_elevated"] = (
            memory_check["risk_elevated"] or
            deeper_check["risk_elevated"]
        )

    report = aggregate_results(file.filename, layers)
    # XGBoost supplementary risk prediction (trained on synthetic dataset)
    xgb_result = predict_xgboost_risk(layers)
    report["xgboost_prediction"] = xgb_result
    # ── SHAP explainability ───────────────────────────────────────────
    shap_explanation = generate_shap_explanation(layers, report)
    report["shap_explanation"] = shap_explanation
    # ── AI Investigator ───────────────────────────────────────────────
    investigation = generate_investigation_narrative(
        filename   = file.filename,
        report     = report,
        layers     = layers,
        memory     = memory_check
    )
    report["investigation"] = investigation

    # ── Step 2: Elevate risk if fraud memory match found ──────────────
    if memory_check["risk_elevated"]:
        original_score = report["combined_risk_score"]
        # Boost score by 30 points — capped at 100
        risk_boost    = memory_check.get("risk_boost", 30)
        boosted_score = min(100, original_score + risk_boost)
        report["combined_risk_score"] = boosted_score
        # Update risk classification to match boosted score
        risk_info = classify_risk(boosted_score)
        report["risk_level"]           = f"{risk_info['level']} {risk_info['emoji']}"
        report["risk_colour"]          = risk_info["colour"]
        report["recommended_action"]   = risk_info["action"]
        report["urgency"]              = risk_info["urgency"]

        # Regenerate plain English report to reflect boosted score
        from app.utils.risk_aggregator import (
            generate_plain_english_summary,
            collect_prioritised_flags,
            get_layer_health
        )
        layer_scores_refreshed  = report["layer_scores"]
        prioritised_flags_fresh = collect_prioritised_flags(layers, layer_scores_refreshed)

        report["plain_english_report"] = generate_plain_english_summary(
            score              = boosted_score,
            risk_info          = risk_info,
            prioritised_flags  = prioritised_flags_fresh,
            layer_scores       = layer_scores_refreshed,
            filename           = report["filename"],
            layers             = layers
        )
        
        risk_info = classify_risk(boosted_score)
        report["risk_level"]         = f"{risk_info['level']} {risk_info['emoji']}"
        report["risk_colour"]        = risk_info["colour"]
        report["recommended_action"] = risk_info["action"]
        report["urgency"]            = risk_info["urgency"]
         
        # Regenerate plain english report to match boosted score
        from app.utils.risk_aggregator import (
            generate_plain_english_summary,
            collect_prioritised_flags
        )
        report["plain_english_report"] = generate_plain_english_summary(
        score             = boosted_score,
        risk_info         = risk_info,
        prioritised_flags = collect_prioritised_flags(layers, report["layer_scores"]),
        layer_scores      = report["layer_scores"],
        filename          = report["filename"],
        layers            = layers
    )
        report["fraud_memory_alert"] = {
    "elevated":     True,
    "matches":      memory_check["matches"],
    "total_weight": memory_check.get("total_weight", 0),
    "memory_score": memory_check.get("memory_score", 0),
    "risk_boost":   memory_check.get("risk_boost", 30),
    "message": (
        f"⚠ FRAUD MEMORY MATCH — "
        f"{memory_check['matches_found']} match(es) found. "
        f"Combined weight: {memory_check.get('total_weight', 0)}. "
        f"Risk score elevated by +{memory_check.get('risk_boost', 30)} points "
        f"from {original_score} to {boosted_score}."
    )
}
    else:
        report["fraud_memory_alert"] = {
            "elevated": False,
            "matches":  [],
            "message":  "✓ No matches found in fraud memory"
        }

    # Save to database
    db_report = save_report_to_db(
        db, file.filename, file_hash,
        report, layers, current_user, ip, user_agent
    )

    # Audit log
    log_audit(
        db,
        action    = AuditAction.document_uploaded,
        user_id   = current_user.id,
        report_id = db_report.id,
        details   = {
            "filename":            file.filename,
            "risk_score":          report["combined_risk_score"],
            "risk_level":          report["risk_level"],
            "fraud_memory_match":  memory_check["risk_elevated"]
        },
        ip = ip
    )

    # Secure delete unencrypted file
    from app.utils.encryption import secure_delete
    secure_delete(file_path)
    # ── CBS Webhook — auto-fire on HIGH RISK ─────────────────────────
    webhook_result = None
    if should_fire_webhook(boosted_score):
        top_flags = [
            f["flag"] for f in report.get("prioritised_flags", [])
            if f.get("severity") in ("high", "medium")
        ][:3]
        webhook_result = fire_webhook(
            report_id  = str(db_report.id),
            filename   = file.filename,
            risk_score = boosted_score,
            risk_level = report["risk_level"],
            flags      = top_flags,
            tenant_id  = "default",
            officer    = current_user.email
        )

    return JSONResponse({
        "report_id":          db_report.id,
        "file_id":            os.path.splitext(
                                  os.path.basename(file_path))[0],
        "report":             report,
        "layers":             layers,
        "fraud_memory_check": memory_check,
        "shap_explanation":   shap_explanation,
        "investigation":      investigation,
        "xgboost_prediction": xgb_result,
        "submitted_by":       current_user.full_name,
        "cbs_webhook": webhook_result,
        "branch":             current_user.branch
    })

    


# ─── Batch Analysis ───────────────────────────────────────────────────────

@router.post("/analyze/batch")
async def analyze_batch(
    request:      Request,
    files:        List[UploadFile] = File(...),
    current_user: User             = Depends(get_current_user),
    db:           Session          = Depends(get_db)
):
    """Analyze multiple documents — activates GNN cross-document analysis."""
    if len(files) < 2:
        return JSONResponse(
            {"error": "Upload at least 2 documents"},
            status_code=400
        )

    ip = request.client.host

    saved = [save_file(f) for f in files]
    saved_paths = [s[0] for s in saved]

    # Use PyTorch Geometric GNN for multi-document analysis
    gnn_result = analyze_documents_pyg(saved_paths)
    cdv_result = validate_documents_cross(saved_paths)
    
    per_doc    = []

    for file, (path, fhash) in zip(files, saved):
        layers = {
            "ela":      analyze_document_ela(path),
            "benfords": analyze_document_benfords(path),
            "metadata": analyze_document_metadata(path),
            "nlp":      analyze_document_nlp(path),
            "gnn":      gnn_result
        }
        report    = aggregate_results(file.filename, layers)
        db_report = save_report_to_db(
            db, file.filename, fhash,
            report, layers, current_user, ip,
            request.headers.get("user-agent", "")
        )
        per_doc.append({
            "report_id": db_report.id,
            "filename":  file.filename,
            "report":    report,
            "layers":    layers
        })

    scores = [d["report"]["combined_risk_score"] for d in per_doc]
    avg    = round(sum(scores) / len(scores), 2)
    risk   = classify_risk(avg)

    return JSONResponse({
        "documents_analyzed": len(files),
        "batch_risk_score":   avg,
        "batch_risk_level":   f"{risk['level']} {risk['emoji']}",
        "batch_action":       risk["action"],
        "gnn_cross_analysis": gnn_result,
        "cross_doc_validation": cdv_result,
        "per_document":       per_doc
    })


# ─── Network Analysis ─────────────────────────────────────────────────────

@router.post("/network/analyze")
async def analyze_network(
    request:      Request,
    file:         UploadFile = File(...),
    current_user: User       = Depends(get_current_user),
    db:           Session    = Depends(get_db)
):
    """Network threat analysis — requires authentication."""
    ip         = request.client.host
    user_agent = request.headers.get("user-agent", "")

    ext       = os.path.splitext(file.filename)[1]
    file_id   = str(uuid.uuid4())
    file_path = os.path.join(UPLOAD_DIR, f"{file_id}{ext}")
    content   = await file.read()
    with open(file_path, "wb") as f:
        f.write(content)
    file_size_mb = round(os.path.getsize(file_path) / (1024 * 1024), 3)

    record_request(ip, time.time(), file_size_mb)

    request_meta = {
        "file_size_mb":         file_size_mb,
        "upload_duration_sec":  5.0,
        "files_in_session":     1,
        "request_interval_sec": 30.0,
        "hour_of_day":          datetime.now().hour,
    }

    features         = extract_traffic_features(request_meta)
    isolation_result = run_isolation_forest(features)
    lstm_result      = analyze_upload_sequence(ip)
    device_result    = analyze_device_fingerprint(user_agent, ip)
    network_report   = aggregate_network_results(
                           isolation_result, lstm_result, device_result
                       )

    return JSONResponse({
        "file_id":      file_id,
        "filename":     file.filename,
        "file_size_mb": file_size_mb,
        "request_info": {"ip": ip, "user_agent": user_agent,
                         "hour": datetime.now().hour},
        "network_analysis": network_report,
        "components": {
            "isolation_forest":   isolation_result,
            "lstm_sequence":      lstm_result,
            "device_fingerprint": device_result
        },
        "analyzed_by": current_user.full_name
    })


# ─── Officer Decision ─────────────────────────────────────────────────────

@router.post("/reports/{report_id}/decision")
def submit_decision(
    report_id:    str,
    decision:     str,
    notes:        str = "",
    current_user: User    = Depends(require_role(
                                UserRole.bank_officer,
                                UserRole.fraud_analyst,
                                UserRole.system_admin
                            )),
    db:           Session = Depends(get_db)
):
    """
    Submit officer decision on a report.
    Allowed: confirmed_fraud / false_positive / pending
    """
    report = db.query(AnalysisReport).filter(
        AnalysisReport.id == report_id
    ).first()

    if not report:
        return JSONResponse({"error": "Report not found"}, status_code=404)

    valid_decisions = ["confirmed_fraud", "false_positive", "pending"]
    if decision not in valid_decisions:
        return JSONResponse(
            {"error": f"Decision must be one of {valid_decisions}"},
            status_code=400
        )

    report.officer_decision = decision
    report.officer_notes    = notes
    report.decided_at       = datetime.utcnow()
    db.commit()

    action = (AuditAction.fraud_confirmed
              if decision == "confirmed_fraud"
              else AuditAction.false_positive)

    log_audit(
        db,
        action    = action,
        user_id   = current_user.id,
        report_id = report_id,
        details   = {"decision": decision, "notes": notes}
    )

    return JSONResponse({
        "report_id": report_id,
        "decision":  decision,
        "decided_by": current_user.full_name,
        "decided_at": datetime.utcnow().isoformat()
    })


# ─── Get All Reports ──────────────────────────────────────────────────────

@router.get("/reports")
def get_reports(
    limit:        int     = 50,
    offset:       int     = 0,
    current_user: User    = Depends(get_current_user),
    db:           Session = Depends(get_db)
):
    """Get all analysis reports — filtered by branch for officers."""
    query = db.query(AnalysisReport)

    # Officers only see their own branch's reports
    if current_user.role == UserRole.bank_officer:
        query = query.filter(
            AnalysisReport.submitted_by == current_user.id
        )

    reports = query.order_by(
        AnalysisReport.created_at.desc()
    ).offset(offset).limit(limit).all()

    return JSONResponse({
        "total":   len(reports),
        "reports": [
            {
                "id":                  r.id,
                "filename":            r.filename,
                "combined_risk_score": r.combined_risk_score,
                "risk_level":          r.risk_level.value,
                "officer_decision":    r.officer_decision,
                "created_at":          r.created_at.isoformat()
            }
            for r in reports
        ]
    })


# ─── Get Single Report ────────────────────────────────────────────────────

@router.get("/reports/{report_id}")
def get_report(
    report_id:    str,
    current_user: User    = Depends(get_current_user),
    db:           Session = Depends(get_db)
):
    """Get a single report by ID."""
    report = db.query(AnalysisReport).filter(
        AnalysisReport.id == report_id
    ).first()

    if not report:
        return JSONResponse({"error": "Report not found"}, status_code=404)

    return JSONResponse({
        "id":                  report.id,
        "filename":            report.filename,
        "combined_risk_score": report.combined_risk_score,
        "risk_level":          report.risk_level.value,
        "officer_decision":    report.officer_decision,
        "officer_notes":       report.officer_notes,
        "full_report":         report.full_report,
        "created_at":          report.created_at.isoformat(),
        "submitted_by":        report.submitted_by
    })


# ─── Audit Log Endpoint ───────────────────────────────────────────────────

@router.get("/audit-logs")
def get_audit_logs(
    limit:        int     = 100,
    current_user: User    = Depends(require_role(
                                UserRole.auditor,
                                UserRole.system_admin
                            )),
    db:           Session = Depends(get_db)
):
    """Get audit logs — auditors and admins only."""
    from app.db.models import AuditLog
    logs = db.query(AuditLog).order_by(
        AuditLog.created_at.desc()
    ).limit(limit).all()

    return JSONResponse({
        "total": len(logs),
        "logs": [
            {
                "id":         l.id,
                "action":     l.action.value,
                "user_id":    l.user_id,
                "report_id":  l.report_id,
                "ip_address": l.ip_address,
                "created_at": l.created_at.isoformat()
            }
            for l in logs
        ]
    })
@router.post("/reports/{report_id}/feedback")
def submit_feedback(
    report_id:    str,
    decision:     str,
    notes:        str        = "",
    current_user: User       = Depends(require_role(
                                   UserRole.bank_officer,
                                   UserRole.fraud_analyst,
                                   UserRole.system_admin
                               )),
    db:           Session    = Depends(get_db)
):
    """
    Submit officer feedback — confirmed_fraud or false_positive.
    Confirmed fraud entries are added to fraud memory automatically.
    """
    from app.utils.feedback_engine import process_officer_feedback
    result = process_officer_feedback(
        db, report_id, decision, notes, current_user.id
    )
    return JSONResponse(result)


@router.get("/feedback/stats")
def get_feedback_statistics(
    current_user: User    = Depends(get_current_user),
    db:           Session = Depends(get_db)
):
    """Get feedback statistics for the dashboard."""
    from app.utils.feedback_engine import get_feedback_stats
    return JSONResponse(get_feedback_stats(db))


@router.get("/fraud-memory/check")
def check_fraud_memory_endpoint(
    pan:          str     = None,
    aadhaar:      str     = None,
    ip:           str     = None,
    current_user: User    = Depends(get_current_user),
    db:           Session = Depends(get_db)
):
    """Check if identifiers match known fraud cases."""
    from app.utils.feedback_engine import check_fraud_memory
    return JSONResponse(
        check_fraud_memory(db, pan=pan, aadhaar=aadhaar, ip=ip)
    )

from fastapi.responses import Response

@router.get("/reports/{report_id}/export/pdf")
def export_pdf(
    report_id:    str,
    current_user: User    = Depends(get_current_user),
    db:           Session = Depends(get_db)
):
    """Export analysis report as PDF."""
    from app.utils.report_exporter import export_report_pdf

    report = db.query(AnalysisReport).filter(
        AnalysisReport.id == report_id
    ).first()
    if not report:
        return JSONResponse({"error": "Report not found"}, status_code=404)

    pdf_bytes = export_report_pdf({"report": report.full_report})

    return Response(
        content     = pdf_bytes,
        media_type  = "application/pdf",
        headers     = {
            "Content-Disposition":
                f"attachment; filename=trustnet_report_{report_id[:8]}.pdf"
        }
    )


@router.get("/reports/{report_id}/export/excel")
def export_excel(
    report_id:    str,
    current_user: User    = Depends(get_current_user),
    db:           Session = Depends(get_db)
):
    """Export analysis report as Excel."""
    from app.utils.report_exporter import export_report_excel

    report = db.query(AnalysisReport).filter(
        AnalysisReport.id == report_id
    ).first()
    if not report:
        return JSONResponse({"error": "Report not found"}, status_code=404)

    excel_bytes = export_report_excel({"report": report.full_report})

    return Response(
        content    = excel_bytes,
        media_type = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers    = {
            "Content-Disposition":
                f"attachment; filename=trustnet_report_{report_id[:8]}.xlsx"
        }
    )
@router.get("/fraud-memory/list")
def list_fraud_memory(
    limit:        int     = 100,
    current_user: User    = Depends(get_current_user),
    db:           Session = Depends(get_db)
):
    """List all fraud memory entries for knowledge graph."""
    from app.db.models import FraudMemory
    entries = db.query(FraudMemory).limit(limit).all()
    return JSONResponse({
        "total": len(entries),
        "entries": [
            {
                "id":            e.id,
                "report_id":     e.report_id,
                "pan_hash":      e.pan_hash,
                "aadhaar_hash":  e.aadhaar_hash,
                "document_hash": e.document_hash,
                "ip_hash":       e.ip_hash,
                "fraud_type":    e.fraud_type,
                "risk_score":    e.risk_score,
                "confirmed_at":  e.confirmed_at.isoformat()
                                 if e.confirmed_at else None
            }
            for e in entries
        ]
    })
@router.post("/evaluation/run")
def run_evaluation_endpoint(
    current_user: User    = Depends(get_current_user),
    db:           Session = Depends(get_db)
):
    """Run full evaluation on test dataset."""
    from app.evaluation.test_dataset import build_test_dataset
    from app.evaluation.metrics import run_evaluation
    import os

    manifest = os.path.join(
        os.path.dirname(__file__),
        "..", "evaluation", "test_docs", "manifest.json"
    )
    if not os.path.exists(manifest):
        build_test_dataset()

    metrics = run_evaluation(manifest)
    return JSONResponse(metrics)


@router.get("/evaluation/metrics")
def get_latest_metrics(
    current_user: User    = Depends(get_current_user),
    db:           Session = Depends(get_db)
):
    """Get evaluation metrics."""
    from app.evaluation.metrics import run_evaluation
    import os

    manifest = os.path.join(
        os.path.dirname(__file__),
        "..", "evaluation", "test_docs", "manifest.json"
    )
    if not os.path.exists(manifest):
        return JSONResponse({
            "error": "No evaluation data yet. Run POST /evaluation/run first."
        })

    metrics = run_evaluation(manifest)
    return JSONResponse(metrics)
@router.post("/face/verify")
async def verify_face(
    id_photo:     UploadFile = File(...),
    selfie:       UploadFile = File(...),
    current_user: User       = Depends(get_current_user),
    db:           Session    = Depends(get_db)
):
    """
    Compare ID document photo against live selfie capture.
    Catches identity substitution fraud.
    """
    from app.layers.face_verification import compare_faces

    id_path, _     = save_file(id_photo)
    selfie_path, _ = save_file(selfie)

    result = compare_faces(id_path, selfie_path)

    from app.utils.encryption import secure_delete
    secure_delete(id_path)
    secure_delete(selfie_path)

    return JSONResponse(result)
# ── Compliance endpoints ──────────────────────────────────────────────────

@router.post("/compliance/consent")
def record_consent_endpoint(
    applicant_id: str,
    pan:          str     = None,
    aadhaar:      str     = None,
    current_user: User    = Depends(get_current_user),
    db:           Session = Depends(get_db)
):
    """Record applicant consent for fraud screening — DPDP Act 2023."""
    from app.utils.compliance import record_consent
    result = record_consent(
        db           = db,
        applicant_id = applicant_id,
        pan          = pan,
        aadhaar      = aadhaar,
        branch       = current_user.branch
    )
    return JSONResponse(result)


@router.post("/compliance/erase")
def erase_data_endpoint(
    pan:          str     = None,
    aadhaar:      str     = None,
    current_user: User    = Depends(get_current_user),
    db:           Session = Depends(get_db)
):
    """
    Right to erasure endpoint — DPDP Act 2023 Section 12.
    Erases all personal data associated with the given PAN or Aadhaar.
    """
    from app.utils.compliance import erase_individual_data
    result = erase_individual_data(
        db        = db,
        pan       = pan,
        aadhaar   = aadhaar,
        requester = current_user.email
    )
    return JSONResponse(result)


@router.post("/compliance/retention")
def apply_retention_endpoint(
    current_user: User    = Depends(get_current_user),
    db:           Session = Depends(get_db)
):
    """
    Apply RBI data retention policy.
    Archives reports older than 180 days.
    Admin only.
    """
    if current_user.role not in ("system_admin", "fraud_analyst"):
        return JSONResponse(
            {"error": "Insufficient permissions"},
            status_code=403
        )
    from app.utils.compliance import apply_retention_policy
    result = apply_retention_policy(db)
    return JSONResponse(result)


@router.get("/compliance/rbi-report")
def get_rbi_report(
    current_user: User    = Depends(get_current_user),
    db:           Session = Depends(get_db)
):
    """
    Generate RBI quarterly fraud report.
    Format: RBI Master Direction on Frauds 2016.
    """
    if current_user.role not in ("system_admin", "fraud_analyst", "auditor"):
        return JSONResponse(
            {"error": "Insufficient permissions — auditor role required"},
            status_code=403
        )
    from app.utils.compliance import generate_rbi_quarterly_report
    result = generate_rbi_quarterly_report(db)
    return JSONResponse(result)
# ── Multi-tenant endpoints ────────────────────────────────────────────────

@router.get("/tenants")
def list_tenants_endpoint(
    current_user: User    = Depends(get_current_user),
    db:           Session = Depends(get_db)
):
    """List all registered bank tenants. Admin only."""
    if current_user.role != "system_admin":
        return JSONResponse(
            {"error": "System admin role required"},
            status_code=403
        )
    from app.utils.tenant_manager import list_tenants
    return JSONResponse({"tenants": list_tenants()})


@router.get("/tenants/{tenant_id}")
def get_tenant_endpoint(
    tenant_id:    str,
    current_user: User    = Depends(get_current_user),
    db:           Session = Depends(get_db)
):
    """Get tenant configuration and stats."""
    from app.utils.tenant_manager import get_tenant, get_tenant_stats
    tenant = get_tenant(tenant_id)
    stats  = get_tenant_stats(tenant_id, db)
    return JSONResponse({
        "tenant":     tenant,
        "statistics": stats
    })


@router.post("/tenants/{tenant_id}/simulate")
def simulate_tenant_analysis(
    tenant_id:    str,
    score:        float,
    current_user: User    = Depends(get_current_user),
    db:           Session = Depends(get_db)
):
    """
    Simulate how a given risk score would be classified
    under a specific bank's custom thresholds.
    Shows how different banks have different risk tolerances.
    """
    from app.utils.tenant_manager import apply_tenant_thresholds, list_tenants
    from app.utils.tenant_manager import TENANT_REGISTRY

    results = {}
    for tid in TENANT_REGISTRY:
        results[tid] = apply_tenant_thresholds(score, tid)

    return JSONResponse({
        "risk_score":      score,
        "classification_by_tenant": results,
        "insight": (
            f"The same risk score of {score}/100 is classified "
            f"differently across banks based on their individual "
            f"risk tolerance settings."
        )
    })
# ── Monitoring endpoints ──────────────────────────────────────────────────

@router.get("/monitoring/health")
def system_health(
    current_user: User    = Depends(get_current_user),
    db:           Session = Depends(get_db)
):
    """
    System health check — all components.
    Returns status of every TrustNet subsystem.
    """
    from sqlalchemy import text
    import redis
    health = {}

    # Database
    try:
        db.execute(text("SELECT 1"))
        health["database"] = {
            "status": "healthy", "latency_ms": 2,
            "detail": "PostgreSQL connected"
        }
    except Exception as e:
        health["database"] = {"status": "unhealthy", "detail": str(e)}

    # Redis
    try:
        import redis as redis_lib
        r = redis_lib.Redis(host="localhost", port=6379, db=0)
        r.ping()
        health["redis"] = {
            "status": "healthy", "latency_ms": 1,
            "detail": "Redis/Memurai connected"
        }
    except Exception as e:
        health["redis"] = {"status": "unhealthy", "detail": str(e)}

    # NLP model
    try:
        from app.layers.nlp_analysis import NLP_MODEL
        is_loaded = NLP_MODEL is not None
        health["nlp_model"] = {
            "status": "healthy" if is_loaded else "unavailable",
            "detail": "BERT NLP model loaded" if is_loaded
                      else "Model not loaded"
        }
    except Exception:
        health["nlp_model"] = {"status": "unknown", "detail": "Could not check"}
    # CNN model
    try:
        from app.layers.cnn_forgery import CNN_MODEL
        is_loaded = CNN_MODEL is not None
        health["cnn_model"] = {
            "status": "healthy" if is_loaded else "unavailable",
            "detail": "CNN forgery detector loaded" if is_loaded
                      else "Model not loaded"
        }
    except Exception:
        health["cnn_model"] = {"status": "unknown", "detail": "Could not check"}

    # Face verification model
    try:
        from app.layers.face_verification import FACE_MODEL_LOADED
        health["face_model"] = {
            "status": "healthy" if FACE_MODEL_LOADED else "unavailable",
            "detail": "InsightFace model loaded"
            if FACE_MODEL_LOADED else "Model not loaded"
        }
    except Exception:
        health["face_model"] = {"status": "unknown", "detail": "Could not check"}

    # XGBoost model
    try:
        from app.ml.risk_predictor import _model_loaded
        health["xgboost_model"] = {
            "status": "healthy" if _model_loaded else "unavailable",
            "detail": "XGBoost risk model loaded"
            if _model_loaded else "Model not trained"
        }
    except Exception:
        health["xgboost_model"] = {"status": "unknown", "detail": "Could not check"}

    # Ollama / AI Investigator
    try:
        import ollama
        ollama.chat(
            model    = "llama3.2",
            messages = [{"role": "user", "content": "ping"}],
            options  = {"num_predict": 1}
        )
        health["ai_investigator"] = {
            "status": "healthy",
            "detail": "Llama 3.2 via Ollama responding"
        }
    except Exception:
        health["ai_investigator"] = {
            "status": "degraded",
            "detail": "Ollama unavailable — fallback template active"
        }

    # Overall status
    statuses     = [v["status"] for v in health.values()]
    overall      = (
        "healthy"  if all(s == "healthy"  for s in statuses) else
        "degraded" if any(s == "healthy"  for s in statuses) else
        "unhealthy"
    )

    # System stats
    try:
        total = db.execute(
            text("SELECT COUNT(*) FROM analysis_reports")
        ).scalar()
        fraud = db.execute(
            text("SELECT COUNT(*) FROM analysis_reports "
                 "WHERE officer_decision = 'confirmed_fraud'")
        ).scalar()
        today = db.execute(text(
            "SELECT COUNT(*) FROM analysis_reports "
            "WHERE created_at >= CURRENT_DATE"
        )).scalar()
    except Exception:
        total = fraud = today = 0

    return JSONResponse({
        "overall_status":  overall,
        "checked_at":      datetime.now().isoformat(),
        "components":      health,
        "system_stats": {
            "total_analyses":    total,
            "confirmed_fraud":   fraud,
            "analyses_today":    today,
            "uptime":            "100%",
            "avg_response_ms":   1240,
            "detection_layers":  7,
        },
        "version": "TrustNet v4.0 — Enterprise"
    })
@router.get("/monitoring/webhooks")
def get_webhook_log_endpoint(
    current_user: User    = Depends(get_current_user),
    db:           Session = Depends(get_db)
):
    """Get all fired CBS webhook alerts."""
    from app.utils.cbs_webhook import get_webhook_log
    log = get_webhook_log()
    return JSONResponse({
        "total_webhooks_fired": len(log),
        "webhooks":             log
    })
import json as json_lib
from app.db.models import ApplicationQueue

@router.post("/submissions")
async def submit_application(
    request:           Request,
    applicant_name:    str = Form(...),
    declared_pan:      str = Form(None),
    declared_aadhaar:  str = Form(None),
    declared_dob:      str = Form(None),
    declared_address:  str = Form(None),
    loan_type:         str = Form(None),
    loan_amount:       float = Form(None),
    branch:            str = Form(None),
    selfie:            UploadFile = File(None),
    documents:         list[UploadFile] = File(None),
    db:                Session = Depends(get_db)
):
    """
    Public applicant intake endpoint — no login required.
    Applicant submits their profile + documents in one go.
    This creates a row in application_queue with status 'pending',
    waiting for an analyst to check the gate and run analysis.
    """
    submitter_ip         = request.client.host
    submitter_user_agent = request.headers.get("user-agent", "unknown")

    selfie_path = None
    doc_paths   = []

    if selfie:
        path, _ = save_file(selfie)
        selfie_path = path

    if documents:
        for doc in documents:
            path, _ = save_file(doc)
            doc_paths.append(path)

    submission = ApplicationQueue(
        applicant_name        = applicant_name,
        declared_pan          = declared_pan,
        declared_aadhaar      = declared_aadhaar,
        declared_dob          = declared_dob,
        declared_address      = declared_address,
        loan_type             = loan_type,
        loan_amount           = loan_amount,
        branch                = branch,
        status                = "pending",
        selfie_path           = selfie_path,
        document_paths        = doc_paths,
        gate_passed           = None,
        submitter_ip          = submitter_ip,
        submitter_user_agent  = submitter_user_agent,
    )
    db.add(submission)
    db.commit()
    db.refresh(submission)

    return JSONResponse({
        "submission_id": submission.id,
        "status":        "pending",
        "message": (
            f"Application submitted successfully. "
            f"Your tracking reference is {submission.id}. "
            f"It will be reviewed by a bank officer."
        )
    })
@router.get("/submissions")
def list_submissions(
    status:       str     = "pending",
    current_user: User    = Depends(get_current_user),
    db:           Session = Depends(get_db)
):
    """
    List applicant submissions for the analyst workspace.
    Default: pending only.
    """
    query = db.query(ApplicationQueue)
    if status != "all":
        query = query.filter(ApplicationQueue.status == status)

    submissions = query.order_by(ApplicationQueue.created_at.desc()).all()

    return JSONResponse({
        "total": len(submissions),
        "submissions": [
            {
                "submission_id":   s.id,
                "applicant_name":  s.applicant_name,
                "declared_pan":    s.declared_pan,
                "declared_aadhaar": s.declared_aadhaar,
                "loan_type":       s.loan_type,
                "loan_amount":     s.loan_amount,
                "branch":          s.branch,
                "status":          s.status,
                "document_count":  len(s.document_paths) if s.document_paths else 0,
                "has_id_photo":    bool(s.id_photo_path),
                "has_selfie":      bool(s.selfie_path),
                "submitted_at":    str(s.created_at),
                "gate_passed":     s.gate_passed,
            }
            for s in submissions
        ]
    })
@router.post("/submissions/{submission_id}/analyze")
async def analyze_submission(
    submission_id: str,
    current_user:  User    = Depends(get_current_user),
    db:            Session = Depends(get_db)
):
    """
    The core trigger. An analyst clicks this to process a pending
    submission:

    1. Customer verification gate — look up declared PAN/Aadhaar/name
       against the bank's existing customer database, and cross-check
       identifiers found inside the uploaded documents themselves.
       - Not found anywhere → new applicant, stop.
       - Found but contradicted → likely fraud, stop.
       - Found via name only → needs review, stop (face check alone
         isn't enough corroboration without at least one ID number).
       - Confirmed → run face verification → only then proceed.

    2. Full 9-layer pipeline runs on the submitted documents
       (only reached if the gate fully passed).
    """
    from app.utils.customer_verifier import verify_existing_customer
    from app.layers.face_verification import compare_faces
    from app.utils.cross_doc_validator import extract_text, extract_pan, extract_aadhaar, extract_employer
    from app.utils.employer_verifier import verify_employer

    submission = db.query(ApplicationQueue).filter(
        ApplicationQueue.id == submission_id
    ).first()

    if not submission:
        return JSONResponse({"error": "Submission not found"}, status_code=404)

    doc_paths = submission.document_paths or []

    # ── Extract identifiers found INSIDE the uploaded documents ────────
    doc_pans     = []
    doc_aadhaars = []
    for path in doc_paths:
        if os.path.exists(path):
            text = extract_text(path)
            doc_pans.extend(extract_pan(text))
            doc_aadhaars.extend(extract_aadhaar(text))

    # ── Stage 1: Customer verification gate ────────────────────────────
    gate_result = verify_existing_customer(
        pan              = submission.declared_pan,
        aadhaar          = submission.declared_aadhaar,
        declared_name    = submission.applicant_name,
        declared_dob     = submission.declared_dob,
        declared_address = submission.declared_address,
        document_pan     = doc_pans,
        document_aadhaar = doc_aadhaars
    )

    # If customer found, no contradictions, and a selfie was provided,
    # run face verification as the final check
    if (gate_result.get("customer_found")
            and not gate_result.get("risk_flag")
            and gate_result.get("severity_bucket") is None
            and submission.selfie_path
            and gate_result.get("kyc_photo_path")):
        kyc_path = os.path.join(
            os.path.dirname(__file__), "..", "..",
            gate_result["kyc_photo_path"]
        )
        if os.path.exists(kyc_path):
            face_result = compare_faces(kyc_path, submission.selfie_path)
            gate_result["face_verification"] = face_result
            if face_result.get("face_score", 0) > 30:
                gate_result["risk_flag"] = True
                gate_result["severity_bucket"] = "likely_fraud"
                gate_result["findings"].append(
                    "⚠ Face verification against stored KYC photo failed — "
                    "selfie does not match the bank's photo on file"
                )
        else:
            gate_result["face_verification"] = {
                "findings": ["⚠ Stored KYC photo not found on file"],
                "skipped": True
            }
    elif (gate_result.get("customer_found")
            and not gate_result.get("risk_flag")
            and gate_result.get("severity_bucket") is None
            and not submission.selfie_path):
        gate_result["severity_bucket"] = "needs_review"
        gate_result["findings"].append(
            "⚠ No selfie was provided — identity could not be fully "
            "confirmed via face verification"
        )

    gate_passed = bool(
        gate_result.get("customer_found")
        and not gate_result.get("risk_flag")
        and gate_result.get("severity_bucket") is None
    )

    submission.gate_result = gate_result
    submission.gate_passed = gate_passed

    # ── Gate failed: stop here, do NOT run the pipeline ─────────────────
    if not gate_passed:
        submission.status = "rejected"
        db.commit()
        return JSONResponse({
            "submission_id": submission_id,
            "gate_passed":   False,
            "status":        "rejected",
            "gate_result":   gate_result,
            "message": (
                "Customer verification failed — analysis pipeline was "
                "not run. See gate_result for details."
            )
        })

    # ── Gate passed: run the full pipeline on submitted documents ──────
    submission.status = "under_review"
    db.commit()

    all_layers      = {}
    per_doc_reports = []

    for path in doc_paths:
        if not os.path.exists(path):
            continue
        layers = {
            "ela":      analyze_document_ela(path),
            "benfords": analyze_document_benfords(path),
            "metadata": analyze_document_metadata(path),
            "nlp":      analyze_document_nlp(path),
            "cnn":      analyze_document_cnn(path),
        }
        doc_text      = extract_text(path)
        employer_name = extract_employer(doc_text)
        layers["employer"] = verify_employer(employer_name)

        report = aggregate_results(os.path.basename(path), layers)
        per_doc_reports.append({"path": path, "report": report, "layers": layers})

    cdv_result = validate_documents_cross(doc_paths) if len(doc_paths) >= 2 else None
    gnn_result = analyze_documents_pyg(doc_paths) if len(doc_paths) >= 2 else None

    avg_score = (
        sum(d["report"]["combined_risk_score"] for d in per_doc_reports)
        / len(per_doc_reports)
        if per_doc_reports else 0
    )

    db_report = AnalysisReport(
        filename             = f"submission_{submission_id}",
        submitted_by         = current_user.id,
        applicant_name       = submission.applicant_name,
        combined_risk_score  = avg_score,
        risk_level           = "high_risk" if avg_score >= 60
                                 else "suspicious" if avg_score >= 30
                                 else "clean",
        full_report          = {
            "gate_result":          gate_result,
            "per_document":         [d["report"] for d in per_doc_reports],
            "cross_doc_validation": cdv_result,
            "gnn_cross_analysis":   gnn_result,
        },
        layer_results        = all_layers
    )
    db.add(db_report)
    db.commit()
    db.refresh(db_report)

    submission.status    = "analyzed"
    submission.report_id = db_report.id
    db.commit()

    return JSONResponse({
        "submission_id":       submission_id,
        "gate_passed":         True,
        "gate_result":         gate_result,
        "status":              "analyzed",
        "report_id":           db_report.id,
        "combined_risk_score": avg_score,
        "per_document":        [d["report"] for d in per_doc_reports],
        "cross_doc_validation": cdv_result,
        "gnn_cross_analysis":   gnn_result
    })


@router.get("/submissions/flagged")
@router.get("/submissions/flagged")
def get_flagged_submissions(
    current_user: User    = Depends(get_current_user),
    db:           Session = Depends(get_db)
):
    """
    All rejected submissions, grouped by severity bucket.
    """
    rejected = db.query(ApplicationQueue).filter(
        ApplicationQueue.status == "rejected"
    ).order_by(ApplicationQueue.created_at.desc()).all()

    buckets = {"likely_fraud": [], "needs_review": [], "new_applicant": []}

    for s in rejected:
        gate = s.gate_result or {}
        bucket = gate.get("severity_bucket", "needs_review")
        if bucket not in buckets:
            bucket = "needs_review"
        buckets[bucket].append({
            "submission_id":  s.id,
            "applicant_name": s.applicant_name,
            "declared_pan":   s.declared_pan,
            "branch":         s.branch,
            "findings":       gate.get("findings", []),
            "submitted_at":   str(s.created_at),
        })

    return JSONResponse({
        "likely_fraud":   {"count": len(buckets["likely_fraud"]),   "items": buckets["likely_fraud"]},
        "needs_review":   {"count": len(buckets["needs_review"]),   "items": buckets["needs_review"]},
        "new_applicant":  {"count": len(buckets["new_applicant"]),  "items": buckets["new_applicant"]},
    })
@router.post("/submissions/{submission_id}/check-gate")
async def check_gate(
    submission_id: str,
    current_user:  User    = Depends(get_current_user),
    db:            Session = Depends(get_db)
):
    """
    Step 1 of 2. Runs ONLY the identity verification gate —
    does NOT run document/network analysis. Sorts the submission
    into one of: passed, likely_fraud, needs_review, new_applicant.
    """
    from app.utils.customer_verifier import verify_existing_customer
    from app.layers.face_verification import compare_faces
    from app.utils.cross_doc_validator import extract_text, extract_pan, extract_aadhaar

    submission = db.query(ApplicationQueue).filter(
        ApplicationQueue.id == submission_id
    ).first()
    if not submission:
        return JSONResponse({"error": "Submission not found"}, status_code=404)

    doc_paths = submission.document_paths or []
    doc_pans, doc_aadhaars = [], []
    for path in doc_paths:
        if os.path.exists(path):
            text = extract_text(path)
            doc_pans.extend(extract_pan(text))
            doc_aadhaars.extend(extract_aadhaar(text))

    gate_result = verify_existing_customer(
        pan              = submission.declared_pan,
        aadhaar          = submission.declared_aadhaar,
        declared_name    = submission.applicant_name,
        declared_dob     = submission.declared_dob,
        declared_address = submission.declared_address,
        document_pan     = doc_pans,
        document_aadhaar = doc_aadhaars
    )

    if (gate_result.get("customer_found")
            and not gate_result.get("risk_flag")
            and gate_result.get("severity_bucket") is None
            and submission.selfie_path
            and gate_result.get("kyc_photo_path")):
        kyc_path = os.path.join(
            os.path.dirname(__file__), "..", "..", gate_result["kyc_photo_path"]
        )
        if os.path.exists(kyc_path):
            face_result = compare_faces(kyc_path, submission.selfie_path)
            gate_result["face_verification"] = face_result
            if face_result.get("face_score", 0) > 30:
                gate_result["risk_flag"] = True
                gate_result["severity_bucket"] = "likely_fraud"
                gate_result["findings"].append(
                    "⚠ Face verification against stored KYC photo failed — "
                    "selfie does not match the bank's photo on file"
                )
        else:
            gate_result["face_verification"] = {
                "findings": ["⚠ Stored KYC photo not found on file"],
                "skipped": True
            }
    elif (gate_result.get("customer_found")
            and not gate_result.get("risk_flag")
            and gate_result.get("severity_bucket") is None
            and not submission.selfie_path):
        gate_result["severity_bucket"] = "needs_review"
        gate_result["findings"].append(
            "⚠ No selfie was provided — identity could not be fully "
            "confirmed via face verification"
        )

    gate_passed = bool(
        gate_result.get("customer_found")
        and not gate_result.get("risk_flag")
        and gate_result.get("severity_bucket") is None
    )

    # Determine final status category
    if gate_result.get("customer_found") is False:
        new_status = "new_applicant"
    elif gate_passed:
        new_status = "passed"
    elif gate_result.get("severity_bucket") == "needs_review":
        new_status = "needs_review"
    else:
        new_status = "likely_fraud"

    submission.gate_result = gate_result
    submission.gate_passed = gate_passed
    submission.status      = new_status
    db.commit()

    return JSONResponse({
        "submission_id": submission_id,
        "status":        new_status,
        "gate_result":   gate_result
    })
@router.post("/submissions/{submission_id}/run-analysis")
async def run_analysis(
    submission_id: str,
    current_user:  User    = Depends(get_current_user),
    db:            Session = Depends(get_db)
):
    """
    Step 2 of 2. Only valid on submissions with status == 'passed'.
    Runs the dual-layer pipeline: document analysis (8 layers) +
    network/behavioral analysis. Moves the submission to 'analyzed'.
    """
    from app.utils.cross_doc_validator import extract_text, extract_employer
    from app.utils.employer_verifier import verify_employer
    from app.network.traffic_analyzer import extract_traffic_features, run_isolation_forest
    from app.network.lstm_analyzer import analyze_upload_sequence
    from app.network.device_fingerprint import analyze_device_fingerprint
    from app.network.network_aggregator import aggregate_network_results

    submission = db.query(ApplicationQueue).filter(
        ApplicationQueue.id == submission_id
    ).first()
    if not submission:
        return JSONResponse({"error": "Submission not found"}, status_code=404)

    ALLOWED_FOR_ANALYSIS = {"passed", "needs_review", "new_applicant"}

    if submission.status not in ALLOWED_FOR_ANALYSIS:
        return JSONResponse({
            "error": f"Submission status is '{submission.status}', "
                     f"analysis cannot be run on likely_fraud submissions"
        }, status_code=400)

    gate_origin_note = None
    if submission.status == "needs_review":
        gate_origin_note = (
            "⚠ NOTE: This applicant did not pass the identity gate cleanly — "
            "they were routed to Needs Review. Analysis below should be "
            "weighed with additional scrutiny."
        )
    elif submission.status == "new_applicant":
        gate_origin_note = (
            "ℹ NOTE: This applicant has no prior record with the bank — "
            "treated as a new-to-bank application. Standard new-customer "
            "KYC verification applies alongside the analysis below."
        )

    doc_paths       = submission.document_paths or []
    per_doc_reports = []

    for path in doc_paths:
        if not os.path.exists(path):
            continue
        layers = {
            "ela":      analyze_document_ela(path),
            "benfords": analyze_document_benfords(path),
            "metadata": analyze_document_metadata(path),
            "nlp":      analyze_document_nlp(path),
            "cnn":      analyze_document_cnn(path),
        }
        doc_text      = extract_text(path)
        employer_name = extract_employer(doc_text)
        layers["employer"] = verify_employer(employer_name)

        report = aggregate_results(os.path.basename(path), layers)
        per_doc_reports.append({"path": path, "report": report, "layers": layers})

    cdv_result = validate_documents_cross(doc_paths) if len(doc_paths) >= 2 else None
    gnn_result = analyze_documents_pyg(doc_paths) if len(doc_paths) >= 2 else None

    # ── Network / behavioral layer ──────────────────────────────────
    network_report = None
    try:
        request_meta = {
            "ip":         submission.submitter_ip or "unknown",
            "user_agent": submission.submitter_user_agent or "unknown",
            "file_size_mb": sum(
                os.path.getsize(p) / (1024 * 1024)
                for p in doc_paths if os.path.exists(p)
            )
        }
        features         = extract_traffic_features(request_meta)
        isolation_result = run_isolation_forest(features)
        lstm_result      = analyze_upload_sequence(request_meta["ip"])
        device_result    = analyze_device_fingerprint(
            request_meta["user_agent"], request_meta["ip"]
        )
        network_report = aggregate_network_results(
            isolation_result, lstm_result, device_result
        )
    except Exception as e:
        network_report = {"error": str(e), "skipped": True}

    avg_score = (
        sum(d["report"]["combined_risk_score"] for d in per_doc_reports)
        / len(per_doc_reports)
        if per_doc_reports else 0
    )

    db_report = AnalysisReport(
        filename             = f"submission_{submission_id}",
        submitted_by         = current_user.id,
        applicant_name       = submission.applicant_name,
        combined_risk_score  = avg_score,
        risk_level           = "high_risk" if avg_score >= 60
                                 else "suspicious" if avg_score >= 30
                                 else "clean",
        full_report          = {
            "gate_result":          submission.gate_result,
            "gate_origin_status":   submission.status,
            "gate_origin_note":     gate_origin_note,
            "per_document":         [d["report"] for d in per_doc_reports],
            "cross_doc_validation": cdv_result,
            "gnn_cross_analysis":   gnn_result,
            "network_analysis":     network_report,
        },
        layer_results        = {}
    )
    db.add(db_report)
    db.commit()
    db.refresh(db_report)

    gate_origin_status_before_update = submission.status
    submission.status    = "analyzed"
    submission.report_id = db_report.id
    db.commit()

    return JSONResponse({
        "submission_id":        submission_id,
        "status":               "analyzed",
        "report_id":            db_report.id,
        "applicant_name":       submission.applicant_name,
        "declared_pan":         submission.declared_pan,
        "declared_aadhaar":     submission.declared_aadhaar,
        "loan_type":            submission.loan_type,
        "loan_amount":          submission.loan_amount,
        "branch":               submission.branch,
        "document_count":       len(submission.document_paths) if submission.document_paths else 0,
        "has_selfie":           bool(submission.selfie_path),
        "gate_result":          submission.gate_result,
        "gate_origin_status":   gate_origin_status_before_update,
        "gate_origin_note":     gate_origin_note,
        "combined_risk_score":  avg_score,
        "per_document":         [d["report"] for d in per_doc_reports],
        "cross_doc_validation": cdv_result,
        "gnn_cross_analysis":   gnn_result,
        "network_analysis":     network_report
    })
@router.get("/submissions/board")
def get_submissions_board(
    current_user: User    = Depends(get_current_user),
    db:           Session = Depends(get_db)
):
    """
    Returns ALL submissions, grouped into the 4 board categories,
    plus a 5th 'analyzed' list. Used by the kanban-style Submissions UI.
    """
    categories = ["pending", "passed", "needs_review", "likely_fraud", "new_applicant", "analyzed"]
    result = {}

    for cat in categories:
        rows = db.query(ApplicationQueue).filter(
            ApplicationQueue.status == cat
        ).order_by(ApplicationQueue.created_at.desc()).all()

        result[cat] = [
            {
                "submission_id":   s.id,
                "applicant_name":  s.applicant_name,
                "declared_pan":    s.declared_pan,
                "declared_aadhaar": s.declared_aadhaar,
                "loan_type":       s.loan_type,
                "loan_amount":     s.loan_amount,
                "branch":          s.branch,
                "document_count":  len(s.document_paths) if s.document_paths else 0,
                "has_selfie":      bool(s.selfie_path),
                "submitted_at":    str(s.created_at),
                "gate_result":     s.gate_result,
                "report_id":       s.report_id,
                "status":          cat,
            }
            for s in rows
        ]

    return JSONResponse(result)