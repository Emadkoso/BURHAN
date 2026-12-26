"""Canonical serialization, hashing, and safe TraceEvent construction."""

from __future__ import annotations

import hashlib
import json
from datetime import datetime, timezone
from typing import Any, Mapping, Optional, Sequence, Tuple

from udt_v01.spec import GENESIS_HASH, STAGES, TraceEvent


def canonical_json(obj: Any) -> str:
    """Deterministic UTF-8 JSON representation for hashing."""
    return json.dumps(obj, sort_keys=True, separators=(",", ":"), ensure_ascii=False)


def sha256_text(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def utc_now_iso() -> str:
    return datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")


def compute_event_body(
    *,
    event_id: str,
    seq: int,
    timestamp_utc: str,
    stage: str,
    expected_upstream_event_ids: Tuple[str, ...],
    observed_upstream_event_ids: Tuple[str, ...],
    missing_upstream_event_ids: Tuple[str, ...],
    payload_hash: str,
    engine_name: Optional[str],
    engine_version: Optional[str],
    verdict: Optional[str],
    engine_replay_hash: Optional[str],
    prev_event_hash: str,
) -> Mapping[str, Any]:
    return {
        "event_id": event_id,
        "seq": seq,
        "timestamp_utc": timestamp_utc,
        "stage": stage,
        "expected_upstream_event_ids": list(expected_upstream_event_ids),
        "observed_upstream_event_ids": list(observed_upstream_event_ids),
        "missing_upstream_event_ids": list(missing_upstream_event_ids),
        "payload_hash": payload_hash,
        "engine_name": engine_name,
        "engine_version": engine_version,
        "verdict": verdict,
        "engine_replay_hash": engine_replay_hash,
        "prev_event_hash": prev_event_hash,
    }


def compute_event_hash(event: TraceEvent) -> str:
    """Recompute the SHA-256 hash of a `TraceEvent` including `prev_event_hash`."""
    payload_hash = sha256_text(canonical_json(dict(event.payload)))
    body = compute_event_body(
        event_id=event.event_id,
        seq=event.seq,
        timestamp_utc=event.timestamp_utc,
        stage=event.stage,
        expected_upstream_event_ids=event.expected_upstream_event_ids,
        observed_upstream_event_ids=event.observed_upstream_event_ids,
        missing_upstream_event_ids=event.missing_upstream_event_ids,
        payload_hash=payload_hash,
        engine_name=event.engine_name,
        engine_version=event.engine_version,
        verdict=event.verdict,
        engine_replay_hash=event.engine_replay_hash,
        prev_event_hash=event.prev_event_hash,
    )
    return sha256_text(canonical_json(body))


def build_trace_event(
    *,
    event_id: str,
    seq: int,
    stage: str,
    payload: Mapping[str, Any],
    expected_upstream_event_ids: Sequence[str] = (),
    observed_upstream_event_ids: Sequence[str] = (),
    prev_event_hash: str = GENESIS_HASH,
    timestamp_utc: Optional[str] = None,
    engine_name: Optional[str] = None,
    engine_version: Optional[str] = None,
    verdict: Optional[str] = None,
    engine_replay_hash: Optional[str] = None,
    replay_inputs: Optional[Mapping[str, Any]] = None,
) -> TraceEvent:
    """Construct an immutable, hash-sealed `TraceEvent`."""
    if not event_id.strip():
        raise ValueError("event_id must be non-empty")
    if stage not in STAGES:
        raise ValueError(f"invalid stage: {stage!r}; expected one of {sorted(STAGES)}")

    expected = tuple(dict.fromkeys(str(x) for x in expected_upstream_event_ids))
    observed = tuple(dict.fromkeys(str(x) for x in observed_upstream_event_ids))
    observed_set = set(observed)
    missing = tuple(eid for eid in expected if eid not in observed_set)

    ts = timestamp_utc or utc_now_iso()
    payload_copy = dict(payload)
    payload_hash = sha256_text(canonical_json(payload_copy))
    replay_copy = dict(replay_inputs) if replay_inputs is not None else None

    body = compute_event_body(
        event_id=event_id,
        seq=seq,
        timestamp_utc=ts,
        stage=stage,
        expected_upstream_event_ids=expected,
        observed_upstream_event_ids=observed,
        missing_upstream_event_ids=missing,
        payload_hash=payload_hash,
        engine_name=engine_name,
        engine_version=engine_version,
        verdict=verdict,
        engine_replay_hash=engine_replay_hash,
        prev_event_hash=prev_event_hash,
    )
    event_hash = sha256_text(canonical_json(body))

    return TraceEvent(
        event_id=event_id,
        seq=seq,
        timestamp_utc=ts,
        stage=stage,
        expected_upstream_event_ids=expected,
        observed_upstream_event_ids=observed,
        missing_upstream_event_ids=missing,
        payload=payload_copy,
        payload_hash=payload_hash,
        engine_name=engine_name,
        engine_version=engine_version,
        verdict=verdict,
        engine_replay_hash=engine_replay_hash,
        replay_inputs=replay_copy,
        prev_event_hash=prev_event_hash,
        event_hash=event_hash,
    )
