"""Mobile browser chat for BURHAN Agent Brain, backed by Cerebras."""
from __future__ import annotations

import hmac
import json
import os
import tempfile
from pathlib import Path
from typing import Optional

from fastapi import FastAPI, Header, HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from burhan import OpenAICompatibleChatAdapter, UniversalAgentBrain

app = FastAPI(title="BURHAN Mobile Agent Brain")
WEB_ROOT = Path(__file__).resolve().parent
MAX_STATE_CHARS = 700_000


class LoginRequest(BaseModel):
    password: str = Field(min_length=1, max_length=256)


class ChatRequest(BaseModel):
    message: str = Field(min_length=1, max_length=6000)
    state_json: Optional[str] = Field(default=None, max_length=MAX_STATE_CHARS)


def configured_password() -> str:
    value = os.environ.get("BURHAN_ACCESS_PASSWORD", "")
    if len(value) < 12:
        raise HTTPException(status_code=503, detail="Server access password is not configured safely")
    return value


def verify_password(password: str) -> None:
    if not hmac.compare_digest(password.encode("utf-8"), configured_password().encode("utf-8")):
        raise HTTPException(status_code=401, detail="Incorrect access password")


@app.get("/")
def home():
    return FileResponse(WEB_ROOT / "index.html")


@app.get("/static.js")
def static_js():
    return FileResponse(WEB_ROOT / "static.js", media_type="application/javascript")


@app.get("/api/health")
def health():
    return {"status": "ok", "engine": "BURHAN UniversalAgentBrain"}


@app.post("/api/login")
def login(body: LoginRequest):
    verify_password(body.password)
    return {"authenticated": True}


@app.post("/api/chat")
def chat(body: ChatRequest, x_burhan_password: Optional[str] = Header(default=None)):
    if not x_burhan_password:
        raise HTTPException(status_code=401, detail="Authentication required")
    verify_password(x_burhan_password)

    api_key = os.environ.get("CEREBRAS_API_KEY", "")
    if not api_key:
        raise HTTPException(status_code=503, detail="Cerebras API key is not configured")
    model_name = os.environ.get("CEREBRAS_MODEL", "qwen-3.8-27b")

    with tempfile.TemporaryDirectory(prefix="burhan-mobile-") as temp_dir:
        base_path = str(Path(temp_dir) / "memory.json")
        if body.state_json:
            try:
                state = json.loads(body.state_json)
                if not isinstance(state, dict):
                    raise ValueError("State must be an object")
                # State is supplied by this authenticated user's browser, not a server path.
                from burhan.agent_storage import namespaced_path
                target = namespaced_path(
                    base_path, tenant_id="personal", agent_id="mobile-assistant", user_id="browser-user"
                )
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_text(json.dumps(state, ensure_ascii=False), encoding="utf-8")
            except (ValueError, OSError):
                raise HTTPException(status_code=400, detail="Invalid memory snapshot")

        adapter = OpenAICompatibleChatAdapter(
            base_url=os.environ.get("CEREBRAS_BASE_URL", "https://api.cerebras.ai/v1"),
            model=model_name,
            api_key=api_key,
            timeout=45.0,
            min_request_interval_seconds=1.0,
            temperature=0.0,
            max_tokens=512,
            max_retries=0,
        )
        brain = UniversalAgentBrain(
            model=adapter,
            persistence_path=base_path,
            tenant_id="personal",
            agent_id="mobile-assistant",
            user_id="browser-user",
            max_tool_calls=0,
            max_requests_per_minute=8,
            max_estimated_tokens_per_run=12000,
        )
        try:
            result = brain.run(body.message)
            brain._persist()
        except Exception as exc:
            # Avoid returning provider details, request headers, or credentials to the browser.
            raise HTTPException(status_code=502, detail=f"Model request failed ({type(exc).__name__})")

        from burhan.agent_storage import namespaced_path
        saved_path = namespaced_path(
            base_path, tenant_id="personal", agent_id="mobile-assistant", user_id="browser-user"
        )
        snapshot = saved_path.read_text(encoding="utf-8") if saved_path.exists() else "{}"
        if len(snapshot) > MAX_STATE_CHARS:
            raise HTTPException(status_code=413, detail="Memory snapshot limit exceeded")
        return {
            "reply": result.get("response", ""),
            "state_json": snapshot,
            "memory_hits": result.get("memory_hits", 0),
            "retrieval": result.get("memory_retrieval", {}),
            "model": model_name,
        }
