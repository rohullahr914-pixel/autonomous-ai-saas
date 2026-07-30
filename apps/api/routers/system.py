from __future__ import annotations

from fastapi import APIRouter
from sqlalchemy import text

from packages.core.db import AsyncSessionLocal
from packages.core.redis import get_redis
from packages.core.schemas import HealthRead

router = APIRouter(tags=["System"])


@router.get("/health", response_model=HealthRead)
async def health() -> HealthRead:
    checks: dict[str, str] = {}
    status = "ok"
    try:
        async with AsyncSessionLocal() as session:
            await session.execute(text("select 1"))
        checks["database"] = "ok"
    except Exception as exc:
        checks["database"] = f"error: {exc}"
        status = "degraded"
    try:
        await get_redis().ping()
        checks["redis"] = "ok"
    except Exception as exc:
        checks["redis"] = f"error: {exc}"
        status = "degraded"
    return HealthRead(status=status, service="api", version="1.0.0", checks=checks)


@router.get("/ready", response_model=HealthRead)
async def ready() -> HealthRead:
    return await health()

