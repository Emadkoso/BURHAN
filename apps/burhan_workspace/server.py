"""BURHAN Intelligence Workspace — local-first web application.

Run from the repository root:
    python -m apps.burhan_workspace.server

The app binds to localhost only and reuses the existing PortableMemorySDK
store. Stop any other BURHAN process using that same memory file first.
"""
from __future__ import annotations

import json
import os
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlparse

from google import genai

from burhan import PortableMemorySDK

ROOT = Path(__file__).resolve().parents[2]
STATIC = Path(__file__).resolve().parent / "static"
MODEL = os.getenv("GEMINI_MODEL", "gemini-3.5-flash-lite")
API_KEY = os.getenv("GEMINI_API_KEY", "").strip()
HOST = os.getenv("BURHAN_WORKSPACE_HOST", "127.0.0.1")
PORT = int(os.getenv("BURHAN_WORKSPACE_PORT", "8765"))
MEMORY_PATH = Path(os.getenv("BURHAN_MEMORY_PATH", ROOT / "burhan-memory.json")).expanduser()
MAX_BODY = 64_000
SDK_LOCK = threading.RLock()

if HOST not in ("127.0.0.1", "localhost", "::1"):
    raise SystemExit("BURHAN Workspace is localhost-only. Do not expose it publicly.")
if not API_KEY:
    raise SystemExit("GEMINI_API_KEY is not set in the server environment.")

client = genai.Client(api_key=API_KEY)


def gemini_model(messages: list[dict[str, str]]) -> str:
    system_text = ""
    conversation = []
    for message in messages:
        role = message.get("role", "user")
        content = str(message.get("content", ""))
        if role == "system":
            system_text += content + "\n"
        elif role == "assistant":
            conversation.append({"role": "model", "parts": [{"text": content}]})
        else:
            conversation.append({"role": "user", "parts": [{"text": content}]})
    response = client.models.generate_content(
        model=MODEL,
        contents=conversation,
        config={"system_instruction": system_text},
    )
    return response.text or ""


# Keep the same stable agent identity and memory path used by burhan_gemini.py.
burhan = PortableMemorySDK(
    gemini_model,
    agent_id=os.getenv("BURHAN_AGENT_ID", "burhan-gemini"),
    storage_path=str(MEMORY_PATH),
    epistemic_retrieval_enabled=True,
)


class Handler(BaseHTTPRequestHandler):
    server_version = "BURHAN-Workspace/1.0"

    def _send(self, status: int, payload: bytes, content_type: str) -> None:
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(payload)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Referrer-Policy", "no-referrer")
        self.send_header(
            "Content-Security-Policy",
            "default-src 'self'; img-src 'self' data:; style-src 'self' 'unsafe-inline'; "
            "script-src 'self' 'unsafe-inline'; connect-src 'self'; base-uri 'none'; "
            "frame-ancestors 'none'",
        )
        self.end_headers()
        self.wfile.write(payload)

    def _json(self, status: int, data: dict) -> None:
        self._send(
            status,
            json.dumps(data, ensure_ascii=False, default=str).encode("utf-8"),
            "application/json; charset=utf-8",
        )

    def do_GET(self) -> None:
        path = urlparse(self.path).path
        if path in ("/", "/index.html"):
            self._send(200, (STATIC / "index.html").read_bytes(), "text/html; charset=utf-8")
            return
        if path == "/api/health":
            self._json(200, {
                "status": "ready",
                "provider": "Gemini",
                "model": MODEL,
                "memory_backend": "PortableMemorySDK",
                "epistemic_retrieval": burhan.epistemic_retrieval_enabled,
            })
            return
        if path == "/api/memory":
            try:
                with SDK_LOCK:
                    snapshot = burhan.recall(include_history=True)
                self._json(200, snapshot)
            except Exception as exc:
                self._json(500, {"error": "Memory snapshot unavailable", "detail_type": type(exc).__name__})
            return
        self._json(404, {"error": "Not found"})

    def do_POST(self) -> None:
        if urlparse(self.path).path != "/api/chat":
            self._json(404, {"error": "Not found"})
            return
        try:
            size = int(self.headers.get("Content-Length", "0"))
            if size < 1 or size > MAX_BODY:
                self._json(400, {"error": "Invalid message size"})
                return
            body = json.loads(self.rfile.read(size).decode("utf-8"))
            message = body.get("message") if isinstance(body, dict) else None
            if not isinstance(message, str) or not message.strip():
                self._json(400, {"error": "Message is empty"})
                return
            if len(message) > 12_000:
                self._json(400, {"error": "Message is too long"})
                return
            with SDK_LOCK:
                result = burhan.run(message.strip())
            self._json(200, {
                "response": result.get("response", ""),
                "memory_hits": result.get("memory_hits", 0),
                "epistemic_retrieval": result.get("epistemic_retrieval"),
                "turn_id": result.get("turn_id"),
            })
        except Exception as exc:
            # Never return provider exception text; it can contain request metadata.
            self._json(502, {"error": "The model request failed", "detail_type": type(exc).__name__})

    def log_message(self, fmt: str, *args) -> None:
        # Do not log message bodies, prompts, or credentials.
        super().log_message(fmt, *args)


def main() -> None:
    httpd = ThreadingHTTPServer((HOST, PORT), Handler)
    print(f"BURHAN Intelligence Workspace: http://127.0.0.1:{PORT}/")
    print(f"Model: {MODEL} | Memory: {MEMORY_PATH}")
    print("Localhost only. Press CTRL+C to stop.")
    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        print("\nBURHAN Workspace stopped.")
    finally:
        httpd.server_close()


if __name__ == "__main__":
    main()
