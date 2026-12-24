import pytest
from starlette.testclient import TestClient
from mcp.server.fastmcp import FastMCP

import burhan_mcp.http_server as http_server


class _FakeMemoryService:
    def backup_snapshot_files(self):
        return {
            "memory.json": b'{"memory":true}',
            "kae-ledger.json": b'{"ledger":true}',
            "trusted-keys.json": b'{"keys":true}',
        }


def _test_app(monkeypatch, token="test-secret"):
    server = FastMCP("BURHAN test")
    monkeypatch.setattr(http_server, "build_service", lambda: _FakeMemoryService())
    monkeypatch.setattr(http_server, "create_server", lambda service=None: server)
    return http_server.create_http_app(token=token)


def test_http_app_requires_bearer_token(monkeypatch):
    monkeypatch.setattr(http_server, "build_service", lambda: _FakeMemoryService())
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

def test_backup_endpoint_requires_separate_admin_token(monkeypatch):
    monkeypatch.setenv("BURHAN_BACKUP_TOKEN", "admin-secret-0123456789-0123456789")
    monkeypatch.setenv("BURHAN_BACKUP_PUBLIC_KEY", "configured")
    app = _test_app(monkeypatch)
    response = TestClient(app).post("/admin/backup")
    assert response.status_code == 401
    assert response.headers["www-authenticate"] == "Bearer"


def test_backup_endpoint_returns_only_encrypted_bundle(monkeypatch):
    monkeypatch.setenv("BURHAN_BACKUP_TOKEN", "admin-secret-0123456789-0123456789")
    monkeypatch.setenv("BURHAN_BACKUP_PUBLIC_KEY", "configured")
    monkeypatch.setattr(
        http_server,
        "create_encrypted_backup",
        lambda files, public_key: b"BRHREC01-encrypted-payload",
    )
    app = _test_app(monkeypatch)
    response = TestClient(app).post(
        "/admin/backup", headers={"Authorization": "Bearer admin-secret-0123456789-0123456789"}
    )
    assert response.status_code == 200
    assert response.content == b"BRHREC01-encrypted-payload"
    assert response.headers["cache-control"] == "no-store"
    assert response.headers["content-type"] == "application/octet-stream"


def test_backup_endpoint_fails_closed_when_not_configured(monkeypatch):
    monkeypatch.delenv("BURHAN_BACKUP_TOKEN", raising=False)
    monkeypatch.delenv("BURHAN_BACKUP_PUBLIC_KEY", raising=False)
    app = _test_app(monkeypatch)
    response = TestClient(app).post(
        "/admin/backup", headers={"Authorization": "Bearer test-secret"}
    )
    assert response.status_code == 503

