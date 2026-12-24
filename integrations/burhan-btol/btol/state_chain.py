"""Deterministic hash-linked observer state chain."""
from __future__ import annotations
import hashlib
import json
from typing import Any, Dict, Optional

GENESIS_HASH = "0" * 64

def canonical_bytes(value: Dict[str, Any]) -> bytes:
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False, allow_nan=False).encode("utf-8")

def sha256_hex(value: bytes) -> str:
    return hashlib.sha256(value).hexdigest()

class StateChain:
    def __init__(self, previous_state_hash: str = GENESIS_HASH, monotonic_sequence: int = 0):
        if len(previous_state_hash) != 64 or monotonic_sequence < 0:
            raise ValueError("invalid initial chain state")
        self.previous_state_hash = previous_state_hash
        self.monotonic_sequence = monotonic_sequence

    def append(self, turn_id: str, n: int, learning_record: Dict[str, Any]) -> Dict[str, Any]:
        next_sequence = self.monotonic_sequence + 1
        body = {"turn_id": turn_id, "n": n, "monotonic_sequence": next_sequence,
                "prev_state_hash": self.previous_state_hash, "learning_record": learning_record}
        state_hash = sha256_hex(canonical_bytes(body))
        state = {**body, "state_hash": state_hash}
        self.previous_state_hash = state_hash
        self.monotonic_sequence = next_sequence
        return state

    @staticmethod
    def verify(state: Dict[str, Any], expected_previous_hash: Optional[str] = None,
               expected_sequence: Optional[int] = None) -> bool:
        body = {k: v for k, v in state.items() if k != "state_hash"}
        if expected_previous_hash is not None and body.get("prev_state_hash") != expected_previous_hash:
            return False
        if expected_sequence is not None and body.get("monotonic_sequence") != expected_sequence:
            return False
        return state.get("state_hash") == sha256_hex(canonical_bytes(body))
