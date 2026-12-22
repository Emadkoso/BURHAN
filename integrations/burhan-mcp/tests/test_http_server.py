from __future__ import annotations

import pytest
from starlette.testclient import TestClient

from burhan_mcp.http_server import create_http_app


def test_http_health_route_returns_ok(tmp_path, monkeypatch):
    monkeypatch.setenv("BURHAN_STORAGE_PATH", str(tmp_path / "memory.json"))
    monkeypatch.setenv("BURHAN_MCP_ALLOW_WRITES", "false")

    app = create_http_app(token="test-token", allow_writes=False)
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
    monkeypatch.delenv("REMOTE_MCP_BEARER_TOKEN", raising=False)

    with pytest.raises(RuntimeError, match="BURHAN_MCP_BEARER_TOKEN is required"):
        create_http_app(token=None, allow_writes=True)

def test_railway_host_and_browser_preflight(tmp_path, monkeypatch):
    monkeypatch.setenv("BURHAN_STORAGE_PATH", str(tmp_path / "memory.json"))
    monkeypatch.setenv("BURHAN_MCP_ALLOW_WRITES", "false")
    host = "burhan-remote-mcp-production.up.railway.app"
    origin = "https://web.postman.co"
    app = create_http_app(token="test-token", allow_writes=False)
    with TestClient(app, base_url=f"https://{host}") as client:
        preflight = client.options("/mcp", headers={
            "Origin": origin,
            "Access-Control-Request-Method": "POST",
            "Access-Control-Request-Headers": "authorization,content-type",
        })
        assert preflight.status_code == 200
        assert preflight.headers["access-control-allow-origin"] == origin
        denied = client.post("/mcp", json={}, headers={"Origin": origin})
        assert denied.status_code == 401
        accepted = client.post("/mcp", json={}, headers={
            "Authorization": "Bearer test-token",
            "Accept": "application/json, text/event-stream",
            "Origin": origin,
        })
        assert accepted.status_code not in (401, 421)
        untrusted = client.post("/mcp", json={}, headers={
            "Authorization": "Bearer test-token",
            "Origin": "https://untrusted.example",
            "Accept": "application/json, text/event-stream",
        })
        assert untrusted.status_code == 421


def test_remote_requires_token_even_without_writes(monkeypatch):
    monkeypatch.delenv("BURHAN_MCP_BEARER_TOKEN", raising=False)
    monkeypatch.delenv("REMOTE_MCP_BEARER_TOKEN", raising=False)
    with pytest.raises(RuntimeError):
        create_http_app(token=None, allow_writes=False)
