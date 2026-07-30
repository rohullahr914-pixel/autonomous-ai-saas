from __future__ import annotations

from fastapi import APIRouter, Depends
from sqlalchemy import func, select

from apps.api.deps import Principal, SessionDep, require_permission
from packages.core.models import AgentRun, AuditLog, Job, JobStatus, User, WorkflowRun
from packages.core.schemas import AnalyticsSummary

router = APIRouter(prefix="/analytics", tags=["Analytics"])


@router.get("/summary", response_model=AnalyticsSummary)
async def summary(
    session: SessionDep,
    _: Principal = Depends(require_permission("analytics:read")),
) -> AnalyticsSummary:
    users = await session.scalar(select(func.count(User.id)))
    agent_runs = await session.scalar(select(func.count(AgentRun.id)))
    workflow_runs = await session.scalar(select(func.count(WorkflowRun.id)))
    queued_jobs = await session.scalar(select(func.count(Job.id)).where(Job.status == JobStatus.QUEUED))
    failed_jobs = await session.scalar(select(func.count(Job.id)).where(Job.status == JobStatus.FAILED))
    events = (
        await session.execute(select(AuditLog).order_by(AuditLog.created_at.desc()).limit(20))
    ).scalars()
    return AnalyticsSummary(
        users=users or 0,
        agent_runs=agent_runs or 0,
        workflow_runs=workflow_runs or 0,
        queued_jobs=queued_jobs or 0,
        failed_jobs=failed_jobs or 0,
        recent_events=[
            {
                "action": event.action,
                "resource_type": event.resource_type,
                "resource_id": event.resource_id,
                "created_at": event.created_at.isoformat(),
            }
            for event in events
        ],
    )

