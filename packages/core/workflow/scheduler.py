from __future__ import annotations

from datetime import datetime, timezone

from croniter import croniter
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from packages.core.jobs import enqueue_job
from packages.core.models import RunStatus, Workflow, WorkflowRun


async def dispatch_due_workflows(session: AsyncSession, now: datetime | None = None) -> int:
    current = now or datetime.now(timezone.utc)
    workflows = (
        await session.execute(
            select(Workflow).where(Workflow.is_active.is_(True), Workflow.schedule_cron.is_not(None))
        )
    ).scalars()
    dispatched = 0
    for workflow in workflows:
        latest_run_at = (
            await session.execute(
                select(func.max(WorkflowRun.created_at)).where(WorkflowRun.workflow_id == workflow.id)
            )
        ).scalar_one_or_none()
        base = latest_run_at or workflow.created_at
        previous_due = croniter(workflow.schedule_cron, current).get_prev(datetime)
        if previous_due <= base:
            continue
        run = WorkflowRun(
            workflow_id=workflow.id,
            owner_user_id=workflow.owner_user_id,
            status=RunStatus.QUEUED,
            input={"scheduled_at": current.isoformat()},
        )
        session.add(run)
        await session.flush()
        await enqueue_job(
            session,
            job_type="workflow.run",
            payload={"run_id": str(run.id), "workflow_id": str(workflow.id)},
        )
        dispatched += 1
    return dispatched

