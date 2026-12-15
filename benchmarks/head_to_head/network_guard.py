"""Fail closed if benchmark code attempts any Python socket/DNS network operation.

This is a test-harness guard, not an OS-level network sandbox. Run each adapter in
an isolated subprocess as well; CI should additionally deny outbound egress where
the runner permits it.
"""
from __future__ import annotations

import socket
from contextlib import ExitStack, contextmanager
from unittest.mock import patch


class NetworkCallBlocked(RuntimeError):
    """Raised when code attempts a network operation under the benchmark guard."""


@contextmanager
def assert_no_network_calls():
    """Block and record outbound socket/DNS attempts, including swallowed failures.

    A model gateway may catch a connection exception and silently fall back. The
    recorded-attempt assertion after the guarded block ensures that such an attempt
    still fails the benchmark.
    """
    attempts: list[str] = []

    def deny(api_name: str):
        def blocked(*args, **kwargs):
            attempts.append(api_name)
            raise NetworkCallBlocked(
                f"network operation blocked by head-to-head harness: {api_name}"
            )
        return blocked

    targets = [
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
