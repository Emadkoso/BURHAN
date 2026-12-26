"""Read-only Warrant adapter connecting frozen `burhan_warrant.engine` to `UDT v0.1`.

Does NOT modify any file or behavior inside `burhan_warrant/`.
"""

from __future__ import annotations

from typing import Any, Dict, Mapping, Optional, Sequence, Tuple

from burhan_warrant.engine import evaluate_warrant
from udt_v01.hash_chain import TraceLog
from udt_v01.spec import TraceEvent

WARRANT_ENGINE_NAME = "burhan_warrant"
WARRANT_ENGINE_VERSION = "burhan_warrant.frozen"


def evaluate_and_log_warrant(
    log: TraceLog,
    *,
    event_id: str,
    warrant_request: Mapping[str, Any],
    expected_upstream_event_ids: Sequence[str] = (),
    observed_upstream_event_ids: Optional[Sequence[str]] = None,
    timestamp_utc: Optional[str] = None,
) -> Tuple[TraceEvent, Dict[str, Any]]:
    """Run read-only `evaluate_warrant()` and append a `WARRANT_CHECK` event to `log`."""
    req_copy = dict(warrant_request)
    res = evaluate_warrant(req_copy)
    verdict = str(res.get("verdict", "UNDERDETERMINED"))
    summary: Dict[str, Any] = {
        "verdict": verdict,
        "warrant_location": res.get("warrant_location"),
        "reason": res.get("reason"),
        "raw_response": res,
    }
    ev = log.append(
        event_id=event_id,
        stage="WARRANT_CHECK",
        payload=summary,
        expected_upstream_event_ids=expected_upstream_event_ids,
        observed_upstream_event_ids=observed_upstream_event_ids,
        timestamp_utc=timestamp_utc,
        engine_name=WARRANT_ENGINE_NAME,
        engine_version=WARRANT_ENGINE_VERSION,
        verdict=verdict,
        engine_replay_hash=res.get("output_sha256"),
        replay_inputs={"warrant_request": req_copy},
    )
    return ev, summary


def replay_warrant_event(replay_inputs: Mapping[str, Any]) -> Tuple[str, str, str]:
    """Re-execute frozen `burhan_warrant.engine.evaluate_warrant` for `UDT` replay."""
    req = replay_inputs.get("warrant_request")
    if not isinstance(req, Mapping):
        raise KeyError("missing 'warrant_request' in replay_inputs")
    res = evaluate_warrant(dict(req))
    verdict = str(res.get("verdict", "UNDERDETERMINED"))
    rhash = str(res.get("output_sha256") or "")
    return (WARRANT_ENGINE_VERSION, verdict, rhash)
