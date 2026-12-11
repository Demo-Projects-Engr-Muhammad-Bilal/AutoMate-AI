from typing import Annotated

from fastapi import Depends, Request
from sqlalchemy.orm import Session

from app.core.errors import AuthenticationError
from app.database.session import get_db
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


Admin = Annotated[AdminPrincipal, Depends(require_admin)]


def client_ip(request: Request) -> str:
    forwarded = request.headers.get("X-Forwarded-For", "")
    return forwarded.split(",")[0].strip() or (request.client.host if request.client else "unknown")
