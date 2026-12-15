import socket

import pytest

from benchmarks.head_to_head.network_guard import (
    NetworkCallBlocked,
    assert_no_network_calls,
)


def test_no_network_attempt_is_accepted():
    with assert_no_network_calls():
        value = 2 + 2
    assert value == 4


def test_swallowed_connection_failure_still_fails_the_benchmark():
    with pytest.raises(AssertionError, match="network attempt"):
        with assert_no_network_calls():
            try:
                socket.create_connection(("127.0.0.1", 9), timeout=0.01)
            except NetworkCallBlocked:
                # Simulate a gateway swallowing a connection failure and falling back.
                pass


def test_udp_attempt_is_blocked_and_counted():
    with pytest.raises(AssertionError, match="network attempt"):
        with assert_no_network_calls():
            sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
            try:
                try:
                    sock.sendto(b"probe", ("127.0.0.1", 9))
                except NetworkCallBlocked:
                    pass
            finally:
                sock.close()
