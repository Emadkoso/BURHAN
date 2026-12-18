import inspect
from abc import ABC

import pytest

from sentience.truth import Claim, Evidence, EvidenceBundle, TruthVerdict, TruthVerifier


def _covenant_observation():
    # Canonical observation-record shape emitted by CovenantKernel.observe().
    # The week-1 types wrap this record; they do not call the kernel.
    return {
        "observation_id": "obs-1",
        "source_id": "sensor-1",
        "source_kind": "SENSOR",
        "observed_sequence": 1,
        "content_type": "visible_cells.v1",
        "content": {"cells": [{"x": 1, "y": 2, "tile": "wall"}]},
        "provenance": {"integrity_status": "VERIFIED"},
        "declared_confidence": 0.9,
        "calibration_profile_id": None,
    }


def test_truth_verdict_is_a_strict_three_member_enum():
    assert set(TruthVerdict) == {
        TruthVerdict.TRUE,
        TruthVerdict.FALSE,
        TruthVerdict.UNKNOWN,
    }
    with pytest.raises(ValueError):
        TruthVerdict("MAYBE")


def test_evidence_wraps_canonical_covenant_observation():
    observation = _covenant_observation()
    evidence = Evidence(observation, interpretation="visible wall observation")
    assert evidence.observation == observation
    assert evidence.id == observation["observation_id"]
    assert evidence.source_id == observation["source_id"]
    assert evidence.content == observation["content"]
    assert evidence.confidence == observation["declared_confidence"]
    assert evidence.timestamp is None


def test_evidence_rejects_parallel_or_incomplete_observation_shape():
    with pytest.raises(ValueError, match="Covenant fields"):
        Evidence({"id": "independent-evidence", "source_id": "sensor", "content": {}})


@pytest.mark.parametrize("domain", ["", "NPC", "drone", "unknown", None])
def test_evidence_bundle_rejects_unknown_domain(domain):
    with pytest.raises(ValueError, match="domain"):
        EvidenceBundle([], domain=domain, adapter_id="adapter-1")


@pytest.mark.parametrize("domain", ["npc", "agent", "robot"])
def test_evidence_bundle_accepts_supported_domains(domain):
    bundle = EvidenceBundle(
        [Evidence(_covenant_observation())], domain=domain, adapter_id="adapter-1"
    )
    assert bundle.domain == domain
    assert len(bundle.evidence) == 1


def test_evidence_bundle_rejects_observation_domain_mismatch():
    observation = _covenant_observation()
    observation["domain"] = "npc"
    evidence = Evidence(observation)
    with pytest.raises(ValueError, match="does not match bundle domain"):
        EvidenceBundle([evidence], domain="agent", adapter_id="adapter-1")


def test_evidence_bundle_requires_evidence_wrappers_and_adapter_id():
    with pytest.raises(TypeError, match="every evidence item"):
        EvidenceBundle([{"observation_id": "obs"}], "npc", "adapter-1")
    with pytest.raises(ValueError, match="adapter_id"):
        EvidenceBundle([], "npc", " ")


def test_claim_requires_content_claim_type_and_source_id():
    claim = Claim("The cell is blocked", "cell_state", "world-model")
    assert claim.content == "The cell is blocked"
    assert claim.claim_type == "cell_state"
    assert claim.source_id == "world-model"
    with pytest.raises(ValueError, match="claim_type"):
        Claim("A claim", "", "source")


def test_truth_verifier_is_abstract_with_exactly_two_abstract_methods():
    assert issubclass(TruthVerifier, ABC)
    assert set(TruthVerifier.__abstractmethods__) == {
        "verify",
        "supports_claim_type",
    }
    with pytest.raises(TypeError):
        TruthVerifier()


def test_truth_verifier_contract_annotations_are_domain_neutral():
    verify = inspect.signature(TruthVerifier.verify)
    supports = inspect.signature(TruthVerifier.supports_claim_type)
    assert list(verify.parameters) == ["self", "claim", "evidence"]
    assert list(supports.parameters) == ["self", "claim_type"]


def test_import_has_no_optional_truth_verifier_dependency():
    # The Truth package itself uses only the Python standard library.
    import sentience.truth as truth

    assert truth.TruthVerifier is TruthVerifier
