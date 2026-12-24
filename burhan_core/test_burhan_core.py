"""Verification suite for the unified single-file `burhan_core.py` kernel."""
from __future__ import annotations

import concurrent.futures
import json
from pathlib import Path
import sys
import tempfile
import time

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))

from burhan_core import (
    BurhanKernel,
    EpistemicState,
    ExecutionEvidence,
    IntegrityError,
    PolicyError,
    StaticPolicyProvider,
    TaskState,
    TaskStateMachine,
    TransitionError,
    authorize_disclosure,
    enforce_consequence_cap,
    responsibility_attribution_allowed,
    testimony_coverage_state,
)


def _fake_verifier(msg: bytes, sig: str, key_id: str) -> bool:
    return sig == f"valid:{key_id}:{len(msg)}"


def test_dual_hash_replay_determinism_and_tamper_detection():
    k1 = BurhanKernel(domain="npc", instance_id="a")
    k2 = BurhanKernel(domain="npc", instance_id="a")
    k1.record_fact(entity="gate", slot="status", value="open", valid_from=10.0, recorded_at=100.0)
    k2.record_fact(entity="gate", slot="status", value="open", valid_from=10.0, recorded_at=999.0)

    # Logical hash chain is identical despite completely different wall-clock timestamps.
    assert k1.logical_tip() == k2.logical_tip()
    assert k1.verify_integrity() is True
    assert k2.verify_integrity() is True

    # Tampering with recorded_at MUST break audit_hash verification.
    snap = k1.to_dict()
    snap["events"][0]["recorded_at"] = 123.0
    with pytest.raises(IntegrityError):
        BurhanKernel.from_dict(snap)

    # Tampering with payload MUST break logical_hash verification.
    snap2 = k2.to_dict()
    snap2["events"][0]["payload"]["value"] = "closed"
    with pytest.raises(IntegrityError):
        BurhanKernel.from_dict(snap2)


def test_bitemporal_corrections_and_conflict_preservation():
    k = BurhanKernel()
    k.record_fact(entity="proj", slot="model", value="A", valid_from=10.0, recorded_at=100.0)
    k.record_fact(entity="proj", slot="model", value="B", valid_from=20.0, recorded_at=200.0)
    assert k.query_fact("proj", "model")["value"] == "B"
    assert k.query_fact("proj", "model", as_of=15.0)["value"] == "A"
    assert k.query_fact("proj", "model", known_at=150.0)["value"] == "A"
    assert k.query_fact("proj", "model")["history_count"] == 2

    # Unconfirmed conflicting statement must NOT overwrite confirmed fact — yields CONTRADICTED.
    k.record_fact(entity="proj", slot="model", value="C", valid_from=25.0, confirmed=False, recorded_at=250.0)
    res = k.query_fact("proj", "model")
    assert res["state"] == EpistemicState.CONTRADICTED.value
    assert res["value"] is None


def test_anti_sybil_key_rotation_and_non_majority_conflict():
    k = BurhanKernel(signature_verifier=_fake_verifier)
    # 3 rotated keys belonging to the SAME canonical issuer.
    for i in range(3):
        k.register_key(f"k-rot-{i}", "entity-alpha")
    k.register_key("k-other", "entity-beta")

    for i in range(3):
        k.record_evidence(
            evidence_id=f"ev-sup-{i}",
            claim_id="c1",
            value="yes",
            signing_key_id=f"k-rot-{i}",
            metadata_valid=True,
            content_verified=False,
            polarity="SUPPORT",
        )
    # Counts as 1 unique issuer, NOT 3!
    assert k.assess_claim("c1")["independent_support_issuers"] == 1
    assert k.assess_claim("c1")["state"] == EpistemicState.SUPPORTED.value

    # 1 independent contradicting issuer forces CONTRADICTED (never majority vote).
    k.record_evidence(
        evidence_id="ev-con-1",
        claim_id="c1",
        value="no",
        signing_key_id="k-other",
        polarity="CONTRADICT",
    )
    assessment = k.assess_claim("c1")
    assert assessment["independent_contradict_issuers"] == 1
    assert assessment["state"] == EpistemicState.CONTRADICTED.value


def test_provenance_not_trust_not_truth_and_metadata_eligible():
    k = BurhanKernel(signature_verifier=_fake_verifier)
    k.register_key("trusted-key", "trusted-org")
    # Valid metadata + registered key WITHOUT signature/content verification -> METADATA_ELIGIBLE (never VERIFIED).
    r = k.record_evidence(
        evidence_id="ev-1",
        claim_id="c-meta",
        value="fact",
        signing_key_id="trusted-key",
        metadata_valid=True,
        content_verified=False,
    )
    assert r["record_status"] == EpistemicState.METADATA_ELIGIBLE.value
    assert r["authenticated"] is False

    # Re-registering the same key to a different issuer is blocked.
    with pytest.raises(IntegrityError):
        k.register_key("trusted-key", "evil-org")


def test_save_load_preserves_pending_decision_and_sequence_exactly():
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / "kernel.json"
        k1 = BurhanKernel(domain="npc", instance_id="sr2")
        for i in range(4):
            did = k1.begin_decision({"step": i})
            if i < 3:
                k1.complete_decision(did, "ok")
        k1.save(path)

        k2 = BurhanKernel.load(path)
        for i in range(4, 8):
            did1 = k1.begin_decision({"step": i})
            did2 = k2.begin_decision({"step": i})
            assert did1 == did2  # No counter reset!
            k1.complete_decision(did1, "ok")
            k2.complete_decision(did2, "ok")

        assert k1.event_count == k2.event_count
        assert k1.logical_tip() == k2.logical_tip()
        assert k2.verify_integrity() is True


def test_atomic_idempotency_under_concurrency():
    k = BurhanKernel()

    def submit(_):
        return k.record_fact(
            entity="order",
            slot="status",
            value="paid",
            valid_from=1.0,
            idempotency_key="turn:1:close",
        )["accepted"]

    with concurrent.futures.ThreadPoolExecutor(max_workers=8) as ex:
        results = list(ex.map(submit, range(20)))
    assert sum(1 for r in results if r) == 1
    assert k.event_count == 1
    assert k.verify_integrity() is True


def test_fail_closed_policy_helpers():
    with pytest.raises(PolicyError):
        authorize_disclosure(None, purpose="p", recipient="r", payload={"secret": 1, "public": 2})

    provider = StaticPolicyProvider(
        disclosure_grants={
            ("audit", "reviewer"): {
                "purpose": "audit",
                "recipient": "reviewer",
                "allowed_fields": ["public"],
                "expires_at": time.time() + 60,
                "revoked": False,
            }
        },
        consequence_caps={"refund": {"max_amount": 50.0, "revoked": False}},
    )
    out = authorize_disclosure(provider, purpose="audit", recipient="reviewer", payload={"secret": 1, "public": 2})
    assert out == {"public": 2}
    assert enforce_consequence_cap(provider, consequence_type="refund", proposed_amount=40.0) is True
    with pytest.raises(PolicyError):
        enforce_consequence_cap(provider, consequence_type="refund", proposed_amount=51.0)

    assert testimony_coverage_state(["a", "b"], ["a"]) == "INCOMPLETE"
    assert testimony_coverage_state(["a", "b"], ["a", "b"]) == "COMPLETE"
    assert responsibility_attribution_allowed({}, verify_evidence=lambda _: True) is False


def test_task_state_machine_blocks_unverified_completion():
    sm = TaskStateMachine("diag-1")
    sm.transition(TaskState.MODELING)
    sm.transition(TaskState.REASONING)
    with pytest.raises(TransitionError):
        sm.transition(TaskState.COMPLETED)

    sm.transition(TaskState.PLANNING)
    sm.transition(TaskState.EXECUTING)
    sm.transition(TaskState.VERIFYING)
    with pytest.raises(TransitionError):
        sm.transition(TaskState.COMPLETED)  # missing ExecutionEvidence

    sm.transition(
        TaskState.COMPLETED,
        evidence=ExecutionEvidence(task_id="diag-1", action="run_pytest", output_ref="log:1", verified=True),
    )
    assert sm.state == TaskState.COMPLETED