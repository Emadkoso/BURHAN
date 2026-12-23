"""Unified host-facing facade over BURHAN shared cognitive-cycle runtimes.

Takes no ownership of model calls, world state, tool execution, robot actuation,
authentication, or source verification. All decisions remain advisory.
"""
from __future__ import annotations

from typing import Any, Optional


class CognitiveIntegrationSDK:
    """Expose one stable integration surface for Agent, NPC, and embodied runtimes.

    Pass an existing BURHAN runtime instance. The SDK delegates to its existing
    CognitiveCycleCoordinator and evidence kernel; it does not create a second
    memory store or evidence ledger.
    """

    def __init__(self, runtime: Any) -> None:
        cycle = getattr(runtime, "cognitive_cycle", None)
        evidence = getattr(runtime, "evidence_kernel", None)
        required_cycle = ("observe", "verify", "decide", "feedback",
                          "remember_supported", "get_memory", "audit")
        missing = [name for name in required_cycle if not callable(getattr(cycle, name, None))]
        if missing or not callable(getattr(evidence, "record_evidence", None)):
            raise TypeError(
                "runtime must expose BURHAN cognitive_cycle and evidence_kernel contracts"
            )
        self.runtime = runtime
        self.cognitive_cycle = cycle
        self.evidence_kernel = evidence

    @classmethod
    def attach(cls, runtime: Any) -> "CognitiveIntegrationSDK":
        """Attach to an existing Agent Brain, NPCBrain, or embodied runtime."""
        return cls(runtime)

    @property
    def domain(self) -> str:
        return self.evidence_kernel.domain

    @property
    def instance_id(self) -> str:
        return self.evidence_kernel.instance_id

    def observe(self, observation_id: str, payload: Any, *, source_id: str,
                claim_id: Optional[str] = None) -> dict:
        """Record a digest-only observation; it remains UNKNOWN by default."""
        return self.cognitive_cycle.observe(
            observation_id, payload, source_id=source_id, claim_id=claim_id,
            source_authenticated=False, content_verified=False,
        )

    def record_host_attestation(self, evidence_id: str, claim_id: str, source_id: str,
                                *, source_authenticated: bool,
                                content_verified: bool, polarity: Any = "support",
                                scope: tuple[str, ...] = ()) -> str:
        """Record caller-supplied attestations; BURHAN does not authenticate them.

        Both booleans must be explicitly provided. The host is responsible for
        establishing their truth before calling this method.
        """
        if not isinstance(source_authenticated, bool) or not isinstance(content_verified, bool):
            raise TypeError("attestation flags must be explicit booleans")
        return self.evidence_kernel.record_evidence(
            evidence_id, claim_id, source_id, polarity=polarity,
            source_authenticated=source_authenticated,
            content_verified=content_verified, scope=scope,
        )

    def verify(self, claim_id: str) -> dict:
        return self.cognitive_cycle.verify(claim_id)

    def assess(self, decision_id: str, claim_id: str, proposal: Any,
               *, require_supported: bool = True) -> dict:
        """Assess a proposal. execution_authorized is always false."""
        return self.cognitive_cycle.decide(
            decision_id, claim_id, proposal, require_supported=require_supported,
        )

    def feedback(self, decision_id: str, outcome: str, *,
                 detail: Optional[str] = None) -> dict:
        """Record host-reported outcome metadata; no outcome is independently verified."""
        return self.cognitive_cycle.feedback(decision_id, outcome, detail=detail)

    def remember_supported(self, claim_id: str, key: str, value: Any) -> dict:
        return self.cognitive_cycle.remember_supported(claim_id, key, value)

    def get_memory(self, key: str) -> Optional[dict]:
        return self.cognitive_cycle.get_memory(key)

    def audit(self) -> dict:
        """Return the shared cycle and evidence-ledger integrity summary."""
        return self.cognitive_cycle.audit()
