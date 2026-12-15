"""Fail-closed offline guards for the head-to-head benchmark.

Python-level interception catches ordinary Python APIs. The CI wrapper additionally
runs the process tree in a network namespace under strace, which catches network
syscalls made through ctypes, native extensions, and child processes.
"""
from __future__ import annotations

import os
import socket
import subprocess
from contextlib import ExitStack, contextmanager
from unittest.mock import patch


class NetworkCallBlocked(RuntimeError):
    """Raised when code attempts a network operation under the benchmark guard."""


class SubprocessCallBlocked(RuntimeError):
    """Raised when code attempts to create or replace a process under the guard."""


@contextmanager
def assert_no_network_calls():
    """Block and record Python socket/DNS attempts, including swallowed failures."""
    attempts: list[str] = []

    def deny(api_name: str):
        def blocked(*args, **kwargs):
            attempts.append(api_name)
            raise NetworkCallBlocked(
                f"network operation blocked by head-to-head harness: {api_name}"
            )
        return blocked

    targets = [
        (socket, "socket", "socket.socket_factory"),
        (socket, "create_connection", "socket.create_connection"),
        (socket, "getaddrinfo", "socket.getaddrinfo"),
        (socket, "gethostbyname", "socket.gethostbyname"),
        (socket, "gethostbyname_ex", "socket.gethostbyname_ex"),
        (socket.socket, "connect", "socket.socket.connect"),
        (socket.socket, "connect_ex", "socket.socket.connect_ex"),
        (socket.socket, "sendto", "socket.socket.sendto"),
    ]
    if hasattr(socket.socket, "sendmsg"):
        targets.append((socket.socket, "sendmsg", "socket.socket.sendmsg"))

    with ExitStack() as stack:
        for owner, attribute, api_name in targets:
            if hasattr(owner, attribute):
                stack.enter_context(
                    patch.object(owner, attribute, new=deny(api_name))
                )
        try:
            yield
        finally:
            if attempts:
                unique = ", ".join(sorted(set(attempts)))
                raise AssertionError(
                    "network attempt(s) detected; offline benchmark rejected: "
                    + unique
                )


@contextmanager
def assert_no_subprocess_calls():
    """Block Python process creation/replacement APIs, including swallowed errors.

    This is defense in depth. Native process creation and raw syscalls are caught by
    the CI strace wrapper, not by monkeypatching Python functions.
    """
    attempts: list[str] = []

    def deny(api_name: str):
        def blocked(*args, **kwargs):
            attempts.append(api_name)
            raise SubprocessCallBlocked(
                f"subprocess operation blocked by head-to-head harness: {api_name}"
            )
        return blocked

    targets = [
        (subprocess, "Popen", "subprocess.Popen"),
        (os, "system", "os.system"),
        (os, "popen", "os.popen"),
    ]
    for name in (
        "posix_spawn", "posix_spawnp", "spawnv", "spawnve", "spawnvp",
        "spawnvpe", "fork", "forkpty",
    ):
        if hasattr(os, name):
            targets.append((os, name, f"os.{name}"))

    for name in ("execl", "execle", "execlp", "execlpe", "execv", "execve",
                 "execvp", "execvpe"):
        if hasattr(os, name):
            targets.append((os, name, f"os.{name}"))

    with ExitStack() as stack:
        for owner, attribute, api_name in targets:
            if hasattr(owner, attribute):
                stack.enter_context(
                    patch.object(owner, attribute, new=deny(api_name))
                )
        try:
            yield
        finally:
            if attempts:
                unique = ", ".join(sorted(set(attempts)))
                raise AssertionError(
                    "subprocess attempt(s) detected; offline benchmark rejected: "
                    + unique
                )


# Strict no-local-model policy. Presence and invocation are separate assertions.
FORBIDDEN_MODEL_MODULES = frozenset({
    "transformers", "llama_cpp", "onnxruntime", "torch", "tensorflow",
    "vllm", "ctransformers", "gpt4all", "openai", "anthropic",
    "litellm", "langchain",
})


def assert_no_forbidden_model_modules():
    """Fail if any prohibited model/provider runtime was imported."""
    import sys
    loaded = sorted(name for name in sys.modules
                    if name.split(".", 1)[0] in FORBIDDEN_MODEL_MODULES)
    if loaded:
        raise AssertionError(f"forbidden model modules loaded: {loaded}")


def assert_model_calls_zero(counter):
    """Require a real counter; a missing counter is never interpreted as zero."""
    if counter is None or not hasattr(counter, "model_calls"):
        raise AssertionError("model_calls counter is required")
    if counter.model_calls != 0:
        raise AssertionError(f"model_calls must be 0, got {counter.model_calls}")
