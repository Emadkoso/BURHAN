"""Experimental KAE evidence/provenance kernel.

This module is intentionally isolated from BURHAN production retrieval and the
v0.1 benchmark. It provides an append-only, hash-chained evidence ledger,
source-lineage provenance, multi-path justifications, four-valued claim states,
and evidence-backed attacks on justifications.

It is a research prototype, not a canonical implementation of Dung AF,
Doyle's TMS/ATMS, a cryptographic identity system, or a real-world truth oracle.
"""
from __future__ import annotations

from dataclasses import dataclass
from enum import Enum
from hashlib import sha256
from itertools import product
import json
from typing import Dict, FrozenSet, Iterable, List, Mapping, Optional, Set, Tuple


_GENESIS = "0" * 64


class Polarity(str, Enum):
    SUPPORT = "support"
    REFUTE = "refute"


class EpistemicState(str, Enum):
    UNKNOWN = "UNKNOWN"
    SUPPORTED = "SUPPORTED"
    REFUTED = "REFUTED"
    CONFLICT = "CONFLICT"


class LedgerIntegrityError(ValueError):
    """Raised when an event log fails its hash-chain or schema checks."""


class ProvenanceLimitError(RuntimeError):
    """Raised rather than silently truncating provenance alternatives."""


@dataclass(frozen=True)
class LedgerEvent:
    sequence: int
    kind: str
    payload_json: str
    previous_hash: str
    event_hash: str


@dataclass(frozen=True)
class Evidence:
    evidence_id: str
    claim_id: str
    source_id: str
    polarity: Polarity
    source_authenticated: bool
    content_verified: bool
    scope: FrozenSet[str]
    derived_from: Tuple[str, ...]
    assumption_roots: Optional[FrozenSet[str]] = None
    issuer_key_id: Optional[str] = None
    issuer_entity_id: Optional[str] = None
    issuer_entity_verified: bool = False


@dataclass(frozen=True)
class Justification:
    justification_id: str
    claim_id: str
    premises: Tuple[str, ...]
    evidence_ids: Tuple[str, ...]
    polarity: Polarity
    rule_id: str
    scope: FrozenSet[str]


@dataclass(frozen=True)
class ProofPath:
    """One admissible derivation represented by its root source identities."""

    root_sources: FrozenSet[str]
    scope: FrozenSet[str]


@dataclass(frozen=True)
class EvaluationResult:
    states: Mapping[str, EpistemicState]
    accepted_justifications: FrozenSet[str]
    support_provenance: Mapping[str, Tuple[FrozenSet[str], ...]]
    refutation_provenance: Mapping[str, Tuple[FrozenSet[str], ...]]
    support_paths: Mapping[str, Tuple[ProofPath, ...]]
    refutation_paths: Mapping[str, Tuple[ProofPath, ...]]
    active_evidence: FrozenSet[str]
    active_attacks: FrozenSet[str]
    rounds: int


class KnowledgeAccountabilityKernel:
    """Event-sourced KAE kernel with provenance-aware, four-valued evaluation.

    Semantics:
      * all premises inside one justification are AND;
      * separate justifications for a claim are OR;
      * every evidence item must have an authenticated source AND verified
        content before it can ground a proof path;
      * derived_from means all listed parent evidence items are dependencies;
      * a justification requires all listed evidence items and all premise
        claims, while alternative justifications remain separate;
      * refutation is represented independently from support, so conflicts are
        retained instead of collapsed into a Boolean value;
      * ungrounded dependency cycles do not bootstrap because evaluation starts
        from direct admissible evidence and computes a least fixed point;
      * active evidence-backed attacks can disable a justification; withdrawing
        or invalidating the attack evidence causes a full deterministic replay.

    The implementation is deliberately conservative and bounded by max_paths.
    It does not perform probabilistic source trust or cryptographic identity
    verification. Those are supplied as explicit Boolean assessments and must
    be provided by a separately trusted verifier in a production design.
    """

    def __init__(self, *, max_paths: int = 10_000) -> None:
        if not isinstance(max_paths, int) or max_paths < 1:
            raise ValueError("max_paths must be a positive integer")
        self.max_paths = max_paths
        self._events: List[LedgerEvent] = []
        self._evidence: Dict[str, Evidence] = {}
        self._justifications: Dict[str, Justification] = {}
        self._revoked_evidence: Set[str] = set()
        self._revoked_sources: Set[str] = set()
        self._withdrawn_justifications: Set[str] = set()
        self._attacks: Dict[str, Tuple[str, str]] = {}
        self._withdrawn_attacks: Set[str] = set()
        self._invalidated_assumption_roots: Set[str] = set()
        self._evaluation_cache: Optional[EvaluationResult] = None

    @staticmethod
    def evidence_argument_id(evidence_id: str) -> str:
        return f"evidence::{evidence_id}"

    @property
    def events(self) -> Tuple[LedgerEvent, ...]:
        return tuple(self._events)

    @property
    def evidence(self) -> Mapping[str, Evidence]:
        return dict(self._evidence)

    @property
    def justifications(self) -> Mapping[str, Justification]:
        return dict(self._justifications)

    @staticmethod
    def _canonical_payload(payload: Mapping[str, object]) -> str:
        return json.dumps(payload, sort_keys=True, separators=(",", ":"), ensure_ascii=False)

    @staticmethod
    def _event_digest(sequence: int, kind: str, payload_json: str, previous_hash: str) -> str:
        material = f"{sequence}\n{kind}\n{payload_json}\n{previous_hash}".encode("utf-8")
        return sha256(material).hexdigest()

    def _append(self, kind: str, payload: Mapping[str, object]) -> None:
        """Append one event and update materialized indexes in O(1) time.

        Event-specific validation and index mutation happen before the event is
        committed to the in-memory log. Full replay remains the restoration and
        audit path; normal writes never rescan historical events.
        """
        payload_json = self._canonical_payload(payload)
        previous = self._events[-1].event_hash if self._events else _GENESIS
        sequence = len(self._events) + 1
        event_hash = self._event_digest(sequence, kind, payload_json, previous)
        event = LedgerEvent(sequence, kind, payload_json, previous, event_hash)
        self._apply_event_to_indexes(event)
        self._events.append(event)
        self._evaluation_cache = None

    def _apply_event_to_indexes(self, event: LedgerEvent) -> None:
        """Validate and apply one event against the current materialized indexes."""
        evidence = self._evidence
        justifications = self._justifications
        revoked_evidence = self._revoked_evidence
        revoked_sources = self._revoked_sources
        withdrawn_justifications = self._withdrawn_justifications
        attacks = self._attacks
        withdrawn_attacks = self._withdrawn_attacks
        invalidated_assumption_roots = self._invalidated_assumption_roots
        payload = json.loads(event.payload_json)
        if event.kind == "evidence_added":
            item_id = payload["evidence_id"]
            if item_id in evidence:
                raise LedgerIntegrityError(f"duplicate evidence id: {item_id}")
            parents = tuple(payload["derived_from"])
            if any(parent not in evidence for parent in parents):
                raise LedgerIntegrityError("evidence parent must precede child")
            if type(payload.get("source_authenticated")) is not bool or type(payload.get("content_verified")) is not bool:
                raise LedgerIntegrityError("evidence verifier fields must be JSON booleans")
            if not isinstance(payload.get("scope"), list) or not payload["scope"]:
                raise LedgerIntegrityError("evidence scope must be a non-empty JSON array")
            roots = payload.get("assumption_roots")
            if roots is not None and (
                not isinstance(roots, list) or not roots
                or any(not isinstance(root, str) or not root.strip() for root in roots)
                or len(set(roots)) != len(roots)
            ):
                raise LedgerIntegrityError("assumption_roots must be null or unique non-empty strings")
            if parents and roots is not None:
                raise LedgerIntegrityError("derived evidence cannot override inherited assumption roots")
            issuer_key_id = payload.get("issuer_key_id")
            if issuer_key_id is not None and (
                not isinstance(issuer_key_id, str) or not issuer_key_id.strip()
            ):
                raise LedgerIntegrityError("issuer_key_id must be null or a non-empty string")
            issuer_entity_id = payload.get("issuer_entity_id")
            entity_verified = payload.get("issuer_entity_verified", False)
            if issuer_entity_id is not None and (
                not isinstance(issuer_entity_id, str) or not issuer_entity_id
                or issuer_entity_id != issuer_entity_id.strip()
                or issuer_entity_id == "*" or "*" in issuer_entity_id or "?" in issuer_entity_id
            ):
                raise LedgerIntegrityError("issuer_entity_id must be null or a valid identifier")
            if type(entity_verified) is not bool or (entity_verified and issuer_entity_id is None):
                raise LedgerIntegrityError("verified issuer identity requires a valid entity identifier")
            evidence[item_id] = Evidence(
                item_id, payload["claim_id"], payload["source_id"],
                Polarity(payload["polarity"]), payload["source_authenticated"],
                payload["content_verified"], frozenset(payload["scope"]), parents,
                (frozenset(payload["assumption_roots"]) if payload.get("assumption_roots") is not None else None),
                payload.get("issuer_key_id"), issuer_entity_id, entity_verified,
            )
        elif event.kind == "assumption_root_invalidated":
            root_id = payload.get("root_id")
            if not isinstance(root_id, str) or not root_id.strip():
                raise LedgerIntegrityError("invalidated assumption root must be a non-empty string")
            if not isinstance(payload.get("reason"), str) or not payload["reason"].strip():
                raise LedgerIntegrityError("assumption root invalidation reason is required")
            if root_id in invalidated_assumption_roots:
                raise LedgerIntegrityError("assumption root cannot be invalidated twice")
            invalidated_assumption_roots.add(root_id)
        elif event.kind == "evidence_revoked":
            item_id = payload["evidence_id"]
            if item_id not in evidence:
                raise LedgerIntegrityError("cannot revoke unknown evidence")
            revoked_evidence.add(item_id)
        elif event.kind == "source_revoked":
            revoked_sources.add(payload["source_id"])
        elif event.kind == "justification_added":
            item_id = payload["justification_id"]
            if item_id in justifications:
                raise LedgerIntegrityError(f"duplicate justification id: {item_id}")
            evidence_ids = tuple(payload["evidence_ids"])
            if any(eid not in evidence for eid in evidence_ids):
                raise LedgerIntegrityError("justification references unknown evidence")
            justification_polarity = Polarity(payload["polarity"])
            if any(evidence[eid].polarity != justification_polarity for eid in evidence_ids):
                raise LedgerIntegrityError("justification evidence polarity must match its conclusion polarity")
            justifications[item_id] = Justification(
                item_id, payload["claim_id"], tuple(payload["premises"]), evidence_ids,
                justification_polarity, payload["rule_id"], frozenset(payload["scope"]),
            )
        elif event.kind == "justification_withdrawn":
            item_id = payload["justification_id"]
            if item_id not in justifications:
                raise LedgerIntegrityError("cannot withdraw unknown justification")
            withdrawn_justifications.add(item_id)
        elif event.kind == "attack_added":
            attack_id = payload["attack_id"]
            evidence_id = payload["evidence_id"]
            justification_id = payload["target_justification_id"]
            if attack_id in attacks:
                raise LedgerIntegrityError(f"duplicate attack id: {attack_id}")
            if evidence_id not in evidence or justification_id not in justifications:
                raise LedgerIntegrityError("attack references unknown evidence or justification")
            if evidence[evidence_id].polarity != Polarity.REFUTE:
                raise LedgerIntegrityError("attack evidence must have REFUTE polarity")
            if not justifications[justification_id].scope.issubset(evidence[evidence_id].scope):
                raise LedgerIntegrityError("attack evidence scope must cover the target justification scope")
            attacks[attack_id] = (evidence_id, justification_id)
        elif event.kind == "attack_withdrawn":
            attack_id = payload["attack_id"]
            if attack_id not in attacks:
                raise LedgerIntegrityError("cannot withdraw unknown attack")
            withdrawn_attacks.add(attack_id)
        else:
            raise LedgerIntegrityError(f"unknown event kind: {event.kind}")

    def _rebuild_indexes(self) -> None:
        """Rebuild indexes by replaying the complete ledger (restore/audit path)."""
        self._evaluation_cache = None
        self._evidence = {}
        self._justifications = {}
        self._revoked_evidence = set()
        self._revoked_sources = set()
        self._withdrawn_justifications = set()
        self._attacks = {}
        self._withdrawn_attacks = set()
        self._invalidated_assumption_roots = set()

        for expected, event in enumerate(self._events, start=1):
            if event.sequence != expected:
                raise LedgerIntegrityError("non-contiguous event sequence")
            self._apply_event_to_indexes(event)

    def verify_ledger(self) -> bool:
        previous = _GENESIS
        for expected, event in enumerate(self._events, start=1):
            if event.sequence != expected or event.previous_hash != previous:
                return False
            try:
                json.loads(event.payload_json)
            except (TypeError, json.JSONDecodeError):
                return False
            digest = self._event_digest(event.sequence, event.kind, event.payload_json, previous)
            if digest != event.event_hash:
                return False
            previous = event.event_hash
        return True

    def to_json(self) -> str:
        data = [
            {
                "sequence": e.sequence,
                "kind": e.kind,
                "payload_json": e.payload_json,
                "previous_hash": e.previous_hash,
                "event_hash": e.event_hash,
            }
            for e in self._events
        ]
        return json.dumps(data, sort_keys=True, separators=(",", ":"), ensure_ascii=False)

    @classmethod
    def from_json(cls, encoded: str, *, max_paths: int = 10_000) -> "KnowledgeAccountabilityKernel":
        try:
            data = json.loads(encoded)
        except json.JSONDecodeError as exc:
            raise LedgerIntegrityError("invalid ledger JSON") from exc
        if not isinstance(data, list):
            raise LedgerIntegrityError("ledger must be a JSON array")
        kernel = cls(max_paths=max_paths)
        events: List[LedgerEvent] = []
        for item in data:
            try:
                events.append(LedgerEvent(
                    int(item["sequence"]), str(item["kind"]), str(item["payload_json"]),
                    str(item["previous_hash"]), str(item["event_hash"]),
                ))
            except (KeyError, TypeError, ValueError) as exc:
                raise LedgerIntegrityError("malformed ledger event") from exc
        kernel._events = events
        if not kernel.verify_ledger():
            raise LedgerIntegrityError("ledger hash chain verification failed")
        kernel._rebuild_indexes()
        return kernel

    def add_evidence(
        self,
        evidence_id: str,
        claim_id: str,
        source_id: str,
        *,
        polarity: Polarity = Polarity.SUPPORT,
        source_authenticated: bool,
        content_verified: bool,
        scope: Iterable[str],
        derived_from: Iterable[str] = (),
        assumption_roots: Optional[Iterable[str]] = None,
        issuer_key_id: Optional[str] = None,
        issuer_entity_id: Optional[str] = None,
        issuer_entity_verified: bool = False,
    ) -> None:
        scope_set = frozenset(scope)
        parents = tuple(derived_from)
        assumption_set = None if assumption_roots is None else frozenset(assumption_roots)
        if assumption_set is not None and (not assumption_set or any(not isinstance(x, str) or not x.strip() for x in assumption_set)):
            raise ValueError("assumption_roots must be a non-empty set of non-empty strings")
        if parents and assumption_set is not None:
            raise ValueError("derived evidence inherits assumption_roots; caller cannot override lineage")
        if issuer_key_id is not None and (not isinstance(issuer_key_id, str) or not issuer_key_id.strip()):
            raise ValueError("issuer_key_id must be a non-empty string when supplied")
        if issuer_entity_id is not None and (
            not isinstance(issuer_entity_id, str) or not issuer_entity_id
            or issuer_entity_id != issuer_entity_id.strip()
            or issuer_entity_id == "*" or "*" in issuer_entity_id or "?" in issuer_entity_id
        ):
            raise ValueError("issuer_entity_id must be a valid identifier when supplied")
        if not isinstance(issuer_entity_verified, bool):
            raise TypeError("issuer_entity_verified must be bool")
        if issuer_entity_verified and issuer_entity_id is None:
            raise ValueError("verified issuer identity requires issuer_entity_id")
        if not evidence_id or not claim_id or not source_id:
            raise ValueError("evidence_id, claim_id, and source_id are required")
        if not scope_set:
            raise ValueError("evidence scope must be explicit and non-empty")
        if not isinstance(source_authenticated, bool) or not isinstance(content_verified, bool):
            raise TypeError("source_authenticated and content_verified must be bool")
        if evidence_id in self._evidence:
            raise ValueError(f"evidence id already exists: {evidence_id}")
        if len(set(parents)) != len(parents) or any(parent not in self._evidence for parent in parents):
            raise ValueError("derived_from must contain unique, previously registered evidence ids")
        self._append("evidence_added", {
            "evidence_id": evidence_id, "claim_id": claim_id, "source_id": source_id,
            "polarity": Polarity(polarity).value,
            "source_authenticated": source_authenticated,
            "content_verified": content_verified, "scope": sorted(scope_set),
            "derived_from": list(parents),
            "assumption_roots": sorted(assumption_set) if assumption_set is not None else None,
            "issuer_key_id": issuer_key_id,
            "issuer_entity_id": issuer_entity_id,
            "issuer_entity_verified": issuer_entity_verified,
        })

    def invalidate_assumption_root(self, root_id: str, *, reason: str) -> None:
        """Append an invalidation event; evidence history is never deleted."""
        if not isinstance(root_id, str) or not root_id.strip() or not reason:
            raise ValueError("root_id and reason are required")
        if root_id in self._invalidated_assumption_roots:
            raise ValueError("assumption root already invalidated")
        self._append("assumption_root_invalidated", {"root_id": root_id, "reason": reason})

    def assumption_roots_for(self, evidence_id: str) -> Optional[FrozenSet[str]]:
        """Return transitive assumption roots; any unknown ancestor yields UNKNOWN."""
        if evidence_id not in self._evidence or evidence_id in self._revoked_evidence:
            return None
        item = self._evidence[evidence_id]
        if item.derived_from:
            inherited = [self.assumption_roots_for(parent) for parent in item.derived_from]
            if any(roots is None for roots in inherited):
                return None
            combined = frozenset().union(*(roots for roots in inherited if roots is not None))
            return combined or None
        return item.assumption_roots

    def assess_assurance(self, claim_id: str, *, scope: Optional[Iterable[str]] = None) -> Dict[str, object]:
        """Assess issuer, evidence, and assumption independence independently.

        Missing issuer identity is UNKNOWN, not independent. A known single
        issuer is FALSE only when every relevant support item has a verified
        issuer identity. Invalidated assumptions invalidate assurance only
        when they are the sole remaining relevant support basis in this scope.
        """
        requested = frozenset(scope) if scope is not None else None
        if requested is not None and not requested:
            raise ValueError("requested scope must be non-empty")

        result = self.evaluate()
        items = [
            item for item in self._evidence.values()
            if item.claim_id == claim_id
            and item.polarity is Polarity.SUPPORT
            and item.evidence_id in result.active_evidence
            and (requested is None or self._covers(item.scope, requested))
        ]

        verified_entity_ids = [
            item.issuer_entity_id for item in items
            if item.issuer_entity_verified and item.issuer_entity_id is not None
        ]
        distinct_verified_entities = set(verified_entity_ids)
        if len(items) < 2:
            signer_independence = None
        elif len(distinct_verified_entities) >= 2:
            signer_independence = True
        elif len(verified_entity_ids) == len(items):
            signer_independence = False
        else:
            # At least one relevant signer has no trusted entity binding.
            signer_independence = None

        evidence_independence = self.has_independent_supports(claim_id, scope=requested)
        roots = [self.assumption_roots_for(item.evidence_id) for item in items]
        if len(items) < 2 or any(value is None for value in roots):
            assumption_independence = "UNKNOWN"
        else:
            overlap = any(
                bool(roots[i] & roots[j])
                for i in range(len(roots))
                for j in range(i + 1, len(roots))
            )
            assumption_independence = (
                "SHARED_ASSUMPTION" if overlap else "INDEPENDENT_WITHIN_MODEL"
            )

        def lineage_is_valid_except_for_assumption_invalidation(
            evidence_id: str, visiting: Optional[Set[str]] = None,
        ) -> bool:
            """Distinguish assumption invalidation from revocation/bad evidence."""
            seen = set() if visiting is None else visiting
            if evidence_id in seen or evidence_id not in self._evidence:
                return False
            item = self._evidence[evidence_id]
            if (
                evidence_id in self._revoked_evidence
                or item.source_id in self._revoked_sources
                or not item.source_authenticated
                or not item.content_verified
            ):
                return False
            seen.add(evidence_id)
            try:
                return all(
                    lineage_is_valid_except_for_assumption_invalidation(parent, seen)
                    for parent in item.derived_from
                )
            finally:
                seen.remove(evidence_id)

        invalidated_support = any(
            item.claim_id == claim_id
            and item.polarity is Polarity.SUPPORT
            and (requested is None or self._covers(item.scope, requested))
            and lineage_is_valid_except_for_assumption_invalidation(item.evidence_id)
            and bool(
                (self.assumption_roots_for(item.evidence_id) or frozenset())
                & self._invalidated_assumption_roots
            )
            for item in self._evidence.values()
        )
        # If another admissible support basis survives, assess that surviving
        # basis rather than allowing a stale invalidated path to poison it.
        invalidated = not items and invalidated_support

        if invalidated:
            status = "INVALIDATED"
        elif (
            signer_independence is not True
            or not evidence_independence
            or assumption_independence == "UNKNOWN"
        ):
            status = "UNKNOWN"
        elif assumption_independence == "SHARED_ASSUMPTION":
            status = "CONDITIONALLY_VERIFIED"
        elif assumption_independence == "INDEPENDENT_WITHIN_MODEL":
            status = "VERIFIED"
        else:
            status = "UNKNOWN"

        return {
            "signer_independence": signer_independence,
            "evidence_independence": evidence_independence,
            "assumption_independence": assumption_independence,
            "assurance_status": status,
        }

    def revoke_evidence(self, evidence_id: str, *, reason: str) -> None:
        if evidence_id not in self._evidence:
            raise KeyError(evidence_id)
        if not reason:
            raise ValueError("revocation reason is required")
        if evidence_id in self._revoked_evidence:
            raise ValueError("evidence already revoked")
        self._append("evidence_revoked", {"evidence_id": evidence_id, "reason": reason})

    def revoke_source(self, source_id: str, *, reason: str) -> None:
        if not source_id or not reason:
            raise ValueError("source_id and reason are required")
        if source_id in self._revoked_sources:
            raise ValueError("source already revoked")
        self._append("source_revoked", {"source_id": source_id, "reason": reason})

    def add_justification(
        self,
        justification_id: str,
        claim_id: str,
        *,
        premises: Iterable[str] = (),
        evidence_ids: Iterable[str] = (),
        polarity: Polarity = Polarity.SUPPORT,
        rule_id: str,
        scope: Iterable[str],
    ) -> None:
        premise_ids = tuple(premises)
        evidence_refs = tuple(evidence_ids)
        scope_set = frozenset(scope)
        if not justification_id or not claim_id or not rule_id:
            raise ValueError("justification_id, claim_id, and rule_id are required")
        if not premise_ids and not evidence_refs:
            raise ValueError("a justification needs evidence or at least one premise")
        if not scope_set:
            raise ValueError("justification scope must be explicit and non-empty")
        if len(set(premise_ids)) != len(premise_ids) or len(set(evidence_refs)) != len(evidence_refs):
            raise ValueError("duplicate premises or evidence references are not allowed")
        if any(eid not in self._evidence for eid in evidence_refs):
            raise ValueError("justification references unknown evidence")
        conclusion_polarity = Polarity(polarity)
        if any(self._evidence[eid].polarity != conclusion_polarity for eid in evidence_refs):
            raise ValueError("justification evidence polarity must match its conclusion polarity")
        if justification_id in self._justifications:
            raise ValueError(f"justification id already exists: {justification_id}")
        self._append("justification_added", {
            "justification_id": justification_id, "claim_id": claim_id,
            "premises": list(premise_ids), "evidence_ids": list(evidence_refs),
            "polarity": conclusion_polarity.value, "rule_id": rule_id,
            "scope": sorted(scope_set),
        })

    def withdraw_justification(self, justification_id: str, *, reason: str) -> None:
        if justification_id not in self._justifications:
            raise KeyError(justification_id)
        if not reason:
            raise ValueError("withdrawal reason is required")
        if justification_id in self._withdrawn_justifications:
            raise ValueError("justification already withdrawn")
        self._append("justification_withdrawn", {"justification_id": justification_id, "reason": reason})

    def attack_justification(
        self,
        attack_id: str,
        evidence_id: str,
        target_justification_id: str,
        *,
        reason: str,
    ) -> None:
        """Attach a verified REFUTE evidence item as an undercut to one path.

        This is an evidence-backed attack edge, not full recursive Dung
        argumentation: the v1 kernel does not yet model counter-attacks against
        attacks or argument-to-argument defence trees.
        """
        if not attack_id or not reason:
            raise ValueError("attack_id and reason are required")
        if evidence_id not in self._evidence or target_justification_id not in self._justifications:
            raise KeyError("unknown evidence or target justification")
        if self._evidence[evidence_id].polarity != Polarity.REFUTE:
            raise ValueError("attack evidence must have REFUTE polarity")
        if not self._justifications[target_justification_id].scope.issubset(self._evidence[evidence_id].scope):
            raise ValueError("attack evidence scope must cover the target justification scope")
        if attack_id in self._attacks:
            raise ValueError(f"attack id already exists: {attack_id}")
        self._append("attack_added", {
            "attack_id": attack_id, "evidence_id": evidence_id,
            "target_justification_id": target_justification_id, "reason": reason,
        })

    def withdraw_attack(self, attack_id: str, *, reason: str) -> None:
        if attack_id not in self._attacks:
            raise KeyError(attack_id)
        if not reason:
            raise ValueError("attack withdrawal reason is required")
        if attack_id in self._withdrawn_attacks:
            raise ValueError("attack already withdrawn")
        self._append("attack_withdrawn", {"attack_id": attack_id, "reason": reason})

    @staticmethod
    def _covers(available_scope: FrozenSet[str], requested_scope: FrozenSet[str]) -> bool:
        return requested_scope.issubset(available_scope)

    @staticmethod
    def _minimal_terms(terms: Iterable[FrozenSet[str]]) -> Tuple[FrozenSet[str], ...]:
        unique = set(terms)
        minimal = {term for term in unique if not any(other < term for other in unique)}
        return tuple(sorted(minimal, key=lambda x: (len(x), tuple(sorted(x)))))

    @staticmethod
    def _copy_evaluation_result(result: EvaluationResult) -> EvaluationResult:
        """Return defensive mapping copies so callers cannot mutate the cache."""
        return EvaluationResult(
            states=dict(result.states),
            accepted_justifications=result.accepted_justifications,
            support_provenance=dict(result.support_provenance),
            refutation_provenance=dict(result.refutation_provenance),
            support_paths=dict(result.support_paths),
            refutation_paths=dict(result.refutation_paths),
            active_evidence=result.active_evidence,
            active_attacks=result.active_attacks,
            rounds=result.rounds,
        )

    def evaluate(self) -> EvaluationResult:
        """Return the cached ledger evaluation, recomputing only after a write."""
        if self._evaluation_cache is not None:
            return self._copy_evaluation_result(self._evaluation_cache)
        active_evidence: Dict[str, Evidence] = {}
        roots_cache: Dict[str, FrozenSet[str]] = {}
        visiting: Set[str] = set()

        def evidence_roots(evidence_id: str) -> Optional[FrozenSet[str]]:
            if evidence_id in roots_cache:
                return roots_cache[evidence_id]
            item = self._evidence[evidence_id]
            if (evidence_id in self._revoked_evidence or item.source_id in self._revoked_sources
                    or not item.source_authenticated or not item.content_verified):
                return None
            assumptions = self.assumption_roots_for(evidence_id)
            if assumptions is not None and assumptions & self._invalidated_assumption_roots:
                return None
            if evidence_id in visiting:
                return None
            visiting.add(evidence_id)
            if item.derived_from:
                parent_roots = [evidence_roots(parent) for parent in item.derived_from]
                if any(value is None for value in parent_roots):
                    roots = None
                else:
                    combined: Set[str] = set()
                    for value in parent_roots:
                        combined.update(value or ())
                    roots = frozenset(combined) if combined else None
            else:
                roots = frozenset({item.source_id})
            visiting.remove(evidence_id)
            if roots is not None:
                roots_cache[evidence_id] = roots
                active_evidence[evidence_id] = item
            return roots

        for evidence_id in self._evidence:
            evidence_roots(evidence_id)

        active_attacks: Dict[str, Tuple[str, str]] = {}
        attacked_justifications: Set[str] = set()
        for attack_id, (evidence_id, target_id) in self._attacks.items():
            if (attack_id not in self._withdrawn_attacks and evidence_id in active_evidence
                    and target_id not in self._withdrawn_justifications):
                active_attacks[attack_id] = (evidence_id, target_id)
                attacked_justifications.add(target_id)

        proof_paths: Dict[Tuple[str, Polarity], Set[ProofPath]] = {}
        for evidence_id, item in active_evidence.items():
            path = ProofPath(roots_cache[evidence_id], item.scope)
            bucket = proof_paths.setdefault((item.claim_id, item.polarity), set())
            bucket.add(path)
            if len(bucket) > self.max_paths:
                raise ProvenanceLimitError(
                    f"claim {item.claim_id} exceeded max_paths={self.max_paths}; no truncation performed"
                )

        eligible: Dict[str, Justification] = {
            jid: item for jid, item in self._justifications.items()
            if jid not in self._withdrawn_justifications and jid not in attacked_justifications
        }
        accepted_justifications: Set[str] = set()
        rounds = 0
        changed = True
        # The state space is finite: roots and scopes come from finite ledger
        # inputs, and max_paths turns provenance explosion into an explicit error.
        # Therefore monotone least-fixed-point iteration terminates or fails closed.
        while changed:
            rounds += 1
            changed = False
            for jid, item in eligible.items():
                evidence_roots_for_j: Set[str] = set()
                evidence_ok = True
                for evidence_id in item.evidence_ids:
                    if evidence_id not in active_evidence:
                        evidence_ok = False
                        break
                    evidence = active_evidence[evidence_id]
                    if not self._covers(evidence.scope, item.scope):
                        evidence_ok = False
                        break
                    evidence_roots_for_j.update(roots_cache[evidence_id])
                if not evidence_ok:
                    continue

                premise_options: List[List[ProofPath]] = []
                premises_ok = True
                for premise_id in item.premises:
                    options = [
                        path for path in proof_paths.get((premise_id, Polarity.SUPPORT), set())
                        if self._covers(path.scope, item.scope)
                    ]
                    if not options:
                        premises_ok = False
                        break
                    premise_options.append(options)
                if not premises_ok:
                    continue

                combinations = product(*premise_options) if premise_options else [()]
                new_paths: Set[ProofPath] = set()
                for combination in combinations:
                    combined_roots = set(evidence_roots_for_j)
                    for premise_path in combination:
                        combined_roots.update(premise_path.root_sources)
                    if not combined_roots:
                        continue
                    new_paths.add(ProofPath(frozenset(combined_roots), item.scope))
                    if len(new_paths) > self.max_paths:
                        raise ProvenanceLimitError(
                            f"justification {jid} exceeded max_paths={self.max_paths}; no truncation performed"
                        )
                if new_paths:
                    accepted_justifications.add(jid)
                    target = proof_paths.setdefault((item.claim_id, item.polarity), set())
                    before = len(target)
                    target.update(new_paths)
                    if len(target) > self.max_paths:
                        raise ProvenanceLimitError(
                            f"claim {item.claim_id} exceeded max_paths={self.max_paths}; no truncation performed"
                        )
                    changed = changed or len(target) != before

        claims = {claim_id for claim_id, _ in proof_paths}
        states: Dict[str, EpistemicState] = {}
        support_terms: Dict[str, Tuple[FrozenSet[str], ...]] = {}
        refute_terms: Dict[str, Tuple[FrozenSet[str], ...]] = {}
        for claim_id in claims:
            support = proof_paths.get((claim_id, Polarity.SUPPORT), set())
            refute = proof_paths.get((claim_id, Polarity.REFUTE), set())
            has_support = bool(support)
            has_refutation = bool(refute)
            states[claim_id] = (
                EpistemicState.CONFLICT if has_support and has_refutation else
                EpistemicState.SUPPORTED if has_support else
                EpistemicState.REFUTED if has_refutation else EpistemicState.UNKNOWN
            )
            support_terms[claim_id] = self._minimal_terms(path.root_sources for path in support)
            refute_terms[claim_id] = self._minimal_terms(path.root_sources for path in refute)

        support_paths = {
            claim: tuple(sorted(paths, key=lambda path: (tuple(sorted(path.root_sources)), tuple(sorted(path.scope)))))
            for (claim, polarity), paths in proof_paths.items() if polarity is Polarity.SUPPORT
        }
        refutation_paths = {
            claim: tuple(sorted(paths, key=lambda path: (tuple(sorted(path.root_sources)), tuple(sorted(path.scope)))))
            for (claim, polarity), paths in proof_paths.items() if polarity is Polarity.REFUTE
        }
        result = EvaluationResult(
            states=states,
            accepted_justifications=frozenset(accepted_justifications),
            support_provenance=support_terms,
            refutation_provenance=refute_terms,
            support_paths=support_paths,
            refutation_paths=refutation_paths,
            active_evidence=frozenset(active_evidence),
            active_attacks=frozenset(active_attacks),
            rounds=rounds,
        )
        self._evaluation_cache = result
        return self._copy_evaluation_result(result)

    def state(self, claim_id: str, *, scope: Optional[Iterable[str]] = None) -> EpistemicState:
        """Return aggregate state, or state restricted to a requested scope.

        With scope=None, any admissible path in any recorded scope is reported.
        Callers making a contextual decision should always pass the requested scope.
        """
        result = self.evaluate()
        if scope is None:
            return result.states.get(claim_id, EpistemicState.UNKNOWN)
        requested = frozenset(scope)
        if not requested:
            raise ValueError("requested scope must be non-empty")
        supports = any(self._covers(path.scope, requested) for path in result.support_paths.get(claim_id, ()))
        refutations = any(self._covers(path.scope, requested) for path in result.refutation_paths.get(claim_id, ()))
        if supports and refutations:
            return EpistemicState.CONFLICT
        if supports:
            return EpistemicState.SUPPORTED
        if refutations:
            return EpistemicState.REFUTED
        return EpistemicState.UNKNOWN

    def is_admissible(self, claim_id: str, *, scope: Optional[Iterable[str]] = None) -> bool:
        """Return True only for supported claims with no recorded refutation."""
        return self.state(claim_id, scope=scope) is EpistemicState.SUPPORTED

    def provenance(
        self, claim_id: str, *, polarity: Polarity = Polarity.SUPPORT,
        scope: Optional[Iterable[str]] = None,
    ) -> Tuple[FrozenSet[str], ...]:
        result = self.evaluate()
        requested = None if scope is None else frozenset(scope)
        if requested is not None and not requested:
            raise ValueError("requested scope must be non-empty")
        paths = result.support_paths if Polarity(polarity) == Polarity.SUPPORT else result.refutation_paths
        selected = paths.get(claim_id, ())
        if requested is not None:
            selected = tuple(path for path in selected if self._covers(path.scope, requested))
            return self._minimal_terms(path.root_sources for path in selected)
        # Without a requested scope, preserve every distinct root set. Dropping
        # supersets across different scopes could hide the only broad-scope path.
        return tuple(sorted(
            {path.root_sources for path in selected},
            key=lambda roots: (len(roots), tuple(sorted(roots))),
        ))

    def has_independent_supports(self, claim_id: str, *, scope: Optional[Iterable[str]] = None) -> bool:
        result = self.evaluate()
        paths = result.support_paths.get(claim_id, ())
        requested = None if scope is None else frozenset(scope)
        if requested is not None and not requested:
            raise ValueError("requested scope must be non-empty")
        if requested is not None:
            paths = tuple(path for path in paths if self._covers(path.scope, requested))
        for index, left in enumerate(paths):
            for right in paths[index + 1:]:
                # Both proof paths must apply in at least one common context.
                if requested is None and not (left.scope & right.scope):
                    continue
                if left.root_sources.isdisjoint(right.root_sources):
                    return True
        return False

    def history_for_claim(self, claim_id: str) -> Tuple[LedgerEvent, ...]:
        result: List[LedgerEvent] = []
        for event in self._events:
            payload = json.loads(event.payload_json)
            if payload.get("claim_id") == claim_id:
                result.append(event)
                continue
            evidence_id = payload.get("evidence_id")
            if evidence_id in self._evidence and self._evidence[evidence_id].claim_id == claim_id:
                result.append(event)
                continue
            justification_id = payload.get("justification_id")
            if justification_id in self._justifications and self._justifications[justification_id].claim_id == claim_id:
                result.append(event)
                continue
            target = payload.get("target_justification_id")
            if target in self._justifications and self._justifications[target].claim_id == claim_id:
                result.append(event)
                continue
            source_id = payload.get("source_id")
            if source_id and any(
                item.claim_id == claim_id and item.source_id == source_id
                for item in self._evidence.values()
            ):
                result.append(event)
                continue
            root_id = payload.get("root_id")
            if root_id and event.kind == "assumption_root_invalidated" and any(
                item.claim_id == claim_id
                and root_id in (self.assumption_roots_for(item.evidence_id) or frozenset())
                for item in self._evidence.values()
            ):
                result.append(event)
        return tuple(result)
