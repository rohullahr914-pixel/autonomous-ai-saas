from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy import select

from apps.api.deps import Principal, SessionDep, require_permission
from packages.core.audit import record_audit
from packages.core.models import ApiKey
from packages.core.schemas import ApiKeyCreate, ApiKeyCreated, ApiKeyRead
from packages.core.security import generate_api_key

router = APIRouter(prefix="/api-keys", tags=["API Keys"])


@router.get("", response_model=list[ApiKeyRead])
async def list_api_keys(
    session: SessionDep,
    principal: Principal = Depends(require_permission("apikeys:read")),
) -> list[ApiKey]:
    result = await session.execute(
        select(ApiKey).where(ApiKey.user_id == principal.user_id).order_by(ApiKey.created_at.desc())
    )
    return list(result.scalars())


@router.post("", response_model=ApiKeyCreated, status_code=status.HTTP_201_CREATED)
async def create_api_key(
    payload: ApiKeyCreate,
    request: Request,
    session: SessionDep,
    principal: Principal = Depends(require_permission("apikeys:write")),
) -> ApiKeyCreated:
    raw_key, prefix, last_four, key_hash = generate_api_key()
    record = ApiKey(
        user_id=principal.user_id,
        name=payload.name,
        prefix=prefix,
        last_four=last_four,
        key_hash=key_hash,
        scopes=payload.scopes,
        expires_at=payload.expires_at,
    )
    session.add(record)
    await session.flush()
    await record_audit(
        session,
        action="api_key.created",
        resource_type="api_key",
        resource_id=str(record.id),
        actor_user_id=principal.user_id,
        ip_address=request.client.host if request.client else None,
        user_agent=request.headers.get("user-agent"),
    )
    await session.commit()
    return ApiKeyCreated(api_key=raw_key, record=ApiKeyRead.model_validate(record))


@router.delete("/{api_key_id}", status_code=status.HTTP_204_NO_CONTENT)
async def revoke_api_key(
    api_key_id: uuid.UUID,
    request: Request,
    session: SessionDep,
    principal: Principal = Depends(require_permission("apikeys:write")),
) -> None:
    record = await session.get(ApiKey, api_key_id)
    if record is None or record.user_id != principal.user_id:
        raise HTTPException(status_code=404, detail="API key not found.")
    record.is_active = False
    await record_audit(
        session,
        action="api_key.revoked",
        resource_type="api_key",
        resource_id=str(record.id),
        actor_user_id=principal.user_id,
        ip_address=request.client.host if request.client else None,
        user_agent=request.headers.get("user-agent"),
    )
    await session.commit()

