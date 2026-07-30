from __future__ import annotations

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import HTMLResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from prometheus_fastapi_instrumentator import Instrumentator

from apps.api.routers import agents, analytics, apikeys, audit, auth, jobs, memory, secrets, system, users, workflows, ws
from packages.core.config import get_settings
from packages.core.middleware import CSRFMiddleware, RateLimitMiddleware, SecurityHeadersMiddleware
from packages.core.observability.logging import configure_logging

configure_logging()
settings = get_settings()
settings.assert_production_ready()

app = FastAPI(
    title=settings.app_name,
    version="1.0.0",
    description=(
        "Autonomous AI SaaS API with JWT auth, RBAC, multi-agent orchestration, RAG memory, "
        "workflow automation, WebSockets, audit logs, and operational telemetry."
    ),
    contact={"name": "Platform Engineering"},
    license_info={"name": "Proprietary"},
    openapi_tags=[
        {"name": "Authentication", "description": "JWT login, registration, and session identity."},
        {"name": "Users", "description": "RBAC-protected user management."},
        {"name": "AI Agents", "description": "Multi-agent task execution and agent messages."},
        {"name": "Memory", "description": "Long-term memory and vector search."},
        {"name": "Workflows", "description": "Automation builder definitions and executions."},
        {"name": "Jobs", "description": "Background job status."},
        {"name": "Analytics", "description": "Operational and usage analytics."},
        {"name": "Audit", "description": "Security audit trail."},
        {"name": "System", "description": "Health and readiness endpoints."},
        {"name": "WebSockets", "description": "Real-time platform events."},
    ],
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)
app.add_middleware(CSRFMiddleware)
app.add_middleware(SecurityHeadersMiddleware)
app.add_middleware(RateLimitMiddleware)

app.mount("/static", StaticFiles(directory="apps/api/static"), name="static")
templates = Jinja2Templates(directory="apps/api/templates")

api_prefix = "/api/v1"
app.include_router(auth.router, prefix=api_prefix)
app.include_router(users.router, prefix=api_prefix)
app.include_router(apikeys.router, prefix=api_prefix)
app.include_router(secrets.router, prefix=api_prefix)
app.include_router(memory.router, prefix=api_prefix)
app.include_router(agents.router, prefix=api_prefix)
app.include_router(workflows.router, prefix=api_prefix)
app.include_router(jobs.router, prefix=api_prefix)
app.include_router(analytics.router, prefix=api_prefix)
app.include_router(audit.router, prefix=api_prefix)
app.include_router(system.router)
app.include_router(ws.router)

Instrumentator().instrument(app).expose(app, endpoint="/metrics", include_in_schema=False)


@app.get("/", response_class=HTMLResponse, include_in_schema=False)
async def dashboard(request: Request) -> HTMLResponse:
    return templates.TemplateResponse(
        "dashboard.html",
        {"request": request, "app_name": settings.app_name, "api_prefix": api_prefix},
    )

