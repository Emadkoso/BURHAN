""""HTTP entrypoint for deploying BURHAN MCP with Streamable HTTP."""

from __future__ import annotations

import hmac
import os
from typing import Any

import uvicorn
from mcp.server.transport_security import TransportSecuritySettings
from starlette.middleware.cors import CORSMiddleware
from starlette.requests import Request
from starlette.responses import JSONResponse
from starlette.routing import Route

from burhan_mcp.server import create_server


class BearerTokenMiddleware:
    """Protect MCP requests when a bearer token is configured."""

    def __init__(self, app: Any, token: str) -> None:
        self.app = app
        self.expected = f"Bearer {token}".encode("utf-8")

    async def __call__(self, scope: dict[str, Any], receive: Any, send: Any) -> None:
        path = scope.get("path", "")
        if scope.get("type") == "http" and (path == "/mcp" or path.startswith("/mcp/")):
            headers = {key.lower(): value for key, value in scope.get("headers", [])}
            supplied = headers.get(b"authorization", b"")
            if not hmac.compare_digest(supplied, self.expected):
                response = JSONResponse(
                    {"error": "unauthorized"},
                    status_code=401,
                    headers={"WWW-Authenticate": "Bearer"},
                )
                await response(scope, receive, send)
                return
        await self.app(scope, receive, send)


async def _health(_: Request) -> JSONResponse:
    return JSONResponse({"status": "ok", "service": "burhan-remote-mcp"})


def _env_flag(name: str, default: bool = False) -> bool:
    value = os.environ.get(name)
    if value is None:
        return default
    return value.strip().casefold() in {"1", "true", "yes", "on"}


def _bearer_token() -> str:
    # Preserve the existing Railway secret name; accept the newer explicit name too.
    return (
        os.environ.get("REMOTE_MCP_BEARER_TOKEN")
        or os.environ.get("BURHAN_MCP_BEARER_TOKEN")
        or ""
    ).strip()


def create_http_app(*, token: str | None = None, allow_writes: bool | None = None) -> Any:
    """Create the Streamable HTTP ASGI app and enforce remote write protection."""
    if allow_writes is None:
        allow_writes = _env_flag("BURHAN_MCP_ALLOW_WRITES")
    token = (token if token is not None else _bearer_token()).strip()

    if not token:
        raise RuntimeError(
            "REMOTE_MCP_BEARER_TOKEN (or BURHAN_MCP_BEARER_TOKEN) is required "
            "for the remote HTTP service"
        )

    server = create_server()
    server.settings.host = "0.0.0.0"
    server.settings.port = int(os.environ.get("PORT", "8080"))
    # Stateless mode avoids retaining per-client MCP sessions in a public service.
    server.settings.stateless_http = True
    public_host = "burhan-remote-mcp-production.up.railway.app"
    origins = [f"https://{public_host}", "https://web.postman.co"]
    server.settings.transport_security = TransportSecuritySettings(
        enable_dns_rebinding_protection=True,
        allowed_hosts=[public_host, f"{public_host}:*", "localhost", "localhost:*", "127.0.0.1", "127.0.0.1:*", "testserver"],
        allowed_origins=origins + ["http://localhost", "http://127.0.0.1"],
    )

    app = server.streamable_http_app()
    app.router.routes.append(Route("/health", _health, methods=["GET"]))

    app.add_middleware(BearerTokenMiddleware, token=token)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=origins,
        allow_methods=["GET", "POST", "DELETE", "OPTIONS"],
        allow_headers=["Authorization", "Content-Type", "Accept", "Mcp-Session-Id", "MCP-Protocol-Version", "Last-Event-ID"],
        expose_headers=["Mcp-Session-Id", "MCP-Protocol-Version", "WWW-Authenticate"],
    )

    return app


def main() -> None:
    app = create_http_app()
    uvicorn.run(
        app,
        host="0.0.0.0",
        port=int(os.environ.get("PORT", "8080")),
        log_level=os.environ.get("LOG_LEVEL", "info").casefold(),
    )


if __name__ == "__main__":
    main()
