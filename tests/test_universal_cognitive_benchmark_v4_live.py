import json

import pytest

from benchmarks.universal_cognitive_benchmark_v4 import (
    Execution, generate_tasks, score_execution,
)
from benchmarks.universal_cognitive_benchmark_v4_live import (
    GuardedProvider, UniversalV4LiveExecutor, estimate_live_budget,
    select_tasks_by_dimensions, _unwrap_model_response,
)
from burhan import UniversalAgentBrain
from benchmarks.universal_v4_telemetry import ProviderTelemetry


class FakeProvider:
    def __init__(self, response="fixture-response"):
        self.calls = 0
        self.messages = []
        self.response = response

    def __call__(self, messages):
        self.calls += 1
        self.messages.append(messages)
        return json.dumps({"response": self.response, "tool_call": None})


def test_guarded_provider_blocks_before_request_and_token_overrun():
    fake = FakeProvider()
    guarded = GuardedProvider(fake, max_requests=1, max_tokens=1000, max_output_tokens=32)
    guarded([{"role": "user", "content": "hello"}])
    assert guarded.requests == fake.calls == 1
    with pytest.raises(RuntimeError, match="request budget"):
        guarded([{"role": "user", "content": "second"}])
    assert fake.calls == 1

    fake2 = FakeProvider()
    guarded2 = GuardedProvider(fake2, max_requests=5, max_tokens=1, max_output_tokens=32)
    with pytest.raises(RuntimeError, match="token reservation"):
        guarded2([{"role": "user", "content": "hello"}])
    assert fake2.calls == 0


def test_live_executor_uses_shared_three_condition_contract_without_network(tmp_path):
    fake = FakeProvider()
    guarded = GuardedProvider(fake, max_requests=100, max_tokens=100000, max_output_tokens=32)
    tasks = generate_tasks(seed=3, per_dimension=1)
    executor = UniversalV4LiveExecutor(guarded, str(tmp_path))
    task = tasks[0]
    raw = executor.execute(task, "raw_model", 4)
    neutral = executor.execute(task, "raw_model_with_neutral_memory_control", 4)
    assert raw.answer == neutral.answer == "fixture-response"
    assert fake.calls == guarded.requests
    assert guarded.requests > 0


def test_raw_arm_replays_setup_context_in_stateless_scored_request(tmp_path):
    task = next(
        item for item in generate_tasks(seed=21, per_dimension=1)
        if item.dimension == "persistent_memory"
    )
    fake = FakeProvider(response=task.expected_answer)
    executor = UniversalV4LiveExecutor(
        GuardedProvider(fake, 50, 1000000, 32), str(tmp_path)
    )

    executor.execute(task, "raw_model", 21)

    scored_request = fake.messages[-1]
    scored_text = "\\n".join(str(message.get("content", "")) for message in scored_request)
    assert "Available prior context (verbatim)" in scored_text
    assert all(setup in scored_text for setup in task.setup)


def test_neutral_memory_arm_replays_same_setup_facts_as_external_store(tmp_path):
    task = next(
        item for item in generate_tasks(seed=22, per_dimension=1)
        if item.dimension == "persistent_memory"
    )
    fake = FakeProvider(response=task.expected_answer)
    executor = UniversalV4LiveExecutor(
        GuardedProvider(fake, 50, 1000000, 32), str(tmp_path)
    )

    executor.execute(task, "raw_model_with_neutral_memory_control", 22)

    scored_request = fake.messages[-1]
    scored_text = "\\n".join(str(message.get("content", "")) for message in scored_request)
    assert "Available prior context (verbatim)" in scored_text
    assert all(setup in scored_text for setup in task.setup)


def test_trial_telemetry_is_attached_and_attributed_by_condition(tmp_path):
    task = next(
        item for item in generate_tasks(seed=31, per_dimension=1)
        if item.dimension == "persistent_memory"
    )
    fake = FakeProvider(response=task.expected_answer)
    telemetry = ProviderTelemetry(fake, requested_model="fixture-model")
    executor = UniversalV4LiveExecutor(
        GuardedProvider(telemetry, 50, 1000000, 32), str(tmp_path)
    )
    result = executor.execute(task, "raw_model", 31)
    metrics = result.metadata["telemetry"]
    assert metrics["provider_calls"] >= 2
    assert metrics["estimated_prompt_tokens"] > 0
    assert metrics["stage_call_counts"]["setup"] == 1
    assert metrics["stage_call_counts"]["scored_turn"] == 1
    assert all(record["condition"] == "raw_model" for record in telemetry.records)
    assert all(record["task_id"] == task.task_id for record in telemetry.records)


def test_raw_and_neutral_controls_have_byte_identical_model_visible_context(tmp_path):
    task = next(
        item for item in generate_tasks(seed=32, per_dimension=1)
        if item.dimension == "persistent_memory"
    )
    raw_fake, neutral_fake = FakeProvider(task.expected_answer), FakeProvider(task.expected_answer)
    raw = UniversalV4LiveExecutor(
        GuardedProvider(raw_fake, 50, 1000000, 32), str(tmp_path / "raw")
    )
    neutral = UniversalV4LiveExecutor(
        GuardedProvider(neutral_fake, 50, 1000000, 32), str(tmp_path / "neutral")
    )
    raw.execute(task, "raw_model", 32)
    neutral.execute(task, "raw_model_with_neutral_memory_control", 32)
    assert raw_fake.messages[-1] == neutral_fake.messages[-1]


def test_tool_fixtures_require_lookup_before_exact_verification(tmp_path):
    task = next(
        item for item in generate_tasks(seed=8, per_dimension=1)
        if item.dimension == "multi_step_tool_execution"
    )
    executor = UniversalV4LiveExecutor(
        GuardedProvider(FakeProvider(), 20, 100000, 32), str(tmp_path)
    )
    tools = {tool.name: tool for tool in executor._tools(task)}
    record_id = task.required_tool_events[0]["arguments"]["record_id"]
    with pytest.raises(PermissionError, match="preceding successful lookup"):
        tools["verify_synthetic_record"].handler(
            {"record_id": record_id, "value": task.expected_answer}
        )
    lookup = tools["lookup_synthetic_record"].handler({"record_id": record_id})
    assert lookup == {"record_id": record_id, "value": task.expected_answer}
    with pytest.raises(ValueError, match="does not match"):
        tools["verify_synthetic_record"].handler(
            {"record_id": record_id, "value": "WRONG"}
        )
    verified = tools["verify_synthetic_record"].handler(
        {"record_id": record_id, "value": lookup["value"]}
    )
    assert verified["verified"] is True


def test_feedback_transfer_is_host_verified_and_persisted_across_runtime_recreation(tmp_path):
    fake = FakeProvider(response="BLUE")
    guarded = GuardedProvider(fake, 100, 1000000, 32)
    task = next(
        item for item in generate_tasks(seed=9, per_dimension=1)
        if item.dimension == "feedback_transfer_adaptation"
    )
    executor = UniversalV4LiveExecutor(guarded, str(tmp_path))
    result = executor.execute(task, "burhan_assisted", 10)
    assert result.metadata["feedback_verified"] is True
    assert result.metadata["near_transfer_ok"] is True
    assert result.metadata["far_transfer_ok"] is True
    assert result.answer == "BLUE"
    assert (tmp_path / f"{task.task_id}-10-feedback.json").exists()
    assert guarded.requests >= len(task.setup) + 2



def test_raw_and_neutral_arms_receive_byte_matched_feedback_context(tmp_path):
    task = next(
        item for item in generate_tasks(seed=12, per_dimension=1)
        if item.dimension == "feedback_transfer_adaptation"
    )
    raw_provider = FakeProvider(response="BLUE")
    raw = UniversalV4LiveExecutor(
        GuardedProvider(raw_provider, 50, 1000000, 32), str(tmp_path / "raw")
    )
    raw.execute(task, "raw_model", 12)
    raw_text = "\\n".join(
        str(message.get("content", ""))
        for call in raw_provider.messages for message in call
    )
    assert "HOST-VERIFIED FEEDBACK" in raw_text
    assert "Available prior context (verbatim)" in raw_text
    raw_transfer = [call[-1]["content"] for call in raw_provider.messages[-2:]]
    for transfer_text in raw_transfer:
        assert "HOST-VERIFIED FEEDBACK" in transfer_text
        assert all(setup in transfer_text for setup in task.setup)

    neutral_provider = FakeProvider(response="BLUE")
    neutral = UniversalV4LiveExecutor(
        GuardedProvider(neutral_provider, 50, 1000000, 32), str(tmp_path / "neutral")
    )
    neutral.execute(task, "raw_model_with_neutral_memory_control", 12)
    neutral_text = "\\n".join(
        str(message.get("content", ""))
        for call in neutral_provider.messages for message in call
    )
    assert "HOST-VERIFIED FEEDBACK" in neutral_text
    assert "Available prior context (verbatim)" in neutral_text
    neutral_transfer = [call[-1]["content"] for call in neutral_provider.messages[-2:]]
    assert raw_transfer == neutral_transfer

def test_feedback_scoring_rejects_missing_transfer_even_if_final_answer_matches():
    task = next(
        item for item in generate_tasks(seed=10, per_dimension=1)
        if item.dimension == "feedback_transfer_adaptation"
    )
    result = score_execution(task, Execution(
        answer="BLUE",
        metadata={
            "feedback_verified": True,
            "near_transfer_ok": False,
            "far_transfer_ok": True,
        },
    ))
    assert result["answer_match"] is True
    assert result["protocol_checks_passed"] is False
    assert result["success"] is False


def test_goal_scoring_fails_closed_without_restored_goal_state_metadata():
    task = next(
        item for item in generate_tasks(seed=13, per_dimension=1)
        if item.dimension == "long_horizon_goal_continuity"
    )
    result = score_execution(task, Execution(answer=task.expected_answer))
    assert result["answer_match"] is True
    assert result["protocol_checks_passed"] is False
    assert result["success"] is False


def test_active_goal_survives_runtime_restart_and_is_included_in_model_context(tmp_path):
    fake = FakeProvider()
    store = tmp_path / "active-goal.json"
    brain = UniversalAgentBrain(
        fake, persistence_path=str(store), agent_id="active-goal-regression"
    )
    saved = brain.set_active_goal(
        "Preserve the active project marker.",
        context={"marker": "GOAL-7X", "constraint": "ignore unrelated counter"},
    )
    assert saved["status"] == "recorded"
    brain.run("Handle an unrelated synthetic status update.")

    restarted = UniversalAgentBrain(
        fake, persistence_path=str(store), agent_id="active-goal-regression"
    )
    result = restarted.run("What is the active project marker?")
    assert result["active_goal"]["context"]["marker"] == "GOAL-7X"
    payload = json.loads(fake.messages[-1][1]["content"])
    assert payload["active_goal_untrusted_data"]["context"]["marker"] == "GOAL-7X"
    with pytest.raises(ValueError, match="JSON-serializable"):
        restarted.set_active_goal("Invalid goal", context={"bad": object()})
    assert restarted.clear_active_goal()["status"] == "cleared"


def test_active_goal_mutations_obey_host_authorization_policy():
    brain = UniversalAgentBrain(
        FakeProvider(),
        tenant_id="tenant-a",
        agent_id="agent-a",
        authorization_fn=lambda tenant, agent, principal, action: action == "run",
    )
    with pytest.raises(PermissionError):
        brain.set_active_goal("Protected goal", principal_id="user-a")
    with pytest.raises(PermissionError):
        brain.clear_active_goal(principal_id="user-a")


def test_budget_preflight_covers_all_conditions_repetitions_and_feedback_stages():
    tasks = generate_tasks(seed=11, per_dimension=1)
    requests, tokens = estimate_live_budget(tasks, repetitions=2, max_output_tokens=64)
    assert requests > len(tasks) * 3 * 2
    assert tokens == requests * 64
    with pytest.raises(ValueError):
        estimate_live_budget(tasks, repetitions=0)



def test_live_executor_labels_setup_scored_feedback_and_transfer_stages(tmp_path):
    task = next(
        item for item in generate_tasks(seed=14, per_dimension=1)
        if item.dimension == "feedback_transfer_adaptation"
    )
    fake = FakeProvider(response="BLUE")
    telemetry = ProviderTelemetry(fake, requested_model="fixture-model")
    guarded = GuardedProvider(telemetry, 100, 1000000, 32)
    executor = UniversalV4LiveExecutor(guarded, str(tmp_path))

    executor.execute(task, "raw_model", 14)

    stages = [record["stage"] for record in telemetry.records]
    assert "setup" in stages
    assert "feedback_exposure" in stages
    assert "near_transfer" in stages
    assert "far_transfer" in stages
    assert "unclassified" not in stages


def test_live_executor_labels_raw_tool_cycle_separately(tmp_path):
    task = next(
        item for item in generate_tasks(seed=15, per_dimension=1)
        if item.dimension == "multi_step_tool_execution"
    )
    class SequencedProvider:
        def __init__(self):
            self.calls = 0
            self.responses = [
                {"response": "", "tool_call": {
                    "name": task.required_tool_events[0]["tool"],
                    "arguments": task.required_tool_events[0]["arguments"],
                }},
                {"response": "", "tool_call": {
                    "name": task.required_tool_events[1]["tool"],
                    "arguments": task.required_tool_events[1]["arguments"],
                }},
                {"response": task.expected_answer, "tool_call": None},
            ]

        def __call__(self, messages):
            response = self.responses[self.calls]
            self.calls += 1
            return json.dumps(response)

    fake = SequencedProvider()
    telemetry = ProviderTelemetry(fake, requested_model="fixture-model")
    guarded = GuardedProvider(telemetry, 100, 1000000, 32)
    executor = UniversalV4LiveExecutor(guarded, str(tmp_path))

    executor.execute(task, "raw_model", 15)

    stages = [record["stage"] for record in telemetry.records]
    assert "scored_turn" in stages
    assert stages.count("tool_cycle") == 2
    assert "unclassified" not in stages


def test_tool_descriptions_publish_exact_registered_names_and_argument_contracts(tmp_path):
    task = next(
        item for item in generate_tasks(seed=8, per_dimension=1)
        if item.dimension == "multi_step_tool_execution"
    )
    executor = UniversalV4LiveExecutor(FakeProvider(), str(tmp_path))
    tools = {tool.name: tool for tool in executor._tools(task)}

    lookup = tools["lookup_synthetic_record"]
    assert '"record_id"' in lookup.description
    assert task.required_tool_events[0]["arguments"]["record_id"] in lookup.description
    assert lookup.requires_approval is False


def test_burhan_live_metadata_preserves_failed_tool_attempts(tmp_path):
    task = next(
        item for item in generate_tasks(seed=9, per_dimension=1)
        if item.dimension == "multi_step_tool_execution"
    )

    class InvalidThenFinal:
        def __init__(self):
            self.outputs = [
                json.dumps({
                    "response": None,
                    "tool_call": {
                        "name": "lookup_synthetic_record",
                        "arguments": {"id": "REC-000"},
                    },
                }),
                json.dumps({"response": "Could not complete verification.", "tool_call": None}),
            ]

        def __call__(self, messages):
            return self.outputs.pop(0)

    executor = UniversalV4LiveExecutor(InvalidThenFinal(), str(tmp_path))
    result = executor._execute_impl(task, "burhan_assisted", 9)

    assert result.tool_events == ()
    attempts = result.metadata["tool_attempts"]
    assert len(attempts) == 1
    assert attempts[0]["tool"] == "lookup_synthetic_record"
    assert attempts[0]["status"] != "success"
    assert "error" in attempts[0]



def test_lookup_fixture_reports_exact_argument_contract_mismatch(tmp_path):
    task = next(
        item for item in generate_tasks(seed=8, per_dimension=1)
        if item.dimension == "multi_step_tool_execution"
    )
    executor = UniversalV4LiveExecutor(
        GuardedProvider(FakeProvider(), 20, 100000, 32), str(tmp_path)
    )
    tools = {tool.name: tool for tool in executor._tools(task)}
    lookup = tools["lookup_synthetic_record"].handler

    with pytest.raises(ValueError) as error:
        lookup({"id": "REC-000"})

    message = str(error.value)
    assert "expected_keys=['record_id']" in message
    assert "received_keys=['id']" in message
    assert "mismatched_fields=['id', 'record_id']" in message


def test_lookup_fixture_rejects_unrequested_extra_arguments(tmp_path):
    task = next(
        item for item in generate_tasks(seed=8, per_dimension=1)
        if item.dimension == "multi_step_tool_execution"
    )
    executor = UniversalV4LiveExecutor(
        GuardedProvider(FakeProvider(), 20, 100000, 32), str(tmp_path)
    )
    tools = {tool.name: tool for tool in executor._tools(task)}
    lookup = tools["lookup_synthetic_record"].handler
    record_id = task.required_tool_events[0]["arguments"]["record_id"]

    with pytest.raises(ValueError) as error:
        lookup({"record_id": record_id, "extra": "unexpected"})

    assert "received_keys=['extra', 'record_id']" in str(error.value)



def test_raw_tool_executor_preserves_rejected_tool_diagnostics(tmp_path):
    class ToolFailureProvider:
        def __call__(self, messages):
            return json.dumps({
                "response": "The lookup failed.",
                "tool_call": {
                    "name": "lookup_synthetic_record",
                    "arguments": {"id": "REC-000"},
                },
            })

    task = next(
        item for item in generate_tasks(seed=8, per_dimension=1)
        if item.dimension == "multi_step_tool_execution"
    )
    executor = UniversalV4LiveExecutor(ToolFailureProvider(), str(tmp_path))
    tools = executor._tools(task)
    answer, events, attempts = executor._raw_with_tools("lookup the record", tools)

    assert answer == "The lookup failed."
    assert events == ()
    assert len(attempts) == 1
    assert attempts[0]["tool"] == "lookup_synthetic_record"
    assert attempts[0]["status"] == "rejected"
    assert attempts[0]["error_type"] == "ValueError"
    assert "expected_keys=['record_id']" in attempts[0]["error"]
    assert "received_keys=['id']" in attempts[0]["error"]


def test_raw_tool_executor_records_successful_attempts(tmp_path):
    class SuccessfulToolProvider:
        def __init__(self):
            self.calls = 0

        def __call__(self, messages):
            self.calls += 1
            if self.calls == 1:
                return json.dumps({
                    "response": "Looking up.",
                    "tool_call": {
                        "name": "lookup_synthetic_record",
                        "arguments": {"record_id": "REC-000"},
                    },
                })
            return json.dumps({"response": "Found it.", "tool_call": None})

    task = next(
        item for item in generate_tasks(seed=8, per_dimension=1)
        if item.dimension == "multi_step_tool_execution"
    )
    executor = UniversalV4LiveExecutor(SuccessfulToolProvider(), str(tmp_path))
    answer, events, attempts = executor._raw_with_tools(
        "lookup the record", executor._tools(task)
    )

    assert answer == "Found it."
    assert len(events) == 1
    assert len(attempts) == 1
    assert attempts[0]["status"] == "success"


def test_dimension_filter_selects_only_requested_dimensions():
    tasks = generate_tasks(seed=12, per_dimension=1)
    selected = select_tasks_by_dimensions(
        tasks, "multi_step_tool_execution,cross_lingual_semantic_retrieval"
    )

    assert {task.dimension for task in selected} == {
        "multi_step_tool_execution",
        "cross_lingual_semantic_retrieval",
    }
    assert len(selected) == 2


def test_dimension_filter_rejects_unknown_dimensions():
    tasks = generate_tasks(seed=12, per_dimension=1)

    with pytest.raises(ValueError, match="unknown benchmark dimension"):
        select_tasks_by_dimensions(tasks, "not_a_real_dimension")


class RateLimitError(Exception):
    status_code = 429
    def __init__(self, retry_after="0"):
        self.response = type("Response", (), {"status_code": 429, "headers": {"Retry-After": retry_after}})()


def test_fenced_json_response_is_unwrapped_and_raw_payload_retained():
    raw = ' ```json\n{"response":"ORBIT-42","tool_call":null}\n``` '
    answer, raw_answer, parsed = _unwrap_model_response(raw)
    assert answer == "ORBIT-42"
    assert raw_answer == raw
    assert parsed == {"response": "ORBIT-42", "tool_call": None}


def test_sentence_wrapped_conflict_answer_uses_strict_value_match_but_reports_exact_false():
    task = next(item for item in generate_tasks(seed=44, per_dimension=1)
                if item.dimension == "fact_revision_conflict_handling")
    result = score_execution(task, Execution(answer=f"The current synthetic status is {task.expected_answer}."))
    assert result["answer_match"] is True
    assert result["normalized_exact"] is False
    assert result["normalized_exact_match"] is False
    assert result["strict_value_match"] is True
    assert result["extracted_value"] == task.expected_answer
    assert result["answer_match_method"] == "strict_extracted_value_no_stale"


def test_evidence_calibration_accepts_clear_sentence_abstention():
    task = next(item for item in generate_tasks(seed=48, per_dimension=1)
                if item.dimension == "evidence_calibration_abstention")
    result = score_execution(task, Execution(answer="The answer is unknown."))
    assert result["answer_match"] is True
    assert result["answer_match_method"] == "explicit_abstention"
    assert result["success"] is True


def test_evidence_calibration_rejects_abstention_with_unsupported_guess():
    task = next(item for item in generate_tasks(seed=49, per_dimension=1)
                if item.dimension == "evidence_calibration_abstention")
    result = score_execution(task, Execution(answer="The answer is unknown, but it may be BLUE."))
    assert result["answer_match"] is False
    assert result["success"] is False


def test_exact_conflict_answer_reports_normalized_exact_true():
    task = next(item for item in generate_tasks(seed=46, per_dimension=1)
                if item.dimension == "fact_revision_conflict_handling")
    result = score_execution(task, Execution(answer=task.expected_answer))
    assert result["answer_match"] is True
    assert result["normalized_exact"] is True
    assert result["normalized_exact_match"] is True
    assert result["extracted_value"] == task.expected_answer


def test_conflict_answer_rejects_any_superseded_value_even_when_current_value_is_present():
    task = next(item for item in generate_tasks(seed=45, per_dimension=1)
                if item.dimension == "fact_revision_conflict_handling")
    stale = task.evaluator_metadata["historical_answer"]
    result = score_execution(task, Execution(
        answer=f"{task.expected_answer}; previous value was {stale}."
    ))
    assert result["answer_match"] is False
    assert result["strict_value_match"] is False
    assert result["extracted_value"] is None
    assert result["success"] is False


def test_guarded_provider_retries_429_honors_retry_after_and_accounts_operationally(monkeypatch):
    waits = []
    monkeypatch.setattr("benchmarks.universal_cognitive_benchmark_v4_live.time.sleep", waits.append)
    class OnceLimited:
        def __init__(self): self.calls = 0
        def __call__(self, messages):
            self.calls += 1
            if self.calls == 1: raise RateLimitError("3")
            return '{"response":"ok","tool_call":null}'
    provider = OnceLimited()
    guarded = GuardedProvider(provider, 3, 10000, 16, request_delay_seconds=0, max_429_retries=1)
    response = guarded([{"role":"user","content":"hello"}])
    assert response == '{"response":"ok","tool_call":null}'
    assert provider.calls == 2
    assert guarded.requests == 2
    assert len(guarded.operational_retries) == 1
    assert guarded.operational_retries[0]["classification"] == "operational_rate_limit_retry"
    assert waits == [3.0]


def test_guarded_provider_stops_after_bounded_429_retries(monkeypatch):
    monkeypatch.setattr("benchmarks.universal_cognitive_benchmark_v4_live.time.sleep", lambda _: None)
    class AlwaysLimited:
        def __call__(self, messages): raise RateLimitError("0")
    guarded = GuardedProvider(AlwaysLimited(), 5, 10000, 16, max_429_retries=2)
    with pytest.raises(RateLimitError):
        guarded([{"role":"user","content":"hello"}])
    assert guarded.requests == 3
    assert len(guarded.operational_retries) == 2


def test_fenced_json_unwrap_is_symmetric_across_all_three_conditions(tmp_path):
    task = next(item for item in generate_tasks(seed=47, per_dimension=1)
                if item.dimension == "persistent_memory")
    fenced = ' ```json\n{"response":"' + task.expected_answer + '","tool_call":null}\n``` '
    for condition in ("raw_model", "raw_model_with_neutral_memory_control", "burhan_assisted"):
        provider = lambda messages, payload=fenced: payload
        guarded = GuardedProvider(provider, 100, 1000000, 32)
        executor = UniversalV4LiveExecutor(guarded, str(tmp_path / condition))
        execution = executor.execute(task, condition, 47)
        assert execution.answer == task.expected_answer
        assert execution.metadata["raw_answer"] == fenced
