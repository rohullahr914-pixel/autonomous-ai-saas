from __future__ import annotations

from packages.core.agents.base import AgentContext, AgentResult
from packages.core.agents.memory import MemoryStore


class ResearchAgent:
    name = "research-agent"

    async def run(self, context: AgentContext) -> AgentResult:
        store = MemoryStore(context.session)
        memories = await store.search(
            owner_user_id=context.owner_user_id,
            namespace="agent",
            query=context.prompt,
            limit=5,
        )
        evidence = "\n".join(f"- ({item.score:.2f}) {item.entry.content}" for item in memories)
        system = (
            "You are the Research Agent. Use available long-term memory as retrieval context. "
            "If memory is sparse, explicitly reason from the provided prompt."
        )
        content = await context.llm.generate(system, f"Prompt:\n{context.prompt}\n\nRetrieved memory:\n{evidence}")
        context.artifacts["research"] = {"memory_hits": [str(item.entry.id) for item in memories], "summary": content}
        return AgentResult(self.name, content, context.artifacts["research"])

