from fastapi import APIRouter, Depends, HTTPException, status, Request
from fastapi.security import OAuth2PasswordRequestForm
from sqlalchemy.orm import Session
from datetime import datetime
from app.db.database import get_db
from app.db.models import User, AuditAction
from app.db.schemas import Token, UserResponse, UserCreate
from app.utils.rate_limiter import check_rate_limit
from app.db.auth import (
    verify_password, hash_password,
    create_access_token, create_refresh_token,
    decode_token, get_current_user, log_audit
)
import uuid

router = APIRouter(prefix="/auth", tags=["Authentication"])


@router.post("/login", response_model=Token)
def login(
    request:    Request,
    form_data:  OAuth2PasswordRequestForm = Depends(),
    db:         Session = Depends(get_db)
):
    check_rate_limit(request, "login")
    """Login with email and password — returns JWT tokens."""
    # Find user
    user = db.query(User).filter(User.email == form_data.username).first()
    if not user or not verify_password(form_data.password, user.hashed_password):
        raise HTTPException(
            status_code = status.HTTP_401_UNAUTHORIZED,
            detail      = "Incorrect email or password"
        )
    if not user.is_active:
        raise HTTPException(
            status_code = status.HTTP_403_FORBIDDEN,
            detail      = "Account is disabled"
        )

    # Update last login
    user.last_login = datetime.utcnow()
    db.commit()

    # Create tokens
    token_data = {
        "sub":   user.id,
        "email": user.email,
        "role":  user.role.value
    }
    access_token  = create_access_token(token_data)
    refresh_token = create_refresh_token(token_data)

    # Audit log
    log_audit(
        db,
        action    = AuditAction.user_login,
        user_id   = user.id,
        details   = {"email": user.email, "role": user.role.value},
        ip        = request.client.host
    )

    return Token(
        access_token  = access_token,
        refresh_token = refresh_token
    )


@router.post("/refresh", response_model=Token)
def refresh_token(token: str, db: Session = Depends(get_db)):
    """Get a new access token using a refresh token."""
    token_data = decode_token(token)
    user = db.query(User).filter(User.id == token_data.user_id).first()
    if not user or not user.is_active:
        raise HTTPException(status_code=401, detail="Invalid refresh token")

    token_payload = {
        "sub":   user.id,
        "email": user.email,
        "role":  user.role.value
    }
    return Token(
        access_token  = create_access_token(token_payload),
        refresh_token = create_refresh_token(token_payload)
    )


@router.get("/me", response_model=UserResponse)
def get_me(current_user: User = Depends(get_current_user)):
    """Get current logged-in user's profile."""
    return current_user


@router.post("/register", response_model=UserResponse)
def register_user(
    user_in: UserCreate,
    db:      Session = Depends(get_db)
):
    """Register a new user (admin only in production)."""
    existing = db.query(User).filter(User.email == user_in.email).first()
    if existing:
        raise HTTPException(status_code=400, detail="Email already registered")

    user = User(
        id              = str(uuid.uuid4()),
        email           = user_in.email,
        full_name       = user_in.full_name,
        hashed_password = hash_password(user_in.password),
        role            = user_in.role,
        branch          = user_in.branch
    )
    db.add(user)
    db.commit()
    db.refresh(user)
    return user