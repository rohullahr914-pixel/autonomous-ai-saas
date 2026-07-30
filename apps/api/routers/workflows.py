from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy import select

from apps.api.deps import Principal, SessionDep, require_permission
from packages.core.audit import record_audit
from packages.core.jobs import enqueue_job
from packages.core.models import RunStatus, Workflow, WorkflowRun
from packages.core.schemas import (
    WorkflowCreate,
    WorkflowExecuteRequest,
    WorkflowRead,
    WorkflowRunRead,
    WorkflowUpdate,
)
from packages.core.workflow.engine import WorkflowEngine, WorkflowValidationError, validate_workflow_definition

router = APIRouter(prefix="/workflows", tags=["Workflows"])


@router.get("/node-types")
async def node_types(_: Principal = Depends(require_permission("workflows:read"))) -> list[dict[str, str]]:
    return [
        {"type": "trigger.manual", "label": "Manual Trigger"},
        {"type": "trigger.schedule", "label": "Schedule Trigger"},
        {"type": "action.transform", "label": "Transform"},
        {"type": "action.http", "label": "HTTP Request"},
        {"type": "action.ai_task", "label": "AI Task"},
        {"type": "action.memory_write", "label": "Write Memory"},
        {"type": "action.memory_search", "label": "Search Memory"},
        {"type": "action.notify", "label": "Notify"},
    ]


@router.get("", response_model=list[WorkflowRead])
async def list_workflows(
    session: SessionDep,
    principal: Principal = Depends(require_permission("workflows:read")),
) -> list[Workflow]:
    result = await session.execute(
        select(Workflow).where(Workflow.owner_user_id == principal.user_id).order_by(Workflow.created_at.desc())
    )
    return list(result.scalars())


@router.post("", response_model=WorkflowRead, status_code=status.HTTP_201_CREATED)
async def create_workflow(
    payload: WorkflowCreate,
    request: Request,
    session: SessionDep,
    principal: Principal = Depends(require_permission("workflows:write")),
) -> Workflow:
    definition = payload.definition.model_dump()
    try:
        validate_workflow_definition(definition)
    except WorkflowValidationError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    workflow = Workflow(
        owner_user_id=principal.user_id,
        name=payload.name,
        description=payload.description,
        definition=definition,
        is_active=payload.is_active,
        schedule_cron=payload.schedule_cron,
    )
    session.add(workflow)
    await session.flush()
    await record_audit(
        session,
        action="workflow.created",
        resource_type="workflow",
        resource_id=str(workflow.id),
        actor_user_id=principal.user_id,
        ip_address=request.client.host if request.client else None,
        user_agent=request.headers.get("user-agent"),
    )
    await session.commit()
    return workflow


@router.get("/{workflow_id}", response_model=WorkflowRead)
async def get_workflow(
    workflow_id: uuid.UUID,
    session: SessionDep,
    principal: Principal = Depends(require_permission("workflows:read")),
) -> Workflow:
    workflow = await session.get(Workflow, workflow_id)
    if workflow is None or workflow.owner_user_id != principal.user_id:
        raise HTTPException(status_code=404, detail="Workflow not found.")
    return workflow


@router.patch("/{workflow_id}", response_model=WorkflowRead)
async def update_workflow(
    workflow_id: uuid.UUID,
    payload: WorkflowUpdate,
    request: Request,
    session: SessionDep,
    principal: Principal = Depends(require_permission("workflows:write")),
) -> Workflow:
    workflow = await session.get(Workflow, workflow_id)
    if workflow is None or workflow.owner_user_id != principal.user_id:
        raise HTTPException(status_code=404, detail="Workflow not found.")
    update_data = payload.model_dump(exclude_unset=True)
    if payload.definition is not None:
        update_data["definition"] = payload.definition.model_dump()
        try:
            validate_workflow_definition(update_data["definition"])
        except WorkflowValidationError as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc
    for field, value in update_data.items():
        setattr(workflow, field, value)
    await record_audit(
        session,
        action="workflow.updated",
        resource_type="workflow",
        resource_id=str(workflow.id),
        actor_user_id=principal.user_id,
        ip_address=request.client.host if request.client else None,
        user_agent=request.headers.get("user-agent"),
    )
    await session.commit()
    return workflow


@router.post("/{workflow_id}/execute", response_model=WorkflowRunRead, status_code=status.HTTP_202_ACCEPTED)
async def execute_workflow(
    workflow_id: uuid.UUID,
    payload: WorkflowExecuteRequest,
    session: SessionDep,
    principal: Principal = Depends(require_permission("workflows:write")),
) -> WorkflowRun:
    workflow = await session.get(Workflow, workflow_id)
    if workflow is None or workflow.owner_user_id != principal.user_id:
        raise HTTPException(status_code=404, detail="Workflow not found.")
    run = WorkflowRun(
        workflow_id=workflow.id,
        owner_user_id=principal.user_id,
        status=RunStatus.QUEUED,
        input=payload.input,
    )
    session.add(run)
    await session.flush()
    if payload.async_execution:
        await enqueue_job(
            session,
            job_type="workflow.run",
            payload={"run_id": str(run.id), "workflow_id": str(workflow.id)},
        )
    else:
        await WorkflowEngine(session).execute(workflow=workflow, run=run)
    await session.commit()
    return run


@router.get("/{workflow_id}/runs", response_model=list[WorkflowRunRead])
async def workflow_runs(
    workflow_id: uuid.UUID,
    session: SessionDep,
    principal: Principal = Depends(require_permission("workflows:read")),
) -> list[WorkflowRun]:
    workflow = await session.get(Workflow, workflow_id)
    if workflow is None or workflow.owner_user_id != principal.user_id:
        raise HTTPException(status_code=404, detail="Workflow not found.")
    result = await session.execute(
        select(WorkflowRun).where(WorkflowRun.workflow_id == workflow_id).order_by(WorkflowRun.created_at.desc())
    )
    return list(result.scalars())

