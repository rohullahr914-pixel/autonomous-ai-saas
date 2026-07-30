from __future__ import annotations

import uuid
from dataclasses import dataclass, field
from typing import Any, Protocol

from sqlalchemy.ext.asyncio import AsyncSession

from packages.core.agents.llm import LLMProvider


@dataclass
class AgentContext:
    run_id: uuid.UUID
    owner_user_id: uuid.UUID | None
    prompt: str
    session: AsyncSession
    llm: LLMProvider
    artifacts: dict[str, Any] = field(default_factory=dict)


@dataclass
class AgentResult:
    agent_name: str
    content: str
    metadata: dict[str, Any] = field(default_factory=dict)


class Agent(Protocol):
    name: str

    async def run(self, context: AgentContext) -> AgentResult:
        ...

