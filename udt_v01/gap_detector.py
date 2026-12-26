"""UDT v0.1 Trace Gap Detector.

Strictly distinguishes between:
  - NOT_REQUIRED: `expected_upstream_event_ids` is empty (no gap fabricated!).
  - COMPLETE: every expected upstream event exists in the log BEFORE this event
    AND is recorded in `observed_upstream_event_ids`.
  - TRACE_GAP: one or more expected upstream events are absent from prior log
    entries or missing from `observed_upstream_event_ids`. Any transition with
    a TRACE_GAP is blocked from receiving `PERMITTED`.
"""

from __future__ import annotations

from typing import List, Sequence, Set, Tuple

from udt_v01.spec import GapEventReport, GapReport, TraceEvent


def detect_trace_gaps(events: Sequence[TraceEvent]) -> GapReport:
    """Verify upstream reference completeness across all events in order."""
    seen_prior_ids: Set[str] = set()
    event_reports: List[GapEventReport] = []
    gap_ids: List[str] = []

    for ev in events:
        expected = tuple(dict.fromkeys(ev.expected_upstream_event_ids))
        observed_declared = set(ev.observed_upstream_event_ids)
        # Actual observed IDs must BOTH be declared as observed AND exist earlier in the log.
        observed_verified = tuple(
            eid for eid in expected if (eid in observed_declared and eid in seen_prior_ids)
        )
        observed_verified_set = set(observed_verified)
        missing = tuple(eid for eid in expected if eid not in observed_verified_set)

        if not expected:
            status = "NOT_REQUIRED"
            effective_verdict = ev.verdict
        elif missing:
            status = "TRACE_GAP"
            gap_ids.append(ev.event_id)
            # Never allow a transition with a missing upstream dependency to pass as PERMITTED.
            if ev.verdict == "PERMITTED" or ev.verdict is None:
                effective_verdict = "TRACE_GAP"
            else:
                effective_verdict = ev.verdict
        else:
            status = "COMPLETE"
            effective_verdict = ev.verdict

        event_reports.append(
            GapEventReport(
                event_id=ev.event_id,
                stage=ev.stage,
                status=status,
                expected_upstream_event_ids=expected,
                observed_upstream_event_ids=observed_verified,
                missing_upstream_event_ids=missing,
                effective_verdict=effective_verdict,
            )
        )
        seen_prior_ids.add(ev.event_id)

    has_gaps = len(gap_ids) > 0
    return GapReport(
        status="TRACE_GAP" if has_gaps else "COMPLETE",
        has_gaps=has_gaps,
        gap_event_ids=tuple(gap_ids),
        events=tuple(event_reports),
    )
