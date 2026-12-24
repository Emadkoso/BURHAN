"""Turn-gated telemetry observer; Phi never controls acceptance or state updates."""
from __future__ import annotations
from dataclasses import dataclass
from typing import Any, Dict
from .idempotency_store import IdempotencyStore
from .state_chain import StateChain

@dataclass(frozen=True)
class LearningTransition:
    accepted: bool
    state: Dict[str, Any] | None
    telemetry: Dict[str, Any]
    status: str

class BTOLObserver:
    def __init__(self, store: IdempotencyStore, chain: StateChain | None = None):
        self.store = store
        self.chain = chain or StateChain()

    def observe_and_close(self, *, turn_id: str, n: int, active: bool,
                          phi: float, learning_record: Dict[str, Any]) -> LearningTransition:
        if not 0.0 <= float(phi) <= 1.0:
            raise ValueError("phi must be within [0, 1]")
        telemetry = {"phi": float(phi), "active": bool(active)}
        if not active:
            return LearningTransition(False, None, telemetry, "INACTIVE")
        previous_hash = self.chain.previous_state_hash
        previous_sequence = self.chain.monotonic_sequence
        state = self.chain.append(turn_id, n, learning_record)
        accepted = self.store.commit_once(turn_id, n, state)
        if not accepted:
            self.chain.previous_state_hash = previous_hash
            self.chain.monotonic_sequence = previous_sequence
            return LearningTransition(False, None, telemetry, "REJECT_DUPLICATE")
        return LearningTransition(True, state, telemetry, "COMMITTED")
