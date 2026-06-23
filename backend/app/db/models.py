from sqlalchemy import (
    Column, String, Float, Integer, Boolean,
    DateTime, Text, ForeignKey, JSON, Enum
)
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func
from app.db.database import Base
import uuid
import enum


# ─── Enums ────────────────────────────────────────────────────────────────

class UserRole(str, enum.Enum):
    bank_officer    = "bank_officer"
    fraud_analyst   = "fraud_analyst"
    auditor         = "auditor"
    system_admin    = "system_admin"


class RiskLevel(str, enum.Enum):
    clean       = "clean"
    suspicious  = "suspicious"
    high_risk   = "high_risk"


class AuditAction(str, enum.Enum):
    document_uploaded   = "document_uploaded"
    analysis_completed  = "analysis_completed"
    fraud_confirmed     = "fraud_confirmed"
    false_positive      = "false_positive"
    application_held    = "application_held"
    application_approved = "application_approved"
    user_login          = "user_login"
    user_logout         = "user_logout"


# ─── Users Table ──────────────────────────────────────────────────────────

class User(Base):
    __tablename__ = "users"

    id              = Column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    email           = Column(String, unique=True, nullable=False, index=True)
    full_name       = Column(String, nullable=False)
    hashed_password = Column(String, nullable=False)
    role            = Column(Enum(UserRole), nullable=False, default=UserRole.bank_officer)
    branch          = Column(String, nullable=True)    # bank branch name
    is_active       = Column(Boolean, default=True)
    created_at      = Column(DateTime(timezone=True), server_default=func.now())
    last_login      = Column(DateTime(timezone=True), nullable=True)

    # Relationships
    analyses        = relationship("AnalysisReport", back_populates="submitted_by_user")
    audit_logs      = relationship("AuditLog", back_populates="user")


# ─── Analysis Reports Table ───────────────────────────────────────────────

class AnalysisReport(Base):
    __tablename__ = "analysis_reports"

    id                  = Column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    filename            = Column(String, nullable=False)
    file_hash           = Column(String, nullable=True)     # SHA-256 of document
    submitted_by        = Column(String, ForeignKey("users.id"), nullable=True)
    applicant_name      = Column(String, nullable=True)

    # Risk scores
    combined_risk_score = Column(Float, nullable=False)
    risk_level          = Column(Enum(RiskLevel), nullable=False)
    ela_score           = Column(Float, nullable=True)
    benfords_score      = Column(Float, nullable=True)
    metadata_score      = Column(Float, nullable=True)
    nlp_score           = Column(Float, nullable=True)
    gnn_score           = Column(Float, nullable=True)

    # Network scores
    network_score       = Column(Float, nullable=True)
    isolation_score     = Column(Float, nullable=True)
    lstm_score          = Column(Float, nullable=True)
    device_score        = Column(Float, nullable=True)

    # Full report stored as JSON
    full_report         = Column(JSON, nullable=True)
    layer_results       = Column(JSON, nullable=True)

    # Officer decision
    officer_decision    = Column(String, nullable=True)     # confirmed_fraud / false_positive / pending
    officer_notes       = Column(Text, nullable=True)
    decided_at          = Column(DateTime(timezone=True), nullable=True)

    # Metadata
    created_at          = Column(DateTime(timezone=True), server_default=func.now())
    ip_address          = Column(String, nullable=True)
    user_agent          = Column(String, nullable=True)

    # Relationships
    submitted_by_user   = relationship("User", back_populates="analyses")
    audit_logs          = relationship("AuditLog", back_populates="report")
    fraud_memory_entries = relationship("FraudMemory", back_populates="report")


# ─── Audit Log Table ──────────────────────────────────────────────────────

class AuditLog(Base):
    __tablename__ = "audit_logs"

    id          = Column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    user_id     = Column(String, ForeignKey("users.id"), nullable=True)
    report_id   = Column(String, ForeignKey("analysis_reports.id"), nullable=True)
    action      = Column(Enum(AuditAction), nullable=False)
    details     = Column(JSON, nullable=True)       # any extra context
    ip_address  = Column(String, nullable=True)
    created_at  = Column(DateTime(timezone=True), server_default=func.now())

    # Relationships
    user        = relationship("User", back_populates="audit_logs")
    report      = relationship("AnalysisReport", back_populates="audit_logs")


# ─── Fraud Memory Table ───────────────────────────────────────────────────

class FraudMemory(Base):
    __tablename__ = "fraud_memory"

    id                  = Column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    report_id           = Column(String, ForeignKey("analysis_reports.id"), nullable=True)

    # Hashed identifiers — never store raw PAN/Aadhaar
    pan_hash            = Column(String, nullable=True, index=True)
    aadhaar_hash        = Column(String, nullable=True, index=True)
    device_fingerprint  = Column(String, nullable=True, index=True)
    document_hash       = Column(String, nullable=True, index=True)
    ip_hash             = Column(String, nullable=True, index=True)
    employer_hash       = Column(String, nullable=True, index=True)

    # Context
    fraud_type          = Column(String, nullable=True)   # forgery / fabrication / identity
    risk_score          = Column(Float, nullable=True)
    confirmed_by        = Column(String, nullable=True)   # officer user ID
    confirmed_at        = Column(DateTime(timezone=True), nullable=True)
    notes               = Column(Text, nullable=True)
    created_at          = Column(DateTime(timezone=True), server_default=func.now())

    # Relationships
    report              = relationship("AnalysisReport", back_populates="fraud_memory_entries")


# ─── Application Queue Table ──────────────────────────────────────────────

class ApplicationQueue(Base):
    __tablename__ = "application_queue"

    id              = Column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    applicant_name  = Column(String, nullable=False)
    loan_type       = Column(String, nullable=True)     # home / business / personal
    loan_amount     = Column(Float, nullable=True)
    branch          = Column(String, nullable=True)
    status          = Column(String, default="pending") # pending/under_review/approved/rejected/held
    report_id       = Column(String, ForeignKey("analysis_reports.id"), nullable=True)
    assigned_to     = Column(String, ForeignKey("users.id"), nullable=True)
    created_at      = Column(DateTime(timezone=True), server_default=func.now())
    updated_at      = Column(DateTime(timezone=True), onupdate=func.now())
     # ── New: applicant-declared identity (from public uploader form) ──
    declared_pan      = Column(String, nullable=True)
    declared_aadhaar   = Column(String, nullable=True)
    declared_dob       = Column(String, nullable=True)
    declared_address   = Column(String, nullable=True)

    # ── New: uploaded file paths ────────────────────────────────────────
    id_photo_path      = Column(String, nullable=True)
    selfie_path        = Column(String, nullable=True)
    document_paths     = Column(JSON, nullable=True)   # list of file paths

    # ── New: gate result, set once an analyst runs the verification ────
    gate_result         = Column(JSON, nullable=True)   # customer_verifier output
    gate_passed         = Column(Boolean, nullable=True) # null = not yet checked
    submitter_ip          = Column(String, nullable=True)
    submitter_user_agent  = Column(String, nullable=True)