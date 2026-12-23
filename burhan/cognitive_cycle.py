"""Shared observe -> evidence -> decision -> feedback -> memory cycle.

The coordinator is advisory: it records observations and decision outcomes but
never executes tools, game actions, robot intents, or physical controls.
"""
from __future__ import annotations

import hashlib
import json
import time
from typing import Any, Mapping, Optional

from burhan.cognitive_kernel import CognitiveEvidenceKernel
from burhan.kae_evidence_kernel import EpistemicState, Polarity


class CognitiveCycleCoordinator:
    """One auditable cognition cycle backed by TII memory and the KAE ledger."""

    STORAGE_KEY = "cognitive_cycle_v1"
    MAX_EVENTS = 2000
    MAX_MEMORY_ITEMS = 2000
    FULL_AUDIT_INTERVAL = 128

    def __init__(self, memory: Any, domain: str, instance_id: str) -> None:
        if memory is None or not isinstance(getattr(memory, "working_memory", None), dict):
            raise TypeError("memory must expose a mutable working_memory dictionary")
        self.memory = memory
        self.domain = domain
        self.instance_id = instance_id
        self.storage_key = self.STORAGE_KEY + ":" + domain + ":" + instance_id
        self.evidence_kernel = CognitiveEvidenceKernel(
            domain, instance_id=instance_id, memory=memory
        )
        state = memory.working_memory.setdefault(self.storage_key, {})
        if not isinstance(state, dict):
            raise ValueError("corrupt cognitive cycle state")
        state.setdefault("schema_version", 2)
        state.setdefault("anchor_sequence", 0)
        state.setdefault("anchor_hash", "0" * 64)
        state.setdefault("events", [])
        state.setdefault("memory", {})
        if state["schema_version"] != 2:
            raise ValueError("unsupported cognitive cycle journal schema")
        if (not isinstance(state["events"], list)
                or not isinstance(state["memory"], dict)
                or isinstance(state["anchor_sequence"], bool)
                or not isinstance(state["anchor_sequence"], int)
                or not isinstance(state["anchor_hash"], str)):
            raise ValueError("corrupt cognitive cycle collections")
        self._append_count = 0
        if not self.verify_cycle_journal():
            raise ValueError("cognitive cycle journal integrity check failed")

    @staticmethod
    def _digest(value: Any) -> str:
        encoded = json.dumps(
            value, sort_keys=True, ensure_ascii=False, separators=(",", ":"),
            allow_nan=False,
        ).encode("utf-8")
        return hashlib.sha256(encoded).hexdigest()

    def _state(self) -> dict:
        return self.memory.working_memory[self.storage_key]

    def _cache_current_tail(self) -> None:
        state = self._state()
        events = state["events"]
        tail = events[-1] if events else None
        self._cached_event_count = len(events)
        self._cached_anchor_sequence = state["anchor_sequence"]
        self._cached_anchor_hash = state["anchor_hash"]
        self._cached_tail_hash = tail.get("event_hash") if tail else None
        if tail:
            body = {key: value for key, value in tail.items() if key != "event_hash"}
            self._cached_tail_body_hash = self._digest(body)
        else:
            self._cached_tail_body_hash = None

    def _ensure_append_integrity(self) -> None:
        state = self._state()
        events = state.get("events")
        if not isinstance(events, list):
            raise ValueError("cognitive cycle journal integrity check failed; invalid event collection")
        tail = events[-1] if events else None
        if tail is not None and not isinstance(tail, dict):
            raise ValueError("cognitive cycle journal integrity check failed; invalid tail event")
        mismatch = (
            len(events) != self._cached_event_count
            or state["anchor_sequence"] != self._cached_anchor_sequence
            or state["anchor_hash"] != self._cached_anchor_hash
            or (tail.get("event_hash") if tail else None) != self._cached_tail_hash
        )
        if not mismatch and tail is not None:
            body = {key: value for key, value in tail.items() if key != "event_hash"}
            try:
                mismatch = self._digest(body) != self._cached_tail_body_hash
            except (TypeError, ValueError, OverflowError):
                mismatch = True
        if mismatch or self._append_count >= self.FULL_AUDIT_INTERVAL:
            if not self.verify_cycle_journal():
                raise ValueError("cognitive cycle journal integrity check failed; refusing append")

    def _append(self, event_type: str, payload: Mapping[str, Any]) -> dict:
        self._ensure_append_integrity()
        state = self._state()
        events = state["events"]
        previous_hash = events[-1]["event_hash"] if events else state["anchor_hash"]
        record = {
            "sequence": state["anchor_sequence"] + len(events) + 1,
            "event_type": event_type,
            "domain": self.domain,
            "instance_id": self.instance_id,
            "recorded_at": time.time(),
            "previous_hash": previous_hash,
            "payload": dict(payload),
        }
        record["event_hash"] = self._digest(record)
        events.append(record)
        if len(events) > self.MAX_EVENTS:
            remove_count = len(events) - self.MAX_EVENTS
            removed = events[:remove_count]
            state["anchor_sequence"] = removed[-1]["sequence"]
            state["anchor_hash"] = removed[-1]["event_hash"]
            del events[:remove_count]
        self._append_count += 1
        self._cache_current_tail()
        return record

    def verify_cycle_journal(self) -> bool:
        """Verify retained cycle events against their hash-chain anchor."""
        state = self._state()
        previous_hash = state.get("anchor_hash")
        anchor_sequence = state.get("anchor_sequence", 0)
        if (state.get("schema_version") != 2
                or isinstance(anchor_sequence, bool)
                or not isinstance(anchor_sequence, int)
                or anchor_sequence < 0):
            return False
        expected_sequence = anchor_sequence + 1
        if not isinstance(previous_hash, str) or len(previous_hash) != 64:
            return False
        events = state.get("events")
        if not isinstance(events, list):
            return False
        for event in events:
            if not isinstance(event, dict):
                return False
            event_hash = event.get("event_hash")
            body = {key: value for key, value in event.items() if key != "event_hash"}
            try:
                calculated_hash = self._digest(body)
            except (TypeError, ValueError, OverflowError):
                return False
            if (
                event.get("sequence") != expected_sequence
                or event.get("previous_hash") != previous_hash
                or event.get("domain") != self.domain
                or event.get("instance_id") != self.instance_id
                or not isinstance(event_hash, str)
                or calculated_hash != event_hash
            ):
                return False
            previous_hash = event_hash
            expected_sequence += 1
        self._cache_current_tail()
        self._append_count = 0
        return True

    def journal_observation(
        self, observation_id: str, payload: Any, *, source_id: str
    ) -> dict:
        """Journal a digest without asserting that the observation is evidence."""
        if not isinstance(observation_id, str) or not observation_id.strip():
            raise ValueError("observation_id must be non-empty")
        if not isinstance(source_id, str) or not source_id.strip():
            raise ValueError("source_id must be non-empty")
        digest = self._digest(payload)
        result = {
            "observation_id": observation_id,
            "payload_sha256": digest,
            "source_id": source_id,
            "epistemic_state": EpistemicState.UNKNOWN.value,
        }
        self._append("observation_received", result)
        return result

    def observe(
        self, observation_id: str, payload: Any, *, source_id: str,
        claim_id: Optional[str] = None, source_authenticated: bool = False,
        content_verified: bool = False,
    ) -> dict:
        """Record a digest-only observation and fail-closed evidence reference."""
        if not isinstance(observation_id, str) or not observation_id.strip():
            raise ValueError("observation_id must be non-empty")
        self._ensure_append_integrity()
        digest = self._digest(payload)
        claim = claim_id or "observation:" + observation_id
        evidence_ref = self.evidence_kernel.record_evidence(
            "observation:" + observation_id, claim, source_id,
            source_authenticated=source_authenticated,
            content_verified=content_verified,
        )
        state = self.evidence_kernel.state(claim)
        self._append("observation", {
            "observation_id": observation_id,
            "payload_sha256": digest,
            "source_id": source_id,
            "claim_id": claim,
            "evidence_ref": evidence_ref,
            "epistemic_state": state.value,
        })
        return {
            "observation_id": observation_id, "payload_sha256": digest,
            "claim_id": claim, "evidence_ref": evidence_ref,
            "epistemic_state": state.value,
        }

    def verify(self, claim_id: str) -> dict:
        """Return the epistemic state and provenance for both polarities.

        The flat provenance list includes distinct support and refutation
        paths. Polarity-specific fields preserve which side each path supports.
        """
        state = self.evidence_kernel.state(claim_id)
        support_paths = [
            sorted(path) for path in self.evidence_kernel.provenance(
                claim_id, polarity=Polarity.SUPPORT
            )
        ]
        refutation_paths = [
            sorted(path) for path in self.evidence_kernel.provenance(
                claim_id, polarity=Polarity.REFUTE
            )
        ]
        combined_paths = sorted(
            {tuple(path) for path in support_paths + refutation_paths}
        )
        result = {
            "claim_id": claim_id,
            "state": state.value,
            "admissible": state is EpistemicState.SUPPORTED,
            "provenance": [list(path) for path in combined_paths],
            "support_provenance": support_paths,
            "refutation_provenance": refutation_paths,
        }
        self._append("verification", result)
        return result

    def decide(
        self, decision_id: str, claim_id: str, proposal: Any, *,
        require_supported: bool = True,
    ) -> dict:
        if not isinstance(decision_id, str) or not decision_id.strip():
            raise ValueError("decision_id must be non-empty")
        digest = self._digest(proposal)
        state = self.evidence_kernel.state(claim_id)
        ready = (state is EpistemicState.SUPPORTED) if require_supported else True
        status = (
            "advisory_ready" if state is EpistemicState.SUPPORTED
            else ("blocked_" + state.value.lower() if require_supported else "recorded_unverified")
        )
        result = {
            "decision_id": decision_id,
            "claim_id": claim_id,
            "proposal_sha256": digest,
            "epistemic_state": state.value,
            "status": status,
            "execution_authorized": False,
        }
        self._append("decision", result)
        return result

    def feedback(
        self, decision_id: str, outcome: str, *, detail: Optional[str] = None,
        source_id: str = "host_feedback", claim_id: Optional[str] = None,
        source_authenticated: bool = False, content_verified: bool = False,
    ) -> dict:
        if not isinstance(decision_id, str) or not decision_id.strip():
            raise ValueError("decision_id must be non-empty")
        if not isinstance(outcome, str) or not outcome.strip():
            raise ValueError("outcome must be non-empty")
        detail_digest = self._digest(detail) if detail is not None else None
        result = {
            "decision_id": decision_id,
            "outcome": outcome,
            "detail_sha256": detail_digest,
            "evidence_ref": None,
        }
        self._ensure_append_integrity()
        if claim_id is not None:
            polarity = Polarity.REFUTE if outcome.casefold() in {
                "failed", "rejected", "incorrect", "refuted"
            } else Polarity.SUPPORT
            result["evidence_ref"] = self.evidence_kernel.record_evidence(
                "feedback:" + decision_id, claim_id, source_id,
                polarity=polarity,
                source_authenticated=source_authenticated,
                content_verified=content_verified,
            )
            result["epistemic_state"] = self.evidence_kernel.state(claim_id).value
        self._append("feedback", result)
        return result

    def remember_supported(self, claim_id: str, key: str, value: Any) -> dict:
        """Project a value into TII only when KAE says SUPPORTED."""
        if not isinstance(key, str) or not key.strip():
            raise ValueError("key must be non-empty")
        self._ensure_append_integrity()
        digest = self._digest(value)
        state = self.evidence_kernel.state(claim_id)
        if state is not EpistemicState.SUPPORTED:
            result = {"status": "withheld", "claim_id": claim_id, "state": state.value}
            self._append("memory_withheld", result)
            return result
        memory_items = self._state()["memory"]
        memory_items[key] = {
            "claim_id": claim_id,
            "value": value,
            "value_sha256": digest,
            "provenance": [sorted(path) for path in self.evidence_kernel.provenance(claim_id)],
            "updated_at": time.time(),
        }
        if len(memory_items) > self.MAX_MEMORY_ITEMS:
            oldest = sorted(memory_items, key=lambda item: memory_items[item].get("updated_at", 0))
            for old_key in oldest[:len(memory_items) - self.MAX_MEMORY_ITEMS]:
                memory_items.pop(old_key, None)
        self._append("memory_updated", {
            "key": key, "claim_id": claim_id, "value_sha256": digest,
        })
        return {"status": "stored", "key": key, "claim_id": claim_id, "value_sha256": digest}

    def get_memory(self, key: str) -> Optional[dict]:
        if not self.verify_cycle_journal():
            return None
        value = self._state()["memory"].get(key)
        if not isinstance(value, dict):
            return None
        claim_id = value.get("claim_id")
        try:
            valid_value = self._digest(value.get("value")) == value.get("value_sha256")
        except (TypeError, ValueError, OverflowError):
            valid_value = False
        if (
            not isinstance(claim_id, str)
            or self.evidence_kernel.state(claim_id) is not EpistemicState.SUPPORTED
            or not valid_value
        ):
            return None
        import copy
        return copy.deepcopy(value)

    def audit(self) -> dict:
        events = self._state()["events"]
        return {
            "domain": self.domain,
            "instance_id": self.instance_id,
            "cycle_event_count": len(events),
            "last_cycle_sequence": events[-1]["sequence"] if events else self._state()["anchor_sequence"],
            "cycle_ledger_valid": self.verify_cycle_journal(),
            "cycle_anchor_sequence": self._state()["anchor_sequence"],
            "evidence": self.evidence_kernel.audit_summary(),
            "memory_items": len(self._state()["memory"]),
        }
