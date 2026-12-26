"""UDT v0.1 End-to-End Deterministic Replay Verifier.

Performs all 5 required verification steps:
  1. Hash chain integrity (+ optional external Checkpoint verification).
  2. Upstream reference completeness (`detect_trace_gaps`).
  3. Engine identity & version verification.
  4. Presence of original raw inputs (`replay_inputs`).
  5. Real engine re-execution comparing replayed `(verdict, replay_hash)` against
     the recorded event.

Missing `replay_inputs` or unavailable engine/version adapters ALWAYS return
`REPLAY_UNAVAILABLE` — never a default pass.
"""

from __future__ import annotations

from typing import Callable, Dict, List, Mapping, Optional, Sequence, Tuple

from udt_v01.adapters.ebi_adapter import EBI_ADAPTER_ENGINE_NAME, replay_ebi_event
from udt_v01.gap_detector import detect_trace_gaps
from udt_v01.hash_chain import verify_hash_chain
from udt_v01.spec import (
    Checkpoint,
    ReplayEventResult,
    ReplayReport,
    TraceEvent,
)

# Signature: replay_fn(replay_inputs) -> (engine_version, verdict, replay_hash)
ReplayFn = Callable[[Mapping[str, object]], Tuple[str, str, str]]

DEFAULT_ENGINE_REPLAYERS: Dict[str, ReplayFn] = {
    EBI_ADAPTER_ENGINE_NAME: replay_ebi_event,
}


def replay_trace(
    events: Sequence[TraceEvent],
    *,
    checkpoint: Optional[Checkpoint] = None,
    signing_secret: Optional[str] = None,
    engine_replayers: Optional[Mapping[str, ReplayFn]] = None,
) -> ReplayReport:
    """Verify integrity, gaps, engine versions, and genuinely re-evaluate engine events."""
    integrity = verify_hash_chain(events, checkpoint=checkpoint, signing_secret=signing_secret)
    gaps = detect_trace_gaps(events)

    if integrity.status != "VALID":
        return ReplayReport(
            overall_status=integrity.status,
            integrity=integrity,
            gaps=gaps,
            event_results=(),
            reasons=integrity.reasons,
        )

    replayers = DEFAULT_ENGINE_REPLAYERS if engine_replayers is None else engine_replayers
    gap_map = {g.event_id: g for g in gaps.events}

    event_results: List[ReplayEventResult] = []
    reasons: List[str] = []

    for ev in events:
        g = gap_map[ev.event_id]
        if g.status == "TRACE_GAP":
            msg = f"TRACE_GAP:{ev.event_id}:missing={list(g.missing_upstream_event_ids)}"
            reasons.append(msg)
            event_results.append(
                ReplayEventResult(
                    event_id=ev.event_id,
                    stage=ev.stage,
                    status="TRACE_GAP",
                    recorded_verdict=ev.verdict,
                    replayed_verdict=None,
                    recorded_replay_hash=ev.engine_replay_hash,
                    replayed_replay_hash=None,
                    reasons=(msg,),
                )
            )
            continue

        # Non-engine events (e.g., OBSERVATION / INFERENCE / DECISION without an attached engine)
        # are integrity- and gap-verified only.
        if ev.stage not in ("EBI_CHECK", "WARRANT_CHECK") and ev.engine_name is None:
            event_results.append(
                ReplayEventResult(
                    event_id=ev.event_id,
                    stage=ev.stage,
                    status="VERIFIED",
                    recorded_verdict=ev.verdict,
                    replayed_verdict=ev.verdict,
                    recorded_replay_hash=None,
                    replayed_replay_hash=None,
                    reasons=(),
                )
            )
            continue

        # Engine-backed check: require engine_name, engine_version, replay_inputs, and registered adapter.
        if not ev.engine_name or not ev.engine_version:
            msg = f"MISSING_ENGINE_IDENTITY:{ev.event_id}"
            reasons.append(msg)
            event_results.append(
                ReplayEventResult(
                    event_id=ev.event_id,
                    stage=ev.stage,
                    status="REPLAY_UNAVAILABLE",
                    recorded_verdict=ev.verdict,
                    replayed_verdict=None,
                    recorded_replay_hash=ev.engine_replay_hash,
                    replayed_replay_hash=None,
                    reasons=(msg,),
                )
            )
            continue

        if ev.engine_name not in replayers:
            msg = f"ENGINE_ADAPTER_UNAVAILABLE:{ev.event_id}:{ev.engine_name}"
            reasons.append(msg)
            event_results.append(
                ReplayEventResult(
                    event_id=ev.event_id,
                    stage=ev.stage,
                    status="REPLAY_UNAVAILABLE",
                    recorded_verdict=ev.verdict,
                    replayed_verdict=None,
                    recorded_replay_hash=ev.engine_replay_hash,
                    replayed_replay_hash=None,
                    reasons=(msg,),
                )
            )
            continue

        if not ev.replay_inputs:
            msg = f"MISSING_REPLAY_INPUTS:{ev.event_id}"
            reasons.append(msg)
            event_results.append(
                ReplayEventResult(
                    event_id=ev.event_id,
                    stage=ev.stage,
                    status="REPLAY_UNAVAILABLE",
                    recorded_verdict=ev.verdict,
                    replayed_verdict=None,
                    recorded_replay_hash=ev.engine_replay_hash,
                    replayed_replay_hash=None,
                    reasons=(msg,),
                )
            )
            continue

        try:
            replayed_ver, replayed_verdict, replayed_hash = replayers[ev.engine_name](ev.replay_inputs)
        except Exception as exc:
            msg = f"REPLAY_EXECUTION_ERROR:{ev.event_id}:{type(exc).__name__}:{exc}"
            reasons.append(msg)
            event_results.append(
                ReplayEventResult(
                    event_id=ev.event_id,
                    stage=ev.stage,
                    status="REPLAY_UNAVAILABLE",
                    recorded_verdict=ev.verdict,
                    replayed_verdict=None,
                    recorded_replay_hash=ev.engine_replay_hash,
                    replayed_replay_hash=None,
                    reasons=(msg,),
                )
            )
            continue

        ev_reasons: List[str] = []
        if replayed_ver != ev.engine_version:
            ev_reasons.append(
                f"ENGINE_VERSION_MISMATCH:{ev.event_id}:recorded={ev.engine_version},replayed={replayed_ver}"
            )
        if replayed_verdict != ev.verdict:
            ev_reasons.append(
                f"VERDICT_MISMATCH:{ev.event_id}:recorded={ev.verdict},replayed={replayed_verdict}"
            )
        if replayed_hash != ev.engine_replay_hash:
            ev_reasons.append(
                f"REPLAY_HASH_MISMATCH:{ev.event_id}:recorded={ev.engine_replay_hash},replayed={replayed_hash}"
            )

        if ev_reasons:
            reasons.extend(ev_reasons)
            event_results.append(
                ReplayEventResult(
                    event_id=ev.event_id,
                    stage=ev.stage,
                    status="MISMATCH",
                    recorded_verdict=ev.verdict,
                    replayed_verdict=replayed_verdict,
                    recorded_replay_hash=ev.engine_replay_hash,
                    replayed_replay_hash=replayed_hash,
                    reasons=tuple(ev_reasons),
                )
            )
        else:
            event_results.append(
                ReplayEventResult(
                    event_id=ev.event_id,
                    stage=ev.stage,
                    status="VERIFIED",
                    recorded_verdict=ev.verdict,
                    replayed_verdict=replayed_verdict,
                    recorded_replay_hash=ev.engine_replay_hash,
                    replayed_replay_hash=replayed_hash,
                    reasons=(),
                )
            )

    statuses = {r.status for r in event_results}
    if "MISMATCH" in statuses:
        overall = "MISMATCH"
    elif "TRACE_GAP" in statuses:
        overall = "TRACE_GAP"
    elif "REPLAY_UNAVAILABLE" in statuses:
        overall = "REPLAY_UNAVAILABLE"
    else:
        overall = "VERIFIED"

    return ReplayReport(
        overall_status=overall,
        integrity=integrity,
        gaps=gaps,
        event_results=tuple(event_results),
        reasons=tuple(reasons),
    )
