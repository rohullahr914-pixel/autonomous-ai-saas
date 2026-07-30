from __future__ import annotations

from packages.core.agents.base import AgentContext, AgentResult


class PlanningAgent:
    name = "planning-agent"

    async def run(self, context: AgentContext) -> AgentResult:
        system = (
            "You are the Planning Agent. Decompose the request into concrete, ordered work packages "
            "with acceptance criteria and dependencies."
        )
        content = await context.llm.generate(system, context.prompt)
        plan = [
            {"step": "understand", "description": "Identify objective, constraints, inputs, and success criteria."},
            {"step": "research", "description": "Retrieve relevant memory and facts before acting."},
            {"step": "implement", "description": "Produce the action, code, or workflow needed for the task."},
            {"step": "verify", "description": "Check correctness, risks, and regressions before returning."},
        ]
        context.artifacts["plan"] = plan
        return AgentResult(self.name, content, {"plan": plan})

