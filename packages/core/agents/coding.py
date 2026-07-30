from __future__ import annotations

from packages.core.agents.base import AgentContext, AgentResult


class CodingAgent:
    name = "coding-agent"

    async def run(self, context: AgentContext) -> AgentResult:
        system = (
            "You are the Coding Agent. Convert the plan and research into implementation-ready technical output. "
            "Favor clean architecture, validation, tests, and maintainable interfaces."
        )
        content = await context.llm.generate(
            system,
            f"Prompt:\n{context.prompt}\n\nPlan:\n{context.artifacts.get('plan')}\n\n"
            f"Research:\n{context.artifacts.get('research')}",
        )
        context.artifacts["implementation"] = content
        return AgentResult(self.name, content, {"artifact": "implementation"})

