from __future__ import annotations

import uuid

from fastapi import Depends, FastAPI, Header, HTTPException, status
from prometheus_fastapi_instrumentator import Instrumentator
from pydantic import BaseModel, Field
from sqlalchemy import text

from packages.core.agents.orchestrator import MultiAgentOrchestrator
from packages.core.config import get_settings
from packages.core.db import AsyncSessionLocal, get_session
from packages.core.observability.logging import configure_logging
from packages.core.redis import get_redis

configure_logging()
settings = get_settings()
settings.assert_production_ready()

app = FastAPI(
    title="Agent Service",
    version="1.0.0",
    description="Dedicated microservice for executing multi-agent AI runs.",
)
Instrumentator().instrument(app).expose(app, endpoint="/metrics", include_in_schema=False)


class AgentRunPayload(BaseModel):
    owner_user_id: uuid.UUID | None = None
    prompt: str = Field(min_length=1, max_length=50000)


def require_internal_token(x_internal_token: str | None = Header(default=None)) -> None:
    if x_internal_token != settings.secret_key.get_secret_value():
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid internal token.")


@app.get("/health")
async def health() -> dict[str, str]:
    checks = {}
    async with AsyncSessionLocal() as session:
        await session.execute(text("select 1"))
    checks["database"] = "ok"
    await get_redis().ping()
    checks["redis"] = "ok"
    return {"status": "ok", "service": "agent-service", **checks}


@app.post("/internal/agent-runs", dependencies=[Depends(require_internal_token)])
async def create_and_execute(payload: AgentRunPayload, session=Depends(get_session)) -> dict:
    run = await MultiAgentOrchestrator(session).run_to_completion(
        owner_user_id=payload.owner_user_id,
        prompt=payload.prompt,
    )
    await session.commit()
    return {"run_id": str(run.id), "status": run.status.value, "result": run.result, "error": run.error}


@app.post("/internal/agent-runs/{run_id}/execute", dependencies=[Depends(require_internal_token)])
async def execute_existing(run_id: uuid.UUID, session=Depends(get_session)) -> dict:
    run = await MultiAgentOrchestrator(session).run_existing(run_id)
    await session.commit()
    return {"run_id": str(run.id), "status": run.status.value, "result": run.result, "error": run.error}
