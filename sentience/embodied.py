"""Transport-neutral interface for embodied agents.

This module defines a safe boundary between SENTIENCE cognition and a host
simulator/controller. It does not connect to hardware or execute actions.
The host remains responsible for validation, safety interlocks and actuation.
"""
from __future__ import annotations

import json
import uuid
from dataclasses import dataclass
from threading import RLock
from typing import Any, Dict, Mapping, Optional

TERMINAL_FEEDBACK = frozenset({"rejected", "completed", "interrupted", "failed"})
VALID_FEEDBACK = TERMINAL_FEEDBACK | {"accepted"}


def _json_copy(value: Any, *, max_bytes: int) -> Dict[str, Any]:
    if not isinstance(value, Mapping):
        raise TypeError("payload must be a mapping")
    try:
        encoded = json.dumps(value, ensure_ascii=False, allow_nan=False, separators=(",", ":"))
    except (TypeError, ValueError, OverflowError) as exc:
        raise ValueError("payload must contain finite JSON-compatible values") from exc
    if len(encoded.encode("utf-8")) > max_bytes:
        raise ValueError("payload exceeds max_payload_bytes")
    return json.loads(encoded)


@dataclass(frozen=True)
class EmbodiedObservation:
    platform: str
    sequence: int
    state: Dict[str, Any]


@dataclass(frozen=True)
class EmbodiedDecision:
    decision_id: str
    observation_sequence: int
    intent: Dict[str, Any]
    status: str = "issued"


@dataclass(frozen=True)
class EmbodiedFeedback:
    decision_id: str
    status: str
    detail: Optional[str] = None


class UniversalEmbodiedAdapter:
    """A bounded, transport-neutral Observe -> Decide -> Feedback boundary.

    Intent is descriptive data, not an executable command. A host must
    independently validate it and decide whether/how to execute it.
    Calls on one instance are serialized. No hardware, network or simulator
    dependency is imported by this module.
    """

    def __init__(self, platform: str, *, max_payload_bytes: int = 65536) -> None:
        if not isinstance(platform, str) or not platform.strip():
            raise ValueError("platform must be a non-empty string")
        if isinstance(max_payload_bytes, bool) or not isinstance(max_payload_bytes, int):
            raise TypeError("max_payload_bytes must be an integer")
        if max_payload_bytes < 256:
            raise ValueError("max_payload_bytes must be at least 256")
        self.platform = platform.strip()
        self.max_payload_bytes = max_payload_bytes
        self._lock = RLock()
        self._last_observation_sequence = -1
        self._latest_observation: Optional[EmbodiedObservation] = None
        self._latest_decision: Optional[EmbodiedDecision] = None
        self._feedback: Dict[str, EmbodiedFeedback] = {}

    def observe(self, sequence: int, state: Mapping[str, Any]) -> EmbodiedObservation:
        if isinstance(sequence, bool) or not isinstance(sequence, int) or sequence < 0:
            raise ValueError("sequence must be a non-negative integer")
        copied = _json_copy(state, max_bytes=self.max_payload_bytes)
        with self._lock:
            if sequence <= self._last_observation_sequence:
                raise ValueError("observation sequence must increase strictly")
            observation = EmbodiedObservation(self.platform, sequence, copied)
            self._last_observation_sequence = sequence
            self._latest_observation = observation
            return observation

    def decide(self, intent: Mapping[str, Any]) -> EmbodiedDecision:
        copied = _json_copy(intent, max_bytes=self.max_payload_bytes)
        if not copied:
            raise ValueError("intent must not be empty")
        with self._lock:
            if self._latest_observation is None:
                raise RuntimeError("observe must be called before decide")
            if (self._latest_decision is not None
                    and self._latest_decision.observation_sequence
                    == self._latest_observation.sequence):
                raise RuntimeError("only one decision is allowed per observation")
            decision = EmbodiedDecision(
                decision_id=uuid.uuid4().hex,
                observation_sequence=self._latest_observation.sequence,
                intent=copied,
            )
            self._latest_decision = decision
            return decision

    def feedback(self, decision_id: str, status: str,
                 detail: Optional[str] = None) -> EmbodiedFeedback:
        if status not in VALID_FEEDBACK:
            raise ValueError("unsupported feedback status")
        if detail is not None and not isinstance(detail, str):
            raise TypeError("detail must be a string or None")
        with self._lock:
            decision = self._latest_decision
            if decision is None or decision.decision_id != decision_id:
                raise ValueError("unknown or stale decision_id")
            if decision_id in self._feedback and self._feedback[decision_id].status in TERMINAL_FEEDBACK:
                raise ValueError("decision already has terminal feedback")
            previous = self._feedback.get(decision_id)
            if previous is not None and previous.status == "accepted":
                if status == "accepted":
                    raise ValueError("duplicate accepted feedback")
            elif previous is not None:
                raise ValueError("feedback already recorded")
            result = EmbodiedFeedback(decision_id, status, detail)
            self._feedback[decision_id] = result
            return result

    @property
    def latest_observation(self) -> Optional[EmbodiedObservation]:
        with self._lock:
            return self._latest_observation

    @property
    def latest_decision(self) -> Optional[EmbodiedDecision]:
        with self._lock:
            return self._latest_decision
