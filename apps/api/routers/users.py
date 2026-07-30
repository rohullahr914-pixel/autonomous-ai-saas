from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends, HTTPException, Request
from sqlalchemy import select

from apps.api.deps import Principal, SessionDep, require_permission
from packages.core.audit import record_audit
from packages.core.models import User
from packages.core.schemas import UserRead, UserUpdate

router = APIRouter(prefix="/users", tags=["Users"])


@router.get("", response_model=list[UserRead])
async def list_users(
    session: SessionDep,
    principal: Principal = Depends(require_permission("users:read")),
) -> list[User]:
    result = await session.execute(select(User).order_by(User.created_at.desc()).limit(200))
    return list(result.scalars())


@router.patch("/{user_id}", response_model=UserRead)
async def update_user(
    user_id: uuid.UUID,
    payload: UserUpdate,
    request: Request,
    session: SessionDep,
    principal: Principal = Depends(require_permission("users:write")),
) -> User:
    user = await session.get(User, user_id)
    if user is None:
        raise HTTPException(status_code=404, detail="User not found.")
    for field, value in payload.model_dump(exclude_unset=True).items():
        setattr(user, field, value)
    await record_audit(
        session,
        action="user.updated",
        resource_type="user",
        resource_id=str(user.id),
        actor_user_id=principal.user_id,
        ip_address=request.client.host if request.client else None,
        user_agent=request.headers.get("user-agent"),
        metadata=payload.model_dump(exclude_unset=True, mode="json"),
    )
    await session.commit()
    return user

