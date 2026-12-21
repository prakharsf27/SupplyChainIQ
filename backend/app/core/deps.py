"""FastAPI authentication and role-based access control (RBAC) dependencies."""

from __future__ import annotations

import uuid
from collections.abc import Callable
from dataclasses import dataclass

import jwt
from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.security import decode_access_token, normalize_role
from app.db.session import get_db
from app.models import RevokedToken, Role, User

bearer_scheme = HTTPBearer(auto_error=False)


@dataclass(frozen=True)
class AuthenticatedUser:
    id: uuid.UUID
    email: str
    full_name: str
    role: str
    jti: str
    token_exp_ts: int


def get_current_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
    db: Session = Depends(get_db),
) -> AuthenticatedUser:
    if credentials is None or credentials.scheme.lower() != "bearer":
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication credentials were not provided",
            headers={"WWW-Authenticate": "Bearer"},
        )
    try:
        payload = decode_access_token(credentials.credentials)
    except jwt.ExpiredSignatureError as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Token has expired",
            headers={"WWW-Authenticate": "Bearer"},
        ) from exc
    except jwt.InvalidTokenError as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid authentication token",
            headers={"WWW-Authenticate": "Bearer"},
        ) from exc

    jti = str(payload.get("jti", ""))
    sub = str(payload.get("sub", ""))
    if not jti or not sub:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Malformed token payload",
        )

    revoked = db.execute(select(RevokedToken.jti).where(RevokedToken.jti == jti)).first()
    if revoked is not None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Token has been revoked",
        )

    try:
        user_id = uuid.UUID(sub)
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid subject identifier",
        ) from exc

    row = db.execute(
        select(User, Role.name).join(Role, User.role_id == Role.id).where(User.id == user_id)
    ).first()
    if row is None or not row[0].is_active:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="User account not found or inactive",
        )
    user_obj, role_name = row
    return AuthenticatedUser(
        id=user_obj.id,
        email=user_obj.email,
        full_name=user_obj.full_name,
        role=normalize_role(role_name),
        jti=jti,
        token_exp_ts=int(payload["exp"]),
    )


def require_roles(*allowed_roles: str) -> Callable[..., AuthenticatedUser]:
    normalized_allowed = {normalize_role(r) for r in allowed_roles}

    def _checker(current: AuthenticatedUser = Depends(get_current_user)) -> AuthenticatedUser:
        if current.role not in normalized_allowed:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Insufficient permissions. Required role: {sorted(normalized_allowed)}",
            )
        return current

    return _checker
