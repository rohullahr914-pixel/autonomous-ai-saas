from __future__ import annotations

from fastapi import APIRouter, Depends
from sqlalchemy import select

from apps.api.deps import Principal, SessionDep, require_permission
from packages.core.models import AuditLog

router = APIRouter(prefix="/audit", tags=["Audit"])


@router.get("")
async def audit_logs(
    session: SessionDep,
    _: Principal = Depends(require_permission("audit:read")),
) -> list[dict]:
    rows = (await session.execute(select(AuditLog).order_by(AuditLog.created_at.desc()).limit(200))).scalars()
    return [
        {
            "id": str(row.id),
            "actor_user_id": str(row.actor_user_id) if row.actor_user_id else None,
            "action": row.action,
            "resource_type": row.resource_type,
            "resource_id": row.resource_id,
            "ip_address": row.ip_address,
            "metadata": row.extra,
            "created_at": row.created_at.isoformat(),
        }
        for row in rows
    ]

