from __future__ import annotations

from packages.core.agents.base import AgentContext, AgentResult


class QAAgent:
    name = "qa-agent"

    async def run(self, context: AgentContext) -> AgentResult:
        system = (
            "You are the QA Agent. Review the implementation for correctness, missing tests, security risks, "
            "operational issues, and acceptance criteria."
        )
        content = await context.llm.generate(
            system,
            f"Prompt:\n{context.prompt}\n\nImplementation:\n{context.artifacts.get('implementation')}",
        )
        context.artifacts["qa"] = content
        return AgentResult(self.name, content, {"artifact": "qa"})

