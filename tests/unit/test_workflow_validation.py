from __future__ import annotations

import pytest

from packages.core.workflow.engine import WorkflowValidationError, validate_workflow_definition


def test_valid_workflow_definition() -> None:
    validate_workflow_definition(
        {
            "nodes": [
                {"id": "manual-1", "type": "trigger.manual", "config": {}},
                {"id": "notify-1", "type": "action.notify", "config": {"message": "done"}},
            ],
            "edges": [{"source": "manual-1", "target": "notify-1"}],
        }
    )


def test_cycle_is_rejected() -> None:
    with pytest.raises(WorkflowValidationError):
        validate_workflow_definition(
            {
                "nodes": [
                    {"id": "a", "type": "trigger.manual"},
                    {"id": "b", "type": "action.notify"},
                ],
                "edges": [{"source": "a", "target": "b"}, {"source": "b", "target": "a"}],
            }
        )


def test_unknown_node_type_is_rejected() -> None:
    with pytest.raises(WorkflowValidationError):
        validate_workflow_definition({"nodes": [{"id": "x", "type": "action.unknown"}], "edges": []})

