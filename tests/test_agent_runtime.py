import sqlite3

import pytest

from burhan.multi_agent_governance import GovernanceError, MultiAgentGovernance
from burhan.agent_runtime import (
    AgentRuntime, BatchExecutionError, RuntimeConfigurationError,
    RuntimeJournalError, RuntimeGovernanceStoreError, SQLiteAuditJournal,
)


def docs_worker(task):
    return {
        "summary": "Documentation artifact prepared",
        "evidence_refs": ["test:docs-worker"],
        "changed_paths": [],
        "test_status": "not_run",
    }


def implementation_worker(task):
    return {
        "summary": "Implementation proposal prepared",
        "evidence_refs": ["test:implementation-worker"],
        "changed_paths": ["src/generated.py"],
        "test_status": "passed",
    }


def make_runtime(tmp_path, workers=None, governance=None, max_workers=4):
    return AgentRuntime(
        workers=workers or {
            "documentarian": docs_worker,
            "core_engineer": implementation_worker,
        },
        journal_path=str(tmp_path / "runtime.sqlite3"),
        governance=governance,
        max_workers=max_workers,
    )


def test_runtime_executes_worker_and_records_durable_audit(tmp_path):
    runtime = make_runtime(tmp_path)
    runtime.create_task("docs-1", "Prepare docs", ["documentation"])
    result = runtime.run_task("docs-1")
    assert result["status"] == "review_required"
    assert result["result"]["evidence_refs"] == ["test:docs-worker"]
    assert runtime.audit()["integrity_valid"] is True
    assert runtime.audit()["persistent"] is True
    assert runtime.audit()["event_count"] >= 4


def test_sqlite_journal_survives_reopen_and_verifies(tmp_path):
    path = str(tmp_path / "durable.sqlite3")
    first = SQLiteAuditJournal(path)
    first.append("test_event", {"value": 42})
    second = SQLiteAuditJournal(path)
    audit = second.verify()
    assert audit["integrity_valid"] is True
    assert audit["event_count"] == 1
    assert second.events()[0]["payload"] == {"value": 42}


def test_sqlite_journal_detects_payload_tampering(tmp_path):
    path = str(tmp_path / "tamper.sqlite3")
    journal = SQLiteAuditJournal(path)
    journal.append("test_event", {"value": "original"})
    with sqlite3.connect(path) as db:
        db.execute("UPDATE runtime_events SET payload_json=?", ('{"value":"changed"}',))
    assert journal.verify()["integrity_valid"] is False


def test_sqlite_journal_detects_head_metadata_tampering(tmp_path):
    path = str(tmp_path / "head.sqlite3")
    journal = SQLiteAuditJournal(path)
    journal.append("test_event", {"value": 1})
    with sqlite3.connect(path) as db:
        db.execute("UPDATE runtime_metadata SET value=? WHERE key='head_hash'", ("0" * 64,))
    assert journal.verify()["integrity_valid"] is False


def test_worker_cannot_self_approve_or_authorize_merge(tmp_path):
    runtime = make_runtime(tmp_path)
    runtime.create_task("impl-1", "Implement", ["implementation"], risk="high")
    result = runtime.run_task("impl-1")
    assert result["status"] == "review_required"
    with pytest.raises(GovernanceError):
        runtime.governance.authorize_merge("impl-1", "repository-owner", True)


def test_high_risk_requires_two_independent_review_domains(tmp_path):
    runtime = make_runtime(tmp_path)
    runtime.create_task("impl-high", "High risk", ["implementation"], risk="high")
    runtime.run_task("impl-high")
    first = runtime.review_task(
        "impl-high", "independent_reviewer-001", "accept", ["diff reviewed"]
    )
    assert first["status"] == "review_required"
    final = runtime.review_task(
        "impl-high", "evidence_auditor-001", "accept", ["evidence refs checked"]
    )
    assert final["status"] == "accepted"


def test_missing_role_worker_fails_closed_and_is_audited(tmp_path):
    runtime = make_runtime(tmp_path, workers={"documentarian": docs_worker})
    runtime.create_task("impl-missing", "No implementation worker", ["implementation"])
    with pytest.raises(RuntimeConfigurationError):
        runtime.run_task("impl-missing")
    events = runtime.journal.events()
    assert events[-1]["event_type"] == "worker_unavailable"
    assert runtime.governance.tasks["impl-missing"]["status"] == "queued"
    assert runtime.governance.tasks["impl-missing"]["assigned_agent"] is None


def test_worker_failure_is_audited_and_re_raised(tmp_path):
    def broken(_task):
        raise RuntimeError("worker offline")
    runtime = make_runtime(tmp_path, workers={"documentarian": broken})
    runtime.create_task("docs-broken", "Broken worker", ["documentation"])
    with pytest.raises(RuntimeError, match="worker offline"):
        runtime.run_task("docs-broken")
    assert runtime.journal.events()[-1]["event_type"] == "worker_failed"
    assert runtime.governance.tasks["docs-broken"]["status"] == "queued"
    assert runtime.governance.tasks["docs-broken"]["assigned_agent"] is None


def test_worker_output_without_evidence_is_rejected(tmp_path):
    runtime = make_runtime(
        tmp_path, workers={"documentarian": lambda _task: {"summary": "No proof"}}
    )
    runtime.create_task("docs-no-proof", "No proof", ["documentation"])
    with pytest.raises(RuntimeConfigurationError):
        runtime.run_task("docs-no-proof")
    assert runtime.journal.events()[-1]["event_type"] == "worker_failed"


def test_run_many_respects_bound_and_returns_input_order(tmp_path):
    import threading
    import time

    active = 0
    peak = 0
    lock = threading.Lock()

    def bounded_worker(_task):
        nonlocal active, peak
        with lock:
            active += 1
            peak = max(peak, active)
        time.sleep(0.02)
        with lock:
            active -= 1
        return {
            "summary": "done",
            "evidence_refs": ["test:bounded"],
            "changed_paths": [],
            "test_status": "not_run",
        }

    runtime = make_runtime(
        tmp_path, workers={"documentarian": bounded_worker}, max_workers=2,
        governance=MultiAgentGovernance(agent_count=30),
    )
    for index in range(6):
        runtime.create_task("task-%d" % index, "Task", ["documentation"])
    results = runtime.run_many(["task-5", "task-1", "task-3", "task-0", "task-2", "task-4"])
    assert [item["task_id"] for item in results] == [
        "task-5", "task-1", "task-3", "task-0", "task-2", "task-4"
    ]
    assert peak <= 2


def test_run_many_reports_partial_success_without_hiding_failures(tmp_path):
    def mixed(task):
        if task["task_id"] == "bad":
            raise RuntimeError("intentional failure")
        return {"summary": "ok", "evidence_refs": ["test:ok"]}
    runtime = make_runtime(
        tmp_path, workers={"documentarian": mixed},
        governance=MultiAgentGovernance(agent_count=20),
    )
    runtime.create_task("good", "Good", ["documentation"])
    runtime.create_task("bad", "Bad", ["documentation"])
    with pytest.raises(BatchExecutionError) as caught:
        runtime.run_many(["good", "bad"])
    assert len(caught.value.completed) == 1
    assert set(caught.value.failures) == {"bad"}


def test_duplicate_batch_ids_are_rejected(tmp_path):
    runtime = make_runtime(tmp_path)
    with pytest.raises(RuntimeConfigurationError):
        runtime.run_many(["same", "same"])


def test_runtime_requires_callable_workers(tmp_path):
    with pytest.raises(RuntimeConfigurationError):
        make_runtime(tmp_path, workers={"documentarian": "not-callable"})



def test_governance_tasks_and_roster_survive_runtime_restart(tmp_path):
    workers = {"documentarian": docs_worker}
    first = make_runtime(tmp_path, workers=workers)
    first.governance.scale_roster(20)
    first.create_task("restart-task", "Survive restart", ["documentation"])
    completed = first.run_task("restart-task")
    assert completed["status"] == "review_required"

    second = make_runtime(tmp_path, workers=workers)
    restored = second.governance.tasks["restart-task"]
    assert second.governance.roster()["agent_count"] == 20
    assert restored["status"] == "review_required"
    assert restored["result"]["summary"] == "Documentation artifact prepared"
    assert second.governance.audit()["integrity_valid"] is True
    assert second.audit()["governance_state_persistent"] is True


def test_governance_state_store_fails_closed_on_snapshot_tampering(tmp_path):
    runtime = make_runtime(tmp_path)
    runtime.create_task("tamper-task", "Tamper", ["documentation"])
    with sqlite3.connect(runtime.journal.path) as db:
        db.execute(
            "UPDATE governance_state SET snapshot_json=? WHERE singleton=1",
            ('{"schema_version":1}',),
        )
    with pytest.raises(RuntimeGovernanceStoreError):
        make_runtime(tmp_path)


def test_host_authorizer_is_not_serialized_and_must_be_reinjected(tmp_path):
    authorizer = lambda actor, action: actor == "host" and action == "authorize_merge"
    first = make_runtime(
        tmp_path, governance=MultiAgentGovernance(host_authorizer=authorizer)
    )
    assert "host_authorizer" not in first.governance.export_state()
    second = make_runtime(
        tmp_path, governance=MultiAgentGovernance(host_authorizer=authorizer)
    )
    assert second.governance._host_authorizer is authorizer


def test_task_state_and_audit_are_persistent(tmp_path):
    runtime = make_runtime(tmp_path)
    assert runtime.audit()["persistent"] is True
    assert runtime.audit()["governance_state_persistent"] is True
    assert runtime.governance.audit()["persistent"] is False
