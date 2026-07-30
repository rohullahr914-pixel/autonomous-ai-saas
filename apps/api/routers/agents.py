from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select

from apps.api.deps import Principal, SessionDep, require_permission
from packages.core.agents.orchestrator import MultiAgentOrchestrator
from packages.core.jobs import enqueue_job
from packages.core.models import AgentMessage, AgentRun
from packages.core.schemas import AgentMessageRead, AgentRunRead, AgentRunRequest

router = APIRouter(prefix="/agents", tags=["AI Agents"])


@router.post("/runs", response_model=AgentRunRead, status_code=status.HTTP_202_ACCEPTED)
async def create_agent_run(
    payload: AgentRunRequest,
    session: SessionDep,
    principal: Principal = Depends(require_permission("agents:run")),
) -> AgentRun:
    orchestrator = MultiAgentOrchestrator(session)
    if payload.async_execution:
        run = await orchestrator.create_run(owner_user_id=principal.user_id, prompt=payload.prompt)
        await enqueue_job(session, job_type="agent.run", payload={"run_id": str(run.id)})
        await session.commit()
        return run
    run = await orchestrator.run_to_completion(owner_user_id=principal.user_id, prompt=payload.prompt)
    await session.commit()
    return run


@router.get("/runs", response_model=list[AgentRunRead])
async def list_agent_runs(
    session: SessionDep,
    principal: Principal = Depends(require_permission("agents:run")),
) -> list[AgentRun]:
    result = await session.execute(
        select(AgentRun)
        .where(AgentRun.owner_user_id == principal.user_id)
        .order_by(AgentRun.created_at.desc())
        .limit(100)
    )
    return list(result.scalars())


@router.get("/runs/{run_id}", response_model=AgentRunRead)
async def get_agent_run(
    run_id: uuid.UUID,
    session: SessionDep,
    principal: Principal = Depends(require_permission("agents:run")),
) -> AgentRun:
    run = await session.get(AgentRun, run_id)
    if run is None or run.owner_user_id != principal.user_id:
        raise HTTPException(status_code=404, detail="Agent run not found.")
    return run


@router.get("/runs/{run_id}/messages", response_model=list[AgentMessageRead])
async def get_agent_messages(
    run_id: uuid.UUID,
    session: SessionDep,
    principal: Principal = Depends(require_permission("agents:run")),
) -> list[AgentMessage]:
    run = await session.get(AgentRun, run_id)
    if run is None or run.owner_user_id != principal.user_id:
        raise HTTPException(status_code=404, detail="Agent run not found.")
    result = await session.execute(
        select(AgentMessage).where(AgentMessage.run_id == run_id).order_by(AgentMessage.created_at.asc())
    )
    return list(result.scalars())

