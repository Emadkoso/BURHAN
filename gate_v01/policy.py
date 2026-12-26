"""GATE v0.1.1 Policy, Decision Records, and Blocking Exception."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import FrozenSet, Optional, Tuple

GATE_VERSION = "gate.v0.1.1"

GATE_MODES: FrozenSet[str] = frozenset({
    "shadow",
    "enforce",
})

GATE_OUTCOMES: FrozenSet[str] = frozenset({
    "ALLOW",
    "REQUIRE_DISCLOSURE",
    "ESCALATE_REVIEW",
    "BLOCK",
})


@dataclass(frozen=True)
class GatePolicy:
    """Explicit, reversible enforcement configuration."""

    mode: str = "enforce"  # "shadow" | "enforce"
    block_on_undetermined: bool = False  # True for high-risk irreversible actions
    block_on_contested: bool = False  # True hard-blocks Warrant upstream CONTESTED even without EBI
    allow_disclosure_in_enforce: bool = False  # True allows REQUIRE_DISCLOSURE to run

    def __post_init__(self) -> None:
        if self.mode not in GATE_MODES:
            raise ValueError(f"invalid mode: {self.mode!r}; expected one of {sorted(GATE_MODES)}")


@dataclass(frozen=True)
class GateDecision:
    """Immutable decision emitted by `EnforcementGate` and logged in `UDT`."""

    gate_version: str
    decision_id: str
    mode: str
    outcome: str  # ALLOW | REQUIRE_DISCLOSURE | ESCALATE_REVIEW | BLOCK
    allowed: bool  # True iff action execution is permitted to proceed right now
    warrant_verdict: Optional[str]
    ebi_epistemic_verdict: Optional[str]
    ebi_decision_verdict: Optional[str]
    udt_integrity_status: str
    udt_gap_status: str
    warrant_upstream_truth_status: Optional[str] = None
    reasons: Tuple[str, ...] = field(default_factory=tuple)
    udt_event_id: Optional[str] = None
    udt_chain_head_hash: Optional[str] = None


class DecisionBlockedError(PermissionError):
    """Raised by `EnforcementGate.guard()` when execution is blocked in enforce mode."""

    def __init__(self, decision: GateDecision) -> None:
        self.decision = decision
        joined = "; ".join(decision.reasons) if decision.reasons else decision.outcome
        super().__init__(f"[{decision.outcome}] Execution blocked for {decision.decision_id}: {joined}")
