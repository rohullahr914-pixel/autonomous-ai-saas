from __future__ import annotations

import uuid
from datetime import datetime, timezone
from typing import Any

import structlog
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from packages.core.agents.base import AgentContext, AgentResult
from packages.core.agents.coding import CodingAgent
from packages.core.agents.llm import get_llm_provider
from packages.core.agents.memory_agent import MemoryAgent
from packages.core.agents.planning import PlanningAgent
from packages.core.agents.qa import QAAgent
from packages.core.agents.research import ResearchAgent
from packages.core.jobs import publish_event
from packages.core.models import AgentMessage, AgentRun, RunStatus, UsageMetric

logger = structlog.get_logger(__name__)


class MultiAgentOrchestrator:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session
        self.agents = [PlanningAgent(), ResearchAgent(), CodingAgent(), QAAgent(), MemoryAgent()]

    async def create_run(self, *, owner_user_id: uuid.UUID | None, prompt: str) -> AgentRun:
        run = AgentRun(owner_user_id=owner_user_id, prompt=prompt, status=RunStatus.QUEUED)
        self.session.add(run)
        await self.session.flush()
        return run

    async def run_existing(self, run_id: uuid.UUID) -> AgentRun:
        result = await self.session.execute(select(AgentRun).where(AgentRun.id == run_id))
        run = result.scalar_one()
        return await self._execute(run)

    async def run_to_completion(self, *, owner_user_id: uuid.UUID | None, prompt: str) -> AgentRun:
        run = await self.create_run(owner_user_id=owner_user_id, prompt=prompt)
        return await self._execute(run)

    async def _execute(self, run: AgentRun) -> AgentRun:
        run.status = RunStatus.RUNNING
        run.updated_at = datetime.now(timezone.utc)
        await self.session.flush()
        await self._emit(run.id, "agent.run.started", {"run_id": str(run.id)})
        context = AgentContext(
            run_id=run.id,
            owner_user_id=run.owner_user_id,
            prompt=run.prompt,
            session=self.session,
            llm=get_llm_provider(),
        )
        outputs: list[dict[str, Any]] = []
        try:
            for agent in self.agents:
                result = await agent.run(context)
                await self._record_message(run.id, result)
                outputs.append(
                    {
                        "agent": result.agent_name,
                        "content": result.content,
                        "metadata": result.metadata,
                    }
                )
                await self._emit(
                    run.id,
                    "agent.message.created",
                    {"run_id": str(run.id), "agent": result.agent_name, "content": result.content},
                )
            run.status = RunStatus.COMPLETED
            run.result = {"outputs": outputs, "artifacts": context.artifacts}
            self.session.add(UsageMetric(owner_user_id=run.owner_user_id, event_name="agent_run_completed"))
            await self._emit(run.id, "agent.run.completed", {"run_id": str(run.id)})
        except Exception as exc:
            logger.exception("agent_run_failed", run_id=str(run.id))
            run.status = RunStatus.FAILED
            run.error = str(exc)
            await self._emit(run.id, "agent.run.failed", {"run_id": str(run.id), "error": str(exc)})
        run.updated_at = datetime.now(timezone.utc)
        await self.session.flush()
        return run

    async def _record_message(self, run_id: uuid.UUID, result: AgentResult) -> None:
        self.session.add(
            AgentMessage(
                run_id=run_id,
                agent_name=result.agent_name,
                role="assistant",
                content=result.content,
                extra=result.metadata,
            )
        )
        await self.session.flush()

    async def _emit(self, run_id: uuid.UUID, event: str, payload: dict[str, Any]) -> None:
        await publish_event(event, payload)
        await publish_event(f"agent_runs:{run_id}", payload)

