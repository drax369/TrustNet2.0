from datetime import datetime, timedelta
from typing import Optional
from jose import JWTError, jwt
from passlib.context import CryptContext
from fastapi import Depends, HTTPException, status
from fastapi.security import OAuth2PasswordBearer
from sqlalchemy.orm import Session
from app.db.database import get_db
from app.db.models import User, UserRole, AuditLog, AuditAction
from app.db.schemas import TokenData
import os
import uuid

# ─── Configuration ────────────────────────────────────────────────────────
SECRET_KEY       = os.getenv("SECRET_KEY", "trustnet-super-secret-key-change-in-production")
ALGORITHM        = "HS256"
ACCESS_TOKEN_EXPIRE_MINUTES  = 30
REFRESH_TOKEN_EXPIRE_DAYS    = 7

# ─── Password hashing ─────────────────────────────────────────────────────
pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")

# ─── OAuth2 scheme ────────────────────────────────────────────────────────
oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/auth/login")


# ─── Password Helpers ─────────────────────────────────────────────────────

def verify_password(plain: str, hashed: str) -> bool:
    return pwd_context.verify(plain, hashed)


def hash_password(password: str) -> str:
    return pwd_context.hash(password)


# ─── Token Helpers ────────────────────────────────────────────────────────

def create_access_token(data: dict, expires_delta: Optional[timedelta] = None) -> str:
    to_encode = data.copy()
    expire = datetime.utcnow() + (expires_delta or timedelta(minutes=ACCESS_TOKEN_EXPIRE_MINUTES))
    to_encode.update({"exp": expire, "type": "access"})
    return jwt.encode(to_encode, SECRET_KEY, algorithm=ALGORITHM)


def create_refresh_token(data: dict) -> str:
    to_encode = data.copy()
    expire = datetime.utcnow() + timedelta(days=REFRESH_TOKEN_EXPIRE_DAYS)
    to_encode.update({"exp": expire, "type": "refresh"})
    return jwt.encode(to_encode, SECRET_KEY, algorithm=ALGORITHM)


def decode_token(token: str) -> TokenData:
    try:
        payload = jwt.decode(token, SECRET_KEY, algorithms=[ALGORITHM])
        return TokenData(
            user_id = payload.get("sub"),
            email   = payload.get("email"),
            role    = payload.get("role")
        )
    except JWTError:
        raise HTTPException(
            status_code = status.HTTP_401_UNAUTHORIZED,
            detail      = "Invalid or expired token",
            headers     = {"WWW-Authenticate": "Bearer"}
        )


# ─── Current User Dependency ──────────────────────────────────────────────

def get_current_user(
    token: str = Depends(oauth2_scheme),
    db:    Session = Depends(get_db)
) -> User:
    token_data = decode_token(token)
    user = db.query(User).filter(User.id == token_data.user_id).first()
    if not user or not user.is_active:
        raise HTTPException(
            status_code = status.HTTP_401_UNAUTHORIZED,
            detail      = "User not found or inactive"
        )
    return user


# ─── Role-Based Access Control ────────────────────────────────────────────

def require_role(*roles: UserRole):
    """
    Dependency factory — restricts endpoint to specific roles.
    Usage: Depends(require_role(UserRole.bank_officer, UserRole.fraud_analyst))
    """
    def role_checker(current_user: User = Depends(get_current_user)) -> User:
        if current_user.role not in roles:
            raise HTTPException(
                status_code = status.HTTP_403_FORBIDDEN,
                detail      = f"Access denied. Required roles: {[r.value for r in roles]}"
            )
        return current_user
    return role_checker


# ─── Convenience Role Dependencies ───────────────────────────────────────

def officer_or_above(user: User = Depends(get_current_user)) -> User:
    """Bank officer, analyst, auditor, or admin."""
    return user


def analyst_or_above(user: User = Depends(
    require_role(
        UserRole.fraud_analyst,
        UserRole.auditor,
        UserRole.system_admin
    )
)) -> User:
    return user


def admin_only(user: User = Depends(
    require_role(UserRole.system_admin)
)) -> User:
    return user


# ─── Audit Logger ─────────────────────────────────────────────────────────

def log_audit(
    db:        Session,
    action:    AuditAction,
    user_id:   Optional[str] = None,
    report_id: Optional[str] = None,
    details:   Optional[dict] = None,
    ip:        Optional[str] = None
):
    """Write an entry to the audit log."""
    entry = AuditLog(
        id         = str(uuid.uuid4()),
        user_id    = user_id,
        report_id  = report_id,
        action     = action,
        details    = details,
        ip_address = ip
    )
    db.add(entry)
    db.commit()