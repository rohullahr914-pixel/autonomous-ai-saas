from __future__ import annotations

from packages.core.agents.base import AgentContext, AgentResult
from packages.core.agents.memory import MemoryStore


class MemoryAgent:
    name = "memory-agent"

    async def run(self, context: AgentContext) -> AgentResult:
        store = MemoryStore(context.session)
        content = (
            f"Prompt: {context.prompt}\n"
            f"Plan: {context.artifacts.get('plan')}\n"
            f"Implementation: {context.artifacts.get('implementation')}\n"
            f"QA: {context.artifacts.get('qa')}"
        )
        entry = await store.add(
            owner_user_id=context.owner_user_id,
            namespace="agent",
            content=content,
            metadata={"run_id": str(context.run_id)},
        )
        return AgentResult(self.name, f"Stored long-term memory entry {entry.id}.", {"memory_id": str(entry.id)})

