import secrets
from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy.orm import Session

from app.auth.security import (
    create_access_token,
    create_refresh_token_pair,
    get_current_user,
    hash_password,
    hash_token,
    verify_password,
)
from app.config import get_settings
from app.database import get_db
from app.models.entities import Company, RefreshToken, Role, User
from app.schemas.all_schemas import (
    AuthResponse,
    CompanyOut,
    CompanyRegisterRequest,
    ForgotPasswordRequest,
    LoginRequest,
    ProfileUpdateRequest,
    RefreshTokenRequest,
    ResetPasswordRequest,
    UserOut,
)
from app.services.audit_service import log_audit
from app.services.industry_service import ensure_default_industries

router = APIRouter(prefix="/auth", tags=["Authentication"])


def _user_to_out(user: User) -> UserOut:
    return UserOut(
        id=user.id,
        company_id=user.company_id,
        department_id=user.department_id,
        role=user.role.name if user.role else "technician",
        full_name=user.full_name,
        email=user.email,
        phone=user.phone,
        is_active=user.is_active,
        created_at=user.created_at,
    )


@router.post("/register-company", response_model=AuthResponse, status_code=status.HTTP_201_CREATED)
def register_company(payload: CompanyRegisterRequest, request: Request, db: Session = Depends(get_db)):
    if db.query(User).filter(User.email == payload.admin_email.lower()).first():
        raise HTTPException(status_code=400, detail="An account with this admin email already exists")

    admin_role = db.query(Role).filter(Role.name == "admin").first()
    if not admin_role:
        admin_role = Role(id=1, name="admin", description="Company Administrator")
        db.add(admin_role)
        db.flush()

    company = Company(
        name=payload.company_name.strip(),
        industry_focus=payload.industry_focus,
        address=payload.address,
        contact_email=payload.contact_email.lower(),
        contact_phone=payload.contact_phone,
    )
    db.add(company)
    db.flush()
    ensure_default_industries(db, company.id)

    admin_user = User(
        company_id=company.id,
        role_id=admin_role.id,
        full_name=payload.admin_full_name.strip(),
        email=payload.admin_email.lower(),
        phone=payload.admin_phone,
        password_hash=hash_password(payload.admin_password),
    )
    db.add(admin_user)
    db.flush()

    raw_refresh, refresh_hash, refresh_exp = create_refresh_token_pair()
    db.add(RefreshToken(user_id=admin_user.id, token_hash=refresh_hash, expires_at=refresh_exp))

    log_audit(
        db,
        company_id=company.id,
        user_id=admin_user.id,
        action="company_registered",
        entity_type="company",
        entity_id=company.id,
        details={"company_name": company.name, "admin_email": admin_user.email},
        ip_address=request.client.host if request.client else None,
    )
    db.commit()
    db.refresh(admin_user)
    db.refresh(company)

    return AuthResponse(
        access_token=create_access_token(admin_user),
        refresh_token=raw_refresh,
        user=_user_to_out(admin_user),
        company=CompanyOut.model_validate(company),
    )


@router.post("/login", response_model=AuthResponse)
def login(payload: LoginRequest, request: Request, db: Session = Depends(get_db)):
    user = db.query(User).filter(User.email == payload.email.lower()).first()
    if not user or not verify_password(payload.password, user.password_hash):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid email or password")
    if not user.is_active:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="User account is deactivated")

    raw_refresh, refresh_hash, refresh_exp = create_refresh_token_pair()
    db.add(RefreshToken(user_id=user.id, token_hash=refresh_hash, expires_at=refresh_exp))

    log_audit(
        db,
        company_id=user.company_id,
        user_id=user.id,
        action="user_login",
        entity_type="user",
        entity_id=user.id,
        ip_address=request.client.host if request.client else None,
    )
    db.commit()

    return AuthResponse(
        access_token=create_access_token(user),
        refresh_token=raw_refresh,
        user=_user_to_out(user),
        company=CompanyOut.model_validate(user.company),
    )


@router.post("/refresh", response_model=AuthResponse)
def refresh_token(payload: RefreshTokenRequest, db: Session = Depends(get_db)):
    token_row = (
        db.query(RefreshToken)
        .filter(RefreshToken.token_hash == hash_token(payload.refresh_token), RefreshToken.revoked == False)  # noqa: E712
        .first()
    )
    now = datetime.now(timezone.utc).replace(tzinfo=None)
    if not token_row or token_row.expires_at < now:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid or expired refresh token")

    user = db.query(User).filter(User.id == token_row.user_id).first()
    if not user or not user.is_active:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="User not active")

    # Rotate refresh token
    token_row.revoked = True
    raw_refresh, refresh_hash, refresh_exp = create_refresh_token_pair()
    db.add(RefreshToken(user_id=user.id, token_hash=refresh_hash, expires_at=refresh_exp))
    db.commit()

    return AuthResponse(
        access_token=create_access_token(user),
        refresh_token=raw_refresh,
        user=_user_to_out(user),
        company=CompanyOut.model_validate(user.company),
    )


@router.post("/logout")
def logout(payload: RefreshTokenRequest, current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    token_row = (
        db.query(RefreshToken)
        .filter(RefreshToken.token_hash == hash_token(payload.refresh_token), RefreshToken.user_id == current_user.id)
        .first()
    )
    if token_row:
        token_row.revoked = True
    log_audit(
        db,
        company_id=current_user.company_id,
        user_id=current_user.id,
        action="user_logout",
        entity_type="user",
        entity_id=current_user.id,
    )
    db.commit()
    return {"message": "Logged out successfully"}


@router.post("/forgot-password")
def forgot_password(payload: ForgotPasswordRequest, db: Session = Depends(get_db)):
    user = db.query(User).filter(User.email == payload.email.lower()).first()
    if not user:
        # Return generic success to prevent email enumeration
        return {"message": "If an account exists, a password reset code has been generated."}

    reset_code = secrets.token_hex(4).upper()
    user.reset_token = hash_token(reset_code)
    user.reset_token_expires_at = datetime.now(timezone.utc).replace(tzinfo=None) + timedelta(minutes=30)
    db.commit()
    settings = get_settings()
    resp = {
        "message": "Password reset code generated (configure SMTP in production to email this code).",
    }
    if settings.DEBUG and settings.APP_ENV.lower() != "production":
        resp["dev_reset_code"] = reset_code
    return resp


@router.post("/reset-password")
def reset_password(payload: ResetPasswordRequest, db: Session = Depends(get_db)):
    user = db.query(User).filter(User.email == payload.email.lower()).first()
    now = datetime.now(timezone.utc).replace(tzinfo=None)
    if (
        not user
        or not user.reset_token
        or not user.reset_token_expires_at
        or user.reset_token != hash_token(payload.reset_token.strip().upper())
        or user.reset_token_expires_at < now
    ):
        raise HTTPException(status_code=400, detail="Invalid or expired reset code")

    user.password_hash = hash_password(payload.new_password)
    user.reset_token = None
    user.reset_token_expires_at = None
    db.query(RefreshToken).filter(RefreshToken.user_id == user.id, RefreshToken.revoked == False).update(  # noqa: E712
        {"revoked": True}
    )
    db.commit()
    return {"message": "Password updated successfully"}


@router.get("/me", response_model=UserOut)
def get_me(current_user: User = Depends(get_current_user)):
    return _user_to_out(current_user)


@router.put("/me", response_model=UserOut)
def update_me(
    payload: ProfileUpdateRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    if payload.full_name is not None:
        current_user.full_name = payload.full_name.strip()
    if payload.phone is not None:
        current_user.phone = payload.phone.strip() or None
    db.commit()
    db.refresh(current_user)
    return _user_to_out(current_user)
