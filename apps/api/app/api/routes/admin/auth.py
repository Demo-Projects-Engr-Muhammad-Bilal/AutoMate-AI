"""Admin sign-in, session and password routes."""

from typing import Annotated

from fastapi import APIRouter, Depends, Request, Response

from app.api.deps import Admin, DbSession, client_ip
from app.schemas.admin import (
    AdminMe,
    ForgotPasswordRequest,
    LoginRequest,
    RefreshRequest,
    ResetPasswordRequest,
    SessionOut,
)
from app.services import auth as auth_svc

router = APIRouter()


def _session_out(db, tokens: dict, verifier) -> SessionOut:
    principal = auth_svc.authorize_admin(db, verifier, tokens["access_token"])
    return SessionOut(
        access_token=tokens["access_token"],
        refresh_token=tokens["refresh_token"],
        expires_at=tokens.get("expires_at"),
        email=principal.email,
        role=principal.role,
    )


@router.post("/auth/login", response_model=SessionOut)
def login(payload: LoginRequest, request: Request, db: DbSession,
          verifier: Annotated[auth_svc.TokenVerifier, Depends(auth_svc.get_token_verifier)]) -> SessionOut:
    email = payload.email.strip().lower()
    keys = (f"ip:{client_ip(request)}", f"email:{email}")
    auth_svc.login_limiter.check(*keys)
    tokens = auth_svc.password_login(email, payload.password)
    session = _session_out(db, tokens, verifier)  # 403 for valid users who are not admins
    auth_svc.login_limiter.reset(*keys)
    return session


@router.post("/auth/refresh", response_model=SessionOut)
def refresh(payload: RefreshRequest, db: DbSession,
            verifier: Annotated[auth_svc.TokenVerifier, Depends(auth_svc.get_token_verifier)]) -> SessionOut:
    return _session_out(db, auth_svc.refresh_session(payload.refresh_token), verifier)


@router.post("/auth/forgot-password", status_code=202)
def forgot_password(payload: ForgotPasswordRequest, request: Request) -> dict:
    """Email a recovery link. The answer is identical for known and unknown emails."""
    email = payload.email.strip().lower()
    auth_svc.login_limiter.check(f"recover-ip:{client_ip(request)}", f"recover-email:{email}")
    auth_svc.request_password_recovery(email)
    return {"status": "If that email belongs to an admin account, a reset link has been sent."}


@router.post("/auth/reset-password", status_code=204)
def reset_password(payload: ResetPasswordRequest, request: Request,
                   verifier: Annotated[auth_svc.TokenVerifier, Depends(auth_svc.get_token_verifier)]) -> Response:
    """Set a new password using the token from the recovery email."""
    auth_svc.login_limiter.check(f"reset-ip:{client_ip(request)}")
    auth_svc.set_new_password(verifier, payload.access_token, payload.password)
    return Response(status_code=204)


@router.post("/auth/logout", status_code=204)
def logout(request: Request) -> Response:
    """Revoke the caller's Supabase session. Needs only a bearer token (an expired one is simply ignored)."""
    header = request.headers.get("Authorization", "")
    token = header.partition(" ")[2].strip()
    if token:
        auth_svc.revoke_session(token)
    return Response(status_code=204)


@router.get("/me", response_model=AdminMe)
def me(admin: Admin) -> AdminMe:
    return AdminMe(user_id=admin.user_id, email=admin.email, role=admin.role)
