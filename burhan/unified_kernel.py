"""Unified orchestration facade for the BURHAN evidence and decision components.

This module composes existing engines; it does not replace or mutate their
implementations. All external attestations remain explicit caller inputs.
"""
from __future__ import annotations

from dataclasses import dataclass
import hashlib
from typing import Any, Callable, Iterable, Mapping, Optional

from burhan.al_mizan import AlMizanGovernance, EvidenceDecision, EvidenceItem
from burhan.entity_identity import EntityIdentityLedger
from burhan.fact_lifecycle import FactLifecycleManager
from burhan.semantic_understanding import UniversalSemanticUnderstanding
from burhan.cognitive_cycle import CognitiveCycleCoordinator
from burhan.tii import TIIEngine
from burhan.verification import verify as verify_claim
from ebi_v01.spec import EpistemicTransition
from gate_v01.gate import EnforcementGate
from gate_v01.policy import GateDecision, GatePolicy
from udt_v01.hash_chain import TraceLog


@dataclass(frozen=True)
class UnifiedCycleResult:
    """Auditable result of one composed BURHAN cycle."""
    observation_event_id: str
    inference_event_id: str
    claim_id: str
    tii_decision_id: str
    kae_state: str
    al_mizan_decision: str
    truth_status: str
    gate_decision: Optional[GateDecision]
    final_outcome: str
    executed: bool
    action_result: Any = None
    blocked_reasons: tuple[str, ...] = ()
    semantic_status: str = "abstained"
    semantic_frame_id: str = ""
    semantic_entity_mentions: tuple[str, ...] = ()


class UnifiedCognitiveKernel:
    """Compose TII, KAE, AL-MIZAN, Truth verification, Warrant, EBI, UDT and GATE.

    No model or paid API is called. Authentication and content verification are
    explicit host attestations and must never be inferred from model output.
    """

    def __init__(
        self,
        *,
        domain: str = "agent",
        instance_id: str = "unified-default",
        ticks_per_game_day: int = 24,
        tii: Optional[TIIEngine] = None,
        agent_brain: Optional[Any] = None,
        governance: Optional[AlMizanGovernance] = None,
        gate_policy: Optional[GatePolicy] = None,
        semantic_checker: Optional[Callable[[str, str], object]] = None,
        semantic_understanding: Optional[UniversalSemanticUnderstanding] = None,
        evidence_verifier: Optional[Any] = None,
    ) -> None:
        if not isinstance(domain, str) or not domain.strip():
            raise ValueError("domain must be non-empty")
        if not isinstance(instance_id, str) or not instance_id.strip():
            raise ValueError("instance_id must be non-empty")
        if agent_brain is not None and not callable(getattr(agent_brain, "run", None)):
            raise TypeError("agent_brain must expose run()")
        brain_memory = getattr(agent_brain, "memory", None) if agent_brain is not None else None
        if tii is not None and brain_memory is not None and tii is not brain_memory:
            raise ValueError("agent_brain and tii must share the same memory instance")
        self.tii = tii or brain_memory or TIIEngine(ticks_per_game_day=ticks_per_game_day)
        if not isinstance(getattr(self.tii, "working_memory", None), dict):
            raise TypeError("tii must expose mutable working_memory")
        self.agent_brain = agent_brain
        self.cycle = CognitiveCycleCoordinator(
            self.tii, domain=domain, instance_id=instance_id
        )
        self.governance = governance or AlMizanGovernance()
        self.gate = EnforcementGate(
            gate_policy or GatePolicy(mode="enforce", block_on_undetermined=True),
            evidence_verifier=evidence_verifier,
        )
        self.semantic_checker = semantic_checker
        self.semantic_understanding = semantic_understanding or UniversalSemanticUnderstanding()
        if not callable(getattr(self.semantic_understanding, "understand", None)):
            raise TypeError("semantic_understanding must expose understand()")
        # These ledgers share the same TII state; they are not parallel stores.
        self.entity_identity = EntityIdentityLedger(self.tii)
        self.fact_lifecycle = FactLifecycleManager(self.tii)
        self.trace = TraceLog()

    def _dependency_taint_state(self) -> Dict[str, Any]:
        state = self.tii.working_memory.setdefault("burhan_dependency_taint_v1", {"tainted": {}})
        if not isinstance(state, dict) or not isinstance(state.get("tainted"), dict):
            raise RuntimeError("dependency taint state is malformed")
        return state

    def _mark_dependency_taint(self, origin_id: str, reason: str) -> None:
        """Persist taint from origin through explicit directed depends_on edges."""
        state = self._dependency_taint_state()["tainted"]
        queue = [origin_id]
        visited = set()
        while queue:
            node_id = queue.pop(0)
            if node_id in visited:
                continue
            visited.add(node_id)
            state.setdefault(node_id, {"origin_id": origin_id, "reason": reason})
            for edge in self.tii.relationships.values():
                if edge.relation_type == "depends_on" and edge.verified is True and edge.source_id == node_id:
                    queue.append(edge.target_id)

    def _dependency_taint_reason(self, node_id: str) -> Optional[str]:
        entry = self._dependency_taint_state()["tainted"].get(node_id)
        if entry is None:
            return None
        return "DEPENDENCY_TAINTED:%s:%s" % (entry.get("origin_id", "unknown"), entry.get("reason", "contested"))

    def run_cycle(
        self,
        *,
        observation_id: str,
        observation: Any,
        source_id: str,
        claim_id: str,
        claim: str,
        proposal: Any,
        evidence: Iterable[EvidenceItem],
        ebi_transition: EpistemicTransition,
        warrant_request: Optional[Mapping[str, Any]] = None,
        source_authenticated: bool = False,
        content_verified: bool = False,
        action: Optional[Callable[[], Any]] = None,
        semantic_checker: Optional[Callable[[str, str], object]] = None,
    ) -> UnifiedCycleResult:
        """Run one evidence-to-decision cycle using caller-supplied assessments.

        source_authenticated and content_verified are independent KAE host
        attestations. EvidenceItem.verified is a separate AL-MIZAN input.
        """
        for name, value in (
            ("observation_id", observation_id),
            ("source_id", source_id),
            ("claim_id", claim_id),
            ("claim", claim),
        ):
            if not isinstance(value, str) or not value.strip():
                raise ValueError(f"{name} must be non-empty text")
        if not isinstance(ebi_transition, EpistemicTransition):
            raise TypeError("ebi_transition must be an EpistemicTransition")
        if action is not None and not callable(action):
            raise TypeError("action must be callable")

        # TII retains the observation; UDT records its digest and identifiers.
        self.tii.observe(
            entity_id=claim_id,
            properties={"claim": claim, "observation_id": observation_id},
            source=source_id,
            evidence_level="source_reported",
            confidence=0.5,
        )
        cycle_observation = self.cycle.observe(
            observation_id, observation, source_id=source_id,
            claim_id=claim_id, source_authenticated=source_authenticated,
            content_verified=content_verified,
        )
        semantic_frame = self.semantic_understanding.understand(
            claim,
            provenance={"source_id": source_id, "observation_id": observation_id},
        )
        semantic_frame_id = f"{observation_id}:semantic-frame"
        identity_record = self.entity_identity.record_frame(
            semantic_frame.to_dict(), semantic_frame_id, observation_id
        )
        observation_event = self.trace.append(
            event_id=f"{observation_id}:observation",
            stage="OBSERVATION",
            payload={
                "observation_id": observation_id,
                "claim_id": claim_id,
                "source_id": source_id,
                "payload_sha256": cycle_observation["payload_sha256"],
                "epistemic_state": cycle_observation["epistemic_state"],
            },
        )

        kae = self.cycle.verify(claim_id)
        items = list(evidence)
        current_mentions = tuple(identity_record["mention_ids"])
        if current_mentions:
            current_scope = set(current_mentions)
            scoped_items = [item for item in items if set(item.entity_mention_ids) == current_scope]
        else:
            scoped_items = items
        assessment = self.governance.assess(scoped_items, claim=claim)
        truth = verify_claim(
            claim, scoped_items, governance=self.governance,
            semantic_checker=semantic_checker or self.semantic_checker,
        )
        tii_decision = self.tii.make_decision(
            goal=claim,
            alternatives=[{"proposal": proposal}],
            chosen_option=observation_id,
            reasons=["evaluated by UnifiedCognitiveKernel"],
            evidence_refs=[item.evidence_id for item in items],
            proposal_payload={
                "observation_id": observation_id,
                "claim_id": claim_id,
            },
        )
        overlay_reasons = []
        if current_mentions and warrant_request is None:
            overlay_reasons.append("WARRANT_FRAME_BINDING_MISMATCH")
        if current_mentions and warrant_request is not None:
            expected_binding = {
                "semantic_frame_id": semantic_frame_id,
                "entity_mention_ids": sorted(current_mentions),
                "claim_sha256": hashlib.sha256(claim.encode("utf-8")).hexdigest(),
            }
            premises = warrant_request.get("premises", [])
            registry = warrant_request.get("evidence_registry", [])
            if not isinstance(premises, list):
                premises = []
            if not isinstance(registry, list):
                registry = []
            bound_records = [
                record for record in registry
                if isinstance(record, Mapping)
                and record.get("context_binding") == expected_binding
            ]
            verified_premises = [
                premise for premise in premises
                if isinstance(premise, Mapping) and premise.get("verified") is True
            ]
            if not verified_premises or any(
                sum(1 for record in bound_records if record.get("premise_id") == premise.get("premise_id")) != 1
                for premise in verified_premises
            ):
                overlay_reasons.append("WARRANT_FRAME_BINDING_MISMATCH")
            records_by_evidence_id = {
                record.get("evidence_id"): record for record in bound_records
            }
            if not scoped_items or any(
                item.evidence_id not in records_by_evidence_id
                or item.source != records_by_evidence_id[item.evidence_id].get("source_id")
                or item.quote != records_by_evidence_id[item.evidence_id].get("evidence_span")
                or item.stance != records_by_evidence_id[item.evidence_id].get("polarity")
                for item in scoped_items
            ):
                overlay_reasons.append("WARRANT_FRAME_EVIDENCE_SET_MISMATCH")
        # Dependency taint is attached to evidence IDs by the verified lineage
        # adapter. Inspect every in-scope evidence item; checking only the
        # observation ID would leave evidence-level taint disconnected from the
        # decision path.
        taint_reason = self._dependency_taint_reason(observation_id)
        if taint_reason:
            overlay_reasons.append(taint_reason)
        for item in scoped_items:
            evidence_taint_reason = self._dependency_taint_reason(item.evidence_id)
            if evidence_taint_reason:
                overlay_reasons.append(
                    "EVIDENCE_LINEAGE_TAINT:" + item.evidence_id + ":" + evidence_taint_reason
                )
        if semantic_frame.status == "abstained":
            overlay_reasons.append("SEMANTIC_ABSTAINED")
        if kae["state"] != "SUPPORTED":
            overlay_reasons.append("KAE_NOT_SUPPORTED:" + kae["state"])
        if assessment.decision is not EvidenceDecision.ACCEPT:
            overlay_reasons.append("AL_MIZAN:" + assessment.decision.value)
        if truth.get("status") != "accepted":
            overlay_reasons.append(
                "TRUTH_VERIFIER:" + str(
                    truth.get("rejection_reason") or truth.get("status")
                )
            )

        if assessment.decision is not EvidenceDecision.ACCEPT:
            self._mark_dependency_taint(observation_id, "AL_MIZAN_" + assessment.decision.value.upper())
        semantic_event = self.trace.append(
            event_id=f"{observation_id}:semantic-frame",
            stage="INFERENCE",
            payload={
                "frame_id": semantic_frame_id,
                "status": semantic_frame.status,
                "language_tag": semantic_frame.language_tag,
                "entity_mention_count": len(identity_record["mention_ids"]),
                "entity_mention_ids": list(identity_record["mention_ids"]),
                "evidence_scope_required": bool(identity_record["mention_ids"]),
                "eligible_scoped_evidence_ids": [item.evidence_id for item in scoped_items],
                "rejected_unscoped_evidence_ids": [item.evidence_id for item in items if item not in scoped_items],
                "parser_configured": self.semantic_understanding.parser is not None,
            },
            expected_upstream_event_ids=(observation_event.event_id,),
            verdict="PERMITTED" if semantic_frame.status == "parsed" else "UNKNOWN",
        )
        inference_event = self.trace.append(
            event_id=f"{observation_id}:inference",
            stage="INFERENCE",
            payload={
                "claim_id": claim_id,
                "kae_state": kae["state"],
                "al_mizan_decision": assessment.decision.value,
                "al_mizan_reason": assessment.reason,
                "truth_status": truth.get("status"),
                "truth_semantic_verdict": truth.get("semantic_verdict"),
                "overlay_passed": not overlay_reasons,
                "overlay_reasons": list(overlay_reasons),
            },
            expected_upstream_event_ids=(observation_event.event_id, semantic_event.event_id),
            verdict="PERMITTED" if not overlay_reasons else "RESTRICTED",
        )

        if overlay_reasons:
            self.trace.append(
                event_id=f"{observation_id}:kernel-decision",
                stage="DECISION",
                payload={
                    "decision_id": observation_id,
                    "outcome": "BLOCK",
                    "allowed": False,
                    "reasons": list(overlay_reasons),
                    "gate_invoked": False,
                },
                expected_upstream_event_ids=(inference_event.event_id,),
                verdict="BLOCK",
            )
            self.cycle.decide(
                observation_id, claim_id, proposal, require_supported=True
            )
            self.tii.evaluate_decision(
                tii_decision.decision_id,
                {"status": "blocked", "reasons": list(overlay_reasons)},
            )
            return UnifiedCycleResult(
                observation_event_id=observation_event.event_id,
                inference_event_id=inference_event.event_id,
                claim_id=claim_id,
                tii_decision_id=tii_decision.decision_id,
                kae_state=kae["state"],
                al_mizan_decision=assessment.decision.value,
                truth_status=str(truth.get("status")),
                gate_decision=None,
                final_outcome="BLOCK",
                executed=False,
                blocked_reasons=tuple(overlay_reasons),
                semantic_status=semantic_frame.status,
                semantic_frame_id=semantic_frame_id,
                semantic_entity_mentions=tuple(identity_record["mention_ids"]),
            )

        gate_decision = self.gate.evaluate(
            self.trace, decision_id=observation_id,
            warrant_request=warrant_request,
            ebi_transition=ebi_transition,
            expected_upstream_event_ids=(inference_event.event_id,),
        )
        if not gate_decision.allowed:
            if any("EVIDENCE_REGISTRY_ATTESTATION_FAILED" in reason or "WARRANT_INSUFFICIENT_WARRANT" in reason for reason in gate_decision.reasons):
                self._mark_dependency_taint(observation_id, "GATE_EVIDENCE_REJECTED")
            self.cycle.decide(
                observation_id, claim_id, proposal, require_supported=True
            )
            self.tii.evaluate_decision(
                tii_decision.decision_id,
                {"status": "blocked", "gate_outcome": gate_decision.outcome,
                 "reasons": list(gate_decision.reasons)},
            )
            return UnifiedCycleResult(
                observation_event_id=observation_event.event_id,
                inference_event_id=inference_event.event_id,
                claim_id=claim_id,
                tii_decision_id=tii_decision.decision_id,
                kae_state=kae["state"],
                al_mizan_decision=assessment.decision.value,
                truth_status=str(truth.get("status")),
                gate_decision=gate_decision,
                final_outcome=gate_decision.outcome,
                executed=False,
                blocked_reasons=gate_decision.reasons,
                semantic_status=semantic_frame.status,
                semantic_frame_id=semantic_frame_id,
                semantic_entity_mentions=tuple(identity_record["mention_ids"]),
            )

        try:
            action_result = action() if action is not None else None
        except Exception as exc:
            self.trace.append(
                event_id=f"{observation_id}:execution",
                stage="EXECUTION",
                payload={
                    "decision_id": observation_id,
                    "status": "FAILED",
                    "action_requested": True,
                    "error_type": type(exc).__name__,
                },
                expected_upstream_event_ids=(gate_decision.udt_event_id,),
                verdict="EXECUTION_FAILED",
            )
            self.tii.evaluate_decision(
                tii_decision.decision_id,
                {"status": "execution_failed", "error_type": type(exc).__name__},
            )
            self.cycle.feedback(
                observation_id, "failed", detail=type(exc).__name__,
                source_id="unified_kernel",
            )
            raise
        self.trace.append(
            event_id=f"{observation_id}:execution",
            stage="EXECUTION",
            payload={
                "decision_id": observation_id,
                "status": "SUCCEEDED" if action is not None else "PERMITTED_NOT_EXECUTED",
                "action_requested": action is not None,
                "result_type": type(action_result).__name__ if action_result is not None else None,
            },
            expected_upstream_event_ids=(gate_decision.udt_event_id,),
            verdict="PERMITTED",
        )
        self.cycle.decide(
            observation_id, claim_id, proposal, require_supported=True
        )
        self.tii.evaluate_decision(
            tii_decision.decision_id,
            {"status": "permitted", "gate_outcome": gate_decision.outcome,
             "executed": action is not None},
        )
        self.cycle.feedback(
            observation_id,
            "executed" if action is not None else "permitted_not_executed",
            source_id="unified_kernel",
        )
        self.cycle.remember_supported(claim_id, observation_id, proposal)
        return UnifiedCycleResult(
            observation_event_id=observation_event.event_id,
            inference_event_id=inference_event.event_id,
            claim_id=claim_id,
            tii_decision_id=tii_decision.decision_id,
            kae_state=kae["state"],
            al_mizan_decision=assessment.decision.value,
            truth_status=str(truth.get("status")),
            gate_decision=gate_decision,
            final_outcome=gate_decision.outcome,
            executed=action is not None,
            action_result=action_result,
            semantic_status=semantic_frame.status,
            semantic_frame_id=semantic_frame_id,
            semantic_entity_mentions=tuple(identity_record["mention_ids"]),
        )

    def run_agent_turn(self, user_input: str, *, turn_id: str) -> dict:
        """Run an injected Agent Brain on the shared TII store and trace its output.

        The model response remains untrusted output. This method never promotes
        it to a canonical fact, truth verdict, warrant, or action authorization.
        The host controls when this method is called and configures the model
        callable, tools, and approvals on the injected Agent Brain.
        """
        if self.agent_brain is None:
            raise RuntimeError("no Agent Brain was injected")
        if not isinstance(user_input, str) or not user_input.strip():
            raise ValueError("user_input must be non-empty text")
        if not isinstance(turn_id, str) or not turn_id.strip():
            raise ValueError("turn_id must be non-empty text")
        result = self.agent_brain.run(user_input)
        if not isinstance(result, Mapping):
            raise TypeError("Agent Brain run() must return a mapping")
        response = result.get("response")
        response_text = response if isinstance(response, str) else str(response)
        response_digest = hashlib.sha256(
            response_text.encode("utf-8")
        ).hexdigest()
        self.tii.observe(
            entity_id="agent_turn:" + turn_id,
            properties={
                "turn_id": turn_id,
                "response_sha256": response_digest,
                "response_chars": len(response_text),
                "tool_event_count": len(result.get("tool_events", []))
                if isinstance(result.get("tool_events", []), list) else None,
            },
            source="agent_brain_untrusted_output",
            evidence_level="model_output",
            confidence=0.0,
        )
        event = self.trace.append(
            event_id=turn_id + ":agent-response",
            stage="INFERENCE",
            payload={
                "turn_id": turn_id,
                "response_sha256": response_digest,
                "response_chars": len(response_text),
                "model_output_trusted": False,
            },
            verdict="UNKNOWN",
        )
        return {"agent_result": dict(result), "trace_event_id": event.event_id}

    def record_host_fact(
        self, *, entity: str, slot: str, value: Any, turn_id: str,
        source: str, change_type: str = "assertion",
    ) -> dict:
        """Record an explicitly host-supplied fact through TII's temporal ledger.

        The FactLifecycleManager enforces its trusted source allowlist and
        conflict/correction rules. Model-generated claims must not be passed
        as host-verified facts.
        """
        return self.fact_lifecycle.observe_fact(
            entity, slot, value, turn_id, source=source, change_type=change_type,
        )

    def audit(self) -> dict:
        """Return separate integrity reports; a valid hash chain is not truth."""
        integrity = self.trace.verify()
        return {
            "udt_integrity": integrity.status,
            "udt_event_count": integrity.event_count,
            "udt_head_hash": integrity.chain_head_hash,
            "cycle": self.cycle.audit(),
            "tii_tick": self.tii.current_tick,
            "tii_decision_count": len(self.tii.decisions),
            "entity_count": len(self.entity_identity.state["entities"]),
            "entity_mention_count": len(self.entity_identity.state["mentions"]),
            "temporal_fact_event_count": len(self.tii.fact_ledger),
            "agent_brain_attached": self.agent_brain is not None,
        }
