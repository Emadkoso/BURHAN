import os
import socket
import subprocess

import pytest

from benchmarks.head_to_head.network_guard import (
    NetworkCallBlocked,
    SubprocessCallBlocked,
    assert_no_network_calls,
    assert_no_subprocess_calls,
)


def test_no_network_or_subprocess_attempt_is_accepted():
    with assert_no_network_calls(), assert_no_subprocess_calls():
        value = 2 + 2
    assert value == 4


def test_swallowed_connection_failure_still_fails_the_benchmark():
    with pytest.raises(AssertionError, match="network attempt"):
        with assert_no_network_calls():
            try:
                socket.create_connection(("127.0.0.1", 9), timeout=0.01)
            except NetworkCallBlocked:
                pass


def test_udp_attempt_is_blocked_and_counted():
    with pytest.raises(AssertionError, match="network attempt"):
        with assert_no_network_calls():
            try:
                sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
            except NetworkCallBlocked:
                # Socket construction itself is already a network-capable attempt.
                pass
            else:
                sock.close()


@pytest.mark.parametrize(
    "attempt",
    [
        lambda: subprocess.Popen(["true"]),
        lambda: subprocess.run(["true"], check=False),
        lambda: os.system("true"),
        lambda: os.popen("true"),
    ],
)
def test_swallowed_subprocess_attempt_still_fails(attempt):
    with pytest.raises(AssertionError, match="subprocess attempt"):
        with assert_no_subprocess_calls():
            try:
                attempt()
            except SubprocessCallBlocked:
                # A gateway that catches the block and falls back still fails.
                pass



def test_model_call_counter_is_mandatory_and_zero():
    from types import SimpleNamespace
    from benchmarks.head_to_head.network_guard import assert_model_calls_zero
    with pytest.raises(AssertionError, match="required"):
        assert_model_calls_zero(None)
    with pytest.raises(AssertionError, match="must be 0"):
        assert_model_calls_zero(SimpleNamespace(model_calls=2))
    assert_model_calls_zero(SimpleNamespace(model_calls=0))


def test_forbidden_local_model_module_is_rejected(monkeypatch):
    import sys
    from benchmarks.head_to_head.network_guard import assert_no_forbidden_model_modules
    monkeypatch.setitem(sys.modules, "llama_cpp", object())
    with pytest.raises(AssertionError, match="llama_cpp"):
        assert_no_forbidden_model_modules()



def test_guard_blocks_httpx_call_to_live_mock_ollama():
    """Positive test: an actual local HTTP endpoint is unreachable under guard."""
    import threading
    from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

    import httpx

    class OllamaTagsHandler(BaseHTTPRequestHandler):
        requests_seen = 0

        def do_GET(self):
            type(self).requests_seen += 1
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.end_headers()
            self.wfile.write(b'{"models": []}')

        def log_message(self, *_args):
            pass

    server = ThreadingHTTPServer(("127.0.0.1", 0), OllamaTagsHandler)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        url = f"http://127.0.0.1:{server.server_port}/api/tags"
        with pytest.raises(AssertionError, match="network attempt"):
            with assert_no_network_calls():
                # httpx uses the real socket path; the guard must reject it.
                httpx.get(url, timeout=1.0)
        assert OllamaTagsHandler.requests_seen == 0
    finally:
        server.shutdown()
        server.server_close()
        thread.join(timeout=2)


def test_model_file_openat_trace_is_rejected(tmp_path):
    from benchmarks.head_to_head.network_guard import assert_no_model_files_opened
    trace = tmp_path / "trace.log"
    trace.write_text(
        'openat(AT_FDCWD, "/models/agent.gguf", O_RDONLY) = 3\\n',
        encoding="utf-8",
    )
    with pytest.raises(AssertionError, match="agent.gguf"):
        assert_no_model_files_opened(trace)


def test_non_model_openat_trace_is_allowed(tmp_path):
    from benchmarks.head_to_head.network_guard import assert_no_model_files_opened
    trace = tmp_path / "trace.log"
    trace.write_text(
        'openat(AT_FDCWD, "/tmp/test-data.json", O_RDONLY) = 3\\n',
        encoding="utf-8",
    )
    assert_no_model_files_opened(trace)
