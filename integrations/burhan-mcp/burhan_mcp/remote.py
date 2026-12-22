"""Authenticated single-tenant Remote MCP endpoint for Railway.

The MCP transport is Streamable HTTP. One bearer token maps to one isolated
BURHAN memory ledger; this adapter intentionally does not implement multi-user
routing or accept agent/storage identifiers from clients.
"""
from __future__ import annotations

import hmac
import os
from typing import Any

from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request
from starlette.responses import JSONResponse
from starlette.routing import Route

from burhan_mcp.server import create_server


class BearerAuthMiddleware(BaseHTTPMiddleware):
    def __init__(self, app: Any, *, token: str) -> None:
        super().__init__(app)
        self._token = token.encode("utf-8")

    async def dispatch(self, request: Request, call_next):
        if request.url.path.rstrip("/") == "/health" and request.method == "GET":
            return await call_next(request)

        supplied = request.headers.get("authorization", "")
        scheme, _, credential = supplied.partition(" ")
        valid = (
            scheme.casefold() == "bearer"
            and bool(credential)
            and hmac.compare_digest(credential.encode("utf-8"), self._token)
        )
        if not valid:
            return JSONResponse(
                {"error": "unauthorized"},
                status_code=401,
                headers={"WWW-Authenticate": "Bearer"},
            )
        return await call_next(request)


async def health(_: Request) -> JSONResponse:
    return JSONResponse({"status": "ok", "service": "burhan-remote-mcp"})


def build_app():
    token = os.environ.get("REMOTE_MCP_BEARER_TOKEN", "").strip()
    if len(token) < 32:
        raise RuntimeError(
            "REMOTE_MCP_BEARER_TOKEN must be configured with at least 32 characters"
        )

    # One server process, one fixed agent identity, one persistent volume path.
    os.environ.setdefault("BURHAN_AGENT_ID", "remote-default")
    os.environ.setdefault("BURHAN_STORAGE_PATH", "/data/memory.json")

    server = create_server()
    app = server.streamable_http_app()
    app.routes.append(Route("/health", health, methods=["GET"]))
    app.add_middleware(BearerAuthMiddleware, token=token)
    return app


app = build_app()
