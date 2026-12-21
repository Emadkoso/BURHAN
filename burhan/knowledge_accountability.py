"""Research prototype: typed, provenance-aware knowledge accountability.

This module is intentionally isolated from BURHAN production retrieval. It is a
small deterministic reference implementation for the KAE ablation benchmark.
It is not a complete or canonical implementation of Doyle's TMS/ATMS.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
from itertools import product
from typing import Callable, Dict, FrozenSet, Iterable, List, Optional, Set, Tuple


class EpistemicStatus(str, Enum):
    OBSERVED = "OBSERVED"
    ATTESTED = "ATTESTED"
    HYPOTHESIZED = "HYPOTHESIZED"
    SUPPORTED = "SUPPORTED"
    PROVED = "PROVED"
    REFUTED = "REFUTED"
    UNKNOWN = "UNKNOWN"


_ADMISSIBLE = {
    EpistemicStatus.OBSERVED,
    EpistemicStatus.ATTESTED,
    EpistemicStatus.SUPPORTED,
    EpistemicStatus.PROVED,
}


@dataclass(frozen=True)
class KnowledgeCertificate:
    claim_id: str
    statement: str
    status: EpistemicStatus
    source_id: Optional[str]
    source_type: str
    source_valid: bool
    justification_kind: str
    dependencies: Tuple[str, ...]
    scope: FrozenSet[str]
    reason: str
    revision: int = 1


@dataclass
class KnowledgeAccountabilityEngine:
    """KAE: typed admission, explicit derivations, and dependency invalidation."""

    certificates: Dict[str, KnowledgeCertificate] = field(default_factory=dict)
    dependents: Dict[str, Set[str]] = field(default_factory=dict)
    history: Dict[str, List[KnowledgeCertificate]] = field(default_factory=dict)
    operations: int = 0
    source_verifier: Optional[Callable[[str, str, str], bool]] = None

    def _store(self, cert: KnowledgeCertificate) -> KnowledgeCertificate:
        previous = self.certificates.get(cert.claim_id)
        if previous is not None:
            cert = KnowledgeCertificate(
                **{**cert.__dict__, "revision": previous.revision + 1}
            )
        self.certificates[cert.claim_id] = cert
        self.history.setdefault(cert.claim_id, []).append(cert)
        self.operations += 1
        return cert

    def admit_source(
        self,
        claim_id: str,
        statement: str,
        *,
        source_id: str,
        source_type: str,
        scope: Iterable[str],
        proof_checker: Optional[Callable[[str], bool]] = None,
    ) -> KnowledgeCertificate:
        """Record a source without treating source authenticity as claim truth."""
        if not claim_id or not statement or not source_id:
            raise ValueError("claim_id, statement, and source_id are required")
        scope_set = frozenset(scope)
        if not scope_set:
            raise ValueError("scope must be explicit and non-empty")
        try:
            source_valid = bool(
                self.source_verifier
                and self.source_verifier(source_id, source_type, claim_id)
            )
        except Exception:
            source_valid = False
        if not source_valid:
            status, reason = EpistemicStatus.HYPOTHESIZED, "source_not_authenticated"
        elif source_type == "direct_observation":
            status, reason = EpistemicStatus.OBSERVED, "authenticated_observation"
        elif source_type == "testimony":
            status, reason = EpistemicStatus.ATTESTED, "authenticated_testimony_not_truth"
        elif source_type == "model_output":
            status, reason = EpistemicStatus.HYPOTHESIZED, "model_output_is_not_verification"
        elif source_type == "formal_proof":
            try:
                passed = bool(proof_checker and proof_checker(claim_id))
            except Exception:
                passed = False
            status = EpistemicStatus.PROVED if passed else EpistemicStatus.UNKNOWN
            reason = "proof_checker_passed" if passed else "proof_not_independently_checked"
        else:
            status, reason = EpistemicStatus.HYPOTHESIZED, "unsupported_source_type"
        cert = KnowledgeCertificate(
            claim_id, statement, status, source_id, source_type, source_valid,
            "source_admission", (), scope_set, reason,
        )
        return self._store(cert)

    def derive(
        self,
        claim_id: str,
        statement: str,
        premises: Iterable[str],
        *,
        justification_kind: str,
        scope: Iterable[str],
        proof_checker: Optional[Callable[[str], bool]] = None,
    ) -> KnowledgeCertificate:
        premise_ids = tuple(premises)
        scope_set = frozenset(scope)
        if not claim_id or not statement or not premise_ids or not scope_set:
            raise ValueError("claim, statement, premises, and scope are required")
        parent_certs = [self.certificates.get(pid) for pid in premise_ids]
        missing = [pid for pid, cert in zip(premise_ids, parent_certs) if cert is None]
        invalid = [
            pid for pid, cert in zip(premise_ids, parent_certs)
            if cert is not None and cert.status not in _ADMISSIBLE
        ]
        out_of_scope = [
            pid for pid, cert in zip(premise_ids, parent_certs)
            if cert is not None and not scope_set.issubset(cert.scope)
        ]
        if missing or invalid or out_of_scope:
            status, reason = EpistemicStatus.UNKNOWN, (
                "missing_dependencies" if missing else
                "inadmissible_dependencies" if invalid else "scope_exceeds_dependency"
            )
        elif justification_kind == "formal_proof":
            try:
                passed = bool(proof_checker and proof_checker(claim_id))
            except Exception:
                passed = False
            status = EpistemicStatus.PROVED if passed else EpistemicStatus.UNKNOWN
            reason = "proof_checker_passed" if passed else "proof_not_independently_checked"
        elif justification_kind in {"logical_rule", "empirical_rule", "causal_inference"}:
            status, reason = EpistemicStatus.SUPPORTED, "derived_from_admissible_dependencies"
        else:
            status, reason = EpistemicStatus.UNKNOWN, "unrecognized_justification"
        cert = KnowledgeCertificate(
            claim_id, statement, status, None, "derived", None,
            justification_kind, premise_ids, scope_set, reason,
        )
        stored = self._store(cert)
        for parent in premise_ids:
            self.dependents.setdefault(parent, set()).add(claim_id)
        return stored

    def invalidate(self, claim_id: str, *, reason: str = "dependency_invalidated") -> Tuple[str, ...]:
        """Invalidate the claim and all downstream dependents; preserve history."""
        if claim_id not in self.certificates:
            return ()
        queue = [claim_id]
        seen: Set[str] = set()
        while queue:
            current = queue.pop(0)
            if current in seen:
                continue
            seen.add(current)
            old = self.certificates[current]
            self._store(KnowledgeCertificate(
                old.claim_id, old.statement, EpistemicStatus.UNKNOWN,
                old.source_id, old.source_type, old.source_valid,
                old.justification_kind, old.dependencies, old.scope,
                reason if current == claim_id else "upstream_dependency_invalidated",
            ))
            queue.extend(sorted(self.dependents.get(current, set())))
        return tuple(sorted(seen))

    def is_admissible(self, claim_id: str) -> bool:
        cert = self.certificates.get(claim_id)
        return bool(cert and cert.status in _ADMISSIBLE)

    def certificate(self, claim_id: str) -> Optional[KnowledgeCertificate]:
        return self.certificates.get(claim_id)


@dataclass
class TruthMaintenanceSystem:
    """Minimal JTMS-style baseline: assumptions are IN until explicitly retracted."""

    labels: Dict[str, bool] = field(default_factory=dict)
    justifications: Dict[str, Tuple[str, ...]] = field(default_factory=dict)
    operations: int = 0

    def assert_assumption(self, claim_id: str) -> None:
        self.labels[claim_id] = True
        self.operations += 1
        self._propagate()

    def derive(self, claim_id: str, premises: Iterable[str]) -> None:
        self.justifications[claim_id] = tuple(premises)
        self.operations += 1
        self._propagate()

    def retract(self, claim_id: str) -> None:
        self.labels[claim_id] = False
        self.operations += 1
        self._propagate()

    def _propagate(self) -> None:
        changed = True
        while changed:
            changed = False
            for claim, premises in self.justifications.items():
                value = bool(premises) and all(self.labels.get(p, False) for p in premises)
                if self.labels.get(claim) != value:
                    self.labels[claim] = value
                    changed = True
                self.operations += 1

    def accepted(self, claim_id: str) -> bool:
        return self.labels.get(claim_id, False)


@dataclass
class AssumptionBasedTMS:
    """Small ATMS-style baseline using minimal assumption environments and nogoods."""

    labels: Dict[str, Set[FrozenSet[str]]] = field(default_factory=dict)
    justifications: Dict[str, Tuple[str, ...]] = field(default_factory=dict)
    assumptions: Set[str] = field(default_factory=set)
    nogoods: Set[FrozenSet[str]] = field(default_factory=set)
    operations: int = 0

    def assume(self, claim_id: str) -> None:
        self.assumptions.add(claim_id)
        self.labels[claim_id] = {frozenset({claim_id})}
        self.operations += 1
        self._propagate()

    def derive(self, claim_id: str, premises: Iterable[str]) -> None:
        self.justifications[claim_id] = tuple(premises)
        self.operations += 1
        self._propagate()

    def mark_nogood(self, environment: Iterable[str]) -> None:
        self.nogoods.add(frozenset(environment))
        self.operations += 1
        self._propagate()

    def _consistent(self, env: FrozenSet[str]) -> bool:
        return not any(bad.issubset(env) for bad in self.nogoods)

    @staticmethod
    def _minimal(environments: Iterable[FrozenSet[str]]) -> Set[FrozenSet[str]]:
        unique = set(environments)
        return {env for env in unique if not any(other < env for other in unique)}

    def _propagate(self) -> None:
        changed = True
        while changed:
            changed = False
            for claim, premises in self.justifications.items():
                if not premises or any(p not in self.labels for p in premises):
                    continue
                combinations = product(*(self.labels[p] for p in premises))
                candidates = {
                    frozenset().union(*combo) for combo in combinations
                }
                new = self._minimal(env for env in candidates if self._consistent(env))
                if new != self.labels.get(claim, set()):
                    self.labels[claim] = new
                    changed = True
                self.operations += 1

    def environments(self, claim_id: str) -> Set[FrozenSet[str]]:
        return set(self.labels.get(claim_id, set()))

    def conditionally_supported(self, claim_id: str) -> bool:
        return bool(self.environments(claim_id))

    def unconditionally_supported(self, claim_id: str) -> bool:
        return frozenset() in self.environments(claim_id)
