"""Append-only hash-chained TraceLog with external Checkpoint verification.

Security honesty note:
  A hash chain alone detects mutation, internal deletion, and reordering,
  but CANNOT detect tail truncation (dropping the final event(s)) unless the
  log is verified against an externally retained trusted `Checkpoint`.
"""

from __future__ import annotations

import hmac
import hashlib
from typing import Any, List, Mapping, Optional, Sequence, Tuple

from udt_v01.event import build_trace_event, canonical_json, compute_event_hash, sha256_text, utc_now_iso
from udt_v01.spec import Checkpoint, GENESIS_HASH, IntegrityReport, TraceEvent


def _sign_checkpoint(checkpoint_id: str, chain_head_hash: str, event_count: int, created_at_utc: str, secret: str) -> str:
    msg = canonical_json({
        "checkpoint_id": checkpoint_id,
        "chain_head_hash": chain_head_hash,
        "event_count": event_count,
        "created_at_utc": created_at_utc,
    }).encode("utf-8")
    return hmac.new(secret.encode("utf-8"), msg, hashlib.sha256).hexdigest()


def create_checkpoint(
    events: Sequence[TraceEvent],
    *,
    checkpoint_id: str,
    created_at_utc: Optional[str] = None,
    signing_secret: Optional[str] = None,
) -> Checkpoint:
    """Create an external checkpoint bound to the current head hash and length."""
    head = events[-1].event_hash if events else GENESIS_HASH
    count = len(events)
    ts = created_at_utc or utc_now_iso()
    sig = _sign_checkpoint(checkpoint_id, head, count, ts, signing_secret) if signing_secret else None
    return Checkpoint(
        checkpoint_id=checkpoint_id,
        chain_head_hash=head,
        event_count=count,
        created_at_utc=ts,
        checkpoint_signature=sig,
    )


def verify_hash_chain(
    events: Sequence[TraceEvent],
    *,
    checkpoint: Optional[Checkpoint] = None,
    signing_secret: Optional[str] = None,
) -> IntegrityReport:
    """Verify full hash-chain integrity and (when provided) external checkpoint."""
    reasons: List[str] = []
    expected_prev = GENESIS_HASH
    seen_ids = set()

    for idx, ev in enumerate(events):
        if ev.seq != idx:
            reasons.append(f"SEQ_MISMATCH:{ev.event_id}:expected={idx},got={ev.seq}")
        if ev.event_id in seen_ids:
            reasons.append(f"DUPLICATE_EVENT_ID:{ev.event_id}")
        seen_ids.add(ev.event_id)

        if ev.prev_event_hash != expected_prev:
            reasons.append(f"PREV_HASH_MISMATCH:{ev.event_id}")

        actual_payload_hash = sha256_text(canonical_json(dict(ev.payload)))
        if ev.payload_hash != actual_payload_hash:
            reasons.append(f"PAYLOAD_HASH_MISMATCH:{ev.event_id}")

        recomputed_hash = compute_event_hash(ev)
        if ev.event_hash != recomputed_hash:
            reasons.append(f"EVENT_HASH_MISMATCH:{ev.event_id}")

        expected_prev = ev.event_hash

    head = events[-1].event_hash if events else GENESIS_HASH

    if reasons:
        return IntegrityReport(
            status="TAMPER_DETECTED",
            event_count=len(events),
            chain_head_hash=head,
            checkpoint_checked=checkpoint is not None,
            checkpoint_id=checkpoint.checkpoint_id if checkpoint else None,
            reasons=tuple(reasons),
        )

    if checkpoint is not None:
        cp_reasons: List[str] = []
        if checkpoint.checkpoint_signature is not None and signing_secret is not None:
            expected_sig = _sign_checkpoint(
                checkpoint.checkpoint_id,
                checkpoint.chain_head_hash,
                checkpoint.event_count,
                checkpoint.created_at_utc,
                signing_secret,
            )
            if not hmac.compare_digest(checkpoint.checkpoint_signature, expected_sig):
                return IntegrityReport(
                    status="TAMPER_DETECTED",
                    event_count=len(events),
                    chain_head_hash=head,
                    checkpoint_checked=True,
                    checkpoint_id=checkpoint.checkpoint_id,
                    reasons=("CHECKPOINT_SIGNATURE_INVALID",),
                )

        if len(events) < checkpoint.event_count:
            cp_reasons.append(
                f"CHECKPOINT_TRUNCATION:expected_count={checkpoint.event_count},actual_count={len(events)}"
            )
            return IntegrityReport(
                status="TRUNCATION_DETECTED",
                event_count=len(events),
                chain_head_hash=head,
                checkpoint_checked=True,
                checkpoint_id=checkpoint.checkpoint_id,
                reasons=tuple(cp_reasons),
            )

        if len(events) > checkpoint.event_count:
            # Verify the checkpointed prefix matches the saved head.
            prefix_head = events[checkpoint.event_count - 1].event_hash if checkpoint.event_count > 0 else GENESIS_HASH
            if prefix_head != checkpoint.chain_head_hash:
                return IntegrityReport(
                    status="TAMPER_DETECTED",
                    event_count=len(events),
                    chain_head_hash=head,
                    checkpoint_checked=True,
                    checkpoint_id=checkpoint.checkpoint_id,
                    reasons=("CHECKPOINT_PREFIX_HEAD_MISMATCH",),
                )
            return IntegrityReport(
                status="TAMPER_DETECTED",
                event_count=len(events),
                chain_head_hash=head,
                checkpoint_checked=True,
                checkpoint_id=checkpoint.checkpoint_id,
                reasons=(
                    f"UNCHECKPOINTED_TAIL:expected_count={checkpoint.event_count},actual_count={len(events)}",
                ),
            )

        if head != checkpoint.chain_head_hash:
            return IntegrityReport(
                status="TAMPER_DETECTED",
                event_count=len(events),
                chain_head_hash=head,
                checkpoint_checked=True,
                checkpoint_id=checkpoint.checkpoint_id,
                reasons=("CHECKPOINT_HEAD_MISMATCH",),
            )

    return IntegrityReport(
        status="VALID",
        event_count=len(events),
        chain_head_hash=head,
        checkpoint_checked=checkpoint is not None,
        checkpoint_id=checkpoint.checkpoint_id if checkpoint else None,
        reasons=(),
    )


class TraceLog:
    """In-memory append-only hash-chained log for UDT v0.1."""

    def __init__(self) -> None:
        self._events: List[TraceEvent] = []

    @property
    def events(self) -> Tuple[TraceEvent, ...]:
        return tuple(self._events)

    @property
    def head_hash(self) -> str:
        return self._events[-1].event_hash if self._events else GENESIS_HASH

    def append(
        self,
        *,
        event_id: str,
        stage: str,
        payload: Mapping[str, Any],
        expected_upstream_event_ids: Sequence[str] = (),
        observed_upstream_event_ids: Optional[Sequence[str]] = None,
        timestamp_utc: Optional[str] = None,
        engine_name: Optional[str] = None,
        engine_version: Optional[str] = None,
        verdict: Optional[str] = None,
        engine_replay_hash: Optional[str] = None,
        replay_inputs: Optional[Mapping[str, Any]] = None,
    ) -> TraceEvent:
        """Append a new sealed event.

        If `observed_upstream_event_ids` is omitted, it is automatically derived
        from whichever `expected_upstream_event_ids` are actually present in the
        log prior to this event.
        """
        existing_ids = {e.event_id for e in self._events}
        if event_id in existing_ids:
            raise ValueError(f"duplicate event_id: {event_id!r}")

        expected = tuple(dict.fromkeys(str(x) for x in expected_upstream_event_ids))
        if observed_upstream_event_ids is None:
            observed = tuple(eid for eid in expected if eid in existing_ids)
        else:
            observed = tuple(dict.fromkeys(str(x) for x in observed_upstream_event_ids))

        ev = build_trace_event(
            event_id=event_id,
            seq=len(self._events),
            stage=stage,
            payload=payload,
            expected_upstream_event_ids=expected,
            observed_upstream_event_ids=observed,
            prev_event_hash=self.head_hash,
            timestamp_utc=timestamp_utc,
            engine_name=engine_name,
            engine_version=engine_version,
            verdict=verdict,
            engine_replay_hash=engine_replay_hash,
            replay_inputs=replay_inputs,
        )
        self._events.append(ev)
        return ev

    def checkpoint(self, checkpoint_id: str, *, signing_secret: Optional[str] = None, created_at_utc: Optional[str] = None) -> Checkpoint:
        return create_checkpoint(
            self._events,
            checkpoint_id=checkpoint_id,
            created_at_utc=created_at_utc,
            signing_secret=signing_secret,
        )

    def verify(self, *, checkpoint: Optional[Checkpoint] = None, signing_secret: Optional[str] = None) -> IntegrityReport:
        return verify_hash_chain(self._events, checkpoint=checkpoint, signing_secret=signing_secret)
