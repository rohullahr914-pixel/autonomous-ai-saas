from __future__ import annotations

from fastapi.testclient import TestClient

from apps.api.main import app


def test_openapi_document_exposes_platform_tags() -> None:
    client = TestClient(app)
    response = client.get("/openapi.json")
    assert response.status_code == 200
    schema = response.json()
    tag_names = {tag["name"] for tag in schema["tags"]}
    assert {"Authentication", "AI Agents", "Workflows", "Memory", "Audit"}.issubset(tag_names)

