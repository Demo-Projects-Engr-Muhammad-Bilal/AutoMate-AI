"""Admin authentication with Supabase Auth.

- Login/refresh are proxied to Supabase Auth (password and refresh-token grants) using
  the public publishable key, so the frontend needs no Supabase configuration.
- Every admin request carries the Supabase access token. It is verified locally against
  the project's JWKS (ES256), then the user must be listed in `admin_users`.
"""

import logging
import threading
import time
import uuid
from collections import defaultdict, deque
from dataclasses import dataclass
from functools import lru_cache

import httpx
import jwt
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.errors import (
    AuthenticationError,
    ExternalServiceError,
    PermissionDeniedError,
    RateLimitedError,
    ServiceNotConfiguredError,
)
from app.models.admin import AdminUser

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class AdminPrincipal:
    user_id: uuid.UUID
    email: str
    access_token: str
    role: str = "agent"


def _require_config() -> tuple[str, str]:
    settings = get_settings()
    if not settings.supabase_base_url or not settings.supabase_publishable_key:
        raise ServiceNotConfiguredError("Admin sign-in is not configured (SUPABASE_URL / SUPABASE_PUBLISHABLE_KEY).")
    return settings.supabase_base_url, settings.supabase_publishable_key


class TokenVerifier:
    def __init__(self, supabase_url: str):
        self.issuer = f"{supabase_url}/auth/v1"
        self._jwks = jwt.PyJWKClient(f"{self.issuer}/.well-known/jwks.json", cache_keys=True, lifespan=3600)

    def _signing_key(self, token: str):
        return self._jwks.get_signing_key_from_jwt(token).key

    def verify(self, token: str) -> dict:
        try:
            return jwt.decode(
                token,
                self._signing_key(token),
                algorithms=["ES256", "RS256"],
                audience="authenticated",
                issuer=self.issuer,
                options={"require": ["exp", "sub", "aud", "iss"]},
            )
        except jwt.PyJWKClientError as exc:
            logger.warning("Could not load Supabase signing keys: %s", type(exc).__name__)
            raise AuthenticationError("Your session could not be verified. Please sign in again.") from exc
        except jwt.ExpiredSignatureError as exc:
            raise AuthenticationError("Your session has expired. Please sign in again.") from exc
        except jwt.PyJWTError as exc:
            raise AuthenticationError("Your session is not valid. Please sign in again.") from exc


@lru_cache
def get_token_verifier() -> TokenVerifier:
    base, _ = _require_config()
    return TokenVerifier(base)


def authorize_admin(db: Session, verifier: TokenVerifier, token: str) -> AdminPrincipal:
    claims = verifier.verify(token)
    try:
        user_id = uuid.UUID(claims["sub"])
    except (KeyError, ValueError):
        raise AuthenticationError("Your session is not valid. Please sign in again.") from None
    admin = db.get(AdminUser, user_id)
    if admin is None:
        raise PermissionDeniedError("This account is not an administrator.")
    return AdminPrincipal(user_id=user_id, email=admin.email, access_token=token, role=admin.role or "agent")


# ---------- Supabase Auth proxy -----------------------------------------------------------

def _token_request(grant_type: str, body: dict) -> dict:
    base, key = _require_config()
    try:
        response = httpx.post(
            f"{base}/auth/v1/token", params={"grant_type": grant_type}, json=body,
            headers={"apikey": key, "Content-Type": "application/json"}, timeout=15,
        )
    except httpx.HTTPError as exc:
        raise ExternalServiceError("The sign-in service is unreachable. Please try again.") from exc
    if response.status_code in (400, 401, 403, 422):
        raise AuthenticationError(
            "Invalid email or password." if grant_type == "password" else "Your session has expired. Please sign in again."
        )
    if response.status_code == 429:
        raise RateLimitedError()
    if response.status_code >= 300:
        logger.error("Supabase Auth %s grant failed status=%s", grant_type, response.status_code)
        raise ExternalServiceError("The sign-in service failed. Please try again.")
    return response.json()


def password_login(email: str, password: str) -> dict:
    return _token_request("password", {"email": email, "password": password})


def refresh_session(refresh_token: str) -> dict:
    return _token_request("refresh_token", {"refresh_token": refresh_token})


def request_password_recovery(email: str) -> None:
    """Ask Supabase to email a recovery link. The caller never learns whether the account exists."""
    base, key = _require_config()
    redirect = f"{get_settings().frontend_origin}/admin/reset-password"
    try:
        response = httpx.post(
            f"{base}/auth/v1/recover", params={"redirect_to": redirect}, json={"email": email},
            headers={"apikey": key, "Content-Type": "application/json"}, timeout=15,
        )
    except httpx.HTTPError as exc:
        raise ExternalServiceError("The sign-in service is unreachable. Please try again.") from exc
    if response.status_code == 429:
        raise RateLimitedError("Too many reset emails were requested. Please wait a few minutes.")
    if response.status_code >= 500:
        logger.error("Supabase recover failed status=%s", response.status_code)
        raise ExternalServiceError("The sign-in service failed. Please try again.")
    # 4xx (unknown email, etc.) is deliberately treated like success.


def set_new_password(verifier: "TokenVerifier", recovery_token: str, password: str) -> None:
    """Set the password with the one-time token from the recovery email (it only works for its own user)."""
    verifier.verify(recovery_token)  # a valid, unexpired Supabase token
    base, key = _require_config()
    try:
        response = httpx.put(
            f"{base}/auth/v1/user", json={"password": password},
            headers={"apikey": key, "Authorization": f"Bearer {recovery_token}"}, timeout=15,
        )
    except httpx.HTTPError as exc:
        raise ExternalServiceError("The sign-in service is unreachable. Please try again.") from exc
    if response.status_code in (400, 401, 403, 422):
        message = "The reset link is no longer valid. Request a new one."
        try:
            detail = (response.json().get("msg") or "")[:200]
        except ValueError:
            detail = ""
        if response.status_code in (400, 422) and detail and "password" in detail.lower():
            message = detail  # e.g. too short or too weak: safe to show
        raise AuthenticationError(message)
    if response.status_code >= 300:
        logger.error("Supabase password update failed status=%s", response.status_code)
        raise ExternalServiceError("The password could not be changed. Please try again.")


def revoke_session(access_token: str) -> bool:
    """Sign out at Supabase so the refresh token stops working. Best effort: a failure is logged,
    never raised, because the browser discards its tokens either way."""
    base, key = _require_config()
    try:
        response = httpx.post(
            f"{base}/auth/v1/logout", params={"scope": "local"},
            headers={"apikey": key, "Authorization": f"Bearer {access_token}"}, timeout=10,
        )
    except httpx.HTTPError:
        logger.warning("Supabase sign-out request failed (network)")
        return False
    if response.status_code >= 300:
        logger.warning("Supabase sign-out returned status=%s", response.status_code)
    return response.status_code < 300


# ---------- login throttling ---------------------------------------------------------------

class LoginLimiter:
    """In-memory sliding window per client and per email. Render free runs one instance."""

    def __init__(self, attempts: int = 5, window_seconds: int = 300):
        self.attempts, self.window = attempts, window_seconds
        self._hits: dict[str, deque] = defaultdict(deque)
        self._lock = threading.Lock()

    def check(self, *keys: str) -> None:
        now = time.monotonic()
        with self._lock:
            for key in keys:
                hits = self._hits[key]
                while hits and now - hits[0] > self.window:
                    hits.popleft()
                if len(hits) >= self.attempts:
                    raise RateLimitedError()
            for key in keys:
                self._hits[key].append(now)

    def reset(self, *keys: str) -> None:
        with self._lock:
            for key in keys:
                self._hits.pop(key, None)


login_limiter = LoginLimiter()
