"""Transport-neutral interface for embodied agents.

This module defines a safe boundary between Burhan cognition and a host
simulator/controller. It does not connect to hardware or execute actions.
The host remains responsible for validation, safety interlocks and actuation.
"""
from __future__ import annotations

import json
import uuid
from dataclasses import dataclass
from threading import RLock
from types import MappingProxyType
from typing import Any, Mapping, Optional

from burhan.cognitive_kernel import CognitiveEvidenceKernel
from burhan.cognitive_cycle import CognitiveCycleCoordinator
from burhan.tii import TIIEngine

TERMINAL_FEEDBACK = frozenset({"rejected", "completed", "interrupted", "failed"})
VALID_FEEDBACK = TERMINAL_FEEDBACK | {"accepted"}


def _json_copy(value: Any, *, max_bytes: int) -> dict[str, Any]:
    if not isinstance(value, Mapping):
        raise TypeError("payload must be a mapping")
    try:
        encoded = json.dumps(value, ensure_ascii=False, allow_nan=False, separators=(",", ":"))
    except (TypeError, ValueError, OverflowError) as exc:
        raise ValueError("payload must contain finite JSON-compatible values") from exc
    if len(encoded.encode("utf-8")) > max_bytes:
        raise ValueError("payload exceeds max_payload_bytes")
    return json.loads(encoded)


def _freeze_json(value: Any) -> Any:
    """Recursively expose JSON data through read-only containers."""
    if isinstance(value, dict):
        return MappingProxyType({key: _freeze_json(item) for key, item in value.items()})
    if isinstance(value, list):
        return tuple(_freeze_json(item) for item in value)
    return value


@dataclass(frozen=True)
class EmbodiedObservation:
    platform: str
    sequence: int
    state: Mapping[str, Any]


@dataclass(frozen=True)
class EmbodiedDecision:
    decision_id: str
    observation_sequence: int
    intent: Mapping[str, Any]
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

    def __init__(
        self, platform: str, *, max_payload_bytes: int = 65536,
        memory: Optional[TIIEngine] = None, instance_id: Optional[str] = None,
    ) -> None:
        if not isinstance(platform, str) or not platform.strip():
            raise ValueError("platform must be a non-empty string")
        if isinstance(max_payload_bytes, bool) or not isinstance(max_payload_bytes, int):
            raise TypeError("max_payload_bytes must be an integer")
        if max_payload_bytes < 256:
            raise ValueError("max_payload_bytes must be at least 256")
        self.platform = platform.strip()
        self.memory = memory if memory is not None else TIIEngine(ticks_per_game_day=86400)
        self.instance_id = instance_id or self.platform
        self.cognitive_cycle = CognitiveCycleCoordinator(
            self.memory, "robot", self.instance_id
        )
        self.evidence_kernel = self.cognitive_cycle.evidence_kernel
        self.max_payload_bytes = max_payload_bytes
        self._lock = RLock()
        self._last_observation_sequence = -1
        self._latest_observation: Optional[EmbodiedObservation] = None
        self._latest_decision: Optional[EmbodiedDecision] = None
        self._latest_feedback: Optional[EmbodiedFeedback] = None
        self._latest_cycle_decision: Optional[dict] = None

    def observe(self, sequence: int, state: Mapping[str, Any]) -> EmbodiedObservation:
        if isinstance(sequence, bool) or not isinstance(sequence, int) or sequence < 0:
            raise ValueError("sequence must be a non-negative integer")
        copied = _json_copy(state, max_bytes=self.max_payload_bytes)
        with self._lock:
            if sequence <= self._last_observation_sequence:
                raise ValueError("observation sequence must increase strictly")
            observation = EmbodiedObservation(self.platform, sequence, _freeze_json(copied))
            self._last_observation_sequence = sequence
            self._latest_observation = observation
            self.cognitive_cycle.observe(
                str(sequence), copied, source_id="host_observation",
                claim_id="observation:" + str(sequence),
                source_authenticated=False, content_verified=False,
            )
            # A newer world state immediately invalidates the prior decision.
            self._latest_decision = None
            self._latest_feedback = None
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
                intent=_freeze_json(copied),
            )
            self._latest_decision = decision
            self._latest_feedback = None
            self._latest_cycle_decision = self.cognitive_cycle.decide(
                decision.decision_id,
                "observation:" + str(decision.observation_sequence),
                copied,
                require_supported=True,
            )
            return decision

    def feedback(self, decision_id: str, status: str,
                 detail: Optional[str] = None) -> EmbodiedFeedback:
        if not isinstance(status, str) or status not in VALID_FEEDBACK:
            raise ValueError("unsupported feedback status")
        if detail is not None and not isinstance(detail, str):
            raise TypeError("detail must be a string or None")
        if detail is not None and len(detail.encode("utf-8")) > self.max_payload_bytes:
            raise ValueError("feedback detail exceeds max_payload_bytes")
        with self._lock:
            decision = self._latest_decision
            if decision is None or decision.decision_id != decision_id:
                raise ValueError("unknown or stale decision_id")
            previous = self._latest_feedback
            if previous is not None and previous.status in TERMINAL_FEEDBACK:
                raise ValueError("decision already has terminal feedback")
            if previous is not None and previous.status == "accepted" and status == "accepted":
                raise ValueError("duplicate accepted feedback")
            result = EmbodiedFeedback(decision_id, status, detail)
            self._latest_feedback = result
            self.cognitive_cycle.feedback(
                decision_id, status, detail=detail, source_id="host_feedback"
            )
            return result

    @property
    def latest_cognitive_assessment(self) -> Optional[dict]:
        with self._lock:
            return dict(self._latest_cycle_decision) if self._latest_cycle_decision else None

    @property
    def latest_observation(self) -> Optional[EmbodiedObservation]:
        with self._lock:
            return self._latest_observation

    @property
    def latest_decision(self) -> Optional[EmbodiedDecision]:
        with self._lock:
            return self._latest_decision
