"""Offline contract tests for Gemini's OpenAI-compatible Chat Completions endpoint.

These tests use a mocked HTTP transport and never contact Google or consume API quota.
"""
import json
import urllib.error

import pytest

from burhan import OpenAICompatibleChatAdapter


GEMINI_BASE_URL = "https://generativelanguage.googleapis.com/v1beta/openai"


def test_gemini_compatible_endpoint_builds_expected_request_and_parses_text(monkeypatch):
    captured = {}

    class Response:
        def __enter__(self):
            return self

        def __exit__(self, *args):
            return False

        def read(self, size=-1):
            return json.dumps({
                "model": "gemini-test-model",
                "choices": [{"message": {"role": "assistant", "content": "offline Gemini reply"}}],
                "usage": {"prompt_tokens": 7, "completion_tokens": 4, "total_tokens": 11},
            }).encode("utf-8")

    def fake_urlopen(request, timeout):
        captured["url"] = request.full_url
        captured["authorization"] = request.get_header("Authorization")
        captured["payload"] = json.loads(request.data.decode("utf-8"))
        captured["timeout"] = timeout
        return Response()

    monkeypatch.setattr("burhan.universal_agent.urllib.request.urlopen", fake_urlopen)
    adapter = OpenAICompatibleChatAdapter(
        GEMINI_BASE_URL,
        "gemini-test-model",
        api_key="offline-test-key",
        temperature=0.0,
        max_tokens=64,
        max_retries=0,
    )

    result = adapter([{"role": "user", "content": "Say hello"}])

    assert result == "offline Gemini reply"
    assert captured["url"] == GEMINI_BASE_URL + "/chat/completions"
    assert captured["authorization"] == "Bearer offline-test-key"
    assert captured["payload"] == {
        "model": "gemini-test-model",
        "messages": [{"role": "user", "content": "Say hello"}],
        "temperature": 0.0,
        "max_tokens": 64,
    }
    assert adapter.response_history[-1]["response_model"] == "gemini-test-model"


def test_gemini_compatible_endpoint_http_error_is_reported_without_retry(monkeypatch):
    calls = []

    def fake_urlopen(request, timeout):
        calls.append(request.full_url)
        body = b'{"error":{"message":"simulated invalid request"}}'
        raise urllib.error.HTTPError(
            request.full_url, 400, "Bad Request", {}, __import__("io").BytesIO(body)
        )

    monkeypatch.setattr("burhan.universal_agent.urllib.request.urlopen", fake_urlopen)
    adapter = OpenAICompatibleChatAdapter(
        GEMINI_BASE_URL, "gemini-test-model", api_key="offline-test-key", max_retries=0
    )

    with pytest.raises(RuntimeError, match="HTTP 400"):
        adapter([{"role": "user", "content": "test"}])

    assert calls == [GEMINI_BASE_URL + "/chat/completions"]


def test_gemini_compatible_base_url_accepts_explicit_chat_completions_suffix(monkeypatch):
    captured = {}

    class Response:
        def __enter__(self):
            return self

        def __exit__(self, *args):
            return False

        def read(self, size=-1):
            return b'{"choices":[{"message":{"content":"ok"}}]}'

    def fake_urlopen(request, timeout):
        captured["url"] = request.full_url
        return Response()

    monkeypatch.setattr("burhan.universal_agent.urllib.request.urlopen", fake_urlopen)
    endpoint = GEMINI_BASE_URL + "/chat/completions"
    adapter = OpenAICompatibleChatAdapter(endpoint, "gemini-test-model", max_retries=0)

    assert adapter([{"role": "user", "content": "test"}]) == "ok"
    assert captured["url"] == endpoint
