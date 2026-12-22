from __future__ import annotations

import pytest
from starlette.testclient import TestClient

from burhan_mcp.http_server import create_http_app


def test_http_health_route_returns_ok(tmp_path, monkeypatch):
    monkeypatch.setenv("BURHAN_STORAGE_PATH", str(tmp_path / "memory.json"))
    monkeypatch.setenv("BURHAN_MCP_ALLOW_WRITES", "false")

    app = create_http_app(token=None, allow_writes=False)
    with TestClient(app) as client:
        response = client.get("/health")

    assert response.status_code == 200
    assert response.json() == {"status": "ok", "service": "burhan-remote-mcp"}


def test_mcp_route_requires_configured_bearer_token(tmp_path, monkeypatch):
    monkeypatch.setenv("BURHAN_STORAGE_PATH", str(tmp_path / "memory.json"))
    monkeypatch.setenv("BURHAN_MCP_ALLOW_WRITES", "false")

    app = create_http_app(token="test-token", allow_writes=False)
    with TestClient(app) as client:
        denied = client.post("/mcp", json={})
        accepted_by_auth_layer = client.post(
            "/mcp",
            json={},
            headers={
                "Authorization": "Bearer test-token",
                "Accept": "application/json, text/event-stream",
            },
        )

    assert denied.status_code == 401
    assert accepted_by_auth_layer.status_code != 401


def test_public_writes_are_rejected_without_bearer_token(monkeypatch):
    monkeypatch.setenv("BURHAN_MCP_ALLOW_WRITES", "true")
    monkeypatch.delenv("BURHAN_MCP_BEARER_TOKEN", raising=False)

    with pytest.raises(RuntimeError, match="BURHAN_MCP_BEARER_TOKEN is required"):
        create_http_app(token=None, allow_writes=True)
