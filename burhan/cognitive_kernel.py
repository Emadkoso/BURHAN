"""Shared evidence-accountability service adopted by Agent, NPC and robot runtimes.

This is an additive integration layer over the KAE ledger. It does not infer
source authentication or content truth: callers must supply those assessments
explicitly. Unverified observations therefore remain UNKNOWN.
"""
from __future__ import annotations

import uuid
from typing import Iterable, Optional

from burhan.kae_evidence_kernel import (
    EpistemicState,
    EvaluationResult,
    KnowledgeAccountabilityKernel,
    LedgerIntegrityError,
    Polarity,
)


class CognitiveEvidenceKernel:
    """Instance-isolated KAE service with one API across cognition adapters."""

    DOMAINS = frozenset({"agent", "npc", "robot"})

    def __init__(
        self,
        domain: str,
        *,
        instance_id: Optional[str] = None,
        max_paths: int = 10_000,
        memory=None,
    ) -> None:
        if domain not in self.DOMAINS:
            raise ValueError("domain must be agent, npc, or robot")
        if instance_id is not None and (
            not isinstance(instance_id, str) or not instance_id.strip()
        ):
            raise ValueError("instance_id must be a non-empty string")
        self.domain = domain
        self.instance_id = instance_id or uuid.uuid4().hex
        self.memory = memory
        self._storage_key = "cognitive_evidence_kernel_v1"
        self._storage_id = domain + ":" + self.instance_id
        self._kernel = KnowledgeAccountabilityKernel(max_paths=max_paths)
        if memory is not None:
            working_memory = getattr(memory, "working_memory", None)
            if not isinstance(working_memory, dict):
                raise TypeError("memory must expose mutable working_memory")
            bucket = working_memory.setdefault(self._storage_key, {})
            if not isinstance(bucket, dict):
                raise LedgerIntegrityError("corrupt persisted cognitive evidence state")
            encoded = bucket.get(self._storage_id)
            if encoded is not None:
                if not isinstance(encoded, str):
                    raise LedgerIntegrityError("persisted evidence ledger must be JSON text")
                self._kernel = KnowledgeAccountabilityKernel.from_json(encoded, max_paths=max_paths)
        self._scope = frozenset({
            "domain:" + self.domain,
            "instance:" + self.instance_id,
        })

    def _persist(self) -> None:
        if self.memory is None:
            return
        bucket = self.memory.working_memory.setdefault(self._storage_key, {})
        if not isinstance(bucket, dict):
            raise LedgerIntegrityError("corrupt persisted cognitive evidence state")
        bucket[self._storage_id] = self._kernel.to_json()

    def _qualified(self, value: str, label: str) -> str:
        if not isinstance(value, str) or not value.strip():
            raise ValueError(label + " must be a non-empty string")
        return self.domain + "/" + self.instance_id + "/" + value.strip()

    def record_evidence(
        self,
        evidence_id: str,
        claim_id: str,
        source_id: str,
        *,
        polarity: Polarity = Polarity.SUPPORT,
        source_authenticated: bool = False,
        content_verified: bool = False,
        scope: Iterable[str] = (),
        derived_from: Iterable[str] = (),
        assumption_roots: Optional[Iterable[str]] = None,
        issuer_key_id: Optional[str] = None,
        issuer_entity_id: Optional[str] = None,
        issuer_entity_verified: bool = False,
    ) -> str:
        """Append evidence; default assessments are deliberately fail-closed."""
        evidence_ref = self._qualified(evidence_id, "evidence_id")
        claim_ref = self._qualified(claim_id, "claim_id")
        source_ref = self._qualified(source_id, "source_id")
        parents = tuple(self._qualified(item, "derived_from") for item in derived_from)
        extra_scope = tuple(scope)
        if any(not isinstance(item, str) or not item.strip() for item in extra_scope):
            raise ValueError("scope entries must be non-empty strings")
        self._kernel.add_evidence(
            evidence_ref,
            claim_ref,
            source_ref,
            polarity=Polarity(polarity),
            source_authenticated=source_authenticated,
            content_verified=content_verified,
            scope=self._scope.union(extra_scope),
            derived_from=parents,
            assumption_roots=assumption_roots,
            issuer_key_id=issuer_key_id,
            issuer_entity_id=issuer_entity_id,
            issuer_entity_verified=issuer_entity_verified,
        )
        self._persist()
        return evidence_ref

    def add_justification(
        self,
        justification_id: str,
        claim_id: str,
        *,
        premises: Iterable[str] = (),
        evidence_ids: Iterable[str] = (),
        polarity: Polarity = Polarity.SUPPORT,
        rule_id: str,
        scope: Iterable[str] = (),
    ) -> None:
        extra_scope = tuple(scope)
        self._kernel.add_justification(
            self._qualified(justification_id, "justification_id"),
            self._qualified(claim_id, "claim_id"),
            premises=tuple(self._qualified(item, "premise") for item in premises),
            evidence_ids=tuple(self._qualified(item, "evidence_id") for item in evidence_ids),
            polarity=Polarity(polarity),
            rule_id=rule_id,
            scope=self._scope.union(extra_scope),
        )
        self._persist()

    def state(self, claim_id: str) -> EpistemicState:
        return self._kernel.state(
            self._qualified(claim_id, "claim_id"), scope=self._scope
        )

    def is_admissible(self, claim_id: str) -> bool:
        return self.state(claim_id) is EpistemicState.SUPPORTED

    def provenance(self, claim_id: str, *, polarity: Polarity = Polarity.SUPPORT):
        return self._kernel.provenance(
            self._qualified(claim_id, "claim_id"),
            polarity=Polarity(polarity),
            scope=self._scope,
        )

    def revoke_evidence(self, evidence_id: str, *, reason: str) -> None:
        self._kernel.revoke_evidence(
            self._qualified(evidence_id, "evidence_id"), reason=reason
        )
        self._persist()

    def revoke_source(self, source_id: str, *, reason: str) -> None:
        self._kernel.revoke_source(
            self._qualified(source_id, "source_id"), reason=reason
        )
        self._persist()

    def evaluate(self) -> EvaluationResult:
        return self._kernel.evaluate()

    def verify_ledger(self) -> bool:
        return self._kernel.verify_ledger()

    def audit_summary(self) -> dict:
        events = self._kernel.events
        return {
            "domain": self.domain,
            "instance_id": self.instance_id,
            "event_count": len(events),
            "last_event_hash": events[-1].event_hash if events else None,
            "ledger_valid": self.verify_ledger(),
        }

    def export_json(self) -> str:
        return self._kernel.to_json()
