import pytest
from starlette.testclient import TestClient
from mcp.server.fastmcp import FastMCP

import burhan_mcp.http_server as http_server


def _test_app(monkeypatch, token="test-secret"):
    server = FastMCP("BURHAN test")
    monkeypatch.setattr(http_server, "create_server", lambda: server)
    return http_server.create_http_app(token=token)


def test_http_app_requires_bearer_token(monkeypatch):
    monkeypatch.setattr(http_server, "create_server", lambda: FastMCP("BURHAN test"))
    with pytest.raises(RuntimeError, match="BEARER_TOKEN"):
        http_server.create_http_app(token="")


def test_health_is_available_without_mcp_auth(monkeypatch):
    app = _test_app(monkeypatch)
    response = TestClient(app).get("/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok", "service": "burhan-remote-mcp"}


def test_mcp_endpoint_rejects_missing_or_invalid_bearer(monkeypatch):
    app = _test_app(monkeypatch)
    client = TestClient(app)

    missing = client.get("/mcp")
    invalid = client.get("/mcp", headers={"Authorization": "Bearer wrong"})

    assert missing.status_code == 401
    assert invalid.status_code == 401
    assert missing.headers["www-authenticate"] == "Bearer"


def test_mcp_endpoint_passes_valid_bearer_to_protocol_app(monkeypatch):
    app = _test_app(monkeypatch)
    initialize = {
        "jsonrpc": "2.0",
        "id": 1,
        "method": "initialize",
        "params": {
            "protocolVersion": "2025-03-26",
            "capabilities": {},
            "clientInfo": {"name": "burhan-http-test", "version": "1.0"},
        },
    }
    with TestClient(app) as client:
        response = client.post(
            "/mcp",
            json=initialize,
            headers={
                "Authorization": "Bearer test-secret",
                "Accept": "application/json, text/event-stream",
            },
        )
    assert response.status_code == 200
    assert response.json()["result"]["serverInfo"]["name"] == "BURHAN Memory and Accountability"
