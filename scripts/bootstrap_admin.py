"""Secure environment-driven local Admin user bootstrap (never hardcodes passwords).

Usage:
    BOOTSTRAP_ADMIN_EMAIL=admin@supplychainiq.local \
    BOOTSTRAP_ADMIN_PASSWORD='<strong-password>' \
    BOOTSTRAP_ADMIN_NAME='System Admin' \
    backend/.venv/bin/python scripts/bootstrap_admin.py
"""

from __future__ import annotations

import os
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
BACKEND_DIR = PROJECT_ROOT / "backend"
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from sqlalchemy import select  # noqa: E402
from sqlalchemy.orm import Session  # noqa: E402

from app.core.security import hash_password  # noqa: E402
from app.db.session import get_engine  # noqa: E402
from app.models import Role, User  # noqa: E402


def main() -> int:
    email = os.environ.get("BOOTSTRAP_ADMIN_EMAIL", "").strip().lower()
    password = os.environ.get("BOOTSTRAP_ADMIN_PASSWORD", "")
    full_name = os.environ.get("BOOTSTRAP_ADMIN_NAME", "SupplyChainIQ Administrator").strip()

    if not email or len(password) < 10:
        print(
            "ERROR: Set BOOTSTRAP_ADMIN_EMAIL and BOOTSTRAP_ADMIN_PASSWORD (min 10 chars).",
            file=sys.stderr,
        )
        return 1

    engine = get_engine()
    with Session(engine) as session:
        role = session.execute(select(Role).where(Role.name == "admin")).scalar_one_or_none()
        if role is None:
            role = Role(name="admin", description="Full system administration")
            session.add(role)
            session.flush()

        existing = session.execute(select(User).where(User.email == email)).scalar_one_or_none()
        if existing is not None:
            print(f"Admin user already exists: {email} (no changes made).")
            return 0

        user = User(
            email=email,
            full_name=full_name,
            password_hash=hash_password(password),
            role_id=role.id,
            is_active=True,
        )
        session.add(user)
        session.commit()
        print(f"Created admin user: {email} (role=admin)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
