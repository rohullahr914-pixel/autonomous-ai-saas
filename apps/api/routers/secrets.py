from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy import select

from apps.api.deps import Principal, SessionDep, require_permission
from packages.core.audit import record_audit
from packages.core.models import Secret
from packages.core.schemas import SecretCreate, SecretRead
from packages.core.security import encrypt_secret

router = APIRouter(prefix="/secrets", tags=["Secrets"])


@router.get("", response_model=list[SecretRead])
async def list_secrets(
    session: SessionDep,
    principal: Principal = Depends(require_permission("secrets:read")),
) -> list[Secret]:
    result = await session.execute(
        select(Secret).where(Secret.owner_user_id == principal.user_id).order_by(Secret.created_at.desc())
    )
    return list(result.scalars())


@router.post("", response_model=SecretRead, status_code=status.HTTP_201_CREATED)
async def upsert_secret(
    payload: SecretCreate,
    request: Request,
    session: SessionDep,
    principal: Principal = Depends(require_permission("secrets:write")),
) -> Secret:
    result = await session.execute(
        select(Secret).where(Secret.owner_user_id == principal.user_id, Secret.name == payload.name)
    )
    record = result.scalar_one_or_none()
    if record is None:
        record = Secret(owner_user_id=principal.user_id, name=payload.name, encrypted_value=encrypt_secret(payload.value))
        session.add(record)
        action = "secret.created"
    else:
        record.encrypted_value = encrypt_secret(payload.value)
        action = "secret.updated"
    await session.flush()
    await record_audit(
        session,
        action=action,
        resource_type="secret",
        resource_id=str(record.id),
        actor_user_id=principal.user_id,
        ip_address=request.client.host if request.client else None,
        user_agent=request.headers.get("user-agent"),
    )
    await session.commit()
    return record


@router.delete("/{secret_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_secret(
    secret_id: uuid.UUID,
    request: Request,
    session: SessionDep,
    principal: Principal = Depends(require_permission("secrets:write")),
) -> None:
    record = await session.get(Secret, secret_id)
    if record is None or record.owner_user_id != principal.user_id:
        raise HTTPException(status_code=404, detail="Secret not found.")
    await session.delete(record)
    await record_audit(
        session,
        action="secret.deleted",
        resource_type="secret",
        resource_id=str(secret_id),
        actor_user_id=principal.user_id,
        ip_address=request.client.host if request.client else None,
        user_agent=request.headers.get("user-agent"),
    )
    await session.commit()

