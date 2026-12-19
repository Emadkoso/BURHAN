import json
from pathlib import Path

from fastapi.testclient import TestClient

import mobile_web.app as web
from burhan.agent_storage import namespaced_path


class FakeBrain:
    def __init__(self, model, persistence_path, tenant_id, agent_id, user_id, **kwargs):
        self.path = namespaced_path(persistence_path, tenant_id, agent_id, user_id)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.state = json.loads(self.path.read_text(encoding="utf-8")) if self.path.exists() else {}

    def run(self, message):
        self.state["last_user_message"] = message
        self.state["turn_count"] = self.state.get("turn_count", 0) + 1
        return {
            "response": "mock reply: " + message,
            "memory_hits": 1 if self.state["turn_count"] > 1 else 0,
            "memory_retrieval": {"mode": "lexical_only", "warning": "test"},
        }

    def _persist(self):
        self.path.write_text(json.dumps(self.state), encoding="utf-8")


def client(monkeypatch):
    monkeypatch.setenv("BURHAN_ACCESS_PASSWORD", "test-password-strong")
    monkeypatch.setenv("CEREBRAS_API_KEY", "test-provider-key")
    monkeypatch.setattr(web, "OpenAICompatibleChatAdapter", lambda **kwargs: object())
    monkeypatch.setattr(web, "UniversalAgentBrain", FakeBrain)
    return TestClient(web.app)


def test_login_and_static_frontend(monkeypatch):
    c = client(monkeypatch)
    assert c.get("/").status_code == 200
    assert c.get("/static.js").status_code == 200
    assert c.post("/api/login", json={"password": "wrong-password"}).status_code == 401
    assert c.post("/api/login", json={"password": "test-password-strong"}).json()["authenticated"] is True


def test_memory_snapshot_round_trips_between_requests(monkeypatch):
    c = client(monkeypatch)
    headers = {"X-Burhan-Password": "test-password-strong"}
    first = c.post("/api/chat", headers=headers, json={"message": "My cat is Mishmish"})
    assert first.status_code == 200
    first_data = first.json()
    snapshot = json.loads(first_data["state_json"])
    assert snapshot["turn_count"] == 1
    assert first_data["retrieval"]["mode"] == "lexical_only"

    second = c.post(
        "/api/chat",
        headers=headers,
        json={"message": "What is my cat's name?", "state_json": first_data["state_json"]},
    )
    assert second.status_code == 200
    second_data = second.json()
    restored = json.loads(second_data["state_json"])
    assert restored["turn_count"] == 2
    assert restored["last_user_message"] == "What is my cat's name?"
    assert second_data["memory_hits"] == 1


def test_chat_requires_authentication_and_provider_key(monkeypatch):
    c = client(monkeypatch)
    assert c.post("/api/chat", json={"message": "hello"}).status_code == 401
    monkeypatch.delenv("CEREBRAS_API_KEY")
    response = c.post(
        "/api/chat",
        headers={"X-Burhan-Password": "test-password-strong"},
        json={"message": "hello"},
    )
    assert response.status_code == 503
