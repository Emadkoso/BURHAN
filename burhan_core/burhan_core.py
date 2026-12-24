"""BURHAN Core — Unified Single-File Evidence, Temporal State & Governance Kernel.

Consolidates the core evidence/ledger/policy/memory responsibilities of BURHAN
into one auditable, standard-library-only object (`BurhanKernel`) with:
  1. Single append-only SHA-256 ledger separating deterministic `logical_hash`
     from wall-clock `audit_hash` (eliminating replay hash drift while keeping
     wall-clock tamper evidence).
  2. Atomic idempotency keys (`UNIQUE` per event key) and full hash-chain verification.
  3. Bitemporal fact state (`valid_from`, `known_at`), `SUPERSEDED` revision history,
     and strict `Provenance != Trust != Truth` separation.
  4. Anti-Sybil independent issuer counting (`issuer_entity_id` decoupled from
     `signing_key_id`) and non-majority conflict preservation (`UNKNOWN`/`CONTRADICTED`).
  5. Fail-closed runtime policy enforcement (`METADATA_ELIGIBLE` != `VERIFIED`).
  6. Single-owner persistence (`to_dict` / `from_dict` / `save` / `load`) so stale
     cross-component references (like the pre-PR#291 NPCBrain bug) cannot exist.
  7. Turn-gated `TaskStateMachine` blocking jumps to `COMPLETED` without `VERIFYING`.

Zero external dependencies required.
"""
from __future__ import annotations

from dataclasses import dataclass
from enum import Enum
import hashlib
import json
from pathlib import Path
import threading
import time
from typing import Any, Callable, Dict, List, Mapping, Optional, Sequence, Tuple


CORE_VERSION = "1.0.0-unified"
GENESIS_HASH = "0" * 64


class EpistemicState(str, Enum):
    UNKNOWN = "UNKNOWN"
    UNVERIFIED = "UNVERIFIED"
    METADATA_ELIGIBLE = "METADATA_ELIGIBLE"
    SUPPORTED = "SUPPORTED"
    CONTRADICTED = "CONTRADICTED"
    VERIFIED = "VERIFIED"
    SUPERSEDED = "SUPERSEDED"


class PolicyError(PermissionError):
    """Raised when a fail-closed host policy denies or cannot evaluate an action."""


class IntegrityError(ValueError):
    """Raised when ledger hash-chain or invariant verification fails."""


class TransitionError(ValueError):
    """Raised on illegal task state machine transitions."""


def _canonical_json(value: Any) -> str:
    return json.dumps(
        value,
        sort_keys=True,
        ensure_ascii=False,
        separators=(",", ":"),
        allow_nan=False,
    )


def _sha256(value: Any) -> str:
    return hashlib.sha256(_canonical_json(value).encode("utf-8")).hexdigest()


# ---------------------------------------------------------------------------
# Fail-Closed Policy Provider Contract
# ---------------------------------------------------------------------------
class PolicyProvider:
    """Host-owned policy interface. Default implementation fails closed."""

    def get_disclosure_grant(self, purpose: str, recipient: str) -> Optional[Mapping[str, Any]]:
        return None

    def get_consequence_cap(self, consequence_type: str) -> Optional[Mapping[str, Any]]:
        return None


class StaticPolicyProvider(PolicyProvider):
    """Simple host-owned in-memory policy provider for tests and isolated runs."""

    def __init__(
        self,
        *,
        disclosure_grants: Optional[Mapping[Tuple[str, str], Mapping[str, Any]]] = None,
        consequence_caps: Optional[Mapping[str, Mapping[str, Any]]] = None,
    ) -> None:
        self._grants = dict(disclosure_grants or {})
        self._caps = dict(consequence_caps or {})

    def get_disclosure_grant(self, purpose: str, recipient: str) -> Optional[Mapping[str, Any]]:
        return self._grants.get((purpose, recipient))

    def get_consequence_cap(self, consequence_type: str) -> Optional[Mapping[str, Any]]:
        return self._caps.get(consequence_type)


def authorize_disclosure(
    provider: Optional[PolicyProvider],
    *,
    purpose: str,
    recipient: str,
    payload: Mapping[str, Any],
    now: Optional[float] = None,
) -> Dict[str, Any]:
    """Fail-closed field-level disclosure gate."""
    if provider is None or not isinstance(provider, PolicyProvider):
        raise PolicyError("missing host PolicyProvider")
    if not isinstance(purpose, str) or not purpose.strip():
        raise PolicyError("invalid disclosure purpose")
    if not isinstance(recipient, str) or not recipient.strip():
        raise PolicyError("invalid disclosure recipient")
    grant = provider.get_disclosure_grant(purpose, recipient)
    if not isinstance(grant, Mapping):
        raise PolicyError("no disclosure grant for purpose/recipient")
    if grant.get("revoked") is True:
        raise PolicyError("disclosure grant revoked")
    if grant.get("purpose") != purpose or grant.get("recipient") != recipient:
        raise PolicyError("disclosure grant scope mismatch")
    expires_at = grant.get("expires_at")
    current = time.time() if now is None else float(now)
    if expires_at is not None and current > float(expires_at):
        raise PolicyError("disclosure grant expired")
    allowed = grant.get("allowed_fields")
    if not isinstance(allowed, (list, tuple, set, frozenset)) or not allowed:
        raise PolicyError("disclosure grant has no allowed_fields")
    allowed_set = {str(f) for f in allowed}
    return {k: v for k, v in payload.items() if k in allowed_set}


def enforce_consequence_cap(
    provider: Optional[PolicyProvider],
    *,
    consequence_type: str,
    proposed_amount: float,
) -> bool:
    """Fail-closed consequence cap check."""
    if provider is None or not isinstance(provider, PolicyProvider):
        raise PolicyError("missing host PolicyProvider")
    cap = provider.get_consequence_cap(consequence_type)
    if not isinstance(cap, Mapping):
        raise PolicyError("missing consequence cap")
    if cap.get("revoked") is True:
        raise PolicyError("consequence cap revoked")
    maximum = cap.get("max_amount")
    if isinstance(maximum, bool) or not isinstance(maximum, (int, float)):
        raise PolicyError("invalid max_amount in consequence cap")
    if isinstance(proposed_amount, bool) or not isinstance(proposed_amount, (int, float)):
        raise PolicyError("invalid proposed_amount")
    if float(proposed_amount) < 0:
        raise PolicyError("negative proposed_amount rejected")
    if float(proposed_amount) > float(maximum):
        raise PolicyError(f"proposed_amount {proposed_amount} exceeds cap {maximum}")
    return True


def responsibility_attribution_allowed(
    elements: Mapping[str, Mapping[str, Any]],
    *,
    verify_evidence: Callable[[str], bool],
) -> bool:
    """Fail-closed attribution requiring knowledge, authority, capability, and intent."""
    required = ("knowledge", "authority", "capability", "intent")
    if not isinstance(elements, Mapping):
        return False
    for name in required:
        item = elements.get(name)
        if not isinstance(item, Mapping):
            return False
        ref = item.get("evidence_ref")
        if not isinstance(ref, str) or not ref.strip():
            return False
        try:
            ok = verify_evidence(ref)
        except Exception:
            return False
        if ok is not True:
            return False
    return True


def testimony_coverage_state(
    required_topics: Sequence[str],
    covered_topics: Sequence[str],
) -> str:
    """Fail-closed coverage check: returns COMPLETE only when every topic is covered."""
    if (
        not isinstance(required_topics, (list, tuple, set, frozenset))
        or not isinstance(covered_topics, (list, tuple, set, frozenset))
        or not required_topics
    ):
        return "INCOMPLETE"
    req_list = list(required_topics)
    if any(not isinstance(t, str) or not t.strip() for t in req_list):
        return "INCOMPLETE"
    if len(req_list) != len(set(req_list)):
        return "INCOMPLETE"
    cov_set = {t for t in covered_topics if isinstance(t, str) and t.strip()}
    return "COMPLETE" if set(req_list).issubset(cov_set) else "INCOMPLETE"


testimony_coverage_state.__test__ = False


# ---------------------------------------------------------------------------
# Task State Machine (CEI-compatible, blocks unverified completion)
# ---------------------------------------------------------------------------
class TaskState(str, Enum):
    RECEIVED = "RECEIVED"
    MODELING = "MODELING"
    REASONING = "REASONING"
    PLANNING = "PLANNING"
    AWAITING_APPROVAL = "AWAITING_APPROVAL"
    EXECUTING = "EXECUTING"
    VERIFYING = "VERIFYING"
    COMPLETED = "COMPLETED"
    PARTIAL = "PARTIAL"
    FAILED = "FAILED"
    ABSTAINED = "ABSTAINED"


_ALLOWED_TRANSITIONS: Dict[TaskState, frozenset] = {
    TaskState.RECEIVED: frozenset({TaskState.MODELING, TaskState.ABSTAINED, TaskState.FAILED}),
    TaskState.MODELING: frozenset({TaskState.REASONING, TaskState.ABSTAINED, TaskState.FAILED}),
    TaskState.REASONING: frozenset({TaskState.PLANNING, TaskState.ABSTAINED, TaskState.FAILED}),
    TaskState.PLANNING: frozenset({
        TaskState.AWAITING_APPROVAL,
        TaskState.EXECUTING,
        TaskState.ABSTAINED,
        TaskState.FAILED,
    }),
    TaskState.AWAITING_APPROVAL: frozenset({TaskState.EXECUTING, TaskState.ABSTAINED, TaskState.FAILED}),
    TaskState.EXECUTING: frozenset({TaskState.VERIFYING, TaskState.FAILED}),
    TaskState.VERIFYING: frozenset({TaskState.COMPLETED, TaskState.PARTIAL, TaskState.FAILED, TaskState.ABSTAINED}),
    TaskState.COMPLETED: frozenset(),
    TaskState.PARTIAL: frozenset(),
    TaskState.FAILED: frozenset(),
    TaskState.ABSTAINED: frozenset(),
}


@dataclass(frozen=True)
class ExecutionEvidence:
    task_id: str
    action: str
    output_ref: str
    verified: bool
    details: str = ""


class TaskStateMachine:
    """Enforces that no task can enter COMPLETED without VERIFYING + evidence."""

    def __init__(self, task_id: str) -> None:
        if not isinstance(task_id, str) or not task_id.strip():
            raise ValueError("task_id must be non-empty")
        self.task_id = task_id
        self.state = TaskState.RECEIVED
        self.history: List[str] = [self.state.value]

    def transition(
        self,
        target: TaskState,
        *,
        evidence: Optional[ExecutionEvidence] = None,
    ) -> TaskState:
        target_state = TaskState(target)
        if target_state not in _ALLOWED_TRANSITIONS[self.state]:
            raise TransitionError(f"illegal transition: {self.state.value} -> {target_state.value}")
        if target_state == TaskState.COMPLETED:
            if (
                evidence is None
                or evidence.task_id != self.task_id
                or evidence.verified is not True
                or not evidence.output_ref.strip()
            ):
                raise TransitionError("COMPLETED requires verified ExecutionEvidence matching task_id")
        self.state = target_state
        self.history.append(target_state.value)
        return self.state


# ---------------------------------------------------------------------------
# Unified Single-Owner Kernel
# ---------------------------------------------------------------------------
class BurhanKernel:
    """One authoritative owner for ledger, facts, evidence, issuers, and counters."""

    def __init__(
        self,
        *,
        domain: str = "default",
        instance_id: str = "main",
        policy_provider: Optional[PolicyProvider] = None,
        signature_verifier: Optional[Callable[[bytes, str, str], bool]] = None,
        thread_safe: bool = True,
    ) -> None:
        self.domain = domain
        self.instance_id = instance_id
        self.version = CORE_VERSION
        self._lock = threading.RLock() if thread_safe else None
        self.policy_provider = policy_provider or PolicyProvider()
        # Optional external Ed25519 verifier: (payload_bytes, signature_b64, key_id) -> bool
        self._signature_verifier = signature_verifier

        self._events: List[Dict[str, Any]] = []
        self._seen_keys: set[str] = set()
        self._logical_prev_hash: str = GENESIS_HASH
        self._audit_prev_hash: str = GENESIS_HASH
        self._sequence: int = 0
        self._cycle_counter: int = 0
        self._pending_decision_id: Optional[str] = None

        # Fact store: (entity, slot) -> ordered list of event records
        self._facts: Dict[Tuple[str, str], List[Dict[str, Any]]] = {}
        # Evidence store: claim_id -> list of evidence records
        self._evidence: Dict[str, List[Dict[str, Any]]] = {}
        # Issuer registry: key_id -> canonical issuer_entity_id (decouples key rotation)
        self._key_to_issuer: Dict[str, str] = {}

    def _with_lock(self, fn: Callable[[], Any]) -> Any:
        if self._lock is None:
            return fn()
        with self._lock:
            return fn()

    # -- Issuer registry -----------------------------------------------------
    def register_key(self, signing_key_id: str, issuer_entity_id: str) -> None:
        """Map a signing key to its canonical issuer entity (prevents key-rotation Sybil)."""
        if not signing_key_id.strip() or not issuer_entity_id.strip():
            raise ValueError("signing_key_id and issuer_entity_id must be non-empty")

        def _op():
            existing = self._key_to_issuer.get(signing_key_id)
            if existing is not None and existing != issuer_entity_id:
                raise IntegrityError(
                    f"signing_key_id {signing_key_id!r} already bound to {existing!r}"
                )
            self._key_to_issuer[signing_key_id] = issuer_entity_id

        self._with_lock(_op)

    def resolve_issuer(self, signing_key_id: str) -> str:
        return self._key_to_issuer.get(signing_key_id, f"unregistered:{signing_key_id}")

    # -- Append-only dual-hash ledger ----------------------------------------
    def _append_event(
        self,
        event_type: str,
        payload: Mapping[str, Any],
        *,
        idempotency_key: Optional[str] = None,
        recorded_at: Optional[float] = None,
    ) -> Tuple[bool, Dict[str, Any]]:
        """Append one event atomically. Returns (accepted, record)."""
        if not event_type.strip():
            raise ValueError("event_type must be non-empty")

        def _op() -> Tuple[bool, Dict[str, Any]]:
            if idempotency_key is not None:
                if not isinstance(idempotency_key, str) or not idempotency_key.strip():
                    raise ValueError("idempotency_key must be non-empty string when provided")
                if idempotency_key in self._seen_keys:
                    existing = next(
                        ev for ev in self._events if ev.get("idempotency_key") == idempotency_key
                    )
                    return False, dict(existing)

            self._sequence += 1
            ts = time.time() if recorded_at is None else float(recorded_at)
            logical_body = {
                "sequence": self._sequence,
                "domain": self.domain,
                "instance_id": self.instance_id,
                "event_type": event_type,
                "idempotency_key": idempotency_key,
                "previous_logical_hash": self._logical_prev_hash,
                "payload": dict(payload),
            }
            logical_hash = _sha256(logical_body)

            audit_body = {
                "logical_hash": logical_hash,
                "recorded_at": ts,
                "previous_audit_hash": self._audit_prev_hash,
            }
            audit_hash = _sha256(audit_body)

            record = dict(logical_body)
            record["logical_hash"] = logical_hash
            record["recorded_at"] = ts
            record["previous_audit_hash"] = self._audit_prev_hash
            record["audit_hash"] = audit_hash

            self._events.append(record)
            self._logical_prev_hash = logical_hash
            self._audit_prev_hash = audit_hash
            if idempotency_key is not None:
                self._seen_keys.add(idempotency_key)
            return True, dict(record)

        return self._with_lock(_op)

    def verify_integrity(self) -> bool:
        """Verify BOTH deterministic logical chain and wall-clock audit chain."""
        def _op() -> bool:
            prev_logical = GENESIS_HASH
            prev_audit = GENESIS_HASH
            expected_seq = 1
            seen: set[str] = set()
            for ev in self._events:
                if (
                    ev.get("sequence") != expected_seq
                    or ev.get("domain") != self.domain
                    or ev.get("instance_id") != self.instance_id
                    or ev.get("previous_logical_hash") != prev_logical
                    or ev.get("previous_audit_hash") != prev_audit
                ):
                    return False
                idem = ev.get("idempotency_key")
                if idem is not None:
                    if idem in seen:
                        return False
                    seen.add(idem)
                logical_body = {
                    k: ev[k]
                    for k in (
                        "sequence",
                        "domain",
                        "instance_id",
                        "event_type",
                        "idempotency_key",
                        "previous_logical_hash",
                        "payload",
                    )
                }
                if _sha256(logical_body) != ev.get("logical_hash"):
                    return False
                audit_body = {
                    "logical_hash": ev["logical_hash"],
                    "recorded_at": ev["recorded_at"],
                    "previous_audit_hash": ev["previous_audit_hash"],
                }
                if _sha256(audit_body) != ev.get("audit_hash"):
                    return False
                prev_logical = ev["logical_hash"]
                prev_audit = ev["audit_hash"]
                expected_seq += 1
            return (
                expected_seq - 1 == self._sequence
                and prev_logical == self._logical_prev_hash
                and prev_audit == self._audit_prev_hash
            )

        return self._with_lock(_op)

    def logical_tip(self) -> str:
        """Deterministic tip hash unaffected by wall-clock timestamps."""
        return self._logical_prev_hash

    @property
    def event_count(self) -> int:
        return len(self._events)

    # -- Evidence & Anti-Sybil Epistemic Assessment --------------------------
    def record_evidence(
        self,
        *,
        evidence_id: str,
        claim_id: str,
        value: Any,
        signing_key_id: str,
        signature: Optional[str] = None,
        metadata_valid: bool = True,
        content_verified: bool = False,
        polarity: str = "SUPPORT",
        supersedes: Optional[str] = None,
        idempotency_key: Optional[str] = None,
        recorded_at: Optional[float] = None,
    ) -> Dict[str, Any]:
        """Record evidence while enforcing Provenance != Trust != Truth."""
        if polarity not in {"SUPPORT", "CONTRADICT"}:
            raise ValueError("polarity must be SUPPORT or CONTRADICT")
        if not evidence_id.strip() or not claim_id.strip() or not signing_key_id.strip():
            raise ValueError("evidence_id, claim_id, and signing_key_id must be non-empty")

        def _op() -> Dict[str, Any]:
            sig_ok = False
            if signature is not None and self._signature_verifier is not None:
                msg = _canonical_json(
                    {
                        "evidence_id": evidence_id,
                        "claim_id": claim_id,
                        "value": value,
                        "polarity": polarity,
                    }
                ).encode("utf-8")
                try:
                    sig_ok = bool(self._signature_verifier(msg, signature, signing_key_id))
                except Exception:
                    sig_ok = False

            issuer_entity_id = self.resolve_issuer(signing_key_id)
            registered_key = signing_key_id in self._key_to_issuer
            # Authenticated only if key is registered AND external signature verifier passed.
            authenticated = bool(registered_key and sig_ok)

            # Metadata eligibility NEVER equals factual verification.
            if not metadata_valid:
                status = EpistemicState.UNVERIFIED.value
            elif authenticated and content_verified:
                status = EpistemicState.VERIFIED.value
            elif metadata_valid:
                status = EpistemicState.METADATA_ELIGIBLE.value
            else:
                status = EpistemicState.UNKNOWN.value

            payload = {
                "evidence_id": evidence_id,
                "claim_id": claim_id,
                "value": value,
                "signing_key_id": signing_key_id,
                "issuer_entity_id": issuer_entity_id,
                "authenticated": authenticated,
                "metadata_valid": bool(metadata_valid),
                "content_verified": bool(content_verified),
                "polarity": polarity,
                "supersedes": supersedes,
                "record_status": status,
            }
            accepted, ev = self._append_event(
                "evidence_recorded",
                payload,
                idempotency_key=idempotency_key or f"ev:{evidence_id}",
                recorded_at=recorded_at,
            )
            if accepted:
                self._evidence.setdefault(claim_id, []).append(payload)
            return {
                "accepted": accepted,
                "evidence_id": evidence_id,
                "issuer_entity_id": issuer_entity_id,
                "authenticated": authenticated,
                "record_status": status,
                "logical_hash": ev["logical_hash"],
            }

        return self._with_lock(_op)

    def assess_claim(self, claim_id: str) -> Dict[str, Any]:
        """Evaluate claim using unique canonical issuers (immune to key-rotation Sybil)."""
        def _op() -> Dict[str, Any]:
            records = list(self._evidence.get(claim_id, ()))
            if not records:
                return {
                    "claim_id": claim_id,
                    "state": EpistemicState.UNKNOWN.value,
                    "independent_support_issuers": 0,
                    "independent_contradict_issuers": 0,
                    "has_verified_support": False,
                    "has_verified_contradict": False,
                }
            superseded_ids = {r["supersedes"] for r in records if r.get("supersedes")}
            active = [r for r in records if r["evidence_id"] not in superseded_ids]
            if not active:
                return {
                    "claim_id": claim_id,
                    "state": EpistemicState.SUPERSEDED.value,
                    "independent_support_issuers": 0,
                    "independent_contradict_issuers": 0,
                    "has_verified_support": False,
                    "has_verified_contradict": False,
                }
            sup_issuers = {r["issuer_entity_id"] for r in active if r["polarity"] == "SUPPORT"}
            con_issuers = {r["issuer_entity_id"] for r in active if r["polarity"] == "CONTRADICT"}
            ver_sup = any(
                r["polarity"] == "SUPPORT" and r["authenticated"] and r["content_verified"]
                for r in active
            )
            ver_con = any(
                r["polarity"] == "CONTRADICT" and r["authenticated"] and r["content_verified"]
                for r in active
            )
            # Non-majority rule: ANY unresolved conflict stays CONTRADICTED (never majority vote).
            if sup_issuers and con_issuers:
                state = EpistemicState.CONTRADICTED.value
            elif ver_sup:
                state = EpistemicState.VERIFIED.value
            elif sup_issuers and any(r["metadata_valid"] for r in active if r["polarity"] == "SUPPORT"):
                state = EpistemicState.SUPPORTED.value
            elif con_issuers:
                state = EpistemicState.CONTRADICTED.value
            else:
                state = EpistemicState.UNKNOWN.value
            return {
                "claim_id": claim_id,
                "state": state,
                "independent_support_issuers": len(sup_issuers),
                "independent_contradict_issuers": len(con_issuers),
                "has_verified_support": ver_sup,
                "has_verified_contradict": ver_con,
            }

        return self._with_lock(_op)

    # -- Bitemporal Fact Store -----------------------------------------------
    def record_fact(
        self,
        *,
        entity: str,
        slot: str,
        value: Any,
        valid_from: float,
        source_id: str = "user_input",
        confirmed: bool = True,
        idempotency_key: Optional[str] = None,
        recorded_at: Optional[float] = None,
    ) -> Dict[str, Any]:
        """Append a fact revision or unconfirmed conflict without erasing history."""
        if not entity.strip() or not slot.strip():
            raise ValueError("entity and slot must be non-empty")

        def _op() -> Dict[str, Any]:
            key = (entity, slot)
            history = self._facts.setdefault(key, [])
            status = "ACTIVE" if confirmed else "UNCONFIRMED_CONFLICT"
            payload = {
                "entity": entity,
                "slot": slot,
                "value": value,
                "valid_from": float(valid_from),
                "source_id": source_id,
                "confirmed": bool(confirmed),
                "status": status,
                "version": len(history) + 1,
            }
            accepted, ev = self._append_event(
                "fact_recorded",
                payload,
                idempotency_key=idempotency_key,
                recorded_at=recorded_at,
            )
            if accepted:
                payload["recorded_at"] = ev["recorded_at"]
                payload["sequence"] = ev["sequence"]
                if confirmed:
                    for old in history:
                        if old["status"] == "ACTIVE" and old["valid_from"] <= payload["valid_from"]:
                            old["status"] = EpistemicState.SUPERSEDED.value
                history.append(payload)
            return {
                "accepted": accepted,
                "fact": dict(payload),
                "history_count": len(history),
                "logical_hash": ev["logical_hash"],
            }

        return self._with_lock(_op)

    def query_fact(
        self,
        entity: str,
        slot: str,
        *,
        as_of: Optional[float] = None,
        known_at: Optional[float] = None,
    ) -> Dict[str, Any]:
        """Bitemporal fact query preserving unresolved conflicts as UNKNOWN."""
        def _op() -> Dict[str, Any]:
            history = list(self._facts.get((entity, slot), ()))
            if not history:
                return {"state": EpistemicState.UNKNOWN.value, "value": None, "history_count": 0}
            candidates = [
                h for h in history
                if (as_of is None or h["valid_from"] <= as_of)
                and (known_at is None or h["recorded_at"] <= known_at)
            ]
            if not candidates:
                return {"state": EpistemicState.UNKNOWN.value, "value": None, "history_count": len(history)}

            # Check if latest unconfirmed candidate conflicts with latest confirmed value.
            confirmed = [h for h in candidates if h["confirmed"]]
            unconfirmed = [h for h in candidates if not h["confirmed"]]
            if confirmed and unconfirmed and unconfirmed[-1]["sequence"] > confirmed[-1]["sequence"]:
                latest_c = confirmed[-1]["value"]
                latest_u = unconfirmed[-1]["value"]
                if latest_u != latest_c:
                    return {
                        "state": EpistemicState.CONTRADICTED.value,
                        "value": None,
                        "candidates": [latest_c, latest_u],
                        "history_count": len(history),
                    }
            if not confirmed:
                vals = list(dict.fromkeys(_canonical_json(h["value"]) for h in unconfirmed))
                if len(vals) > 1:
                    return {
                        "state": EpistemicState.CONTRADICTED.value,
                        "value": None,
                        "history_count": len(history),
                    }
                return {
                    "state": EpistemicState.UNVERIFIED.value,
                    "value": unconfirmed[-1]["value"],
                    "history_count": len(history),
                }
            # Latest confirmed fact by (valid_from, sequence) wins.
            best = max(confirmed, key=lambda h: (h["valid_from"], h["sequence"]))
            return {
                "state": EpistemicState.SUPPORTED.value,
                "value": best["value"],
                "valid_from": best["valid_from"],
                "history_count": len(history),
            }

        return self._with_lock(_op)

    # -- Decision Lifecycle (never loses pending_decision_id on restore) -----
    def begin_decision(self, observation: Mapping[str, Any], *, source_id: str = "host") -> str:
        def _op() -> str:
            if self._pending_decision_id is not None:
                self._append_event(
                    "decision_feedback",
                    {"decision_id": self._pending_decision_id, "outcome": "superseded_by_next_step"},
                )
            self._cycle_counter += 1
            did = f"{self.domain}-step-{self._cycle_counter}"
            self._append_event(
                "observation_received",
                {"decision_id": did, "source_id": source_id, "payload_sha256": _sha256(dict(observation))},
            )
            self._pending_decision_id = did
            return did

        return self._with_lock(_op)

    def complete_decision(self, decision_id: str, outcome: str) -> None:
        def _op() -> None:
            if self._pending_decision_id != decision_id:
                raise IntegrityError(f"decision_id {decision_id!r} is not the active pending decision")
            self._append_event(
                "decision_feedback",
                {"decision_id": decision_id, "outcome": outcome},
            )
            self._pending_decision_id = None

        self._with_lock(_op)

    # -- Single-Owner Persistence (impossible to drop coordinator refs) ------
    def to_dict(self) -> Dict[str, Any]:
        def _op() -> Dict[str, Any]:
            return {
                "schema_version": 1,
                "core_version": self.version,
                "domain": self.domain,
                "instance_id": self.instance_id,
                "sequence": self._sequence,
                "logical_prev_hash": self._logical_prev_hash,
                "audit_prev_hash": self._audit_prev_hash,
                "cycle_counter": self._cycle_counter,
                "pending_decision_id": self._pending_decision_id,
                "key_to_issuer": dict(self._key_to_issuer),
                "events": [dict(ev) for ev in self._events],
            }

        return self._with_lock(_op)

    @classmethod
    def from_dict(
        cls,
        data: Mapping[str, Any],
        *,
        policy_provider: Optional[PolicyProvider] = None,
        signature_verifier: Optional[Callable[[bytes, str, str], bool]] = None,
    ) -> "BurhanKernel":
        if not isinstance(data, Mapping) or data.get("schema_version") != 1:
            raise IntegrityError("unsupported or corrupt BurhanKernel snapshot")
        kernel = cls(
            domain=str(data["domain"]),
            instance_id=str(data["instance_id"]),
            policy_provider=policy_provider,
            signature_verifier=signature_verifier,
        )
        kernel._sequence = int(data["sequence"])
        kernel._logical_prev_hash = str(data["logical_prev_hash"])
        kernel._audit_prev_hash = str(data["audit_prev_hash"])
        kernel._cycle_counter = int(data.get("cycle_counter", 0))
        kernel._pending_decision_id = data.get("pending_decision_id")
        kernel._key_to_issuer = {str(k): str(v) for k, v in data.get("key_to_issuer", {}).items()}
        kernel._events = [dict(ev) for ev in data.get("events", [])]

        if not kernel.verify_integrity():
            raise IntegrityError("BurhanKernel integrity check failed on restore")

        # Deterministically rebuild indexed views from the verified ledger.
        for ev in kernel._events:
            idem = ev.get("idempotency_key")
            if idem is not None:
                kernel._seen_keys.add(idem)
            etype = ev["event_type"]
            payload = dict(ev["payload"])
            if etype == "evidence_recorded":
                kernel._evidence.setdefault(payload["claim_id"], []).append(payload)
            elif etype == "fact_recorded":
                key = (payload["entity"], payload["slot"])
                history = kernel._facts.setdefault(key, [])
                payload["recorded_at"] = ev["recorded_at"]
                payload["sequence"] = ev["sequence"]
                if payload["confirmed"]:
                    for old in history:
                        if old["status"] == "ACTIVE" and old["valid_from"] <= payload["valid_from"]:
                            old["status"] = EpistemicState.SUPERSEDED.value
                history.append(payload)
        return kernel

    def save(self, path: str | Path) -> Path:
        target = Path(path)
        target.parent.mkdir(parents=True, exist_ok=True)
        tmp = target.with_suffix(target.suffix + ".tmp")
        tmp.write_text(_canonical_json(self.to_dict()), encoding="utf-8")
        tmp.replace(target)
        return target

    @classmethod
    def load(
        cls,
        path: str | Path,
        *,
        policy_provider: Optional[PolicyProvider] = None,
        signature_verifier: Optional[Callable[[bytes, str, str], bool]] = None,
    ) -> "BurhanKernel":
        raw = json.loads(Path(path).read_text(encoding="utf-8"))
        return cls.from_dict(raw, policy_provider=policy_provider, signature_verifier=signature_verifier)