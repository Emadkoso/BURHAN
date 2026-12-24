import pytest
from starlette.testclient import TestClient
from mcp.server.fastmcp import FastMCP

import burhan_mcp.http_server as http_server


def _test_app(monkeypatch, token="test-secret"):
    server = FastMCP("BURHAN test")
    monkeypatch.setattr(http_server, "create_server", lambda service=None: server)
    return http_server.create_http_app(token=token)


def test_http_app_requires_bearer_token(monkeypatch):
    monkeypatch.setattr(http_server, "create_server", lambda service=None: FastMCP("BURHAN test"))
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


@pytest.mark.asyncio
async def test_mcp_endpoint_passes_valid_bearer_to_protocol_app():
    called = False
    sent = []

    async def app(scope, receive, send):
        nonlocal called
        called = True
        await send({"type": "http.response.start", "status": 204, "headers": []})
        await send({"type": "http.response.body", "body": b""})

    async def receive():
        return {"type": "http.request", "body": b"", "more_body": False}

    async def send(message):
        sent.append(message)

    middleware = http_server.BearerTokenMiddleware(app, "test-secret")
    await middleware(
        {
            "type": "http",
            "method": "POST",
            "path": "/mcp",
            "headers": [(b"authorization", b"Bearer test-secret")],
        },
        receive,
        send,
    )

    assert called is True
    assert sent[0]["status"] == 204
