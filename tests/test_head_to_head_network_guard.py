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
