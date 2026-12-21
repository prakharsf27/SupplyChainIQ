"""Password hashing (bcrypt), JWT creation/verification, and role normalization."""

from __future__ import annotations

import uuid
from datetime import UTC, datetime, timedelta
from typing import Any

import bcrypt
import jwt

from app.core.config import get_settings

# Canonical RBAC roles mapped cleanly with backward compatibility for Phase 2 role seeds.
ROLE_ALIASES: dict[str, str] = {
    "admin": "admin",
    "administrator": "admin",
    "analyst": "analyst",
    "operations_manager": "analyst",
    "viewer": "viewer",
    "business_analyst": "viewer",
}

CANONICAL_ROLES: tuple[tuple[str, str], ...] = (
    ("admin", "Full system administration, user management, and pipeline monitoring"),
    ("analyst", "Analytics, ML predictions, inventory simulations, and reports"),
    ("viewer", "Read-only dashboard, analytics, and forecast viewing"),
)


def normalize_role(role_name: str) -> str:
    return ROLE_ALIASES.get(role_name.strip().lower(), role_name.strip().lower())


def hash_password(password: str) -> str:
    return bcrypt.hashpw(password.encode("utf-8"), bcrypt.gensalt()).decode("utf-8")


def verify_password(plain_password: str, hashed_password: str) -> bool:
    try:
        return bcrypt.checkpw(plain_password.encode("utf-8"), hashed_password.encode("utf-8"))
    except ValueError:
        return False


def create_access_token(
    subject: str,
    role: str,
    email: str,
    expires_minutes: int | None = None,
) -> tuple[str, str, datetime]:
    """Return (encoded_jwt, jti, expires_at_utc)."""
    settings = get_settings()
    now = datetime.now(UTC)
    expire_delta = timedelta(minutes=expires_minutes or settings.jwt_access_token_expire_minutes)
    expires_at = now + expire_delta
    jti = uuid.uuid4().hex
    payload: dict[str, Any] = {
        "sub": subject,
        "role": normalize_role(role),
        "email": email,
        "jti": jti,
        "iat": int(now.timestamp()),
        "exp": int(expires_at.timestamp()),
    }
    token = jwt.encode(payload, settings.jwt_secret_key, algorithm=settings.jwt_algorithm)
    return token, jti, expires_at


def decode_access_token(token: str) -> dict[str, Any]:
    settings = get_settings()
    return jwt.decode(token, settings.jwt_secret_key, algorithms=[settings.jwt_algorithm])
