from __future__ import annotations

import uuid
from datetime import UTC, datetime

from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.deps import AuthenticatedUser, get_current_user, require_roles
from app.core.rate_limit import enforce_auth_rate_limit
from app.core.security import (
    create_access_token,
    hash_password,
    normalize_role,
    verify_password,
)
from app.db.session import get_db
from app.models import RevokedToken, Role, User
from app.schemas.auth import (
    LoginRequest,
    RegisterRequest,
    TokenResponse,
    UpdateUserRoleRequest,
    UserResponse,
)
from app.services.audit import write_audit_log

router = APIRouter(prefix="/auth", tags=["Authentication & RBAC"])


def _user_to_response(user: User, role_name: str) -> UserResponse:
    return UserResponse(
        id=user.id,
        email=user.email,
        full_name=user.full_name,
        role=normalize_role(role_name),
        is_active=user.is_active,
        created_at=user.created_at,
    )


@router.post(
    "/register",
    response_model=TokenResponse,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(enforce_auth_rate_limit)],
)
def register(
    payload: RegisterRequest,
    request: Request,
    db: Session = Depends(get_db),
) -> TokenResponse:
    email = payload.email.lower().strip()
    existing = db.execute(select(User).where(User.email == email)).scalar_one_or_none()
    if existing is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="An account with this email already exists",
        )

    # Public self-registration strictly defaults to least-privilege 'viewer' role.
    viewer_role = db.execute(select(Role).where(Role.name == "viewer")).scalar_one_or_none()
    if viewer_role is None:
        viewer_role = Role(name="viewer", description="Read-only viewer role")
        db.add(viewer_role)
        db.flush()

    user = User(
        email=email,
        full_name=payload.full_name.strip(),
        password_hash=hash_password(payload.password),
        role_id=viewer_role.id,
        is_active=True,
    )
    db.add(user)
    db.commit()
    db.refresh(user)

    token, _, expires_at = create_access_token(
        subject=str(user.id), role="viewer", email=user.email
    )
    write_audit_log(
        db,
        action="user_registered",
        resource=f"user:{user.id}",
        user_id=user.id,
        request_id=getattr(request.state, "request_id", None),
        details={"email": user.email, "role": "viewer"},
    )
    return TokenResponse(
        access_token=token,
        expires_at=expires_at,
        user=_user_to_response(user, viewer_role.name),
    )


@router.post(
    "/login",
    response_model=TokenResponse,
    dependencies=[Depends(enforce_auth_rate_limit)],
)
def login(
    payload: LoginRequest,
    request: Request,
    db: Session = Depends(get_db),
) -> TokenResponse:
    email = payload.email.lower().strip()
    row = db.execute(
        select(User, Role.name).join(Role, User.role_id == Role.id).where(User.email == email)
    ).first()
    if row is None or not verify_password(payload.password, row[0].password_hash):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password",
        )
    user, role_name = row
    if not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="User account is inactive",
        )

    canonical_role = normalize_role(role_name)
    token, _, expires_at = create_access_token(
        subject=str(user.id), role=canonical_role, email=user.email
    )
    write_audit_log(
        db,
        action="user_login",
        resource=f"user:{user.id}",
        user_id=user.id,
        request_id=getattr(request.state, "request_id", None),
    )
    return TokenResponse(
        access_token=token,
        expires_at=expires_at,
        user=_user_to_response(user, role_name),
    )


@router.post("/logout", status_code=status.HTTP_200_OK)
def logout(
    request: Request,
    current: AuthenticatedUser = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict[str, str]:
    exists = db.execute(
        select(RevokedToken.jti).where(RevokedToken.jti == current.jti)
    ).first()
    if exists is None:
        db.add(
            RevokedToken(
                jti=current.jti,
                expires_at=datetime.fromtimestamp(current.token_exp_ts, tz=UTC),
            )
        )
        db.commit()
    write_audit_log(
        db,
        action="user_logout",
        resource=f"user:{current.id}",
        user_id=current.id,
        request_id=getattr(request.state, "request_id", None),
    )
    return {"message": "Successfully logged out and token revoked"}


@router.get("/me", response_model=UserResponse)
def get_me(
    current: AuthenticatedUser = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> UserResponse:
    user = db.execute(select(User).where(User.id == current.id)).scalar_one()
    return _user_to_response(user, current.role)


@router.get(
    "/users",
    response_model=list[UserResponse],
    dependencies=[Depends(require_roles("admin"))],
)
def list_users(db: Session = Depends(get_db)) -> list[UserResponse]:
    rows = db.execute(
        select(User, Role.name).join(Role, User.role_id == Role.id).order_by(User.created_at.desc())
    ).all()
    return [_user_to_response(u, r) for u, r in rows]


@router.patch("/users/{user_id}", response_model=UserResponse)
def update_user_role(
    user_id: uuid.UUID,
    payload: UpdateUserRoleRequest,
    request: Request,
    admin: AuthenticatedUser = Depends(require_roles("admin")),
    db: Session = Depends(get_db),
) -> UserResponse:
    user = db.execute(select(User).where(User.id == user_id)).scalar_one_or_none()
    if user is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found")

    target_role = db.execute(select(Role).where(Role.name == payload.role)).scalar_one_or_none()
    if target_role is None:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST, detail=f"Role '{payload.role}' not found"
        )
    user.role_id = target_role.id
    if payload.is_active is not None:
        user.is_active = payload.is_active
    db.commit()
    db.refresh(user)
    write_audit_log(
        db,
        action="user_role_updated",
        resource=f"user:{user.id}",
        user_id=admin.id,
        request_id=getattr(request.state, "request_id", None),
        details={"new_role": payload.role, "is_active": user.is_active},
    )
    return _user_to_response(user, target_role.name)
