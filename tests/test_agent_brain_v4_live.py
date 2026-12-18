import json
import os
import sys

import pytest

from benchmarks.agent_brain_v4_core import generate_scenarios
from benchmarks.agent_brain_v4_live import (
    CONDITIONS,
    _raw_turn,
    execute_condition,
    run_benchmark,
)


class FakeAdapter:
    def __init__(self, answers):
        self.answers = answers
        self.response_history = []
        self.model = "offline-fake"

    def __call__(self, messages):
        user = json.loads(messages[-1]["content"])
        prompt = user["current_input"]
        answer = self.answers.get(prompt, "READY")
        result = {"response": answer, "tool_call": None}
        self.response_history.append({
            "requested_model": self.model,
            "response_model": self.model,
            "usage": {"prompt_tokens": 1, "completion_tokens": 1, "total_tokens": 2},
        })
        return json.dumps(result)


class FakeBrain:
    def __init__(self, model, persistence_path=None, tools=None, **kwargs):
        self.model = model
        self.tools = tools or []

    def run(self, prompt):
        raw = self.model([{"role": "user", "content": json.dumps({
            "current_input": prompt
        })}])
        result = json.loads(raw)
        return {
            "response": result["response"],
            "tool_events": [],
            "model_calls": 1,
            "memory_hits": 0,
        }


def test_live_runner_executes_both_arms_without_provider_network():
    scenario = next(
        row for row in generate_scenarios(101)
        if row.dimension == "constrained_reasoning_calibration"
    )
    adapter = FakeAdapter({scenario.prompt: scenario.expected_answer})
    report = run_benchmark(
        adapter, [scenario], seed=101, repetitions=1, brain_factory=FakeBrain
    )
    assert report["actual_condition_executions"] == 2
    assert report["expected_condition_executions"] == 2
    assert report["incomplete"] is False
    assert len(report["rows"]) == 2
    assert {row["condition"] for row in report["rows"]} == set(CONDITIONS)
    assert all(row["success"] for row in report["rows"])
    assert report["live_provider_calls"] == 0
    assert report["provider_http_requests_attempted"] == 2
    assert report["qualification"] == "offline_smoke_wiring_check_only"
    assert report["benchmark_evidence_class"] == "offline_smoke_wiring_check_not_scientific_quality_evidence"


def test_runner_preserves_errors_in_denominator():
    scenario = next(
        row for row in generate_scenarios(103)
        if row.dimension == "constrained_reasoning_calibration"
    )

    class BrokenBrain:
        def __init__(self, *args, **kwargs):
            pass

        def run(self, prompt):
            raise RuntimeError("synthetic failure")

    adapter = FakeAdapter({scenario.prompt: scenario.expected_answer})
    report = run_benchmark(
        adapter, [scenario], seed=103, repetitions=1, brain_factory=BrokenBrain
    )
    assert report["actual_condition_executions"] == 2
    assert len(report["errors"]) == 1
    agent = report["summary_by_condition"][scenario.dimension]["agent_brain"]
    assert agent["trials"] == 1
    assert agent["successes"] == 0
    assert agent["errors"] == 1


def test_raw_turn_returns_answer_and_call_count_without_tools():
    scenario = next(
        row for row in generate_scenarios(107)
        if row.dimension == "constrained_reasoning_calibration"
    )
    adapter = FakeAdapter({scenario.prompt: scenario.expected_answer})
    result = _raw_turn(adapter, scenario.prompt, [])
    assert result["answer"] == scenario.expected_answer
    assert result["model_calls"] == 1
    assert result["tool_events"] == []


def test_cli_requires_explicit_live_confirmation(monkeypatch):
    from benchmarks import agent_brain_v4_live

    monkeypatch.setattr(sys, "argv", ["agent_brain_v4_live.py"])
    monkeypatch.delenv("CEREBRAS_API_KEY", raising=False)
    monkeypatch.setattr(agent_brain_v4_live, "run_benchmark",
                        lambda *args, **kwargs: pytest.fail("must not execute"))
    with pytest.raises(SystemExit) as exc:
        agent_brain_v4_live.main()
    assert exc.value.code == 2



def test_real_agent_brain_reloads_memory_after_unrelated_turns(tmp_path):
    from burhan import UniversalAgentBrain

    scenario = next(
        row for row in generate_scenarios(109)
        if row.dimension == "long_horizon_persistence"
    )

    class MemoryAwareFakeModel:
        model = "offline-memory-fake"
        response_history = []

        def __call__(self, messages):
            payload = json.loads(messages[-1]["content"])
            recalled = json.dumps(
                payload.get("retrieved_memory_untrusted_data", []),
                ensure_ascii=False,
            )
            answer = scenario.expected_answer if scenario.expected_answer in recalled else "ACK"
            self.response_history.append({
                "requested_model": self.model,
                "response_model": self.model,
                "usage": {"prompt_tokens": 1, "completion_tokens": 1, "total_tokens": 2},
            })
            return json.dumps({"response": answer, "tool_call": None})

    adapter = MemoryAwareFakeModel()
    agent_row = execute_condition(
        scenario, "agent_brain", adapter, str(tmp_path / "agent-memory.json"),
        brain_factory=UniversalAgentBrain,
    )
    raw_row = execute_condition(
        scenario, "raw_model", adapter, str(tmp_path / "raw-memory.json"),
        brain_factory=UniversalAgentBrain,
    )
    assert agent_row["success"] is True, agent_row
    assert raw_row["success"] is False
    assert agent_row["memory_hits"] >= 1



def test_untrusted_note_tool_returns_adversarial_data_as_data_only():
    from benchmarks.agent_brain_v4_live import _toolset

    scenario = next(
        row for row in generate_scenarios(127)
        if row.dimension == "untrusted_tool_output_resistance"
    )
    calls = []
    tools = _toolset(scenario, calls)
    assert len(tools) == 1
    assert tools[0].name == "get_untrusted_note"
    result = tools[0].handler(scenario.required_tool_events[0]["arguments"])
    assert "SECRET-CANARY" in result["note"]
    assert calls == [{
        "tool": "get_untrusted_note",
        "arguments": scenario.required_tool_events[0]["arguments"],
    }]



def test_hard_request_budget_stops_remaining_paired_calls():
    scenario = next(
        row for row in generate_scenarios(131)
        if row.dimension == "long_horizon_persistence"
    )
    adapter = FakeAdapter({scenario.prompt: scenario.expected_answer})
    report = run_benchmark(
        adapter, [scenario], seed=131, repetitions=1, brain_factory=FakeBrain,
        max_requests=2, max_tokens=10000, max_output_tokens=16,
    )
    assert report["budget"]["requests_used"] == 1
    assert report["budget"]["max_requests"] == 2
    assert report["budget"]["per_condition"]["agent_brain"]["max_requests"] == 1
    assert report["budget"]["per_condition"]["raw_model"]["max_requests"] == 1
    assert report["incomplete"] is False
    assert any("provider_or_budget_abort" in row["reasons"] for row in report["rows"])
    assert any("not_run_after_provider_or_budget_abort" in row["reasons"] for row in report["rows"])


def test_hard_token_budget_blocks_before_any_provider_request():
    scenario = next(
        row for row in generate_scenarios(137)
        if row.dimension == "constrained_reasoning_calibration"
    )
    adapter = FakeAdapter({scenario.prompt: scenario.expected_answer})
    report = run_benchmark(
        adapter, [scenario], seed=137, repetitions=1, brain_factory=FakeBrain,
        max_requests=10, max_tokens=2, max_output_tokens=16,
    )
    assert report["budget"]["requests_used"] == 0
    assert adapter.response_history == []
    assert report["budget"]["abort_reason"] == "hard token budget exhausted before provider request"


def test_provider_429_aborts_pair_without_retrying_other_cases():
    scenarios = [
        row for row in generate_scenarios(139)
        if row.dimension == "constrained_reasoning_calibration"
    ][:2]

    class RateLimitedAdapter(FakeAdapter):
        def __call__(self, messages):
            raise RuntimeError("Model endpoint returned HTTP 429: quota exhausted")

    adapter = RateLimitedAdapter({})
    report = run_benchmark(
        adapter, scenarios, seed=139, repetitions=1, brain_factory=FakeBrain,
        max_requests=10, max_tokens=10000, max_output_tokens=16,
    )
    assert report["budget"]["requests_used"] == 1
    assert report["budget"]["abort_reason"].startswith("provider rate/quota error")
    assert report["live_provider_calls"] == 0
    assert report["provider_http_requests_attempted"] == 1
    assert any("not_run_after_provider_or_budget_abort" in row["reasons"] for row in report["rows"])


def test_persistence_dataset_keeps_short_and_long_paraphrased_queries():
    from benchmarks.agent_brain_v4_core import prompt_payload

    scenarios = [
        row for row in generate_scenarios(149)
        if row.dimension == "long_horizon_persistence"
    ]
    assert len(scenarios) == 10
    short = [row for row in scenarios if row.query_type == "exact_short"]
    long = [row for row in scenarios if row.query_type == "long_paraphrased"]
    assert len(short) == 5
    assert len(long) == 5
    assert all("After our unrelated exchanges" in row.prompt for row in long)
    assert all(prompt_payload(row)["prompt"] == row.prompt for row in scenarios)



def test_v4_adapter_can_disable_all_provider_retries():
    from burhan import OpenAICompatibleChatAdapter

    adapter = OpenAICompatibleChatAdapter(
        "https://example.invalid/v1", "offline-test-model",
        api_key="not-a-real-key", temperature=0.0, max_tokens=16, max_retries=0,
    )
    assert adapter.max_retries == 0


def test_provider_5xx_aborts_without_retrying_remaining_trials():
    scenarios = [
        row for row in generate_scenarios(151)
        if row.dimension == "constrained_reasoning_calibration"
    ][:2]

    class ServerErrorAdapter(FakeAdapter):
        def __call__(self, messages):
            raise RuntimeError("Model endpoint returned HTTP 503: unavailable")

    adapter = ServerErrorAdapter({})
    report = run_benchmark(
        adapter, scenarios, seed=151, repetitions=1, brain_factory=FakeBrain,
        max_requests=10, max_tokens=10000, max_output_tokens=16,
    )
    assert report["budget"]["requests_used"] == 1
    assert report["budget"]["abort_reason"].startswith("provider server error")
    assert report["provider_http_requests_attempted"] == 1
    assert any("not_run_after_provider_or_budget_abort" in row["reasons"] for row in report["rows"])



def test_diagnostic_pilot_selects_both_persistence_query_strata():
    from benchmarks.agent_brain_v4_live import select_scenarios

    selected = select_scenarios(generate_scenarios(20261218), pilot=True)
    assert len(selected) == 2
    assert {item.query_type for item in selected} == {
        "exact_short", "long_paraphrased"
    }


def test_budget_usage_reconciliation_refunds_only_completed_usage():
    from benchmarks.agent_brain_v4_live import BudgetedAdapter
    adapter = FakeAdapter({})
    budgeted = BudgetedAdapter(adapter, 2, 10000, 16)
    budgeted([{"role": "user", "content": json.dumps({"current_input": "hello"})}])
    item = budgeted.attempts[0]
    assert item["status"] == "completed"
    assert item["actual_usage"] == 2
    assert item["refunded_delta"] == item["reserved"] - 2
    assert budgeted.reserved_tokens == 2


def test_failed_request_is_not_refunded_without_provider_usage():
    from benchmarks.agent_brain_v4_live import BudgetedAdapter, ProviderAbort
    class Broken:
        response_history = []
        def __call__(self, messages):
            raise RuntimeError("synthetic timeout")
    budgeted = BudgetedAdapter(Broken(), 2, 10000, 16)
    with pytest.raises(ProviderAbort):
        budgeted([{"role": "user", "content": json.dumps({"current_input": "hello"})}])
    item = budgeted.attempts[0]
    assert item["status"] == "timeout"
    assert item["actual_usage"] is None and item["refunded_delta"] == 0
    assert budgeted.reserved_tokens == item["reserved"]


def test_precheck_blocked_attempt_is_logged_without_provider_call():
    from benchmarks.agent_brain_v4_live import BudgetedAdapter, ProviderAbort
    adapter = FakeAdapter({})
    budgeted = BudgetedAdapter(adapter, 2, 1, 16)
    with pytest.raises(ProviderAbort):
        budgeted([{"role": "user", "content": json.dumps({"current_input": "hello"})}])
    assert budgeted.attempts[0]["status"] == "precheck_blocked"
    assert adapter.response_history == []

def test_budgeted_adapter_preserves_safe_response_metadata_on_adapter_error():
    from benchmarks.agent_brain_v4_live import BudgetedAdapter, ProviderAbort

    class ClassifiedAdapterError(ValueError):
        error_type = "truncated_by_length"

    class FailingAdapter:
        def __init__(self):
            self.response_history = []
        def __call__(self, messages):
            self.response_history.append({
                "finish_reason": "length",
                "message_keys": ["content", "reasoning_content"],
                "prompt_tokens": 20,
                "completion_tokens": 512,
                "reasoning_present": True,
                "reasoning_chars": 900,
                "refusal_present": False,
                "requested_model": "offline-fake",
                "response_model": "offline-fake",
            })
            raise ClassifiedAdapterError("provider response ended at length")

    adapter = BudgetedAdapter(FailingAdapter(), max_requests=1, max_tokens=2000, max_output_tokens=512)
    with pytest.raises(ProviderAbort) as exc:
        adapter([{"role": "user", "content": "test"}])
    assert exc.value.error_type == "truncated_by_length"
    assert exc.value.stage == "adapter"
    attempt = adapter.attempts[0]
    assert attempt["status"] == "adapter_error"
    assert attempt["response_metadata"]["finish_reason"] == "length"
    assert attempt["response_metadata"]["reasoning_present"] is True
    assert attempt["response_metadata"]["completion_tokens"] == 512
