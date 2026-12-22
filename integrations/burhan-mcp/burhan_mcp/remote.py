"""Public single-tenant Remote MCP endpoint for Railway.

WARNING: This deployment intentionally exposes the single shared BURHAN
memory ledger and all enabled MCP tools without authentication. Do not store
secrets or personal data in this instance.
"""
from __future__ import annotations

import os

from starlette.requests import Request
from starlette.responses import JSONResponse
from starlette.routing import Route

from burhan_mcp.server import create_server


async def health(_: Request) -> JSONResponse:
    return JSONResponse({"status": "ok", "service": "burhan-remote-mcp"})


def build_app():
    # One public server process, one fixed agent identity, one persistent volume.
    os.environ.setdefault("BURHAN_AGENT_ID", "remote-default")
    os.environ.setdefault("BURHAN_STORAGE_PATH", "/data/memory.json")
    os.environ["BURHAN_MCP_ALLOW_WRITES"] = "true"

    server = create_server()
    app = server.streamable_http_app()
    app.routes.append(Route("/health", health, methods=["GET"]))
    return app


app = build_app()
