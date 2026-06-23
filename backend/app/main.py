from fastapi import FastAPI, UploadFile, File, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from typing import List
from datetime import datetime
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
from app.db.database import engine
from app.db import models
import shutil, os, uuid, time

# ─── 1. Create DB tables ──────────────────────────────────────────────────
models.Base.metadata.create_all(bind=engine)

# ─── 2. Create app ────────────────────────────────────────────────────────
app = FastAPI(
    title="TrustNet API",
    version="2.0.0",
    description="AI-powered financial document fraud detection"
)

# ─── 3. Middleware ────────────────────────────────────────────────────────
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

# ─── 4. Routers (AFTER app is created) ───────────────────────────────────
from app.routers.auth_router import router as auth_router
from app.routers.analysis_router import router as analysis_router

app.include_router(auth_router)
app.include_router(analysis_router)

# ─── 5. Upload directory ──────────────────────────────────────────────────
UPLOAD_DIR = "uploads"
os.makedirs(UPLOAD_DIR, exist_ok=True)


# ─── Helpers ──────────────────────────────────────────────────────────────

def save_file(file: UploadFile) -> str:
    ext       = os.path.splitext(file.filename)[1]
    file_id   = str(uuid.uuid4())
    file_path = os.path.join(UPLOAD_DIR, f"{file_id}{ext}")
    with open(file_path, "wb") as buffer:
        shutil.copyfileobj(file.file, buffer)
    return file_path


def run_all_layers(file_path: str, all_paths: list = None) -> dict:
    return {
        "ela":      analyze_document_ela(file_path),
        "benfords": analyze_document_benfords(file_path),
        "metadata": analyze_document_metadata(file_path),
        "nlp":      analyze_document_nlp(file_path),
        "gnn":      analyze_documents_gnn(all_paths or [file_path])
    }


# ─── Endpoints ────────────────────────────────────────────────────────────

@app.get("/")
def root():
    return {
        "status": "TrustNet API v2.0 running ✓",
        "endpoints": {
            "single":  "POST /analyze",
            "batch":   "POST /analyze/batch",
            "network": "POST /network/analyze",
            "auth":    "POST /auth/login",
            "health":  "GET /health"
        }
    }


@app.get("/health")
def health():
    return {
        "status":  "healthy",
        "layers":  ["ELA", "Benford's Law", "Metadata Forensics",
                    "NLP Semantic Analysis", "Graph Neural Network"],
        "version": "2.0.0"
    }


@app.post("/analyze")
async def analyze_document(file: UploadFile = File(...)):
    file_path = save_file(file)
    layers    = run_all_layers(file_path)
    report    = aggregate_results(file.filename, layers)
    return JSONResponse({
        "file_id": os.path.splitext(os.path.basename(file_path))[0],
        "report":  report,
        "layers":  layers
    })


@app.post("/analyze/batch")
async def analyze_batch(files: List[UploadFile] = File(...)):
    if len(files) < 2:
        return JSONResponse(
            {"error": "Upload at least 2 documents for batch analysis"},
            status_code=400
        )
    saved_paths = [save_file(f) for f in files]
    gnn_result  = analyze_documents_gnn(saved_paths)
    per_doc = []
    for file, path in zip(files, saved_paths):
        layers = {
            "ela":      analyze_document_ela(path),
            "benfords": analyze_document_benfords(path),
            "metadata": analyze_document_metadata(path),
            "nlp":      analyze_document_nlp(path),
            "gnn":      gnn_result
        }
        report = aggregate_results(file.filename, layers)
        per_doc.append({
            "filename": file.filename,
            "report":   report,
            "layers":   layers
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
        "per_document":       per_doc
    })


@app.post("/network/analyze")
async def analyze_network(request: Request, file: UploadFile = File(...)):
    ip           = request.client.host
    user_agent   = request.headers.get("user-agent", "")
    ext          = os.path.splitext(file.filename)[1]
    file_id      = str(uuid.uuid4())
    file_path    = os.path.join(UPLOAD_DIR, f"{file_id}{ext}")
    with open(file_path, "wb") as buffer:
        shutil.copyfileobj(file.file, buffer)
    file_size_mb = round(os.path.getsize(file_path) / (1024 * 1024), 3)
    now          = time.time()
    record_request(ip, now, file_size_mb)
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
        "request_info": {
            "ip":         ip,
            "user_agent": user_agent,
            "hour":       datetime.now().hour
        },
        "network_analysis": network_report,
        "components": {
            "isolation_forest":   isolation_result,
            "lstm_sequence":      lstm_result,
            "device_fingerprint": device_result
        }
    })