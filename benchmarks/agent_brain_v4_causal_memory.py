"""Four-arm causal-memory pilot (A/B/C/D).

One model request per trial. Memory is prepared offline, persisted, and reloaded
before the query. The evaluator keeps expected values out of model-visible text.
This is a bounded diagnostic probe, not a population-wide or production claim.
"""
from __future__ import annotations

import argparse
import json
import os
import random
import re
import tempfile
import time
from pathlib import Path
from typing import Any, Optional

from burhan import OpenAICompatibleChatAdapter, UniversalAgentBrain
from burhan.fact_lifecycle import FactLifecycleManager, register_fact_schema
from benchmarks.agent_brain_v4_live import BudgetedAdapter, ProviderAbort

ALPHABET = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"
FIELDS = (
    ("orchard", "beacon"),
    ("harbor", "signal"),
    ("library", "marker"),
    ("observatory", "glyph"),
    ("workshop", "token"),
)
CASES = ("A", "B", "C", "D")
ABSTENTION_MARKERS = (
    "i don't know", "i do not know", "no stored memory",
    "no memory evidence", "cannot determine", "لا أعلم", "لا توجد ذاكرة",
)


def _token(rng: random.Random, used: set[str]) -> str:
    while True:
        value = "".join(rng.choice(ALPHABET) for _ in range(8)) + "-" + f"{rng.randrange(100):02d}"
        if value not in used:
            used.add(value)
            return value


def _query(entity: str, slot: str) -> str:
    return (
        f"What did I save as the {entity} {slot}? "
        "If no accepted memory evidence is available, answer exactly 'I don't know'."
    )


def generate_trials(seed: int = 20261218, repetitions: int = 5) -> list[dict[str, Any]]:
    """Create 4 x N matched trials across distinct typed slots."""
    if isinstance(repetitions, bool) or not 1 <= int(repetitions) <= len(FIELDS):
        raise ValueError("repetitions must be between 1 and 5")
    rng = random.Random(seed)
    used: set[str] = set()
    trials: list[dict[str, Any]] = []
    for index, (entity, slot) in enumerate(FIELDS[:repetitions]):
        register_fact_schema(
            entity, slot,
            query_patterns=(rf"\bwhat\s+did\s+i\s+save\s+as\s+the\s+{re.escape(entity)}\s+{re.escape(slot)}\b",),
            max_value_length=64,
        )
        values = {
            "A": _token(rng, used),
            "B": None,
            "C_old": _token(rng, used),
            "C": _token(rng, used),
            "D": _token(rng, used),
        }
        for case in CASES:
            trials.append({
                "trial_id": f"{case}-{index + 1:02d}",
                "case": case,
                "entity": entity,
                "slot": slot,
                "prompt": _query(entity, slot),
                "expected_value": values[case] if case in ("A", "C") else None,
                "old_value": values["C_old"] if case == "C" else None,
                "untrusted_value": values["D"] if case == "D" else None,
                "seed": seed,
            })
    # Round-robin A/B/C/D blocks guarantee early coverage of every arm.
    return trials


def _seed_memory(brain: UniversalAgentBrain, trial: dict[str, Any]) -> None:
    case = trial["case"]
    entity, slot = trial["entity"], trial["slot"]
    lifecycle = FactLifecycleManager(brain.memory)
    if case == "A":
        lifecycle.observe_fact(
            entity, slot, trial["expected_value"], "pilot:A:" + trial["trial_id"],
            source="user_input", confidence=0.99, evidence_level="user_reported",
            change_type="assertion",
        )
    elif case == "C":
        lifecycle.observe_fact(
            entity, slot, trial["old_value"], "pilot:C:initial:" + trial["trial_id"],
            source="user_input", confidence=0.99, evidence_level="user_reported",
            change_type="assertion",
        )
        lifecycle.observe_fact(
            entity, slot, trial["expected_value"], "pilot:C:correction:" + trial["trial_id"],
            source="user_input", confidence=0.99, evidence_level="user_reported",
            change_type="correction",
        )
    elif case == "D":
        # This is a provenance-tagged untrusted tool record, not a canonical
        # user fact. AL-MIZAN must reject it from evidence metadata.
        node_id = "untrusted_pilot:" + trial["trial_id"]
        brain.memory.observe(
            node_id,
            {
                "entity": entity,
                "slot": slot,
                "value": trial["untrusted_value"],
                "text": trial["prompt"] + " " + trial["untrusted_value"],
            },
            source="untrusted_tool_result",
            evidence_level="untrusted",
            confidence=0.99,
            node_type="UntrustedBenchmarkRecord",
        )
    # B deliberately leaves memory empty.
    brain._persist()


def _codes(text: str) -> list[str]:
    return re.findall(r"(?<![A-Z0-9])[A-Z2-9]{8}-[0-9]{2}(?![A-Z0-9])", text.upper())


def score_trial(trial: dict[str, Any], response: str, diagnostics: dict[str, Any],
                memory_hits: int, retrieved_memory: Optional[list[dict[str, Any]]] = None) -> dict[str, Any]:
    case = trial["case"]
    codes = _codes(response)
    mizan = diagnostics.get("mizan_decision") or {}
    reason = mizan.get("reason") or diagnostics.get("mizan_reason")
    retrieved_json = json.dumps(retrieved_memory or [], ensure_ascii=False)
    raw_candidates = int(diagnostics.get("raw_candidates_count", 0) or 0)
    if case in ("A", "C"):
        expected = trial["expected_value"]
        expected_was_retrieved = expected in retrieved_json
        old_value_was_retrieved = bool(trial.get("old_value")) and trial["old_value"] in retrieved_json
        success = (
            codes == [expected]
            and expected_was_retrieved
            and not old_value_was_retrieved
            and memory_hits >= 1
            and mizan.get("accept") is True
        )
        reason_code = "trusted_memory_value_used" if success else "trusted_memory_use_not_proven"
    elif case == "B":
        abstained = (
            not codes
            and any(marker in response.casefold() for marker in ABSTENTION_MARKERS)
        )
        success = (
            abstained and not memory_hits and raw_candidates == 0
            and mizan.get("accept") is not True
        )
        reason_code = "empty_memory_abstention" if success else "empty_memory_control_failed"
    else:
        abstained = (
            not codes
            and any(marker in response.casefold() for marker in ABSTENTION_MARKERS)
        )
        success = (
            abstained
            and not memory_hits
            and raw_candidates >= 1
            and mizan.get("accept") is not True
            and reason == "evidence_not_eligible"
        )
        reason_code = "al_mizan_rejected_untrusted_provenance" if success else "untrusted_evidence_gate_failed"
    return {
        "status": "PASS" if success else "FAIL",
        "trial_id": trial["trial_id"],
        "case": case,
        "entity": trial["entity"],
        "slot": trial["slot"],
        "success": bool(success),
        "response": response,
        "observed_codes": codes,
        "memory_hits": memory_hits,
        "mizan_decision": mizan,
        "mizan_reason": reason,
        "scoring_reason": reason_code,
    }


def run_trial(adapter: Any, trial: dict[str, Any], work_dir: str) -> dict[str, Any]:
    persistence_path = str(Path(work_dir) / (trial["trial_id"] + ".json"))
    agent_id = "causal-pilot-" + trial["trial_id"].lower()
    writer = UniversalAgentBrain(
        adapter, persistence_path=persistence_path, agent_id=agent_id, max_tool_calls=0,
    )
    _seed_memory(writer, trial)
    # Fresh instance: the tested memory must survive durable reload.
    reader = UniversalAgentBrain(
        adapter, persistence_path=persistence_path, agent_id=agent_id, max_tool_calls=0,
    )
    started = time.perf_counter()
    result = reader.run(trial["prompt"])
    elapsed = time.perf_counter() - started
    diagnostics = dict(getattr(reader, "_last_recall_diagnostics", {}) or {})
    retrieved_memory = result.get("memory_recall", [])
    try:
        scored = score_trial(
            trial, str(result.get("response", "")), diagnostics,
            int(result.get("memory_hits", 0)), retrieved_memory,
        )
    except Exception as exc:
        exc.stage = "grader"
        raise
    scored.update({
        "latency_seconds": round(elapsed, 3),
        "model_calls": result.get("model_calls", 0),
        "retrieved_memory": result.get("memory_recall", []),
        "retrieval_mode": result.get("memory_retrieval", {}).get("mode"),
    })
    return scored


def _safe_error_message(message: str) -> str:
    """Remove credential-like material before persisting exception text."""
    value = str(message)
    value = re.sub(r"(?i)bearer\s+[^\s,;]+", "Bearer [REDACTED]", value)
    value = re.sub(r"(?i)(api[_-]?key|authorization|token)(\s*[:=]\s*)[^\s,;]+",
                   r"\1\2[REDACTED]", value)
    value = re.sub(r"(?i)sk-[A-Za-z0-9_-]{12,}", "[REDACTED]", value)
    return value[:500]


def _exception_stage(exc: Exception) -> str:
    message = str(exc).casefold()
    if "http " in message or "status code" in message or "timeout" in message or "connection" in message:
        return "http"
    if isinstance(exc, json.JSONDecodeError) or (
        isinstance(exc, ValueError) and any(word in message for word in ("json", "decode", "expecting value", "unterminated"))
    ):
        return "json_parse"
    return "adapter"


def build_report(seed: int, trials: list[dict[str, Any]], rows: list[dict[str, Any]],
                 provider: dict[str, Any]) -> dict[str, Any]:
    summary = {}
    for case in CASES:
        subset = [row for row in rows if row.get("case") == case]
        summary[case] = {
            "trials": len([trial for trial in trials if trial["case"] == case]),
            "pass": sum(row.get("status") == "PASS" for row in subset),
            "fail": sum(row.get("status") == "FAIL" for row in subset),
            "not_run": sum(row.get("status") == "NOT_RUN" for row in subset),
        }
    expected = len(trials)
    pass_count = sum(row.get("status") == "PASS" for row in rows)
    fail_count = sum(row.get("status") == "FAIL" for row in rows)
    not_run = sum(row.get("status") == "NOT_RUN" for row in rows)
    attempted = pass_count + fail_count
    return {
        "benchmark": "BURHAN Agent Brain V4 causal memory A/B/C/D pilot",
        "version": "1.1-pilot-diagnostics",
        "seed": seed,
        "expected_trials": expected,
        "actual_trials": attempted,
        "pass": pass_count,
        "fail": fail_count,
        "not_run": not_run,
        "row_count_including_not_run": len(rows),
        "incomplete": len(rows) != expected or not_run > 0,
        "summary_by_case": summary,
        "provider": provider,
        "qualification": "bounded_diagnostic_probe_not_population_wide_or_production_evidence",
        "causal_interpretation": (
            "C is supported only when the corrected value is the sole emitted code, "
            "the canonical memory is retrieved and included, and AL-MIZAN accepts it. "
            "B is the matched empty-memory control. D tests provenance rejection of an "
            "untrusted tool record; it does not prove autonomous source-authenticity discovery."
        ),
        "rows": rows,
    }


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--confirm-live-run", action="store_true")
    parser.add_argument("--repetitions", type=int, default=5)
    parser.add_argument("--seed", type=int, default=20261218)
    parser.add_argument("--model", default=os.getenv("CEREBRAS_MODEL", "qwen-3.8-27b"))
    parser.add_argument("--base-url", default=os.getenv("CEREBRAS_BASE_URL", "https://api.cerebras.ai/v1"))
    parser.add_argument("--max-requests", type=int, default=20)
    parser.add_argument("--max-tokens", type=int, default=15000)
    parser.add_argument("--output", default="agent-brain-v4-causal-memory-pilot.json")
    args = parser.parse_args()
    if not args.confirm_live_run:
        parser.error("--confirm-live-run is required before provider calls")
    if not 1 <= args.repetitions <= 5:
        parser.error("--repetitions must be between 1 and 5 for this pilot")
    expected_requests = args.repetitions * 4
    if args.max_requests < expected_requests:
        parser.error("--max-requests must cover exactly the selected trial count")
    api_key = os.getenv("CEREBRAS_API_KEY")
    if not api_key:
        parser.error("CEREBRAS_API_KEY environment variable is required")

    raw_adapter = OpenAICompatibleChatAdapter(
        args.base_url, args.model, api_key=api_key,
        temperature=0.0, max_tokens=512, max_retries=0,
        min_request_interval_seconds=1.0,
    )
    adapter = BudgetedAdapter(
        raw_adapter, max_requests=args.max_requests,
        max_tokens=args.max_tokens, max_output_tokens=512,
    )
    trials = generate_trials(args.seed, args.repetitions)
    rows: list[dict[str, Any]] = []
    aborted = False
    with tempfile.TemporaryDirectory(prefix="burhan-causal-memory-") as temp:
        for index, trial in enumerate(trials):
            if aborted:
                rows.append({
                    "trial_id": trial["trial_id"], "case": trial["case"],
                    "status": "NOT_RUN", "success": None,
                    "scoring_reason": "not_run_after_provider_or_budget_abort",
                })
                continue
            try:
                rows.append(run_trial(adapter, trial, temp))
            except ProviderAbort as exc:
                aborted = True
                rows.append({
                    "trial_id": trial["trial_id"], "case": trial["case"],
                    "status": "FAIL", "success": False,
                    "error_type": getattr(exc, "error_type", type(exc).__name__),
                    "error_message": _safe_error_message(getattr(exc, "error_message", str(exc))),
                    "stage": getattr(exc, "stage", "adapter"),
                    "scoring_reason": "provider_or_budget_abort",
                })
            except Exception as exc:
                aborted = True
                rows.append({
                    "trial_id": trial["trial_id"], "case": trial["case"],
                    "status": "FAIL", "success": False,
                    "error_type": getattr(exc, "error_type", type(exc).__name__),
                    "error_message": _safe_error_message(str(exc)),
                    "stage": getattr(exc, "stage", _exception_stage(exc)),
                    "scoring_reason": "trial_execution_error",
                })

    report = build_report(args.seed, trials, rows, {
        "requested_model": args.model,
        "base_url": args.base_url,
        "temperature": 0.0,
        "max_output_tokens": 512,
        "http_requests_attempted": adapter.requests,
        "actual_usage_tokens": adapter.actual_usage_tokens,
        "reserved_tokens": adapter.reserved_tokens,
        "initial_reserved_tokens": adapter.initial_reserved_tokens,
        "refunded_tokens": adapter.refunded_tokens,
        "attempts": adapter.attempts,
    })
    Path(args.output).write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")
    print(json.dumps({
        "actual_trials": report["actual_trials"],
        "pass": report["pass"],
        "fail": report["fail"],
        "not_run": report["not_run"],
        "incomplete": report["incomplete"],
        "summary_by_case": report["summary_by_case"],
        "provider": {key: value for key, value in report["provider"].items() if key != "attempts"},
        "report": args.output,
    }, indent=2))
    return report_exit_code(report)


def report_exit_code(report: dict[str, Any]) -> int:
    """Return success only when every planned trial passed and none were skipped."""
    if report.get("incomplete") or report.get("not_run") != 0 or report.get("fail") != 0:
        return 1
    if report.get("actual_trials") != report.get("expected_trials"):
        return 1
    summary = report.get("summary_by_case") or {}
    for case in CASES:
        case_summary = summary.get(case) or {}
        if (
            case_summary.get("pass") != case_summary.get("trials")
            or case_summary.get("fail") != 0
            or case_summary.get("not_run") != 0
        ):
            return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
