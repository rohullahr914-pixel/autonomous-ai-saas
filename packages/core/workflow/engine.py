from __future__ import annotations

import uuid
from collections import defaultdict, deque
from datetime import datetime, timezone
from typing import Any
from urllib.parse import urlparse

import httpx
from jinja2.sandbox import SandboxedEnvironment
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from packages.core.agents.memory import MemoryStore
from packages.core.agents.orchestrator import MultiAgentOrchestrator
from packages.core.jobs import publish_event
from packages.core.models import RunStatus, UsageMetric, Workflow, WorkflowRun

env = SandboxedEnvironment(autoescape=False)


class WorkflowValidationError(ValueError):
    """Raised when a workflow definition is invalid."""


ALLOWED_NODE_TYPES = {
    "trigger.manual",
    "trigger.schedule",
    "action.transform",
    "action.http",
    "action.ai_task",
    "action.memory_write",
    "action.memory_search",
    "action.notify",
}


def validate_workflow_definition(definition: dict[str, Any]) -> None:
    nodes = definition.get("nodes", [])
    edges = definition.get("edges", [])
    if not isinstance(nodes, list) or not nodes:
        raise WorkflowValidationError("Workflow requires at least one node.")
    node_ids = {node.get("id") for node in nodes}
    if None in node_ids or len(node_ids) != len(nodes):
        raise WorkflowValidationError("Workflow node ids must be present and unique.")
    invalid_types = [node.get("type") for node in nodes if node.get("type") not in ALLOWED_NODE_TYPES]
    if invalid_types:
        raise WorkflowValidationError(f"Unsupported node types: {', '.join(invalid_types)}")
    for edge in edges:
        if edge.get("source") not in node_ids or edge.get("target") not in node_ids:
            raise WorkflowValidationError("Workflow edge references an unknown node.")
    _topological_order(nodes, edges)


def _topological_order(nodes: list[dict[str, Any]], edges: list[dict[str, str]]) -> list[str]:
    ids = [node["id"] for node in nodes]
    indegree = dict.fromkeys(ids, 0)
    adjacency: dict[str, list[str]] = defaultdict(list)
    for edge in edges:
        adjacency[edge["source"]].append(edge["target"])
        indegree[edge["target"]] += 1
    queue: deque[str] = deque([node_id for node_id in ids if indegree[node_id] == 0])
    order: list[str] = []
    while queue:
        node_id = queue.popleft()
        order.append(node_id)
        for target in adjacency[node_id]:
            indegree[target] -= 1
            if indegree[target] == 0:
                queue.append(target)
    if len(order) != len(ids):
        raise WorkflowValidationError("Workflow graph cannot contain cycles.")
    return order


class WorkflowEngine:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def execute_run(self, run_id: uuid.UUID) -> WorkflowRun:
        run = (await self.session.execute(select(WorkflowRun).where(WorkflowRun.id == run_id))).scalar_one()
        workflow = (
            await self.session.execute(select(Workflow).where(Workflow.id == run.workflow_id))
        ).scalar_one()
        return await self.execute(workflow=workflow, run=run)

    async def execute(self, *, workflow: Workflow, run: WorkflowRun) -> WorkflowRun:
        validate_workflow_definition(workflow.definition)
        run.status = RunStatus.RUNNING
        run.started_at = datetime.now(timezone.utc)
        await self.session.flush()
        await publish_event("workflow.run.started", {"run_id": str(run.id), "workflow_id": str(workflow.id)})
        context: dict[str, Any] = {"input": run.input, "nodes": {}}
        try:
            nodes = {node["id"]: node for node in workflow.definition["nodes"]}
            for node_id in _topological_order(workflow.definition["nodes"], workflow.definition.get("edges", [])):
                node = nodes[node_id]
                output = await self._execute_node(node, context, workflow.owner_user_id)
                context["nodes"][node_id] = output
                await publish_event(
                    "workflow.node.completed",
                    {"run_id": str(run.id), "node_id": node_id, "output": output},
                )
            run.output = {"nodes": context["nodes"]}
            run.status = RunStatus.COMPLETED
            run.completed_at = datetime.now(timezone.utc)
            self.session.add(UsageMetric(owner_user_id=workflow.owner_user_id, event_name="workflow_run_completed"))
            await publish_event("workflow.run.completed", {"run_id": str(run.id), "workflow_id": str(workflow.id)})
        except Exception as exc:
            run.status = RunStatus.FAILED
            run.error = str(exc)
            run.completed_at = datetime.now(timezone.utc)
            await publish_event("workflow.run.failed", {"run_id": str(run.id), "error": str(exc)})
        await self.session.flush()
        return run

    async def _execute_node(
        self, node: dict[str, Any], context: dict[str, Any], owner_user_id: uuid.UUID | None
    ) -> dict[str, Any]:
        node_type = node["type"]
        config = node.get("config", {})
        if node_type.startswith("trigger."):
            return {"triggered": True, "input": context["input"]}
        if node_type == "action.transform":
            text = self._render(config.get("template", "{{ input }}"), context)
            return {"text": text}
        if node_type == "action.http":
            return await self._http_action(config, context)
        if node_type == "action.ai_task":
            prompt = self._render(config.get("prompt", "{{ input }}"), context)
            run = await MultiAgentOrchestrator(self.session).run_to_completion(
                owner_user_id=owner_user_id, prompt=prompt
            )
            return {"agent_run_id": str(run.id), "status": run.status.value, "result": run.result}
        if node_type == "action.memory_write":
            content = self._render(config.get("content", "{{ input }}"), context)
            namespace = config.get("namespace", "workflow")
            entry = await MemoryStore(self.session).add(
                owner_user_id=owner_user_id,
                namespace=namespace,
                content=content,
                metadata={"source": "workflow"},
            )
            return {"memory_id": str(entry.id), "namespace": namespace}
        if node_type == "action.memory_search":
            query = self._render(config.get("query", "{{ input }}"), context)
            namespace = config.get("namespace", "workflow")
            results = await MemoryStore(self.session).search(
                owner_user_id=owner_user_id,
                namespace=namespace,
                query=query,
                limit=int(config.get("limit", 5)),
            )
            return {
                "results": [
                    {"id": str(item.entry.id), "content": item.entry.content, "score": item.score}
                    for item in results
                ]
            }
        if node_type == "action.notify":
            message = self._render(config.get("message", "Workflow notification"), context)
            await publish_event("workflow.notification", {"message": message})
            return {"sent": True, "message": message}
        raise WorkflowValidationError(f"Unsupported node type: {node_type}")

    async def _http_action(self, config: dict[str, Any], context: dict[str, Any]) -> dict[str, Any]:
        url = self._render(config["url"], context)
        parsed = urlparse(url)
        if parsed.scheme not in {"http", "https"} or not parsed.netloc:
            raise WorkflowValidationError("HTTP action requires an absolute http or https URL.")
        method = config.get("method", "GET").upper()
        headers = config.get("headers", {})
        json_body = config.get("json")
        if isinstance(json_body, str):
            json_body = self._render(json_body, context)
        async with httpx.AsyncClient(timeout=30) as client:
            response = await client.request(method, url, headers=headers, json=json_body)
        return {
            "status_code": response.status_code,
            "headers": dict(response.headers),
            "body": response.text[:20000],
        }

    @staticmethod
    def _render(template: str, context: dict[str, Any]) -> str:
        return env.from_string(template).render(**context)
