import pytest

from sentience.truth import Claim, Evidence, EvidenceBundle, TruthVerdict
from sentience.truth.npc import NPCTruthVerifier


def _evidence(sequence, state, confidence=1.0, source_id="sensor"):
    observation = {
        "observation_id": "obs-%s" % sequence,
        "source_id": source_id,
        "source_kind": "SENSOR",
        "observed_sequence": sequence,
        "content_type": "visible_cells.v1",
        "content": {"visible_cells": {(2, 3): state}},
        "provenance": {"integrity_status": "FAILED"},
        "declared_confidence": confidence,
        "calibration_profile_id": None,
    }
    return Evidence(observation)


def _bundle(*items):
    return EvidenceBundle(list(items), domain="npc", adapter_id="npc-grid")


def _claim(state="empty", source_id="any-source"):
    return Claim({"cell": (2, 3), "state": state}, "cell_state", source_id)


def test_visible_matching_cell_returns_true():
    assert NPCTruthVerifier().verify(_claim(), _bundle(_evidence(1, "empty"))) is TruthVerdict.TRUE


def test_visible_conflicting_cell_returns_false():
    assert NPCTruthVerifier().verify(_claim("empty"), _bundle(_evidence(1, "wall"))) is TruthVerdict.FALSE


def test_unseen_cell_returns_unknown():
    evidence = Evidence({
        "observation_id": "obs-1", "source_id": "sensor", "source_kind": "SENSOR",
        "observed_sequence": 1, "content_type": "visible_cells.v1",
        "content": {"visible_cells": {}}, "provenance": {},
        "declared_confidence": 1.0,
    })
    assert NPCTruthVerifier().verify(_claim(), _bundle(evidence)) is TruthVerdict.UNKNOWN


def test_confidence_below_lower_threshold_returns_unknown():
    assert NPCTruthVerifier().verify(_claim(), _bundle(_evidence(1, "empty", 0.5))) is TruthVerdict.UNKNOWN


def test_confidence_above_true_threshold_returns_true():
    assert NPCTruthVerifier().verify(_claim(), _bundle(_evidence(1, "empty", 0.8))) is TruthVerdict.TRUE


def test_confidence_between_thresholds_returns_unknown_even_on_conflict():
    assert NPCTruthVerifier().verify(_claim(), _bundle(_evidence(1, "wall", 0.6))) is TruthVerdict.UNKNOWN


def test_empty_bundle_returns_unknown():
    assert NPCTruthVerifier().verify(_claim(), _bundle()) is TruthVerdict.UNKNOWN


def test_latest_observation_overrides_older_conflicting_state():
    old = _evidence(10, "empty")
    current = _evidence(50, "wall")
    assert NPCTruthVerifier().verify(_claim("empty"), _bundle(old, current)) is TruthVerdict.FALSE


def test_supports_only_cell_state_claim_type():
    verifier = NPCTruthVerifier()
    assert verifier.supports_claim_type("cell_state") is True
    assert verifier.supports_claim_type("key_location") is False


def test_verdict_does_not_depend_on_claim_source_trust_or_provenance():
    verifier = NPCTruthVerifier()
    liar_claim = _claim("empty", source_id="liar")
    honest_claim = _claim("empty", source_id="honest")
    visible_empty = _bundle(_evidence(1, "empty", source_id="untrusted-observer"))
    visible_wall = _bundle(_evidence(2, "wall", source_id="trusted-observer"))
    assert verifier.verify(liar_claim, visible_empty) is TruthVerdict.TRUE
    assert verifier.verify(honest_claim, visible_wall) is TruthVerdict.FALSE
def test_conflicting_observations_with_equal_latest_sequence_return_unknown():
    first = _evidence(5, "empty")
    second = _evidence(5, "wall", source_id="other-sensor")
    assert NPCTruthVerifier().verify(_claim("empty"), _bundle(first, second)) is TruthVerdict.UNKNOWN


def test_equal_latest_sequence_is_ambiguous_even_if_input_order_is_reversed():
    first = _evidence(5, "empty")
    second = _evidence(5, "wall", source_id="other-sensor")
    verifier = NPCTruthVerifier()
    assert verifier.verify(_claim("empty"), _bundle(first, second)) is TruthVerdict.UNKNOWN
    assert verifier.verify(_claim("empty"), _bundle(second, first)) is TruthVerdict.UNKNOWN


def test_equal_latest_sequence_returns_unknown_even_when_observations_agree():
    first = _evidence(5, "empty")
    second = _evidence(5, "empty", source_id="other-sensor")
    assert NPCTruthVerifier().verify(_claim("empty"), _bundle(first, second)) is TruthVerdict.UNKNOWN
