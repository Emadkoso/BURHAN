"""Strict native decision-trace canonicalization and replay comparison.

This module compares traces captured by engine-specific restore/continuation
harnesses. It does not itself create snapshots or execute an NPC policy.
"""
from __future__ import annotations

import hashlib
import json
from typing import Any, Mapping, Sequence

TRACE_SCHEMA_VERSION = "1.0"
REQUIRED_DECISION_FIELDS = ("tick", "sequence", "actor_id", "action", "target")


def canonical_decision(record: Mapping[str, Any]) -> dict:
    if not isinstance(record, Mapping):
        raise TypeError("decision record must be a mapping")
    missing = [key for key in REQUIRED_DECISION_FIELDS if key not in record]
    if missing:
        raise ValueError("decision record missing: " + ", ".join(missing))
    tick, sequence = record["tick"], record["sequence"]
    if isinstance(tick, bool) or not isinstance(tick, int) or tick < 0:
        raise ValueError("tick must be a non-negative integer")
    if isinstance(sequence, bool) or not isinstance(sequence, int) or sequence < 0:
        raise ValueError("sequence must be a non-negative integer")
    if not isinstance(record["actor_id"], str) or not record["actor_id"]:
        raise ValueError("actor_id must be a non-empty string")
    if not isinstance(record["action"], str) or not record["action"]:
        raise ValueError("action must be a non-empty native action identifier")
    # Preserve native target semantics exactly; null is a valid no-target action.
    packet = {key: record[key] for key in REQUIRED_DECISION_FIELDS}
    # Include all explicitly supplied behavioral decision fields. Exclude only
    # diagnostic timing/host metadata by an explicit allowlist, never by fuzzy names.
    for key in ("reason", "confidence", "chosen_option", "policy_state"):
        if key in record:
            packet[key] = record[key]
    json.dumps(packet, sort_keys=True, separators=(",", ":"), allow_nan=False)
    return packet


def canonical_trace(records: Sequence[Mapping[str, Any]]) -> list[dict]:
    if isinstance(records, (str, bytes)) or not isinstance(records, Sequence):
        raise TypeError("decision trace must be a sequence of records")
    result = [canonical_decision(record) for record in records]
    order = [(item["tick"], item["sequence"]) for item in result]
    if order != sorted(order):
        raise ValueError("decision trace must be ordered by (tick, sequence)")
    if len(order) != len(set(order)):
        raise ValueError("decision trace contains duplicate (tick, sequence)")
    return result


def trace_fingerprint(records: Sequence[Mapping[str, Any]]) -> str:
    payload = json.dumps(
        {"schema_version": TRACE_SCHEMA_VERSION, "decisions": canonical_trace(records)},
        sort_keys=True, separators=(",", ":"), ensure_ascii=False, allow_nan=False,
    ).encode("utf-8")
    return hashlib.sha256(payload).hexdigest()


def compare_decision_traces(
    control: Sequence[Mapping[str, Any]],
    restored: Sequence[Mapping[str, Any]],
) -> dict:
    """Compare a control continuation with a restored continuation, without normalization."""
    left = canonical_trace(control)
    right = canonical_trace(restored)
    left_hash = trace_fingerprint(left)
    right_hash = trace_fingerprint(right)
    return {
        "schema_version": TRACE_SCHEMA_VERSION,
        "status": "pass" if left == right else "fail",
        "control_count": len(left),
        "restored_count": len(right),
        "control_sha256": left_hash,
        "restored_sha256": right_hash,
        "first_divergence": next(
            (index for index, pair in enumerate(zip(left, right)) if pair[0] != pair[1]),
            min(len(left), len(right)) if len(left) != len(right) else None,
        ),
    }
