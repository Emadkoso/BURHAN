"""UDT v0.1 Formal Specification: Immutable Trace & Checkpoint Types.

Important scope honesty:
  - Tamper and tail-truncation detection rely on comparing the log against an
    externally stored trusted `Checkpoint` (chain_head_hash + event_count +
    optional signature). Without an external reference, truncation of the tail
    cannot be guaranteed detectable.
  - This records *declared* reasoning events, evidence references, and engine
    verdicts—NOT hidden model weights or latent chain-of-thought.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, FrozenSet, Mapping, Optional, Tuple

UDT_VERSION = "udt.v0.1"
GENESIS_HASH = "0" * 64

STAGES: FrozenSet[str] = frozenset({
    "OBSERVATION",
    "INFERENCE",
    "EBI_CHECK",
    "WARRANT_CHECK",
    "EVIDENCE_CHECK",
    "DECISION",
    "EXECUTION",
})

INTEGRITY_STATUSES: FrozenSet[str] = frozenset({
    "VALID",
    "TAMPER_DETECTED",
    "TRUNCATION_DETECTED",
})

REPLAY_STATUSES: FrozenSet[str] = frozenset({
    "VERIFIED",
    "MISMATCH",
    "REPLAY_UNAVAILABLE",
    "TRACE_GAP",
    "TAMPER_DETECTED",
    "TRUNCATION_DETECTED",
})


@dataclass(frozen=True)
class TraceEvent:
    """Single immutable event inside a hash-chained Unified Decision Trace."""

    event_id: str
    seq: int
    timestamp_utc: str
    stage: str  # OBSERVATION | INFERENCE | EBI_CHECK | WARRANT_CHECK | EVIDENCE_CHECK | DECISION | EXECUTION
    expected_upstream_event_ids: Tuple[str, ...]
    observed_upstream_event_ids: Tuple[str, ...]
    missing_upstream_event_ids: Tuple[str, ...]
    payload: Mapping[str, Any]
    payload_hash: str
    engine_name: Optional[str] = None
    engine_version: Optional[str] = None
    verdict: Optional[str] = None
    engine_replay_hash: Optional[str] = None
    replay_inputs: Optional[Mapping[str, Any]] = None
    prev_event_hash: str = GENESIS_HASH
    event_hash: str = ""


@dataclass(frozen=True)
class Checkpoint:
    """Trusted external reference to detect tail truncation and head substitution."""

    checkpoint_id: str
    chain_head_hash: str
    event_count: int
    created_at_utc: str
    checkpoint_signature: Optional[str] = None


@dataclass(frozen=True)
class IntegrityReport:
    """Outcome of verifying hash chain links and optional external checkpoint."""

    status: str  # VALID | TAMPER_DETECTED | TRUNCATION_DETECTED
    event_count: int
    chain_head_hash: str
    checkpoint_checked: bool
    checkpoint_id: Optional[str]
    reasons: Tuple[str, ...] = field(default_factory=tuple)


@dataclass(frozen=True)
class GapEventReport:
    """Per-event upstream reference completeness report."""

    event_id: str
    stage: str
    status: str  # COMPLETE | NOT_REQUIRED | TRACE_GAP
    expected_upstream_event_ids: Tuple[str, ...]
    observed_upstream_event_ids: Tuple[str, ...]
    missing_upstream_event_ids: Tuple[str, ...]
    effective_verdict: Optional[str]


@dataclass(frozen=True)
class GapReport:
    """Log-wide upstream reference completeness report."""

    status: str  # COMPLETE | TRACE_GAP
    has_gaps: bool
    gap_event_ids: Tuple[str, ...]
    events: Tuple[GapEventReport, ...]


@dataclass(frozen=True)
class ReplayEventResult:
    """Per-event result from real engine re-evaluation."""

    event_id: str
    stage: str
    status: str  # VERIFIED | MISMATCH | REPLAY_UNAVAILABLE | TRACE_GAP
    recorded_verdict: Optional[str]
    replayed_verdict: Optional[str]
    recorded_replay_hash: Optional[str]
    replayed_replay_hash: Optional[str]
    reasons: Tuple[str, ...] = field(default_factory=tuple)


@dataclass(frozen=True)
class ReplayReport:
    """Full end-to-end replay verification report."""

    overall_status: str  # VERIFIED | MISMATCH | REPLAY_UNAVAILABLE | TRACE_GAP | TAMPER_DETECTED | TRUNCATION_DETECTED
    integrity: IntegrityReport
    gaps: GapReport
    event_results: Tuple[ReplayEventResult, ...]
    reasons: Tuple[str, ...] = field(default_factory=tuple)
