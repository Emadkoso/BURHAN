"""Single-tenant authenticated Remote MCP endpoint for Railway."""
from __future__ import annotations

import os
import secrets

from starlette.middleware.cors import CORSMiddleware
from starlette.requests import Request
from starlette.responses import JSONResponse
from starlette.routing import Route
from mcp.server.transport_security import TransportSecuritySettings

from burhan_mcp.server import create_server


class BearerAuthMiddleware:
    """Authenticate MCP requests without buffering streaming responses."""
    def __init__(self, app, token: str):
        self.app = app
        self.token = token.encode("utf-8")

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http" or scope.get("path") == "/health":
            return await self.app(scope, receive, send)
        values = [v for k, v in scope.get("headers", []) if k.lower() == b"authorization"]
        parts = values[0].split(b" ", 1) if len(values) == 1 else []
        if (len(parts) != 2 or parts[0].lower() != b"bearer"
                or not secrets.compare_digest(parts[1], self.token)):
            response = JSONResponse({"detail": "Unauthorized"}, status_code=401,
                                    headers={"WWW-Authenticate": "Bearer"})
            return await response(scope, receive, send)
        return await self.app(scope, receive, send)


async def health(_: Request) -> JSONResponse:
    return JSONResponse({"status": "ok", "service": "burhan-remote-mcp"})


def build_app():
    token = os.environ.get("REMOTE_MCP_BEARER_TOKEN", "")
    if len(token) < 32 or token != token.strip():
        raise RuntimeError("REMOTE_MCP_BEARER_TOKEN must be at least 32 characters without surrounding whitespace")
    os.environ["BURHAN_AGENT_ID"] = "remote-default"
    os.environ["BURHAN_STORAGE_PATH"] = "/data/memory.json"
    os.environ.setdefault("BURHAN_MCP_ALLOW_WRITES", "false")

    public_host = "burhan-remote-mcp-production.up.railway.app"
    # Explicit browser origin; preflight must run outside bearer authentication.
    origins = [f"https://{public_host}", "https://web.postman.co"]
    transport_security = TransportSecuritySettings(
        enable_dns_rebinding_protection=True,
        allowed_hosts=[public_host, f"{public_host}:*"],
        allowed_origins=origins,
    )
    server = create_server(transport_security=transport_security)
    app = server.streamable_http_app()
    app.add_middleware(BearerAuthMiddleware, token=token)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=origins,
        allow_methods=["GET", "POST", "DELETE", "OPTIONS"],
        allow_headers=["Authorization", "Content-Type", "Accept", "Mcp-Session-Id", "MCP-Protocol-Version", "Last-Event-ID"],
        expose_headers=["Mcp-Session-Id", "MCP-Protocol-Version", "WWW-Authenticate"],
    )
    app.routes.append(Route("/health", health, methods=["GET"]))
    return app


app = build_app()
