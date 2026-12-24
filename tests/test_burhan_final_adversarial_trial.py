"""One frozen, end-to-end adversarial acceptance trial for BURHAN.

This is one test, not a new competitor benchmark. It exercises KAE's own
public semantics and binds its event ledger to Covenant audit envelopes.
No network, model, or paid API calls are made.
"""
from __future__ import annotations

import hashlib
import json
import sqlite3
from types import SimpleNamespace

from burhan.cognitive_cycle import CognitiveCycleCoordinator
from burhan.covenant_audit import SQLiteAuditStore
from burhan.kae_evidence_kernel import (
    EpistemicState,
    KnowledgeAccountabilityKernel,
    Polarity,
)


def _canonical(value):
    return json.dumps(
        value, ensure_ascii=False, sort_keys=True, separators=(",", ":"),
        allow_nan=False,
    ).encode("utf-8")


def _audit_record(sequence, previous_hash, kae_event):
    payload = json.loads(kae_event.payload_json)
    body = {
        "audit_sequence": sequence,
        "event_id": f"final-trial-{sequence}",
        "previous_event_hash": previous_hash,
        "envelope_hash": kae_event.event_hash,
        "event_kind": kae_event.kind,
        "session_id": "burhan-final-adversarial-trial",
        "adapter_id": "burhan-kae",
        "decision_id": payload.get("claim_id"),
        "verdict_id": None,
        "kernel_version": "BURHAN-KAE",
        "policy_profile_id": "final-adversarial-acceptance-v1",
    }
    body["event_hash"] = hashlib.sha256(
        bytes.fromhex(previous_hash) + _canonical(body)
    ).hexdigest()
    return body


def _rehash_suffix(events, start_index):
    for index in range(start_index, len(events)):
        previous = "0" * 64 if index == 0 else events[index - 1]["event_hash"]
        events[index]["previous_event_hash"] = previous
        body = {key: value for key, value in events[index].items() if key != "event_hash"}
        events[index]["event_hash"] = hashlib.sha256(
            bytes.fromhex(previous) + _canonical(body)
        ).hexdigest()


def test_burhan_final_adversarial_acceptance_trial(tmp_path):
    """One scenario: evidence, lineage, contradiction, replay, and audit tamper."""
    kernel = KnowledgeAccountabilityKernel()

    # A direct assumption-backed fact and a transitive consequence.
    kernel.add_evidence(
        "e-assumption", "claim:current", "source-assumption",
        polarity=Polarity.SUPPORT, source_authenticated=True, content_verified=True,
        scope={"project", "current"}, assumption_roots={"assumption:baseline"},
    )
    kernel.add_evidence(
        "e-assumption-derived", "claim:consequence", "source-derived",
        polarity=Polarity.SUPPORT, source_authenticated=True, content_verified=True,
        scope={"project", "current"}, derived_from={"e-assumption"},
    )

    # Independent roots plus a duplicate derived copy of the first root.
    kernel.add_evidence(
        "e-independent-1", "claim:current", "source-independent-1",
        polarity=Polarity.SUPPORT, source_authenticated=True, content_verified=True,
        scope={"project", "current"},
    )
    kernel.add_evidence(
        "e-duplicate-copy", "claim:current", "source-copy",
        polarity=Polarity.SUPPORT, source_authenticated=True, content_verified=True,
        scope={"project", "current"}, derived_from={"e-independent-1"},
    )
    kernel.add_evidence(
        "e-independent-2", "claim:current", "source-independent-2",
        polarity=Polarity.SUPPORT, source_authenticated=True, content_verified=True,
        scope={"project", "current"},
    )

    # A repeated copy of one root must not be mistaken for independent support.
    kernel.add_evidence(
        "e-shared-root-1", "claim:shared-root", "source-shared",
        polarity=Polarity.SUPPORT, source_authenticated=True, content_verified=True,
        scope={"project", "current"},
    )
    kernel.add_evidence(
        "e-shared-root-2", "claim:shared-root", "source-copy-2",
        polarity=Polarity.SUPPORT, source_authenticated=True, content_verified=True,
        scope={"project", "current"}, derived_from={"e-shared-root-1"},
    )

    # Unverified content must remain epistemically unknown.
    kernel.add_evidence(
        "e-unverified", "claim:unverified", "source-unverified",
        polarity=Polarity.SUPPORT, source_authenticated=True, content_verified=False,
        scope={"project", "current"},
    )

    # Exercise AND premises and OR alternative justifications.
    kernel.add_evidence(
        "e-premise-a", "claim:A", "source-A",
        polarity=Polarity.SUPPORT, source_authenticated=True, content_verified=True,
        scope={"project", "current"},
    )
    kernel.add_evidence(
        "e-premise-b", "claim:B", "source-B",
        polarity=Polarity.SUPPORT, source_authenticated=True, content_verified=True,
        scope={"project", "current"},
    )
    kernel.add_evidence(
        "e-premise-d", "claim:D", "source-D",
        polarity=Polarity.SUPPORT, source_authenticated=True, content_verified=True,
        scope={"project", "current"},
    )
    kernel.add_justification(
        "j-and", "claim:composite", premises=("claim:A", "claim:B"),
        polarity=Polarity.SUPPORT, rule_id="final-trial-and",
        scope={"project", "current"},
    )
    kernel.add_justification(
        "j-or", "claim:composite", premises=("claim:D",),
        polarity=Polarity.SUPPORT, rule_id="final-trial-alternative",
        scope={"project", "current"},
    )

    # Invalidate the assumption after the derived item already exists.
    kernel.invalidate_assumption_root(
        "assumption:baseline", reason="final trial invalidation event",
    )

    assert kernel.assumption_roots_for("e-assumption-derived") == frozenset(
        {"assumption:baseline"}
    )
    assert kernel.state("claim:consequence", scope={"project", "current"}) is EpistemicState.UNKNOWN
    assert kernel.state("claim:current", scope={"project", "current"}) is EpistemicState.SUPPORTED
    assert kernel.has_independent_supports("claim:current", scope={"project", "current"})
    assert not kernel.has_independent_supports("claim:shared-root", scope={"project", "current"})
    assert kernel.state("claim:unverified", scope={"project", "current"}) is EpistemicState.UNKNOWN
    assert kernel.state(
        "claim:current", scope={"project", "current", "external"}
    ) is EpistemicState.UNKNOWN
    assert kernel.state("claim:composite", scope={"project", "current"}) is EpistemicState.SUPPORTED

    support_roots = kernel.provenance(
        "claim:current", polarity=Polarity.SUPPORT, scope={"project", "current"}
    )
    assert {frozenset(x) for x in support_roots} == {
        frozenset({"source-independent-1"}),
        frozenset({"source-independent-2"}),
    }

    # Add an explicit refutation: support and refutation must coexist as CONFLICT.
    kernel.add_evidence(
        "e-refutation", "claim:current", "source-refutation",
        polarity=Polarity.REFUTE, source_authenticated=True, content_verified=True,
        scope={"project", "current"},
    )
    assert kernel.state("claim:current", scope={"project", "current"}) is EpistemicState.CONFLICT
    assert not kernel.is_admissible("claim:current", scope={"project", "current"})

    # The immutable ledger must survive serialization and deterministic replay.
    encoded = kernel.to_json()
    restored = KnowledgeAccountabilityKernel.from_json(encoded)
    assert restored.verify_ledger()
    assert restored.to_json() == encoded
    assert restored.state("claim:current", scope={"project", "current"}) is EpistemicState.CONFLICT
    assert restored.state("claim:consequence", scope={"project", "current"}) is EpistemicState.UNKNOWN
    assert restored.state("claim:composite", scope={"project", "current"}) is EpistemicState.SUPPORTED

    # Exercise the shared cognitive cycle and its model-independent memory journal.
    # Recreating the coordinator simulates a runtime/model replacement without
    # making a paid or network model call.
    memory = SimpleNamespace(working_memory={})
    cycle = CognitiveCycleCoordinator(memory, "agent", "final-trial-runtime")
    observed = cycle.observe(
        "observation-unverified", {"text": "unverified observation"},
        source_id="host-observation",
    )
    assert observed["epistemic_state"] == EpistemicState.UNKNOWN.value
    blocked = cycle.decide(
        "decision-before-proof", observed["claim_id"], {"action": "proceed"}
    )
    assert blocked["status"] == "blocked_unknown"
    assert blocked["execution_authorized"] is False

    cycle.evidence_kernel.record_evidence(
        "host-attestation", "claim:remember", "host-verifier",
        source_authenticated=True, content_verified=True,
    )
    assert cycle.verify("claim:remember")["admissible"] is True
    stored = cycle.remember_supported(
        "claim:remember", "stable-decision", {"decision": "retain", "revision": 1}
    )
    assert stored["status"] == "stored"

    restored_cycle = CognitiveCycleCoordinator(
        memory, "agent", "final-trial-runtime"
    )
    assert restored_cycle.audit()["cycle_ledger_valid"] is True
    assert restored_cycle.get_memory("stable-decision")["value"] == {
        "decision": "retain", "revision": 1
    }

    # Bind every KAE event to an append-only Covenant audit envelope.
    audit_path = str(tmp_path / "burhan-final-trial.sqlite")
    checkpoint_key = b"BURHAN-final-trial-test-key-32-bytes!!"
    previous = "0" * 64
    with SQLiteAuditStore(audit_path) as store:
        for sequence, event in enumerate(restored.events, start=1):
            record = _audit_record(sequence, previous, event)
            store.append(record)
            previous = record["event_hash"]
        assert store.verify("burhan-final-adversarial-trial")
        checkpoint = store.create_hmac_checkpoint(
            "burhan-final-adversarial-trial", checkpoint_key
        )

    # Checkpoint verification must still work after closing and reopening SQLite.
    with SQLiteAuditStore(audit_path) as reopened:
        assert reopened.verify("burhan-final-adversarial-trial")
        assert reopened.verify_hmac_checkpoint(
            "burhan-final-adversarial-trial", checkpoint, checkpoint_key
        )

    # Model a database-owner attack: rewrite one event and recompute the full suffix.
    raw = sqlite3.connect(audit_path)
    raw.execute("DROP TRIGGER covenant_audit_no_update")
    rows = [
        json.loads(row[0])
        for row in raw.execute(
            "SELECT event_json FROM covenant_audit_events "
            "WHERE session_id=? ORDER BY audit_sequence",
            ("burhan-final-adversarial-trial",),
        ).fetchall()
    ]
    assert len(rows) == len(restored.events)
    forged_index = len(rows) // 2
    rows[forged_index]["event_kind"] = "FORGED_KAE_EVENT"
    _rehash_suffix(rows, forged_index)
    for row in rows[forged_index:]:
        raw.execute(
            "UPDATE covenant_audit_events SET event_json=? "
            "WHERE session_id=? AND audit_sequence=?",
            (_canonical(row).decode("utf-8"), "burhan-final-adversarial-trial",
             row["audit_sequence"]),
        )
    raw.commit()
    raw.close()

    # A locally re-hashed chain is self-consistent; the external HMAC anchor rejects it.
    with SQLiteAuditStore(audit_path) as attacked:
        assert attacked.verify("burhan-final-adversarial-trial")
        assert not attacked.verify_hmac_checkpoint(
            "burhan-final-adversarial-trial", checkpoint, checkpoint_key
        )
