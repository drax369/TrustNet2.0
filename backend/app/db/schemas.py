from pydantic import BaseModel, EmailStr
from typing import Optional
from datetime import datetime
from app.db.models import UserRole


# ─── Token Schemas ────────────────────────────────────────────────────────

class Token(BaseModel):
    access_token:  str
    refresh_token: str
    token_type:    str = "bearer"


class TokenData(BaseModel):
    user_id:  Optional[str] = None
    email:    Optional[str] = None
    role:     Optional[str] = None


# ─── User Schemas ─────────────────────────────────────────────────────────

class UserBase(BaseModel):
    email:     EmailStr
    full_name: str
    role:      UserRole
    branch:    Optional[str] = None


class UserCreate(UserBase):
    password: str


class UserResponse(UserBase):
    id:         str
    is_active:  bool
    created_at: datetime
    last_login: Optional[datetime] = None

    class Config:
        from_attributes = True


class UserLogin(BaseModel):
    email:    EmailStr
    password: str


# ─── Analysis Schemas ─────────────────────────────────────────────────────

class AnalysisReportResponse(BaseModel):
    id:                  str
    filename:            str
    combined_risk_score: float
    risk_level:          str
    recommended_action:  Optional[str] = None
    officer_decision:    Optional[str] = None
    created_at:          datetime

    class Config:
        from_attributes = True


# ─── Officer Decision Schema ──────────────────────────────────────────────

class OfficerDecision(BaseModel):
    decision: str        # confirmed_fraud / false_positive / pending
    notes:    Optional[str] = None


# ─── Audit Log Schema ─────────────────────────────────────────────────────

class AuditLogResponse(BaseModel):
    id:         str
    action:     str
    details:    Optional[dict] = None
    ip_address: Optional[str] = None
    created_at: datetime

    class Config:
        from_attributes = True