from __future__ import annotations

import uuid
from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator

from packages.core.models import JobStatus, RunStatus, UserRole


class BaseReadModel(BaseModel):
    model_config = ConfigDict(from_attributes=True, populate_by_name=True)


class UserCreate(BaseModel):
    email: EmailStr
    full_name: str = Field(min_length=1, max_length=200)
    password: str = Field(min_length=10, max_length=128)


class UserUpdate(BaseModel):
    full_name: str | None = Field(default=None, min_length=1, max_length=200)
    role: UserRole | None = None
    is_active: bool | None = None


class UserRead(BaseReadModel):
    id: uuid.UUID
    email: EmailStr
    full_name: str
    role: UserRole
    is_active: bool
    created_at: datetime


class LoginRequest(BaseModel):
    email: EmailStr
    password: str = Field(min_length=1, max_length=128)


class TokenResponse(BaseModel):
    access_token: str
    token_type: Literal["bearer"] = "bearer"
    expires_in: int
    csrf_token: str
    user: UserRead


class ApiKeyCreate(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    scopes: list[str] = Field(default_factory=lambda: ["api:read", "api:write"])
    expires_at: datetime | None = None


class ApiKeyRead(BaseReadModel):
    id: uuid.UUID
    name: str
    prefix: str
    last_four: str
    scopes: list[str]
    is_active: bool
    expires_at: datetime | None
    created_at: datetime


class ApiKeyCreated(BaseModel):
    api_key: str
    record: ApiKeyRead


class SecretCreate(BaseModel):
    name: str = Field(min_length=1, max_length=120, pattern=r"^[A-Za-z0-9_.:-]+$")
    value: str = Field(min_length=1, max_length=20000)


class SecretRead(BaseReadModel):
    id: uuid.UUID
    name: str
    created_at: datetime
    updated_at: datetime


class MemoryCreate(BaseModel):
    namespace: str = Field(default="default", min_length=1, max_length=120)
    content: str = Field(min_length=1, max_length=50000)
    metadata: dict[str, Any] = Field(default_factory=dict)


class MemorySearch(BaseModel):
    namespace: str = Field(default="default", min_length=1, max_length=120)
    query: str = Field(min_length=1, max_length=5000)
    limit: int = Field(default=5, ge=1, le=25)


class MemoryRead(BaseReadModel):
    id: uuid.UUID
    namespace: str
    content: str
    metadata: dict[str, Any] = Field(default_factory=dict, validation_alias="extra", serialization_alias="metadata")
    created_at: datetime
    score: float | None = None


class AgentRunRequest(BaseModel):
    prompt: str = Field(min_length=1, max_length=50000)
    async_execution: bool = True


class AgentRunRead(BaseReadModel):
    id: uuid.UUID
    prompt: str
    status: RunStatus
    result: dict[str, Any]
    error: str | None
    created_at: datetime
    updated_at: datetime


class AgentMessageRead(BaseReadModel):
    id: uuid.UUID
    run_id: uuid.UUID
    agent_name: str
    role: str
    content: str
    metadata: dict[str, Any] = Field(default_factory=dict, validation_alias="extra", serialization_alias="metadata")
    created_at: datetime


class WorkflowDefinition(BaseModel):
    nodes: list[dict[str, Any]] = Field(default_factory=list)
    edges: list[dict[str, str]] = Field(default_factory=list)

    @field_validator("nodes")
    @classmethod
    def require_node_ids(cls, value: list[dict[str, Any]]) -> list[dict[str, Any]]:
        ids = [node.get("id") for node in value]
        if any(not item for item in ids):
            raise ValueError("Every workflow node requires an id.")
        if len(set(ids)) != len(ids):
            raise ValueError("Workflow node ids must be unique.")
        return value


class WorkflowCreate(BaseModel):
    name: str = Field(min_length=1, max_length=160)
    description: str = Field(default="", max_length=5000)
    definition: WorkflowDefinition
    is_active: bool = True
    schedule_cron: str | None = Field(default=None, max_length=120)


class WorkflowUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=160)
    description: str | None = Field(default=None, max_length=5000)
    definition: WorkflowDefinition | None = None
    is_active: bool | None = None
    schedule_cron: str | None = Field(default=None, max_length=120)


class WorkflowRead(BaseReadModel):
    id: uuid.UUID
    owner_user_id: uuid.UUID | None
    name: str
    description: str
    definition: dict[str, Any]
    is_active: bool
    schedule_cron: str | None
    created_at: datetime
    updated_at: datetime


class WorkflowExecuteRequest(BaseModel):
    input: dict[str, Any] = Field(default_factory=dict)
    async_execution: bool = True


class WorkflowRunRead(BaseReadModel):
    id: uuid.UUID
    workflow_id: uuid.UUID | None
    status: RunStatus
    input: dict[str, Any]
    output: dict[str, Any]
    error: str | None
    created_at: datetime
    started_at: datetime | None
    completed_at: datetime | None


class JobRead(BaseReadModel):
    id: uuid.UUID
    type: str
    status: JobStatus
    payload: dict[str, Any]
    result: dict[str, Any]
    error: str | None
    attempts: int
    max_attempts: int
    run_at: datetime
    created_at: datetime
    updated_at: datetime


class AnalyticsSummary(BaseModel):
    users: int
    agent_runs: int
    workflow_runs: int
    queued_jobs: int
    failed_jobs: int
    recent_events: list[dict[str, Any]]


class HealthRead(BaseModel):
    status: Literal["ok", "degraded"]
    service: str
    version: str
    checks: dict[str, str]
