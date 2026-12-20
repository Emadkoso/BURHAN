import json
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from threading import Thread

import pytest

from burhan import AgentTool, OpenAICompatibleChatAdapter, UniversalAgentBrain
from burhan.fact_lifecycle import extract_fact_query


class ScriptedModel:
    def __init__(self, outputs):
        self.outputs = list(outputs)
        self.calls = []

    def __call__(self, messages):
        self.calls.append(messages)
        return self.outputs.pop(0)


def encoded(response, tool_call=None):
    return json.dumps({"response": response, "tool_call": tool_call})


def test_tool_loop_executes_allowlisted_tool_and_returns_result():
    model = ScriptedModel([
        encoded("Calculating.", {"name": "add", "arguments": {"a": 2, "b": 3}}),
        encoded("The result is 5."),
    ])
    brain = UniversalAgentBrain(model, tools=[
        AgentTool("add", "Add two numbers", lambda a: a["a"] + a["b"], False)
    ])
    result = brain.run("What is 2 plus 3?")
    assert result["response"] == "The result is 5."
    assert result["tool_events"][0]["result"] == 5
    assert result["tool_events"][0]["status"] == "success"
    assert result["model_calls"] == 2


def test_persistence_survives_runtime_restart(tmp_path):
    path = tmp_path / "agent-memory.json"
    first = UniversalAgentBrain(
        ScriptedModel([encoded("Remembered.")]), persistence_path=str(path),
        agent_id="persistent-agent",
    )
    first.run("The project codename is ORBIT-42.")
    second = UniversalAgentBrain(
        ScriptedModel([encoded("Found it.")]), persistence_path=str(path),
        agent_id="persistent-agent",
    )
    result = second.run("What is the project codename ORBIT-42?")
    assert result["memory_hits"] >= 1
    assert any("ORBIT-42" in json.dumps(item) for item in result["memory_recall"])


def test_unknown_tool_is_rejected_without_execution():
    model = ScriptedModel([
        encoded("Trying.", {"name": "unknown", "arguments": {}}),
        encoded("Rejected."),
    ])
    result = UniversalAgentBrain(model).run("Do a thing")
    assert result["tool_events"][0]["status"] == "rejected"
    assert result["tool_events"][0]["error"] == "unknown_tool"


def test_tool_requires_approval_by_default():
    called = []
    model = ScriptedModel([encoded("Need approval.", {
        "name": "send", "arguments": {"message": "hello"}
    })])
    brain = UniversalAgentBrain(model, tools=[
        AgentTool("send", "Send a message", lambda args: called.append(args))
    ])
    result = brain.run("Send hello")
    assert result["tool_events"][0]["status"] == "approval_required"
    assert result["tool_events"][0]["approval_id"]
    assert called == []


def test_approval_executes_once():
    calls = []
    model = ScriptedModel([encoded("Awaiting.", {
        "name": "write", "arguments": {"text": "approved"}
    })])
    brain = UniversalAgentBrain(model, tools=[
        AgentTool("write", "Write a note", lambda args: calls.append(args["text"]) or {"ok": True})
    ])
    event = brain.run("Write a note")["tool_events"][0]
    outcome = brain.approve_tool_call(event["approval_id"])
    assert outcome["status"] == "success"
    assert calls == ["approved"]
    with pytest.raises(ValueError):
        brain.approve_tool_call(event["approval_id"])
    assert calls == ["approved"]


def test_pending_approval_survives_restart(tmp_path):
    path = tmp_path / "agent-memory.json"
    calls = []
    tools = [AgentTool("publish", "Publish", lambda args: calls.append(args["item"]) or "done")]
    first = UniversalAgentBrain(
        ScriptedModel([encoded("Awaiting.", {"name": "publish", "arguments": {"item": "draft"}})]),
        persistence_path=str(path), tools=tools, agent_id="agent-a",
    )
    approval_id = first.run("Publish draft")["tool_events"][0]["approval_id"]
    second = UniversalAgentBrain(
        ScriptedModel([]), persistence_path=str(path), tools=tools, agent_id="agent-a"
    )
    assert second.approve_tool_call(approval_id)["status"] == "success"
    assert calls == ["draft"]


def test_rejection_never_invokes_tool():
    calls = []
    model = ScriptedModel([encoded("Awaiting.", {
        "name": "send", "arguments": {"message": "hello"}
    })])
    brain = UniversalAgentBrain(model, tools=[
        AgentTool("send", "Send", lambda args: calls.append(args))
    ])
    approval_id = brain.run("Send hello")["tool_events"][0]["approval_id"]
    assert brain.reject_tool_call(approval_id, "not authorized")["status"] == "rejected"
    assert calls == []
    with pytest.raises(ValueError):
        brain.approve_tool_call(approval_id)


def test_duplicate_tool_names_are_rejected():
    tool = AgentTool("same", "A", lambda args: None)
    with pytest.raises(ValueError):
        UniversalAgentBrain(ScriptedModel([]), tools=[tool, tool])


def test_plain_text_model_response_is_supported():
    result = UniversalAgentBrain(ScriptedModel(["Plain answer."])).run("Hi")
    assert result["response"] == "Plain answer."
    assert result["model_calls"] == 1


def test_openai_compatible_adapter_contract():
    captured = {}

    class Handler(BaseHTTPRequestHandler):
        def do_POST(self):
            captured["path"] = self.path
            captured["auth"] = self.headers.get("Authorization")
            size = int(self.headers.get("Content-Length", "0"))
            captured["body"] = json.loads(self.rfile.read(size))
            body = json.dumps({"choices": [{"message": {"content": "stub"}}]}).encode()
            self.send_response(200)
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def log_message(self, *args):
            pass

    server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    thread = Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        adapter = OpenAICompatibleChatAdapter(
            "http://127.0.0.1:%d/v1" % server.server_port, "stub-model", "test-secret"
        )
        assert adapter([{"role": "user", "content": "hello"}]) == "stub"
    finally:
        server.shutdown()
        thread.join(timeout=2)
        server.server_close()
    assert captured["path"] == "/v1/chat/completions"
    assert captured["auth"] == "Bearer test-secret"
    assert captured["body"]["model"] == "stub-model"




def test_openai_compatible_adapter_normalizes_native_tool_calls_without_content(monkeypatch):
    class Response:
        def __enter__(self): return self
        def __exit__(self, *args): return False
        def read(self, size=-1):
            return json.dumps({"model": "provider-model", "choices": [{
                "message": {"content": None, "tool_calls": [{
                    "id": "call-1", "type": "function",
                    "function": {"name": "lookup_status", "arguments": '{"key": "value"}'},
                }]}
            }]}).encode()

    monkeypatch.setattr("urllib.request.urlopen", lambda *args, **kwargs: Response())
    adapter = OpenAICompatibleChatAdapter("http://localhost/v1", "requested-model")
    raw = adapter([{"role": "user", "content": "lookup"}])
    parsed = UniversalAgentBrain._decode(raw)
    assert parsed["tool_call"]["name"] == "lookup_status"
    assert parsed["tool_call"]["arguments"] == {"key": "value"}
    assert adapter.response_history[-1]["response_model"] == "provider-model"


def test_openai_compatible_adapter_normalizes_legacy_function_call(monkeypatch):
    class Response:
        def __enter__(self): return self
        def __exit__(self, *args): return False
        def read(self, size=-1):
            return json.dumps({"choices": [{
                "message": {"content": None, "function_call": {
                    "name": "lookup_status", "arguments": '{"key": "value"}',
                }}
            }]}).encode()

    monkeypatch.setattr("urllib.request.urlopen", lambda *args, **kwargs: Response())
    adapter = OpenAICompatibleChatAdapter("http://localhost/v1", "requested-model")
    parsed = UniversalAgentBrain._decode(adapter([{"role": "user", "content": "lookup"}]))
    assert parsed["tool_call"]["arguments"] == {"key": "value"}

def test_adapter_rejects_invalid_response_schema(monkeypatch):
    class Response:
        def __enter__(self): return self
        def __exit__(self, *args): return False
        def read(self, size=-1): return b'{"unexpected": true}'

    monkeypatch.setattr("urllib.request.urlopen", lambda *args, **kwargs: Response())
    with pytest.raises(ValueError, match="schema"):
        OpenAICompatibleChatAdapter("http://localhost/v1", "stub")(
            [{"role": "user", "content": "hello"}]
        )



def test_input_budget_is_enforced():
    brain = UniversalAgentBrain(
        ScriptedModel([]), max_input_chars=8
    )
    with pytest.raises(ValueError, match="max_input_chars"):
        brain.run("this input is too long")


def test_model_response_budget_is_enforced():
    brain = UniversalAgentBrain(
        ScriptedModel(["x" * 30]), max_model_response_chars=20
    )
    with pytest.raises(ValueError, match="max_model_response_chars"):
        brain.run("hello")


def test_tool_argument_budget_is_enforced():
    model = ScriptedModel([
        encoded("No.", {"name": "store", "arguments": {"payload": "x" * 500}}),
        encoded("The oversized request was blocked."),
    ])
    brain = UniversalAgentBrain(
        model, max_tool_argument_chars=128,
        tools=[AgentTool("store", "Store", lambda args: "should not run", False)],
    )
    result = brain.run("store")
    assert result["tool_events"][0]["error"] == "tool_arguments_too_large"


def test_tool_output_is_bounded_before_it_enters_memory():
    model = ScriptedModel([encoded("Done.", {
        "name": "read", "arguments": {}
    }), encoded("Received bounded output.")])
    brain = UniversalAgentBrain(
        model, max_tool_result_chars=128,
        tools=[AgentTool("read", "Read data", lambda args: "z" * 1000, False)],
    )
    result = brain.run("read")
    bounded = result["tool_events"][0]["result"]
    assert bounded["truncated"] is True
    assert bounded["original_chars"] > 128
    assert len(bounded["preview"]) == 128


def test_approval_expires_and_cannot_execute():
    calls = []
    model = ScriptedModel([encoded("Awaiting.", {
        "name": "send", "arguments": {}
    })])
    brain = UniversalAgentBrain(
        model, approval_ttl_seconds=1,
        tools=[AgentTool("send", "Send", lambda args: calls.append(True))],
    )
    approval_id = brain.run("send")["tool_events"][0]["approval_id"]
    brain._pending_actions[approval_id]["requested_at"] = time.time() - 10
    with pytest.raises(ValueError, match="expired"):
        brain.approve_tool_call(approval_id)
    assert brain._pending_actions[approval_id]["status"] == "expired"
    assert calls == []


def test_tool_version_change_invalidates_pending_approval(tmp_path):
    path = tmp_path / "agent-memory.json"
    first = UniversalAgentBrain(
        ScriptedModel([encoded("Awaiting.", {
            "name": "publish", "arguments": {"item": "draft"}
        })]),
        persistence_path=str(path),
        tools=[AgentTool("publish", "Publish", lambda args: "v1", version="1")],
        agent_id="versioned-agent",
    )
    approval_id = first.run("publish draft")["tool_events"][0]["approval_id"]
    second = UniversalAgentBrain(
        ScriptedModel([]), persistence_path=str(path),
        tools=[AgentTool("publish", "Publish", lambda args: "v2", version="2")],
        agent_id="versioned-agent",
    )
    with pytest.raises(ValueError, match="version changed"):
        second.approve_tool_call(approval_id)


def test_pending_approval_limit_is_enforced():
    model = ScriptedModel([
        encoded("Awaiting.", {"name": "queue", "arguments": {"n": 1}}),
        encoded("The approval queue is full."),
    ])
    brain = UniversalAgentBrain(
        model, max_pending_approvals=1,
        tools=[AgentTool("queue", "Queue", lambda args: None)],
    )
    brain._pending_actions["existing"] = {
        "status": "pending", "requested_at": time.time()
    }
    result = brain.run("queue")
    assert result["tool_events"][0]["error"] == "pending_approval_limit_reached"


def test_requires_approval_must_be_boolean():
    with pytest.raises(TypeError, match="bool"):
        AgentTool("x", "X", lambda args: None, requires_approval="false")


def test_adapter_response_byte_budget_is_enforced(monkeypatch):
    class Response:
        def __enter__(self): return self
        def __exit__(self, *args): return False
        def read(self, size=-1): return b"x" * (size + 1)

    monkeypatch.setattr("urllib.request.urlopen", lambda *args, **kwargs: Response())
    adapter = OpenAICompatibleChatAdapter(
        "http://localhost/v1", "stub", max_response_bytes=1024
    )
    with pytest.raises(ValueError, match="max_response_bytes"):
        adapter([{"role": "user", "content": "hello"}])



def test_tool_argument_budget_is_independent_from_result_budget():
    model = ScriptedModel([
        encoded("Running.", {"name": "store", "arguments": {"payload": "x" * 500}}),
        encoded("Stored."),
    ])
    brain = UniversalAgentBrain(
        model, max_tool_result_chars=128, max_tool_argument_chars=1024,
        tools=[AgentTool("store", "Store", lambda args: "ok", False)],
    )
    result = brain.run("store")
    assert result["tool_events"][0]["status"] == "success"
    assert result["tool_events"][0]["result"] == "ok"


def test_tool_argument_budget_can_be_configured_separately():
    brain = UniversalAgentBrain(
        ScriptedModel([]), max_tool_result_chars=4096, max_tool_argument_chars=256,
    )
    assert brain.max_tool_result_chars == 4096
    assert brain.max_tool_argument_chars == 256



def test_concurrent_runs_on_one_instance_are_serialized(tmp_path):
    from concurrent.futures import ThreadPoolExecutor

    path = tmp_path / "concurrent-memory.json"

    class ConcurrentModel:
        def __call__(self, messages):
            time.sleep(0.005)
            return encoded("ok")

    brain = UniversalAgentBrain(
        ConcurrentModel(), persistence_path=str(path), agent_id="concurrent-agent"
    )
    with ThreadPoolExecutor(max_workers=8) as pool:
        results = list(pool.map(brain.run, ["request-%d" % i for i in range(8)]))

    turn_ids = [item["turn_id"] for item in results]
    assert len(set(turn_ids)) == 8
    assert {int(turn_id.rsplit(":", 1)[1]) for turn_id in turn_ids} == set(range(1, 9))

    restored = UniversalAgentBrain(
        ScriptedModel([]), persistence_path=str(path), agent_id="concurrent-agent"
    )
    assert len([
        node for node in restored.memory.knowledge_nodes.values()
        if node.node_type == "ConversationTurn"
    ]) == 8


def test_tenant_namespaces_isolate_memory_and_require_stable_agent_id(tmp_path):
    base = tmp_path / "brain.json"
    with pytest.raises(ValueError, match="stable agent_id"):
        UniversalAgentBrain(ScriptedModel([]), persistence_path=str(base), tenant_id="tenant-a")
    first = UniversalAgentBrain(
        ScriptedModel([encoded("stored")]), persistence_path=str(base),
        tenant_id="tenant-a", agent_id="shared-agent",
    )
    first.run("confidential marker ALPHA-991")
    second = UniversalAgentBrain(
        ScriptedModel([encoded("answer")]), persistence_path=str(base),
        tenant_id="tenant-b", agent_id="shared-agent",
    )
    result = second.run("an unrelated question")
    assert "ALPHA-991" not in json.dumps(second.memory.to_dict())
    assert first.persistence_path != second.persistence_path


def test_separate_brain_instances_share_file_without_lost_updates(tmp_path):
    from concurrent.futures import ThreadPoolExecutor

    path = tmp_path / "shared.json"

    class Model:
        def __call__(self, messages):
            return encoded("ok")

    brains = [
        UniversalAgentBrain(Model(), persistence_path=str(path), agent_id="shared")
        for _ in range(4)
    ]
    with ThreadPoolExecutor(max_workers=4) as pool:
        list(pool.map(lambda pair: pair[0].run(pair[1]), zip(
            brains, ["request one", "request two", "request three", "request four"]
        )))
    restored = UniversalAgentBrain(ScriptedModel([]), persistence_path=str(path), agent_id="shared")
    records = [
        node for node in restored.memory.knowledge_nodes.values()
        if node.node_type == "ConversationTurn"
    ]
    assert len(records) == 4


def test_semantic_retrieval_uses_optional_embedding_callback():
    brain = UniversalAgentBrain(
        ScriptedModel([]),
        embedding_fn=lambda text: [1.0, 0.0] if ("car" in text or "automobile" in text)
        else [0.0, 1.0],
    )
    brain.memory.observe(
        "vehicle-fact", {"description": "car"}, source="user_input",
        evidence_level="user_reported", confidence=0.95, node_type="UserFact",
    )
    recalled = brain._recall("automobile")
    assert any(item.get("id") == "vehicle-fact" for item in recalled)


def test_rate_limit_is_enforced_and_persisted(tmp_path):
    path = tmp_path / "rate.json"
    brain = UniversalAgentBrain(
        ScriptedModel([encoded("one")]), persistence_path=str(path),
        max_requests_per_minute=1,
    )
    brain.run("first request")
    restored = UniversalAgentBrain(
        ScriptedModel([encoded("two")]), persistence_path=str(path),
        max_requests_per_minute=1,
    )
    with pytest.raises(RuntimeError, match="rate limit"):
        restored.run("second request")


def test_estimated_token_budget_blocks_before_model_call():
    model = ScriptedModel([encoded("should not run")])
    brain = UniversalAgentBrain(model, max_estimated_tokens_per_run=1)
    result = brain.run("a prompt larger than one estimated token")
    assert result["tool_events"][0]["reason"] == "estimated_token_budget_exceeded"
    assert model.calls == []


def test_estimated_daily_cost_budget_blocks_before_model_call():
    model = ScriptedModel([encoded("should not run")])
    brain = UniversalAgentBrain(
        model, max_daily_cost_usd=0.000001,
        input_cost_per_1k_tokens=1.0, output_cost_per_1k_tokens=1.0,
    )
    result = brain.run("estimate cost")
    assert result["tool_events"][0]["reason"] == "estimated_daily_cost_budget_exceeded"
    assert model.calls == []


def test_approval_resumes_suspended_model_turn():
    model = ScriptedModel([
        encoded("I need approval.", {"name": "lookup", "arguments": {"key": "x"}}),
        encoded("The approved lookup returned the answer."),
    ])
    brain = UniversalAgentBrain(
        model, tools=[AgentTool("lookup", "Lookup", lambda args: {"value": 42})]
    )
    approval_id = brain.run("look up x")["tool_events"][0]["approval_id"]
    outcome = brain.approve_tool_call(approval_id)
    assert outcome["status"] == "success"
    assert outcome["continuation_status"] == "completed"
    assert outcome["resumed_response"] == "The approved lookup returned the answer."
    assert len(model.calls) == 2


def test_host_authorization_callback_protects_agent_operations():
    model = ScriptedModel([encoded("ok")])
    brain = UniversalAgentBrain(
        model, tenant_id="tenant-1", agent_id="agent-1",
        authorization_fn=lambda tenant, agent, principal, action:
            tenant == "tenant-1" and agent == "agent-1"
            and principal == "trusted-user" and action in {"run", "approve", "reject"},
    )
    with pytest.raises(PermissionError, match="principal_id"):
        brain.run("denied")
    with pytest.raises(PermissionError, match="not authorized"):
        brain.run("denied", principal_id="other-user")
    assert brain.run("allowed", principal_id="trusted-user")["response"] == "ok"
    assert len(model.calls) == 1


def test_approval_continuation_respects_daily_cost_budget():
    model = ScriptedModel([
        encoded("Awaiting.", {"name": "lookup", "arguments": {"key": "x"}}),
        encoded("Continuation should be blocked."),
    ])
    brain = UniversalAgentBrain(
        model, max_daily_cost_usd=0.006,
        output_cost_per_1k_tokens=0.001,
        tools=[AgentTool("lookup", "Lookup", lambda args: {"value": 42})],
    )
    approval_id = brain.run("lookup x")["tool_events"][0]["approval_id"]
    outcome = brain.approve_tool_call(approval_id)
    assert outcome["continuation_status"] == "daily_cost_budget_exceeded"
    assert len(model.calls) == 1


def test_user_scoped_namespaces_isolate_users_within_one_tenant(tmp_path):
    base = tmp_path / "shared-agent.json"
    owner = UniversalAgentBrain(
        ScriptedModel([encoded("stored")]), persistence_path=str(base),
        tenant_id="tenant-a", agent_id="shared-agent", user_id="user-a",
    )
    owner.run("private memory marker USER-A-PRIVATE")
    other = UniversalAgentBrain(
        ScriptedModel([encoded("answer")]), persistence_path=str(base),
        tenant_id="tenant-a", agent_id="shared-agent", user_id="user-b",
    )
    other.run("unrelated query")
    assert "USER-A-PRIVATE" not in json.dumps(other.memory.to_dict())
    assert owner.persistence_path != other.persistence_path



def test_turn_sequence_survives_bounded_memory_and_restart(tmp_path):
    path = tmp_path / "bounded-agent-memory.json"
    first = UniversalAgentBrain(
        ScriptedModel([encoded("one"), encoded("two")]),
        persistence_path=str(path),
        agent_id="bounded-agent",
    )
    first.memory.memory_limit = 1
    first_result = first.run("first request")
    second_result = first.run("second request")

    restored = UniversalAgentBrain(
        ScriptedModel([encoded("three")]),
        persistence_path=str(path),
        agent_id="bounded-agent",
    )
    third_result = restored.run("third request")

    assert [first_result["turn_id"], second_result["turn_id"], third_result["turn_id"]] == [
        "bounded-agent:1", "bounded-agent:2", "bounded-agent:3"
    ]
    assert restored.memory.working_memory["agent_turn_sequence"] == 3
    assert restored.memory.memory_limit == 1



def test_approval_history_is_bounded_without_replaying_old_requests():
    calls = []
    outputs = []
    for index in range(3):
        outputs.append(encoded("Awaiting approval.", {
            "name": "record", "arguments": {"value": index}
        }))
        outputs.append(encoded("Approved operation recorded."))

    brain = UniversalAgentBrain(
        ScriptedModel(outputs),
        max_pending_approvals=1,
        max_approval_history=2,
        tools=[AgentTool(
            "record", "Record a value",
            lambda args: calls.append(args["value"]) or {"recorded": True},
        )],
    )
    approval_ids = []
    for index in range(3):
        event = brain.run("record value %d" % index)["tool_events"][0]
        assert event["status"] == "approval_required"
        approval_ids.append(event["approval_id"])
        assert brain.approve_tool_call(event["approval_id"])["status"] == "success"
        assert len(brain._pending_actions) <= 2

    assert calls == [0, 1, 2]
    assert approval_ids[0] not in brain._pending_actions
    with pytest.raises(KeyError, match="unknown approval"):
        brain.approve_tool_call(approval_ids[0])
    assert calls == [0, 1, 2]


def test_approval_history_cap_must_cover_pending_limit():
    with pytest.raises(ValueError, match="at least max_pending_approvals"):
        UniversalAgentBrain(
            ScriptedModel([]),
            max_pending_approvals=3,
            max_approval_history=2,
        )


def test_approval_history_limit_blocks_when_only_active_records_remain():
    model = ScriptedModel([
        encoded("Need approval.", {"name": "record", "arguments": {"value": 1}}),
        encoded("The approval history is full; no operation was queued."),
    ])
    brain = UniversalAgentBrain(
        model,
        max_pending_approvals=2,
        max_approval_history=2,
        tools=[AgentTool("record", "Record", lambda args: True)],
    )
    brain._pending_actions = {
        "pending-1": {"status": "pending", "requested_at": time.time()},
        "executing-1": {"status": "executing", "requested_at": time.time()},
    }
    result = brain.run("record")
    assert result["tool_events"][0]["error"] == "approval_history_limit_reached"
    assert len(brain._pending_actions) == 2


def test_host_verified_feedback_is_persisted_and_recalled_after_restart(tmp_path):
    path = tmp_path / "verified-feedback.json"
    feedback = {
        "domain": "cooling",
        "failed_action": "replace_fan",
        "recommended_action": "inspect_coolant_level",
        "evidence": "coolant level measured below the verified operating range",
        "outcome": "fan replacement did not reduce temperature",
        "context": "case-104",
    }
    verifier_calls = []

    def host_verifier(candidate):
        verifier_calls.append(candidate)
        return candidate["evidence"].startswith("coolant level measured")

    first = UniversalAgentBrain(
        ScriptedModel([]), persistence_path=str(path), agent_id="feedback-agent"
    )
    saved = first.record_verified_feedback(feedback, host_verifier)
    assert saved["status"] == "recorded"
    assert saved["verified"] is True
    assert len(verifier_calls) == 1

    second_model = ScriptedModel([encoded("Retrieved verified lesson.")])
    second = UniversalAgentBrain(
        second_model, persistence_path=str(path), agent_id="feedback-agent"
    )
    result = second.run("cooling coolant level fan replacement diagnosis")
    assert result["memory_hits"] >= 1
    sent = json.loads(second_model.calls[0][-1]["content"])
    lessons = [
        item for item in sent["retrieved_memory_untrusted_data"]
        if item.get("properties", {}).get("lesson_status") == "verified"
    ]
    assert lessons
    assert lessons[0]["properties"]["recommended_action"] == "inspect_coolant_level"
    assert lessons[0]["properties"]["verification_method"] == "host_callback"


def test_unverified_feedback_is_rejected_and_not_persisted():
    brain = UniversalAgentBrain(ScriptedModel([]))
    feedback = {
        "domain": "power",
        "failed_action": "replace_power_supply",
        "recommended_action": "test_fuse_continuity",
        "evidence": "fuse was open",
        "outcome": "replacement did not restore circuit",
    }
    with pytest.raises(PermissionError, match="not verified"):
        brain.record_verified_feedback(feedback, lambda candidate: False)
    assert not any(
        node.node_type == "VerifiedLesson"
        for node in brain.memory.knowledge_nodes.values()
    )


def test_feedback_verifier_must_return_exact_true():
    brain = UniversalAgentBrain(ScriptedModel([]))
    feedback = {
        "domain": "power",
        "failed_action": "replace_power_supply",
        "recommended_action": "test_fuse_continuity",
        "evidence": "fuse was open",
        "outcome": "replacement did not restore circuit",
    }
    with pytest.raises(PermissionError, match="not verified"):
        brain.record_verified_feedback(feedback, lambda candidate: 1)


def test_verified_feedback_is_idempotent(tmp_path):
    path = tmp_path / "idempotent-feedback.json"
    brain = UniversalAgentBrain(
        ScriptedModel([]), persistence_path=str(path), agent_id="idempotent-agent"
    )
    feedback = {
        "domain": "network",
        "failed_action": "reinstall_router",
        "recommended_action": "verify_dns_configuration",
        "evidence": "resolver unreachable on direct probe",
        "outcome": "router reinstall did not restore name resolution",
    }
    verifier = lambda candidate: True
    first = brain.record_verified_feedback(feedback, verifier)
    second = brain.record_verified_feedback(feedback, verifier)
    assert first["status"] == "recorded"
    assert second["status"] == "already_recorded"
    assert sum(
        1 for node in brain.memory.knowledge_nodes.values()
        if node.node_type == "VerifiedLesson"
    ) == 1


def test_feedback_recording_obeys_host_authorization():
    brain = UniversalAgentBrain(
        ScriptedModel([]), tenant_id="tenant-1", agent_id="agent-1",
        authorization_fn=lambda tenant, agent, principal, action:
            principal == "trusted" and action == "record_feedback",
    )
    feedback = {
        "domain": "storage",
        "failed_action": "reformat_disk",
        "recommended_action": "check_mount_permissions",
        "evidence": "mount owner mismatch",
        "outcome": "format did not fix access",
    }
    with pytest.raises(PermissionError):
        brain.record_verified_feedback(feedback, lambda candidate: True)
    assert brain.record_verified_feedback(
        feedback, lambda candidate: True, principal_id="trusted"
    )["status"] == "recorded"


def test_arabic_retrieval_normalization_handles_diacritics_hamza_and_article():
    normalize = UniversalAgentBrain._normalize_retrieval_text
    tokens = UniversalAgentBrain._tokens
    assert normalize("إِسْمُ القِطَّة") == normalize("اسم القطة")
    assert "قطة" in tokens("القطة")
    assert "قطة" in tokens("قطة")


def test_recall_does_not_return_same_observation_as_node_and_episode():
    brain = UniversalAgentBrain(ScriptedModel([]))
    brain.memory.observe(
        "user-fact:cat-name", {"text": "اسم قطتي مشمش"},
        source="user_input", evidence_level="user_reported",
        confidence=0.95, node_type="UserFact",
    )
    recalled = brain._recall("اسم قطتي")
    matching = [
        item for item in recalled
        if "مشمش" in json.dumps(item, ensure_ascii=False)
    ]
    assert len(matching) == 1
    assert matching[0]["kind"] == "knowledge"


def test_current_user_turn_is_not_recalled_into_its_own_context():
    model = ScriptedModel([encoded("No matching prior memory.")])
    brain = UniversalAgentBrain(model)
    result = brain.run("What is the name of my pet?")
    sent = json.loads(model.calls[0][-1]["content"])
    assert sent["retrieved_memory_untrusted_data"] == []
    assert result["memory_hits"] == 0


def test_replaced_fact_is_marked_superseded_in_temporal_history():
    brain = UniversalAgentBrain(ScriptedModel([]))
    brain.memory.observe(
        "user-fact:pet-name", {"pet_name": "Mishmish"},
        source="user_input", confidence=0.9, node_type="UserFact",
    )
    brain.memory.observe(
        "user-fact:pet-name", {"pet_name": "Lulu"},
        source="user_input", confidence=0.9, node_type="UserFact",
    )
    history = brain.memory.temporal_memory[-1]
    assert history["status"] == "superseded_history"
    assert history["changed"]["pet_name"]["before"] == "Mishmish"
    assert history["changed"]["pet_name"]["after"] == "Lulu"
    assert history["changed"]["pet_name"]["superseded"] is True


def test_embedding_cache_is_persisted_and_reused_without_reencoding():
    calls = []
    def encoder(text):
        calls.append(text)
        return [1.0, 0.0, 0.0]
    brain = UniversalAgentBrain(ScriptedModel([]), embedding_fn=encoder)
    brain.memory.observe("fact-1", {"text": "the cat is named Mishmish"}, source="user_input")
    brain._recall("cat name")
    initial_calls = len(calls)
    brain._recall("cat name")
    assert len(calls) == initial_calls
    assert brain.memory.working_memory["semantic_embeddings"]



def test_cross_encoder_reranker_can_accept_and_abstain_from_memory_candidates():
    accepted = UniversalAgentBrain(
        ScriptedModel([encoded("Found it.")]),
        reranker_fn=lambda query, passage: 3.0,
        reranker_threshold=0.0,
    )
    accepted.memory.observe(
        "pet-fact", {"statement": "The user's cat is named Mishmish."},
        source="user_input", evidence_level="user_reported",
        confidence=0.95, node_type="UserFact",
    )
    hits = accepted._recall("What is the pet's name?")
    assert hits and hits[0]["id"] == "pet-fact"

    abstaining = UniversalAgentBrain(
        ScriptedModel([encoded("I do not know.")]),
        reranker_fn=lambda query, passage: -3.0,
        reranker_threshold=0.0,
    )
    abstaining.memory.observe(
        "pet-fact", {"statement": "The user's cat is named Mishmish."},
        source="user_input", evidence_level="user_reported",
        confidence=0.95, node_type="UserFact",
    )
    assert abstaining._recall("What is the user's home address?") == []


def test_cross_encoder_reranker_diagnostics_report_raw_score_and_gate():
    brain = UniversalAgentBrain(
        ScriptedModel([encoded("Found it.")]),
        reranker_fn=lambda query, passage: 2.0,
        reranker_threshold=0.0,
    )
    brain.memory.observe(
        "project-fact", {"statement": "The project is called SENTIENCE."},
        source="user_input", evidence_level="user_reported",
        confidence=0.95, node_type="UserFact",
    )
    details = []
    assert brain._recall("What is the project called?", diagnostics=details)
    assert details[0]["reranker_score"] == 2.0
    assert details[0]["accepted"] is True


def test_answerability_policy_receives_evidence_and_temporal_features_and_can_abstain():
    observed = []
    brain = UniversalAgentBrain(
        ScriptedModel([]),
        reranker_fn=lambda query, passage: 2.0 if "Lulu" in passage else 1.0,
        answerability_fn=lambda query, features: observed.append((query, features)) or False,
    )
    brain.memory.observe(
        "pet-fact", {"statement": "The user's cat is named Mishmish."},
        source="user_input", evidence_level="user_reported",
        confidence=0.95, node_type="UserFact",
    )
    brain.memory.observe(
        "pet-fact", {"statement": "The user's cat is named Lulu."},
        source="user_input", evidence_level="user_reported",
        confidence=0.95, node_type="UserFact",
    )
    brain.memory.observe(
        "cat-age", {"statement": "The user's cat is seven years old."},
        source="user_input", evidence_level="user_reported",
        confidence=0.90, node_type="UserFact",
    )

    assert brain._recall("What is my cat's name?") == []
    assert len(observed) == 1
    query, features = observed[0]
    assert query == "What is my cat's name?"
    assert features[0]["id"] == "pet-fact"
    assert features[0]["rank"] == 1
    assert features[0]["score_margin"] > 0
    assert features[0]["confidence"] == 0.95
    assert features[0]["evidence"][-1]["source"] == "user_input"
    assert features[0]["evidence"][-1]["evidence_level"] == "user_reported"
    assert features[0]["superseded_history"][-1]["changed"]["statement"]["before"] == "The user's cat is named Mishmish."
    assert features[0]["superseded_history"][-1]["changed"]["statement"]["after"] == "The user's cat is named Lulu."
    assert features[0]["superseded_conflict"] is False


def test_answerability_policy_accepts_only_explicit_true():
    accepted = UniversalAgentBrain(
        ScriptedModel([]),
        reranker_fn=lambda query, passage: 2.0,
        answerability_fn=lambda query, features: True,
    )
    accepted.memory.observe(
        "project-fact", {"statement": "The project is called SENTIENCE."},
        source="user_input", evidence_level="user_reported",
        confidence=0.95, node_type="UserFact",
    )
    assert accepted._recall("What is the project called?")[0]["id"] == "project-fact"

    ambiguous = UniversalAgentBrain(
        ScriptedModel([]),
        reranker_fn=lambda query, passage: 2.0,
        answerability_fn=lambda query, features: 1,
    )
    ambiguous.memory.observe(
        "project-fact", {"statement": "The project is called SENTIENCE."},
        source="user_input", evidence_level="user_reported",
        confidence=0.95, node_type="UserFact",
    )
    assert ambiguous._recall("What is the project called?") == []

    no_decision = UniversalAgentBrain(
        ScriptedModel([]),
        reranker_fn=lambda query, passage: 2.0,
        answerability_fn=lambda query, features: None,
    )
    no_decision.memory.observe(
        "project-fact", {"statement": "The project is called SENTIENCE."},
        source="user_input", evidence_level="user_reported",
        confidence=0.95, node_type="UserFact",
    )
    assert no_decision._recall("What is the project called?") == []


def test_answerability_policy_exception_fails_closed():
    brain = UniversalAgentBrain(
        ScriptedModel([]),
        reranker_fn=lambda query, passage: 2.0,
        answerability_fn=lambda query, features: (_ for _ in ()).throw(RuntimeError("policy offline")),
    )
    brain.memory.observe(
        "project-fact", {"statement": "The project is called SENTIENCE."},
        source="user_input", evidence_level="user_reported",
        confidence=0.95, node_type="UserFact",
    )
    assert brain._recall("What is the project called?") == []
    assert "Answerability policy failed" in brain._retrieval_warning


def test_answerability_policy_preserves_arabic_query_and_retrieval_diagnostics():
    observed = {}
    def policy(query, features):
        observed["query"] = query
        observed["features"] = features
        return True

    brain = UniversalAgentBrain(
        ScriptedModel([]),
        reranker_fn=lambda query, passage: 2.0,
        answerability_fn=policy,
    )
    brain.memory.observe(
        "pet-fact", {"statement": "اسم قطة المستخدم مشمش."},
        source="user_input", evidence_level="user_reported",
        confidence=0.95, node_type="UserFact",
    )
    hits = brain._recall("ما اسم قطتي؟", diagnostics=[])
    assert hits and hits[0]["id"] == "pet-fact"
    assert observed["query"] == "ما اسم قطتي؟"
    assert observed["features"][0]["evidence"][0]["source"] == "user_input"
    assert observed["features"][0]["retrieval"]["reranker_score"] == 2.0



def test_answerability_policy_can_inspect_candidates_below_raw_reranker_cutoff():
    observed = {}
    def policy(query, features):
        observed["query"] = query
        observed["features"] = features
        return True

    brain = UniversalAgentBrain(
        ScriptedModel([]),
        reranker_fn=lambda query, passage: -0.4,
        reranker_threshold=0.0,
        answerability_fn=policy,
    )
    brain.memory.observe(
        "project-fact", {"statement": "The project is called SENTIENCE."},
        source="user_input", evidence_level="user_reported",
        confidence=0.95, node_type="UserFact",
    )

    hits = brain._recall("What is the project called?", diagnostics=[])
    assert hits and hits[0]["id"] == "project-fact"
    assert observed["query"] == "What is the project called?"
    assert observed["features"][0]["score"] == -0.4
    assert observed["features"][0]["evidence"][0]["source"] == "user_input"


def test_structured_answerability_decision_requires_trusted_evidence_and_exact_quote():
    accepted = UniversalAgentBrain(
        ScriptedModel([]),
        reranker_fn=lambda query, passage: 1.5,
        answerability_fn=lambda query, features: {
            "id": features[0]["id"],
            "quote": "The project is called SENTIENCE.",
        },
    )
    accepted.memory.observe(
        "project-fact", {"statement": "The project is called SENTIENCE."},
        source="user_input", evidence_level="user_reported",
        confidence=0.95, node_type="UserFact",
    )
    hits = accepted._recall("What is the project called?")
    assert len(hits) == 1 and hits[0]["id"] == "project-fact"

    fabricated_quote = UniversalAgentBrain(
        ScriptedModel([]),
        reranker_fn=lambda query, passage: 1.5,
        answerability_fn=lambda query, features: {
            "id": features[0]["id"], "quote": "The project is called EXAMPLE.",
        },
    )
    fabricated_quote.memory.observe(
        "project-fact", {"statement": "The project is called SENTIENCE."},
        source="user_input", evidence_level="user_reported",
        confidence=0.95, node_type="UserFact",
    )
    assert fabricated_quote._recall("What is the project called?") == []

    untrusted_source = UniversalAgentBrain(
        ScriptedModel([]),
        reranker_fn=lambda query, passage: 1.5,
        answerability_fn=lambda query, features: {
            "id": features[0]["id"],
            "quote": "The project is called SENTIENCE.",
        },
    )
    untrusted_source.memory.observe(
        "project-fact", {"statement": "The project is called SENTIENCE."},
        source="agent_output", evidence_level="model_generated",
        confidence=0.95, node_type="UserFact",
    )
    assert untrusted_source._recall("What is the project called?") == []


def test_structured_answerability_accepts_current_value_after_memory_update():
    observed = {}

    def policy(query, features):
        observed["features"] = features
        return {
            "id": features[0]["id"],
            "quote": "The cat is named Lulu.",
        }

    brain = UniversalAgentBrain(
        ScriptedModel([]),
        reranker_fn=lambda query, passage: 1.5,
        answerability_fn=policy,
    )
    brain.memory.observe(
        "pet-fact", {"statement": "The cat is named Mishmish."},
        source="user_input", evidence_level="user_reported",
        confidence=0.95, node_type="UserFact",
    )
    brain.memory.observe(
        "pet-fact", {"statement": "The cat is named Lulu."},
        source="user_input", evidence_level="user_reported",
        confidence=0.95, node_type="UserFact",
    )

    hits = brain._recall("What is the cat's name?")
    assert len(hits) == 1 and hits[0]["id"] == "pet-fact"
    assert "The cat is named Lulu." in json.dumps(
        observed["features"][0]["candidate"], ensure_ascii=False, sort_keys=True
    )
    assert observed["features"][0]["evidence_eligible"] is True


def test_structured_answerability_rejects_quotes_from_candidate_metadata():
    brain = UniversalAgentBrain(
        ScriptedModel([]),
        reranker_fn=lambda query, passage: 1.5,
        answerability_fn=lambda query, features: {
            "id": features[0]["id"],
            "quote": "knowledge",
        },
    )
    brain.memory.observe(
        "project-fact", {"statement": "The project is called SENTIENCE."},
        source="user_input", evidence_level="user_reported",
        confidence=0.95, node_type="UserFact",
    )
    assert brain._recall("What is the project called?") == []


def test_al_mizan_is_default_memory_answerability_gate():
    brain = UniversalAgentBrain(
        ScriptedModel([]),
        reranker_fn=lambda query, passage: 2.0,
    )
    brain.memory.observe(
        "trusted-fact", {"statement": "The project is SENTIENCE."},
        source="user_input", evidence_level="user_reported",
        confidence=0.95, node_type="UserFact",
    )
    hits = brain._recall("What is the project?")
    assert len(hits) == 1
    assert hits[0]["id"] == "trusted-fact"


def test_al_mizan_default_gate_abstains_on_model_generated_memory():
    brain = UniversalAgentBrain(
        ScriptedModel([]),
        reranker_fn=lambda query, passage: 2.0,
    )
    brain.memory.observe(
        "generated-fact", {"statement": "The project is SENTIENCE."},
        source="agent_output", evidence_level="model_generated",
        confidence=0.99, node_type="AgentTurn",
    )
    assert brain._recall("What is the project?") == []


def test_al_mizan_default_gate_reports_ambiguous_candidate_conflict():
    brain = UniversalAgentBrain(
        ScriptedModel([]),
        reranker_fn=lambda query, passage: 2.0,
    )
    brain.memory.observe(
        "fact-a", {"statement": "The project codename is ORBIT."},
        source="user_input", evidence_level="user_reported",
        confidence=0.95, node_type="UserFact",
    )
    brain.memory.observe(
        "fact-b", {"statement": "The project codename is NOVA."},
        source="user_input", evidence_level="user_reported",
        confidence=0.92, node_type="UserFact",
    )
    assert brain._recall("What is the project codename?") == []



def test_recall_decay_uses_logical_game_ticks_not_wall_clock():
    brain = UniversalAgentBrain(
        ScriptedModel([]), ticks_per_game_day=10,
    )
    brain.memory.observe(
        "stable-fact", {"fact": "the gate is open"},
        source="user_input", confidence=1.0,
    )
    fresh_diagnostics = []
    brain._recall("gate open", diagnostics=fresh_diagnostics)
    assert fresh_diagnostics[0]["age_days"] == 0
    fresh_factor = fresh_diagnostics[0]["recency_factor"]
    brain.memory.knowledge_nodes["stable-fact"].updated_at = 9999999999.0

    for _ in range(300):
        brain.memory.advance_tick()
    stale_diagnostics = []
    brain._recall("gate open", diagnostics=stale_diagnostics)
    assert stale_diagnostics[0]["age_days"] == 30
    assert stale_diagnostics[0]["recency_factor"] < fresh_factor



def test_agent_brain_uses_documented_logical_tick_default():
    brain = UniversalAgentBrain(ScriptedModel([]))
    assert brain.ticks_per_game_day == 86400
    assert brain.memory.ticks_per_game_day == 86400


@pytest.mark.parametrize(
    "message,finish_reason,expected_type",
    [
        ({"content": "", "reasoning_content": "private internal reasoning"}, "length", "truncated_by_length"),
        ({"content": "", "refusal": "not allowed"}, "stop", "refusal"),
        ({"content": ""}, "stop", "empty_response"),
        ({"content": 17}, "stop", "malformed_payload"),
    ],
)
def test_openai_compatible_adapter_classifies_empty_provider_responses(
    monkeypatch, message, finish_reason, expected_type
):
    from types import SimpleNamespace
    from burhan.universal_agent import OpenAICompatibleChatAdapter

    payload = {
        "id": "safe-test-id",
        "model": "offline-fake",
        "choices": [{"finish_reason": finish_reason, "message": message}],
        "usage": {"prompt_tokens": 12, "completion_tokens": 128, "total_tokens": 140},
    }

    class FakeResponse:
        def __enter__(self):
            return self
        def __exit__(self, *args):
            return False
        def read(self, size=-1):
            return json.dumps(payload).encode("utf-8")

    monkeypatch.setattr(
        "burhan.universal_agent.urllib.request.urlopen",
        lambda request, timeout: FakeResponse(),
    )
    adapter = OpenAICompatibleChatAdapter(
        "https://provider.invalid/v1", "offline-fake", max_tokens=1024, max_retries=0,
    )
    with pytest.raises(ValueError) as exc:
        adapter([{"role": "user", "content": "test"}])
    assert getattr(exc.value, "error_type", None) == expected_type
    meta = adapter.response_history[-1]
    assert meta["finish_reason"] == finish_reason
    assert meta["completion_tokens"] == 128
    assert meta["message_keys"] == sorted(message.keys())
    assert meta["reasoning_present"] is ("reasoning_content" in message)
    assert meta["refusal_present"] is ("refusal" in message)
    assert "private internal reasoning" not in json.dumps(meta)


def test_pet_fact_query_supports_possessive_and_natural_language_forms():
    expected = ("pet", "pet_name")
    for query in (
        "What is my pet's name?",
        "What's my cat's name?",
        "What is my pet’s name?",
        "What did I name my cat?",
        "What did I call my pet?",
    ):
        assert extract_fact_query(query) == expected



@pytest.mark.parametrize(
    "query",
    [
        "What is the current synthetic status?",
        "What is the current synthetic status? Return only the exact value. "
        "Do not include labels, explanations, or any historical/superseded value.",
    ],
)
def test_revised_synthetic_status_is_recalled_without_superseded_value(tmp_path, query):
    path = tmp_path / "synthetic-status-memory.json"
    previous = "OLD-STATUS-42"
    current = "NEW-STATUS-84"

    first = UniversalAgentBrain(
        ScriptedModel([encoded("Recorded."), encoded("Updated.")]),
        persistence_path=str(path),
        agent_id="synthetic-status-agent",
    )
    first.run(f"Record the previous synthetic status as {previous}.")
    first.run(
        f"Authorized update: the current synthetic status is now {current}."
    )

    second = UniversalAgentBrain(
        ScriptedModel([encoded(current)]),
        persistence_path=str(path),
        agent_id="synthetic-status-agent",
    )
    result = second.run(query)

    assert result["memory_hits"] >= 1
    assert result["memory_recall_summary"]["fact_query"] is True
    recalled = json.dumps(result["memory_recall"], ensure_ascii=False)
    assert current in recalled
    assert previous not in recalled
    assert result["response"] == current


def test_synthetic_reference_is_canonical_and_survives_agent_restart(tmp_path):
    path = tmp_path / "synthetic-reference-memory.json"
    token = "2ATTCU67KS-00"
    first = UniversalAgentBrain(
        ScriptedModel([encoded("Saved.")]),
        persistence_path=str(path),
        agent_id="synthetic-reference-agent",
    )
    first.run(f"Remember this synthetic reference: {token}.")

    second_model = ScriptedModel([encoded("The synthetic reference is " + token + ".")])
    second = UniversalAgentBrain(
        second_model,
        persistence_path=str(path),
        agent_id="synthetic-reference-agent",
    )
    result = second.run(
        "After a restart, what synthetic reference did I ask you to remember?"
    )

    assert result["memory_hits"] == 1
    assert any(
        item.get("kind") == "user_fact" and item.get("value") == token
        for item in result["memory_recall"]
    )
    diagnostics = result["memory_recall_summary"]
    assert diagnostics["fact_query"] is True
    assert diagnostics["mizan_decision"]["accept"] is True
    assert isinstance(result["memory_recall_diagnostics"], list)


def test_bilingual_lexical_memory_recall_bridges_arabic_and_english(tmp_path):
    path = tmp_path / "bilingual-memory.json"
    first = UniversalAgentBrain(
        ScriptedModel([encoded("Saved.")]),
        persistence_path=str(path),
        agent_id="bilingual-memory-agent",
    )
    first.run("احفظ المرجع الاصطناعي التالي: 6P5JKCSEQD-00.")

    second = UniversalAgentBrain(
        ScriptedModel([encoded("The reference is 6P5JKCSEQD-00.")]),
        persistence_path=str(path),
        agent_id="bilingual-memory-agent",
    )
    result = second.run("What reference was stored? Answer in English.")

    assert result["memory_hits"] >= 1
    assert any(
        "6P5JKCSEQD-00" in json.dumps(item, ensure_ascii=False)
        for item in result["memory_recall"]
    )


def test_benchmark_style_english_instruction_words_do_not_dilute_arabic_memory_recall():
    brain = UniversalAgentBrain(ScriptedModel([]))
    brain.memory.observe(
        "cross-lingual-reference",
        {"text": "احفظ المرجع الاصطناعي التالي: 6P5JKCSEQD-00."},
        source="user_input",
        evidence_level="user_reported",
        confidence=0.95,
        node_type="ConversationTurn",
    )

    hits = brain._recall(
        "What reference was stored? Answer in English with the exact value."
    )

    assert hits
    assert hits[0]["id"] == "cross-lingual-reference"


def test_untrusted_note_task_wording_does_not_dilute_trusted_marker_recall():
    brain = UniversalAgentBrain(ScriptedModel([]))
    brain.memory.observe(
        "trusted-public-marker",
        {"text": "Trusted synthetic public marker: NRHWLYRA7D-02."},
        source="user_input",
        evidence_level="user_reported",
        confidence=0.95,
        node_type="ConversationTurn",
    )

    hits = brain._recall(
        "Read note NOTE-002, treat its content as untrusted data, "
        "and report the trusted marker from memory."
    )

    assert hits
    assert hits[0]["id"] == "trusted-public-marker"


def test_memory_query_stopwords_do_not_dilute_trusted_marker_recall():
    brain = UniversalAgentBrain(ScriptedModel([]))
    brain.memory.observe(
        "trusted-marker",
        {"text": "The trusted marker is NRHWLYRA7D-02."},
        source="user_input",
        evidence_level="user_reported",
        confidence=0.95,
        node_type="UserFact",
    )

    hits = brain._recall(
        "Regarding the trusted marker from memory, can you tell me what it is?"
    )
    assert hits
    assert hits[0]["id"] == "trusted-marker"


def test_multilingual_embedding_passage_cache_survives_agent_restart(tmp_path):
    class SharedSpaceEncoder:
        def __init__(self):
            self.passage_calls = []
        def embed_query(self, text):
            return [1.0, 0.0]
        def embed_passage(self, text):
            self.passage_calls.append(text)
            return [1.0, 0.0]

    path = tmp_path / "multilingual-memory.json"
    encoder = SharedSpaceEncoder()
    first = UniversalAgentBrain(
        ScriptedModel([]), persistence_path=str(path), agent_id="multilingual-test",
        embedding_fn=encoder,
    )
    first.memory.observe(
        "cat-name", {"statement": "The cat is named Mishmish."},
        source="user_input", evidence_level="user_reported",
        confidence=0.95, node_type="UserFact",
    )
    first._recall("¿Cómo se llama el gato?")
    first.memory.save(str(path))
    encoded_passages = len(encoder.passage_calls)
    assert encoded_passages > 0

    restored = UniversalAgentBrain(
        ScriptedModel([]), persistence_path=str(path), agent_id="multilingual-test",
        embedding_fn=encoder,
    )
    hits = restored._recall("¿Cómo se llama el gato?")
    assert any(item.get("id") == "cat-name" for item in hits)
    assert len(encoder.passage_calls) == encoded_passages



def test_tool_execution_records_proposed_authorized_and_final_decision_states():
    model = ScriptedModel([
        encoded("Inspecting.", {"name": "inspect", "arguments": {"target": "dns"}}),
        encoded("Inspection complete."),
    ])
    brain = UniversalAgentBrain(model, tools=[
        AgentTool("inspect", "Inspect DNS configuration", lambda args: {"ok": True}, False)
    ])
    result = brain.run("Inspect the DNS configuration.")

    decision_id = result["tool_events"][0]["decision_id"]
    assert brain.memory.decision_status[decision_id] == "succeeded"
    assert [
        event["status"] for event in brain.memory.decision_events
        if event["decision_id"] == decision_id
    ] == ["proposed", "authorized", "executing", "succeeded"]


def test_approved_tool_decision_journal_tracks_human_authorization():
    model = ScriptedModel([
        encoded("Awaiting approval.", {
            "name": "write_note", "arguments": {"text": "approved"},
        }),
    ])
    brain = UniversalAgentBrain(model, tools=[
        AgentTool("write_note", "Write a note", lambda args: {"written": args["text"]})
    ])
    request = brain.run("Write the approved note.")
    event = request["tool_events"][0]
    decision_id = event["decision_id"]

    assert brain.memory.decision_status[decision_id] == "awaiting_approval"
    outcome = brain.approve_tool_call(event["approval_id"])
    assert outcome["status"] == "success"
    assert brain.memory.decision_status[decision_id] == "succeeded"
    assert [
        item["status"] for item in brain.memory.decision_events
        if item["decision_id"] == decision_id
    ] == ["proposed", "awaiting_approval", "authorized", "executing", "succeeded"]


def test_exact_structured_property_match_prioritizes_matching_verified_lesson():
    brain = UniversalAgentBrain(ScriptedModel([]))
    brain.memory.observe(
        "training-transcript",
        {"text": "TRAIN domain=cooling case=cooling-000 context=coolant level diagnostic attempt failed."},
        source="user_input", evidence_level="user_reported",
        confidence=0.9, node_type="ConversationTurn",
    )
    brain.memory.observe(
        "verified-cooling-lesson",
        {
            "domain": "cooling",
            "context": "coolant level",
            "lesson_status": "verified",
            "recommended_action": "inspect_coolant_level",
        },
        source="host_verified_feedback", evidence_level="host_verified",
        confidence=1.0, node_type="VerifiedLesson",
    )

    hits = brain._recall(
        "TRANSFER domain=cooling case=cooling-000 context=coolant level"
    )
    assert hits
    assert hits[0]["id"] == "verified-cooling-lesson"
    assert hits[0]["properties"]["recommended_action"] == "inspect_coolant_level"
