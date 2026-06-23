# 🛡️ TrustNet — AI-Powered Fraud Detection Platform

> An offline-first, multi-layer fraud detection system for document and identity verification, built for the **IEEE SA Cybersecurity Hackathon 2026** and **SuRaksha by Canara Bank**.

![alt text](image.png)

---

## 📌 Overview

TrustNet is a full-stack fraud detection platform that combines **8 independent detection layers**, a **genuine local LLM investigator**, **biometric identity verification**, and an **applicant-to-analyst workflow** — all running **100% offline**, with no external API calls, satisfying strict hackathon data-privacy requirements.

It is designed to catch the fraud patterns that single-document tools miss: fabricated financial figures, forged documents, identity substitution, shell-company employers, and cross-document inconsistencies — while remaining explainable enough for a bank officer to act on with confidence.

---

## ✨ Key Features

### Document Fraud Detection (8 Layers)
| Layer | What it catches |
|---|---|
| **Error Level Analysis (ELA)** | Pixel-level digital editing artifacts |
| **Benford's Law Analysis** | Fabricated/unnatural financial figures |
| **Metadata Forensics** | Impossible dates, consumer-tool editing, anonymous authorship |
| **BERT NLP Semantic Analysis** | Tense inconsistencies, semantic outliers, entity extraction |
| **GraphSAGE Cross-Document GNN** | Contradictions across multiple submitted documents |
| **CNN Visual Forgery Detection** | Sophisticated forgeries invisible to ELA |
| **Employer Verification (MCA/GST)** | Shell companies, unregistered employers |
| **Cross-Document Financial Validator** | Salary slip vs. bank statement mismatches |

![alt text](image-1.png)

![alt text](image-3.png)

### Identity Verification Gate
A 6-rule decision engine that checks submitted PAN, Aadhaar, name, and a live selfie against a bank customer database **before** any document analysis runs:

- ✅ All identifiers match → proceeds to full analysis
- 🔴 PAN/Aadhaar matches a real customer but other details contradict → flagged as likely fraud
- 🟡 Partial match (e.g. name only) → routed to manual review
- 🟢 No record found → treated as a new-to-bank applicant

Includes **live camera capture or photo upload** for the applicant-facing selfie step, and face comparison against the bank's stored KYC photo using **InsightFace**.

![alt text](image-4.png)

![alt text](image-5.png)

### AI-Powered Investigation
A genuinely AI-generated (not template-based) investigation narrative using **Llama 3.2 running locally via Ollama** — synthesizes evidence across all layers into a coherent fraud theory, entirely offline.

![alt text](image-2.png)

### Fraud Memory & Knowledge Graph
- Weighted fraud-memory matching (PAN=40, Aadhaar=40, Document=35, Device=30, IP=20, Employer=15)
- Interactive force-directed knowledge graph visualizing fraud rings across documents, identities, and IP addresses

![alt text](image-6.png)

### Enterprise Features
- **XGBoost risk model** (supplementary signal, transparently labeled as experimental)
- **RBI Master Direction + DPDP Act 2023 compliance** — consent tracking, right-to-erasure, quarterly fraud reports
- **Multi-tenant simulation** — same risk score classified differently per bank's risk policy
- **Live system monitoring** — health checks for all 7 ML components + CBS webhook simulation
- **Network/behavioral analysis** — Isolation Forest, LSTM session analysis, device fingerprinting

![alt text](image-7.png)

---

## 🏗️ Architecture

```
trustnet/
├── backend/                  FastAPI + PostgreSQL + Redis
│   ├── app/
│   │   ├── layers/           8 detection layers
│   │   ├── network/          Behavioral/network analysis
│   │   ├── ml/                XGBoost training + inference
│   │   ├── utils/             Risk aggregation, fraud memory, AI investigator,
│   │   │                      customer verification, compliance, webhooks
│   │   ├── routers/           API endpoints
│   │   ├── db/                Models, auth, database
│   │   ├── data/               Mock customer DB, MCA registry, KYC photos
│   │   └── evaluation/         Synthetic test dataset + metrics
│   └── demo_docs/              Pre-built demo documents
├── frontend/                  React + Vite + Framer Motion
│   └── src/
│       ├── pages/              Login, Analysis, Metrics, Monitoring,
│       │                       Fraud Graph, Submissions, Uploader
│       ├── components/         Reusable UI (ReportCard, LayerBreakdown, etc.)
│       └── context/            Auth context
├── start_backend.bat
├── start_frontend.bat
└── start_all.bat
```

---

## ⚙️ Tech Stack

**Backend:** FastAPI, PostgreSQL, Redis (Memurai on Windows), SQLAlchemy
**ML/AI:** PyTorch, PyTorch Geometric, BERT (Sentence Transformers), XGBoost, scikit-learn, InsightFace, Llama 3.2 (via Ollama)
**Frontend:** React, Vite, Framer Motion, Recharts, Axios
**Security:** JWT auth, AES-256 encryption, bcrypt, RBAC (4 roles)

All ML models run **fully offline** after the first download — no internet required at runtime, satisfying hackathon data-privacy rules.

---

## 🚀 Getting Started

### Prerequisites
- Python 3.11+
- Node.js 18+
- PostgreSQL
- Redis or Memurai (Windows)
- [Ollama](https://ollama.com) with `llama3.2` pulled (`ollama pull llama3.2`)

### Backend Setup

```bash
cd backend
python -m venv venv
venv\Scripts\activate          # Windows
# source venv/bin/activate     # macOS/Linux

pip install -r requirements.txt --break-system-packages
pip install bcrypt==4.0.1       # pinned version, required

# Set up the database
python -m app.db.init_db

# Start the server
uvicorn app.main:app --reload
```

Backend runs at `http://127.0.0.1:8000` — API docs at `http://127.0.0.1:8000/docs`.

### Frontend Setup

```bash
cd frontend
npm install
npm run dev
```

Frontend runs at `http://localhost:5173`.

### One-Click Startup (Windows)

```bash
start_all.bat
```

Starts both backend and frontend in separate windows automatically.

### Default Login Credentials

| Role | Email | Password |
|---|---|---|
| Bank Officer | officer@trustnet.com | Officer@123 |
| Fraud Analyst | analyst@trustnet.com | Analyst@123 |
| Auditor | auditor@trustnet.com | Auditor@123 |
| System Admin | admin@trustnet.com | Admin@123 |

### Public Applicant Form
Visit `http://localhost:5173/apply` — no login required.

---

## 🧪 Running the Evaluation Suite

```bash
curl -X POST "http://127.0.0.1:8000/evaluation/run" -H "Authorization: Bearer YOUR_TOKEN"
```

Evaluates the full pipeline against a 200-document synthetic dataset (100 clean, 100 fraud across 5 distinct fraud patterns), returning accuracy, precision, recall, F1, ROC-AUC, and a per-document confusion matrix.

> **Known limitation, documented transparently:** Benford's Law requires ≥20 numeric values to activate; short single-page synthetic test documents sometimes fall below this threshold, capping detection on 3 of 5 fraud-pattern types in this specific dataset. The system correctly catches the same patterns when given richer real-world documents (see `demo_docs/`).

---

## 📋 Demo Script

1. **Clean document** → `demo_docs/clean_salary_*.pdf` → CLEAN verdict
2. **Fabricated financial figures** → `demo_docs/fraud_salary_80k.pdf` + `fraud_bank_22k.pdf` (batch) → Cross-Document Validator catches 3.2x salary mismatch
3. **Identity substitution** → Submit via `/apply` with a real customer's PAN/Aadhaar but a different person's selfie → gate blocks before document analysis even runs
4. **Full applicant workflow** → Submit → Check Gate → Run Analysis → view in Analyzed Documents
5. **Multi-tenant comparison** → Same risk score classified differently across Canara Bank / HDFC / SBI risk policies

---

## ⚠️ Compliance & Data Handling

- All personal data handled per **DPDP Act 2023**
- Document images deleted immediately after analysis (`secure_delete`)
- PAN/Aadhaar/device identifiers stored only as **salted SHA-256 hashes**, never in plaintext
- Right-to-erasure endpoint available at `/compliance/erase`
- 180-day active retention, 8-year archive per RBI Master Direction on Frauds 2016

---

## 🙏 Acknowledgements

Built for IEEE SA Cybersecurity Hackathon 2026 and SuRaksha by Canara Bank.

---

## 📄 License

This project was built for hackathon submission purposes.
