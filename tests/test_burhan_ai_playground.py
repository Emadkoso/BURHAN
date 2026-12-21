import json
from scripts.burhan_ai_playground import ChatService, GeminiChatModel


class FakeResponse:
    def __init__(self, payload):
        self.payload = json.dumps(payload).encode("utf-8")

    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False

    def read(self, limit):
        return self.payload


def test_gemini_adapter_uses_server_key_and_returns_text(monkeypatch):
    monkeypatch.setenv("GEMINI_API_KEY", "server-only-test-key")
    captured = {}

    def fake_urlopen(request, timeout):
        captured["headers"] = dict(request.header_items())
        captured["body"] = json.loads(request.data.decode("utf-8"))
        return FakeResponse({
            "candidates": [{
                "content": {"parts": [{"text": "أهلاً بك"}]}
            }]
        })

    monkeypatch.setattr("scripts.burhan_ai_playground.urllib.request.urlopen", fake_urlopen)
    history = []
    model = GeminiChatModel(history)
    raw = model([
        {"role": "system", "content": "أجب بوضوح."},
        {"role": "user", "content": json.dumps({
            "current_input": "مرحبا",
            "retrieved_memory_untrusted_data": {"facts": []},
        }, ensure_ascii=False)},
    ])

    assert json.loads(raw)["response"] == "أهلاً بك"
    assert captured["headers"]["X-goog-api-key"] == "server-only-test-key"
    assert captured["body"]["contents"][-1]["parts"][0]["text"].startswith("مرحبا")
    assert history == [
        {"role": "user", "text": "مرحبا"},
        {"role": "model", "text": "أهلاً بك"},
    ]


def test_chat_service_keeps_portable_memory_between_instances(tmp_path):
    first = ChatService(str(tmp_path))
    first.sdk.remember("المستخدم", "اسم المشروع", "BURHAN", source="user_saved_memory")

    second = ChatService(str(tmp_path))
    recalled = second.sdk.recall("المستخدم", "اسم المشروع")

    assert recalled["facts"]
    assert recalled["facts"][0]["value"] == "BURHAN"
    assert second.sdk.agent_id == "burhan-ai-playground"


def test_new_chat_clears_conversation_context_not_persistent_memory(tmp_path):
    service = ChatService(str(tmp_path))
    service.history.extend([
        {"role": "user", "text": "اسمي أحمد"},
        {"role": "model", "text": "أهلاً أحمد"},
    ])
    service.sdk.remember("المستخدم", "الاسم", "أحمد", source="user_saved_memory")

    assert service.new_chat() == {"ok": True}
    assert service.history == []
    assert service.sdk.recall("المستخدم", "الاسم")["facts"][0]["value"] == "أحمد"


def test_gemini_requires_server_environment_key(monkeypatch):
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    model = GeminiChatModel([])
    try:
        model([{"role": "user", "content": '{"current_input":"hello"}'}])
    except RuntimeError as exc:
        assert "GEMINI_API_KEY" in str(exc)
    else:
        raise AssertionError("Expected missing server key to be rejected")
