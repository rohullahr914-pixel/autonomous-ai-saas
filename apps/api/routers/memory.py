from __future__ import annotations

from fastapi import APIRouter, Depends, Request, status

from apps.api.deps import Principal, SessionDep, require_permission
from packages.core.agents.memory import MemoryStore
from packages.core.audit import record_audit
from packages.core.schemas import MemoryCreate, MemoryRead, MemorySearch

router = APIRouter(prefix="/memory", tags=["Memory"])


@router.post("", response_model=MemoryRead, status_code=status.HTTP_201_CREATED)
async def create_memory(
    payload: MemoryCreate,
    request: Request,
    session: SessionDep,
    principal: Principal = Depends(require_permission("memory:write")),
) -> dict:
    entry = await MemoryStore(session).add(
        owner_user_id=principal.user_id,
        namespace=payload.namespace,
        content=payload.content,
        metadata=payload.metadata,
    )
    await record_audit(
        session,
        action="memory.created",
        resource_type="memory",
        resource_id=str(entry.id),
        actor_user_id=principal.user_id,
        ip_address=request.client.host if request.client else None,
        user_agent=request.headers.get("user-agent"),
    )
    await session.commit()
    return {
        "id": entry.id,
        "namespace": entry.namespace,
        "content": entry.content,
        "metadata": entry.extra,
        "created_at": entry.created_at,
        "score": None,
    }


@router.post("/search", response_model=list[MemoryRead])
async def search_memory(
    payload: MemorySearch,
    session: SessionDep,
    principal: Principal = Depends(require_permission("memory:read")),
) -> list[dict]:
    results = await MemoryStore(session).search(
        owner_user_id=principal.user_id,
        namespace=payload.namespace,
        query=payload.query,
        limit=payload.limit,
    )
    return [
        {
            "id": item.entry.id,
            "namespace": item.entry.namespace,
            "content": item.entry.content,
            "metadata": item.entry.extra,
            "created_at": item.entry.created_at,
            "score": item.score,
        }
        for item in results
    ]

