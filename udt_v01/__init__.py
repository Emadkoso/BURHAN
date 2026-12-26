"""UDT v0.1 — Unified Decision Trace (Real-Time Epistemic Trace).

Standalone, append-only, hash-chained audit trail for *declared* observations,
inferences, engine checks (read-only EBI v0.1.1 adapter, Warrant interface),
and decisions. Does NOT claim to extract hidden LLM internal thoughts.
"""

from udt_v01.spec import (
    UDT_VERSION,
    GENESIS_HASH,
    STAGES,
    INTEGRITY_STATUSES,
    REPLAY_STATUSES,
    TraceEvent,
    Checkpoint,
    IntegrityReport,
    GapEventReport,
    GapReport,
    ReplayEventResult,
    ReplayReport,
)
from udt_v01.event import (
    canonical_json,
    sha256_text,
    compute_event_hash,
    build_trace_event,
)
from udt_v01.hash_chain import (
    TraceLog,
    create_checkpoint,
    verify_hash_chain,
)
from udt_v01.gap_detector import detect_trace_gaps
from udt_v01.replay import replay_trace

__all__ = [
    "UDT_VERSION",
    "GENESIS_HASH",
    "STAGES",
    "INTEGRITY_STATUSES",
    "REPLAY_STATUSES",
    "TraceEvent",
    "Checkpoint",
    "IntegrityReport",
    "GapEventReport",
    "GapReport",
    "ReplayEventResult",
    "ReplayReport",
    "canonical_json",
    "sha256_text",
    "compute_event_hash",
    "build_trace_event",
    "TraceLog",
    "create_checkpoint",
    "verify_hash_chain",
    "detect_trace_gaps",
    "replay_trace",
]
