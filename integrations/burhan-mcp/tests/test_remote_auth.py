import os
os.environ.setdefault("REMOTE_MCP_BEARER_TOKEN", "t" * 40)

import pytest
from starlette.applications import Starlette
from starlette.middleware import Middleware
from starlette.requests import Request
from starlette.responses import JSONResponse
from starlette.routing import Route
from starlette.testclient import TestClient

from burhan_mcp.remote import BearerAuthMiddleware


async def endpoint(_: Request):
    return JSONResponse({"ok": True})


def make_client(token="a" * 40):
    app = Starlette(
        routes=[Route("/health", endpoint), Route("/mcp", endpoint, methods=["POST"])],
        middleware=[Middleware(BearerAuthMiddleware, token=token)],
    )
    return TestClient(app)


def test_health_is_public():
    response = make_client().get("/health")
    assert response.status_code == 200


@pytest.mark.parametrize("header", [None, "Basic abc", "Bearer wrong"])
def test_missing_or_invalid_bearer_is_rejected(header):
    headers = {} if header is None else {"Authorization": header}
    response = make_client().post("/mcp", headers=headers)
    assert response.status_code == 401
    assert response.headers["www-authenticate"] == "Bearer"


def test_valid_bearer_reaches_mcp_route():
    token = "z" * 48
    response = make_client(token).post(
        "/mcp", headers={"Authorization": f"Bearer {token}"}
    )
    assert response.status_code == 200


def test_app_refuses_missing_or_short_token(monkeypatch):
    from burhan_mcp import remote
    monkeypatch.setenv("REMOTE_MCP_BEARER_TOKEN", "short")
    with pytest.raises(RuntimeError, match="at least 32"):
        remote.build_app()


def test_browser_preflight_and_auth(monkeypatch):
    from burhan_mcp.remote import build_app
    monkeypatch.setenv("REMOTE_MCP_BEARER_TOKEN", "t" * 40)
    monkeypatch.setenv("BURHAN_MCP_ALLOW_WRITES", "false")
    host = "burhan-remote-mcp-production.up.railway.app"
    origin = "https://web.postman.co"
    with TestClient(build_app(), base_url=f"https://{host}") as client:
        response = client.options("/mcp/", headers={
            "Origin": origin,
            "Access-Control-Request-Method": "POST",
            "Access-Control-Request-Headers": "authorization,content-type",
        })
        assert response.status_code == 200
        assert response.headers["access-control-allow-origin"] == origin
        response = client.post("/mcp/", headers={"Origin": origin})
        assert response.status_code == 401
        assert response.headers["access-control-allow-origin"] == origin
        response = client.options("/mcp/", headers={
            "Origin": "https://untrusted.example",
            "Access-Control-Request-Method": "POST",
        })
        assert response.status_code == 400
