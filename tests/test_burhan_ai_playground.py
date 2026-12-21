import io
import json
import urllib.error

import pytest

from scripts.burhan_ai_playground import (
    ChatService,
    GeminiChatModel,
    GeminiRequestError,
)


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


def _invoke_gemini_with_exception(monkeypatch, error):
    monkeypatch.setenv("GEMINI_API_KEY", "diagnostic-test-secret")

    def fail_urlopen(request, timeout):
        raise error

    monkeypatch.setattr("scripts.burhan_ai_playground.urllib.request.urlopen", fail_urlopen)
    model = GeminiChatModel([])
    messages = [
        {"role": "system", "content": "Be helpful."},
        {"role": "user", "content": json.dumps({"current_input": "hello"})},
    ]
    with pytest.raises(GeminiRequestError) as caught:
        model(messages)
    return caught.value


@pytest.mark.parametrize(
    ("status", "provider_message", "expected_public"),
    [
        (400, "Invalid request payload", "Gemini service returned an error."),
        (403, "API key is not authorized", "Gemini rejected the API key"),
        (429, "Quota exceeded", "Gemini request limit or quota reached."),
    ],
)
def test_gemini_http_errors_are_sanitized_and_diagnostic(
    monkeypatch, status, provider_message, expected_public
):
    body = json.dumps({"error": {"message": provider_message}}).encode("utf-8")
    error = urllib.error.HTTPError(
        "https://generativelanguage.googleapis.com/test",
        status,
        "provider error",
        {},
        io.BytesIO(body),
    )

    caught = _invoke_gemini_with_exception(monkeypatch, error)

    assert expected_public in caught.public_message
    assert "HTTP %s" % status in caught.diagnostic
    assert provider_message in caught.diagnostic
    assert "diagnostic-test-secret" not in caught.diagnostic
    assert len(caught.diagnostic) <= 560


def test_gemini_url_error_reports_sanitized_dns_category(monkeypatch):
    caught = _invoke_gemini_with_exception(
        monkeypatch, urllib.error.URLError("Name or service not known")
    )

    assert "Could not reach Gemini" in caught.public_message
    assert "DNS" in caught.diagnostic
    assert "Name or service not known" not in caught.diagnostic


def test_gemini_timeout_has_specific_diagnostic(monkeypatch):
    caught = _invoke_gemini_with_exception(monkeypatch, TimeoutError("timed out"))

    assert "Could not reach Gemini" in caught.public_message
    assert "timed out" in caught.diagnostic
