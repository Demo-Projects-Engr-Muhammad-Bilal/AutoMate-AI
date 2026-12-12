from typing import Annotated

from fastapi import Depends, Request
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.errors import AuthenticationError, PermissionDeniedError
from app.database.session import get_db
from app.services import rate_limit
from app.services.roles import at_least
from app.services.auth import AdminPrincipal, TokenVerifier, authorize_admin, get_token_verifier

DbSession = Annotated[Session, Depends(get_db)]


def bearer_token(request: Request) -> str:
    header = request.headers.get("Authorization", "")
    scheme, _, token = header.partition(" ")
    if scheme.lower() != "bearer" or not token.strip():
        raise AuthenticationError()
    return token.strip()


def require_admin(
    db: DbSession,
    token: Annotated[str, Depends(bearer_token)],
    verifier: Annotated[TokenVerifier, Depends(get_token_verifier)],
) -> AdminPrincipal:
    return authorize_admin(db, verifier, token)


def require_role(minimum: str):
    """Dependency factory: the signed-in admin must have at least this role."""

    def check(principal: Annotated[AdminPrincipal, Depends(require_admin)]) -> AdminPrincipal:
        if not at_least(principal.role, minimum):
            raise PermissionDeniedError("Your role does not allow this action.")
        return principal

    return check


Admin = Annotated[AdminPrincipal, Depends(require_admin)]  # any admin (agent and above)
Manager = Annotated[AdminPrincipal, Depends(require_role("admin"))]  # admin or owner


def client_ip(request: Request) -> str:
    header = get_settings().client_ip_header
    trusted = request.headers.get(header, "").strip() if header else ""
    if trusted:
        return trusted
    forwarded = request.headers.get("X-Forwarded-For", "")
    return forwarded.split(",")[0].strip() or (request.client.host if request.client else "unknown")


def limit_public_reads(request: Request) -> None:
    rate_limit.check_public_read(client_ip(request))


def limit_admin_requests(request: Request) -> None:
    rate_limit.check_admin(client_ip(request))
