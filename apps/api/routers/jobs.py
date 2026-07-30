from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select

from apps.api.deps import Principal, SessionDep, require_permission
from packages.core.models import Job
from packages.core.schemas import JobRead

router = APIRouter(prefix="/jobs", tags=["Jobs"])


@router.get("", response_model=list[JobRead])
async def list_jobs(
    session: SessionDep,
    _: Principal = Depends(require_permission("jobs:read")),
) -> list[Job]:
    result = await session.execute(select(Job).order_by(Job.created_at.desc()).limit(200))
    return list(result.scalars())


@router.get("/{job_id}", response_model=JobRead)
async def get_job(
    job_id: uuid.UUID,
    session: SessionDep,
    _: Principal = Depends(require_permission("jobs:read")),
) -> Job:
    job = await session.get(Job, job_id)
    if job is None:
        raise HTTPException(status_code=404, detail="Job not found.")
    return job

