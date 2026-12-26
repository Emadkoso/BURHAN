"""GATE v0.1 Deterministic Execution Gate.

Combines:
  - Read-only `burhan_warrant.engine.evaluate_warrant()` (optional)
  - Read-only `ebi_v01.engine.evaluate_transition()` (optional)
  - `udt_v01` hash chain integrity + gap detection + append-only decision logging

Never modifies any underlying engine. In `mode="enforce"`, `guard()` physically
prevents `action_fn()` from executing when the decision is not allowed.
"""

from __future__ import annotations

from typing import Any, Callable, List, Mapping, Optional, Sequence, Tuple, TypeVar

from ebi_v01.spec import EpistemicTransition
from gate_v01.policy import (
    GATE_VERSION,
    DecisionBlockedError,
    GateDecision,
    GatePolicy,
)
from gate_v01.warrant_adapter import evaluate_and_log_warrant
from udt_v01.adapters.ebi_adapter import evaluate_and_log_ebi_transition
from udt_v01.gap_detector import detect_trace_gaps
from udt_v01.spec import Checkpoint
from udt_v01.hash_chain import TraceLog

T = TypeVar("T")


class EnforcementGate:
    """Thin fail-closed execution gate wrapping frozen Warrant, EBI, and UDT."""

    def __init__(self, policy: Optional[GatePolicy] = None) -> None:
        self.policy = policy or GatePolicy()

    def evaluate(
        self,
        log: TraceLog,
        *,
        decision_id: str,
        warrant_request: Optional[Mapping[str, Any]] = None,
        ebi_transition: Optional[EpistemicTransition] = None,
        expected_upstream_event_ids: Sequence[str] = (),
        checkpoint: Optional[Checkpoint] = None,
        signing_secret: Optional[str] = None,
    ) -> GateDecision:
        """Evaluate active checks, enforce policy, and append a `DECISION` event to `log`."""
        if warrant_request is None and ebi_transition is None:
            raise ValueError("at least one of warrant_request or ebi_transition must be provided")

        reasons: List[str] = []
        upstream_for_decision: List[str] = list(dict.fromkeys(str(x) for x in expected_upstream_event_ids))

        warrant_verdict: Optional[str] = None
        if warrant_request is not None:
            w_ev, w_sum = evaluate_and_log_warrant(
                log,
                event_id=f"{decision_id}:warrant",
                warrant_request=warrant_request,
                expected_upstream_event_ids=expected_upstream_event_ids,
            )
            warrant_verdict = w_sum["verdict"]
            upstream_for_decision.append(w_ev.event_id)

        ebi_ep: Optional[str] = None
        ebi_dec: Optional[str] = None
        if ebi_transition is not None:
            e_ev, e_sum = evaluate_and_log_ebi_transition(
                log,
                event_id=f"{decision_id}:ebi",
                transition=ebi_transition,
                expected_upstream_event_ids=expected_upstream_event_ids,
            )
            ebi_ep = e_sum["epistemic_verdict"]
            ebi_dec = e_sum["decision_verdict"]
            upstream_for_decision.append(e_ev.event_id)

        # Verify UDT integrity and upstream completeness BEFORE issuing final permission.
        integrity = log.verify(checkpoint=checkpoint, signing_secret=signing_secret)
        gaps = detect_trace_gaps(log.events)

        hard_block = False
        needs_disclosure = False
        needs_review = False

        if integrity.status != "VALID":
            hard_block = True
            reasons.append(f"UDT_{integrity.status}")
            reasons.extend(integrity.reasons)

        if gaps.has_gaps:
            hard_block = True
            reasons.append(f"UDT_TRACE_GAP:{list(gaps.gap_event_ids)}")

        if warrant_verdict == "INSUFFICIENT_WARRANT":
            hard_block = True
            reasons.append("WARRANT_INSUFFICIENT_WARRANT")
        elif warrant_verdict == "CONDITIONALLY_JUSTIFIED":
            needs_disclosure = True
            reasons.append("WARRANT_CONDITIONALLY_JUSTIFIED")
        elif warrant_verdict == "UNDERDETERMINED":
            if self.policy.block_on_undetermined:
                hard_block = True
                reasons.append("WARRANT_UNDERDETERMINED_BLOCKED")
            else:
                needs_review = True
                reasons.append("WARRANT_UNDERDETERMINED_REVIEW")

        if ebi_dec == "PROHIBITED":
            hard_block = True
            reasons.append("EBI_PROHIBITED")
        elif ebi_dec == "RESTRICTED":
            needs_disclosure = True
            reasons.append("EBI_RESTRICTED")
        elif ebi_dec == "UNDETERMINED":
            if self.policy.block_on_undetermined:
                hard_block = True
                reasons.append("EBI_UNDETERMINED_BLOCKED")
            else:
                needs_review = True
                reasons.append("EBI_UNDETERMINED_REVIEW")

        if hard_block:
            outcome = "BLOCK"
        elif needs_review:
            outcome = "ESCALATE_REVIEW"
        elif needs_disclosure:
            outcome = "REQUIRE_DISCLOSURE"
        else:
            outcome = "ALLOW"

        if self.policy.mode == "shadow":
            allowed = True
        else:
            if outcome == "ALLOW":
                allowed = True
            elif outcome == "REQUIRE_DISCLOSURE" and self.policy.allow_disclosure_in_enforce:
                allowed = True
            else:
                allowed = False

        d_ev = log.append(
            event_id=f"{decision_id}:decision",
            stage="DECISION",
            payload={
                "decision_id": decision_id,
                "gate_version": GATE_VERSION,
                "mode": self.policy.mode,
                "outcome": outcome,
                "allowed": allowed,
                "warrant_verdict": warrant_verdict,
                "ebi_epistemic_verdict": ebi_ep,
                "ebi_decision_verdict": ebi_dec,
                "reasons": list(reasons),
            },
            expected_upstream_event_ids=tuple(upstream_for_decision),
            verdict="PERMITTED" if allowed else outcome,
        )

        return GateDecision(
            gate_version=GATE_VERSION,
            decision_id=decision_id,
            mode=self.policy.mode,
            outcome=outcome,
            allowed=allowed,
            warrant_verdict=warrant_verdict,
            ebi_epistemic_verdict=ebi_ep,
            ebi_decision_verdict=ebi_dec,
            udt_integrity_status=integrity.status,
            udt_gap_status=gaps.status,
            reasons=tuple(reasons),
            udt_event_id=d_ev.event_id,
            udt_chain_head_hash=d_ev.event_hash,
        )

    def guard(
        self,
        action_fn: Callable[[], T],
        log: TraceLog,
        *,
        decision_id: str,
        warrant_request: Optional[Mapping[str, Any]] = None,
        ebi_transition: Optional[EpistemicTransition] = None,
        expected_upstream_event_ids: Sequence[str] = (),
        checkpoint: Optional[Checkpoint] = None,
        signing_secret: Optional[str] = None,
    ) -> Tuple[T, GateDecision]:
        """Evaluate gate policy and execute `action_fn()` ONLY when `decision.allowed` is True.

        Raises `DecisionBlockedError` in `enforce` mode without calling `action_fn()`.
        """
        decision = self.evaluate(
            log,
            decision_id=decision_id,
            warrant_request=warrant_request,
            ebi_transition=ebi_transition,
            expected_upstream_event_ids=expected_upstream_event_ids,
            checkpoint=checkpoint,
            signing_secret=signing_secret,
        )
        if not decision.allowed:
            raise DecisionBlockedError(decision)
        return action_fn(), decision
