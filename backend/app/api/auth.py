from __future__ import annotations

import random

from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.security import OAuth2PasswordRequestForm
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.security import (
    client_ip,
    create_access_token,
    hash_password,
    verify_password,
)
from app.models import AuditLog, User, UserProfile
from app.schemas import (
    ForgotPasswordRequest,
    LoginRequest,
    RegisterRequest,
    ResetPasswordRequest,
    TokenResponse,
    UserOut,
    VerifyRequest,
)

router = APIRouter(prefix="/auth", tags=["auth"])

ALLOWED_ROLES = {"entrepreneur", "administrator", "institutional_officer"}


def _log(db: Session, actor: User | None, action: str, detail: dict, ip: str | None) -> None:
    db.add(
        AuditLog(
            actor_id=actor.id if actor else None,
            actor_role=actor.role if actor else "anonymous",
            action=action,
            entity="user",
            entity_id=actor.id if actor else None,
            detail=detail,
            ip_address=ip,
        )
    )


def _user_out(user: User) -> UserOut:
    return UserOut.model_validate(user)


@router.post("/register", response_model=dict, status_code=201)
def register(payload: RegisterRequest, request: Request, db: Session = Depends(get_db)):
    if db.query(User).filter(User.email == payload.email.lower()).first():
        raise HTTPException(status_code=409, detail="Email already registered")
    role = payload.role if payload.role in ALLOWED_ROLES else "entrepreneur"
    # Public signup may not self-assign admin.
    if role == "administrator":
        role = "entrepreneur"
    code = f"{random.randint(100000, 999999)}"
    user = User(
        full_name=payload.full_name.strip(),
        email=payload.email.lower(),
        mobile=payload.mobile.strip(),
        password_hash=hash_password(payload.password),
        role=role,
        language=payload.language or "en",
        verification_code=code,
    )
    user.profile = UserProfile(
        state=payload.state.strip(),
        district=payload.district.strip(),
        block=payload.block.strip(),
        gram_panchayat=payload.gram_panchayat.strip(),
        village=payload.village.strip(),
    )
    db.add(user)
    _log(db, None, "register", {"email": user.email, "role": user.role}, client_ip(request))
    db.commit()
    db.refresh(user)
    # No email provider configured: return the code for in-app verification.
    return {
        "message": "Registered successfully. Verify your account to continue.",
        "verification_required": True,
        "verification_code": code,
        "email_delivery": "demo (no email provider configured)",
        "user": _user_out(user).model_dump(),
    }


@router.post("/login", response_model=TokenResponse)
def login(request: Request, form: OAuth2PasswordRequestForm = Depends(), db: Session = Depends(get_db)):
    # OAuth2 form uses `username`; accept either email or mobile.
    ident = form.username.strip().lower()
    user = (
        db.query(User)
        .filter((User.email == ident) | (User.mobile == form.username.strip()))
        .first()
    )
    if not user or not verify_password(form.password, user.password_hash):
        raise HTTPException(status_code=401, detail="Invalid email or password")
    if not user.is_active:
        raise HTTPException(status_code=403, detail="Account is disabled")
    from datetime import datetime, timezone

    user.last_login_at = datetime.now(timezone.utc)
    _log(db, user, "login", {"method": "password"}, client_ip(request))
    db.commit()
    db.refresh(user)
    token = create_access_token(user.id, user.role)
    return TokenResponse(access_token=token, user=_user_out(user))


@router.post("/login-json", response_model=TokenResponse)
def login_json(payload: LoginRequest, request: Request, db: Session = Depends(get_db)):
    user = db.query(User).filter(User.email == payload.email.lower()).first()
    if not user or not verify_password(payload.password, user.password_hash):
        raise HTTPException(status_code=401, detail="Invalid email or password")
    if not user.is_active:
        raise HTTPException(status_code=403, detail="Account is disabled")
    _log(db, user, "login", {"method": "json"}, client_ip(request))
    db.commit()
    db.refresh(user)
    token = create_access_token(user.id, user.role)
    return TokenResponse(access_token=token, user=_user_out(user))


@router.post("/verify")
def verify(payload: VerifyRequest, db: Session = Depends(get_db)):
    user = db.query(User).filter(User.email == payload.email.lower()).first()
    if not user:
        raise HTTPException(status_code=404, detail="User not found")
    if user.is_verified:
        return {"message": "Already verified"}
    if not user.verification_code or user.verification_code != payload.code:
        raise HTTPException(status_code=400, detail="Invalid verification code")
    user.is_verified = True
    user.verification_code = None
    db.commit()
    return {"message": "Account verified successfully"}


@router.post("/forgot-password")
def forgot_password(payload: ForgotPasswordRequest, db: Session = Depends(get_db)):
    user = db.query(User).filter(User.email == payload.email.lower()).first()
    if not user:
        # Avoid account enumeration.
        return {"message": "If the account exists, a reset code has been sent."}
    code = f"{random.randint(100000, 999999)}"
    user.verification_code = code
    db.commit()
    return {
        "message": "Password reset code generated.",
        "reset_code": code,
        "email_delivery": "demo (no email provider configured)",
    }


@router.post("/reset-password")
def reset_password(payload: ResetPasswordRequest, db: Session = Depends(get_db)):
    user = db.query(User).filter(User.email == payload.email.lower()).first()
    if not user or user.verification_code != payload.code:
        raise HTTPException(status_code=400, detail="Invalid reset code")
    user.password_hash = hash_password(payload.new_password)
    user.verification_code = None
    db.commit()
    return {"message": "Password reset successful"}
