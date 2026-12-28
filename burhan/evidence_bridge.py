"""Host-controlled bridge from agent evidence references to BURHAN verification engines."""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Callable, Dict, Mapping, Optional, Sequence

from burhan_warrant.evidence_attestation import HMACEvidenceRegistryVerifier
from gate_v01.gate import EnforcementGate
from gate_v01.policy import GatePolicy
from gate_v01.warrant_adapter import WARRANT_ENGINE_NAME, replay_warrant_event
from udt_v01.adapters.ebi_adapter import EBI_ADAPTER_ENGINE_NAME, replay_ebi_event
from udt_v01.hash_chain import TraceLog
from udt_v01.replay import replay_trace


@dataclass(frozen=True)
class EvidenceBridgeReport:
    verified: bool
    decision_id: str
    gate_outcome: str
    allowed: bool
    evidence_refs: tuple
    verified_evidence_ids: tuple
    warrant_verdict: Optional[str]
    ebi_decision_verdict: Optional[str]
    udt_integrity: str
    udt_gaps: str
    replay_status: str
    reasons: tuple
    chain_head_hash: str

    def as_dict(self) -> Dict[str, Any]:
        return {
            "verified": self.verified, "decision_id": self.decision_id,
            "gate_outcome": self.gate_outcome, "allowed": self.allowed,
            "evidence_refs": list(self.evidence_refs),
            "verified_evidence_ids": list(self.verified_evidence_ids),
            "warrant_verdict": self.warrant_verdict,
            "ebi_decision_verdict": self.ebi_decision_verdict,
            "udt_integrity": self.udt_integrity, "udt_gaps": self.udt_gaps,
            "replay_status": self.replay_status, "reasons": list(self.reasons),
            "chain_head_hash": self.chain_head_hash,
        }


class EvidenceResolutionError(ValueError):
    """Raised when trusted host resolution cannot bind worker refs to engine inputs."""


class EvidenceVerificationBridge:
    """Resolve worker refs and run real Warrant, EBI, GATE, and UDT verification.

    The trusted host resolver returns native inputs:
    {"warrant_request": Mapping, "ebi_transition": EpistemicTransition}.
    """

    def __init__(
        self, *, verifier: HMACEvidenceRegistryVerifier,
        resolver: Callable[[Sequence[str], Mapping[str, Any], Mapping[str, Any]], Mapping[str, Any]],
        gate_policy: Optional[GatePolicy] = None,
    ) -> None:
        if not isinstance(verifier, HMACEvidenceRegistryVerifier):
            raise TypeError("verifier must be a host-configured HMACEvidenceRegistryVerifier")
        if not callable(resolver):
            raise TypeError("resolver must be a trusted host callable")
        self._verifier = verifier
        self._resolver = resolver
        self._gate_policy = gate_policy or GatePolicy(mode="enforce", block_on_undetermined=True)

    def verify_result(
        self, *, task: Mapping[str, Any], worker_output: Mapping[str, Any], decision_id: str,
    ) -> Dict[str, Any]:
        refs = worker_output.get("evidence_refs")
        if not isinstance(refs, (list, tuple)) or not refs:
            raise EvidenceResolutionError("worker result must contain non-empty evidence_refs")
        if any(not isinstance(ref, str) or not ref.strip() for ref in refs):
            raise EvidenceResolutionError("evidence_refs must contain non-empty strings")
        if len(set(refs)) != len(refs):
            raise EvidenceResolutionError("duplicate evidence_refs are not permitted")

        resolved = self._resolver(tuple(refs), task, worker_output)
        if not isinstance(resolved, Mapping):
            raise EvidenceResolutionError("host resolver must return a mapping")
        warrant_request = resolved.get("warrant_request")
        ebi_transition = resolved.get("ebi_transition")
        if not isinstance(warrant_request, Mapping) or ebi_transition is None:
            raise EvidenceResolutionError("host resolver must provide native Warrant and EBI inputs")

        registry = warrant_request.get("evidence_registry")
        if not isinstance(registry, list):
            raise EvidenceResolutionError("resolved Warrant request has no evidence registry")
        resolved_ids = [
            item.get("evidence_id") for item in registry
            if isinstance(item, Mapping) and isinstance(item.get("evidence_id"), str)
        ]
        if set(refs) != set(resolved_ids) or len(resolved_ids) != len(refs):
            raise EvidenceResolutionError("worker evidence_refs do not exactly match resolved registry records")

        log = TraceLog()
        decision = EnforcementGate(
            self._gate_policy, evidence_verifier=self._verifier
        ).evaluate(
            log, decision_id=str(decision_id),
            warrant_request=warrant_request, ebi_transition=ebi_transition,
        )
        replay = replay_trace(
            log.events,
            engine_replayers={
                WARRANT_ENGINE_NAME: replay_warrant_event,
                EBI_ADAPTER_ENGINE_NAME: replay_ebi_event,
            },
        )
        reasons = list(decision.reasons)
        if decision.udt_integrity_status != "VALID":
            reasons.append("UDT_INTEGRITY_NOT_VALID")
        if decision.udt_gap_status != "COMPLETE":
            reasons.append("UDT_UPSTREAM_GAPS_PRESENT")
        if replay.overall_status != "VERIFIED":
            reasons.append("UDT_ENGINE_REPLAY_NOT_VERIFIED")
            reasons.extend(replay.reasons)
        try:
            evidence_report = self._verifier.verify_request(warrant_request)
        except Exception as exc:
            raise EvidenceResolutionError("host evidence verification raised an error") from exc
        if not evidence_report.valid:
            reasons.extend(
                reason for reason in evidence_report.reasons if reason not in reasons
            )

        return EvidenceBridgeReport(
            verified=bool(
                decision.allowed and evidence_report.valid and not reasons
                and replay.overall_status == "VERIFIED"
            ),
            decision_id=str(decision_id), gate_outcome=decision.outcome,
            allowed=bool(decision.allowed), evidence_refs=tuple(refs),
            verified_evidence_ids=(
                tuple(evidence_report.verified_evidence_ids) if evidence_report.valid else ()
            ),
            warrant_verdict=decision.warrant_verdict,
            ebi_decision_verdict=decision.ebi_decision_verdict,
            udt_integrity=decision.udt_integrity_status,
            udt_gaps=decision.udt_gap_status, replay_status=replay.overall_status,
            reasons=tuple(reasons), chain_head_hash=log.head_hash,
        ).as_dict()
