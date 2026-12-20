"""Instrumented Universal V4 live runner.

This opt-in runner uses the existing task/scoring/execution implementation and
adds per-trial provider telemetry. It makes no provider calls on import.
"""
from __future__ import annotations

import argparse
import json
import os
import tempfile
from pathlib import Path

from burhan import OpenAICompatibleChatAdapter
from benchmarks.universal_cognitive_benchmark_v4 import DIMENSIONS, Execution, generate_tasks, run_suite
from benchmarks.universal_cognitive_benchmark_v4_live import (
    GuardedProvider, UniversalV4LiveExecutor, estimate_live_budget,
)
from benchmarks.universal_v4_telemetry import ProviderTelemetry


def select_tasks_by_dimension(tasks, dimensions=None):
    """Return all tasks or a deterministic dimension-limited pilot subset."""
    if dimensions is None:
        return list(tasks)
    selected = set(dimensions)
    chosen = [task for task in tasks if task.dimension in selected]
    if not chosen:
        raise ValueError("dimension selection produced no tasks")
    return chosen


class TrialTelemetryExecutor:
    """Attach per-trial provider-call records to the shared scorer's result row."""

    evidence_class = "live_provider_evaluation_with_per_call_telemetry"

    def __init__(self, executor, telemetry):
        self.executor = executor
        self.telemetry = telemetry

    @property
    def live_provider_calls(self):
        return self.executor.live_provider_calls

    def execute(self, task, condition, seed):
        offset = self.telemetry.snapshot()
        self.telemetry.set_context(
            task_id=task.task_id,
            family_id=task.family_id,
            dimension=task.dimension,
            condition=condition,
            execution_seed=seed,
            stage="trial_execution_unclassified",
        )
        try:
            execution = self.executor.execute(task, condition, seed)
        except Exception as exc:
            execution = Execution(
                answer="",
                valid_model_attempt=False,
                operational_error=f"{type(exc).__name__}: {str(exc)[:300]}",
            )
        execution.metadata["provider_telemetry"] = {
            "summary": self.telemetry.summary_since(offset),
            "calls": self.telemetry.records_since(offset),
        }
        return execution


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--confirm-live-run", action="store_true")
    parser.add_argument("--base-url", default=os.getenv("OPENAI_BASE_URL", "https://api.openai.com/v1"))
    parser.add_argument("--model", default=os.getenv("OPENAI_MODEL", ""))
    parser.add_argument("--api-key-env", default="OPENAI_API_KEY")
    parser.add_argument("--seed", type=int, default=20261218)
    parser.add_argument("--per-dimension", type=int, default=1)
    parser.add_argument(
        "--dimensions", nargs="+", choices=DIMENSIONS, default=None,
        help="Optional subset of dimensions. Use one dimension for a bounded pilot.",
    )
    parser.add_argument("--repetitions", type=int, default=1)
    parser.add_argument("--max-requests", type=int, default=None)
    parser.add_argument("--max-tokens", type=int, default=None)
    parser.add_argument("--max-output-tokens", type=int, default=128)
    parser.add_argument("--output", default="universal-v4-instrumented-live-report.json")
    args = parser.parse_args()

    if not args.confirm_live_run:
        parser.error("live execution blocked; pass --confirm-live-run after reviewing cost")
    api_key = os.getenv(args.api_key_env)
    if not api_key:
        parser.error(f"missing API key environment variable: {args.api_key_env}")
    if not args.model:
        parser.error("--model or OPENAI_MODEL is required")
    if args.per_dimension < 1 or args.repetitions < 1 or args.max_output_tokens < 1:
        parser.error("per-dimension, repetitions, and max-output-tokens must be positive")

    try:
        tasks = select_tasks_by_dimension(
            generate_tasks(args.seed, args.per_dimension), args.dimensions
        )
    except ValueError as exc:
        parser.error(f"{exc}; no provider calls")
    request_ceiling, token_ceiling = estimate_live_budget(
        tasks, args.repetitions, args.max_output_tokens
    )
    args.max_requests = request_ceiling if args.max_requests is None else args.max_requests
    args.max_tokens = token_ceiling if args.max_tokens is None else args.max_tokens
    if args.max_requests < request_ceiling:
        parser.error(f"request budget below full paired-plan ceiling {request_ceiling}; no provider calls")
    if args.max_tokens < token_ceiling:
        parser.error(f"token budget below conservative reservation {token_ceiling}; no provider calls")

    provider = OpenAICompatibleChatAdapter(
        args.base_url, args.model, api_key=api_key,
        temperature=0.0, max_tokens=args.max_output_tokens, max_retries=0,
    )
    telemetry = ProviderTelemetry(provider, requested_model=args.model)
    guarded = GuardedProvider(
        telemetry, args.max_requests, args.max_tokens, args.max_output_tokens
    )

    with tempfile.TemporaryDirectory(prefix="burhan-universal-v4-instrumented-") as temp:
        base_executor = UniversalV4LiveExecutor(guarded, temp)
        executor = TrialTelemetryExecutor(base_executor, telemetry)
        report = run_suite(executor, tasks, args.seed, args.repetitions)

    all_calls = [call for row in report["rows"]
                 for call in row.get("metadata", {}).get("provider_telemetry", {}).get("calls", [])]
    report.update({
        "evaluation_mode": "live_provider_instrumented",
        "requested_model": args.model,
        "selected_dimensions": sorted({task.dimension for task in tasks}),
        "base_url": args.base_url,
        "provider_returned_models": sorted({
            call["returned_model"] for call in all_calls if call.get("returned_model")
        }),
        "provider_usage_available": any("provider_usage" in call for call in all_calls),
        "provider_call_records": len(all_calls),
        "provider_calls": guarded.requests,
        "telemetry_scope": "per_trial_calls; stage is deliberately marked trial_execution_unclassified",
        "budget": {
            "max_requests": args.max_requests,
            "requests_used": guarded.requests,
            "max_tokens": args.max_tokens,
            "conservative_tokens_reserved": guarded.reserved_tokens,
            "reservation_is_billing_telemetry": False,
        },
        "evidence_class": "live_model_evaluation_with_trial_telemetry",
        "qualification": "exploratory_development_only_not_confirmatory",
    })
    Path(args.output).write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps({
        "tasks": report["task_count"],
        "scheduled_executions": report["scheduled_executions"],
        "provider_calls": guarded.requests,
        "provider_call_records": len(all_calls),
        "provider_usage_available": report["provider_usage_available"],
        "output": args.output,
        "qualification": report["qualification"],
    }, indent=2))
    return 1 if any(row.get("operational_error") for row in report["rows"]) else 0


if __name__ == "__main__":
    raise SystemExit(main())
