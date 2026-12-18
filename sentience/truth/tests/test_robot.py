from sentience.truth import Claim, Evidence, EvidenceBundle, TruthVerdict
from sentience.truth.robot import RobotTruthVerifier


def _evidence(sequence, state, confidence=0.9, source_id="sensor"):
    return Evidence({
        "observation_id": "robot-obs-%s" % sequence,
        "source_id": source_id,
        "source_kind": "SENSOR",
        "observed_sequence": sequence,
        "content_type": "robot.cell_reading.v1",
        "content": {"cell": (4, 7), "state": state},
        "provenance": {"integrity_status": "FAILED"},
        "declared_confidence": confidence,
        "calibration_profile_id": None,
    })


def _bundle(*items):
    return EvidenceBundle(list(items), domain="robot", adapter_id="robot-sensors-v1")


def _claim(state="obstacle", claim_type="cell_state", source_id="claim-source"):
    return Claim({"cell": (4, 7), "state": state}, claim_type, source_id)


def test_single_sensor_supporting_claim_returns_true():
    assert RobotTruthVerifier().verify(_claim(), _bundle(_evidence(1, "obstacle", 0.9))) is TruthVerdict.TRUE


def test_single_sensor_contradicting_claim_returns_false():
    assert RobotTruthVerifier().verify(_claim(), _bundle(_evidence(1, "empty", 0.9))) is TruthVerdict.FALSE


def test_single_sensor_below_confidence_threshold_returns_unknown():
    assert RobotTruthVerifier().verify(_claim(), _bundle(_evidence(1, "obstacle", 0.5))) is TruthVerdict.UNKNOWN


def test_two_agreeing_sensors_supporting_claim_return_true():
    bundle = _bundle(_evidence(1, "obstacle"), _evidence(2, "obstacle", 0.88, "camera"))
    assert RobotTruthVerifier().verify(_claim(), bundle) is TruthVerdict.TRUE


def test_two_agreeing_sensors_contradicting_claim_return_false():
    bundle = _bundle(_evidence(1, "empty"), _evidence(2, "empty", 0.88, "camera"))
    assert RobotTruthVerifier().verify(_claim(), bundle) is TruthVerdict.FALSE


def test_conflicting_sensors_return_unknown():
    bundle = _bundle(_evidence(1, "obstacle"), _evidence(2, "empty", 0.91, "camera"))
    assert RobotTruthVerifier().verify(_claim(), bundle) is TruthVerdict.UNKNOWN


def test_two_supporting_and_one_contradicting_sensor_return_unknown():
    bundle = _bundle(
        _evidence(1, "obstacle"),
        _evidence(2, "obstacle", 0.88, "camera"),
        _evidence(3, "empty", 0.97, "lidar"),
    )
    assert RobotTruthVerifier().verify(_claim(), bundle) is TruthVerdict.UNKNOWN


def test_empty_bundle_returns_unknown():
    assert RobotTruthVerifier().verify(_claim(), _bundle()) is TruthVerdict.UNKNOWN


def test_supports_robot_cell_state_and_obstacle_present_claim_types():
    verifier = RobotTruthVerifier()
    assert verifier.supports_claim_type("cell_state") is True
    assert verifier.supports_claim_type("obstacle_present") is True


def test_does_not_support_agent_file_content_claim_type():
    assert RobotTruthVerifier().supports_claim_type("file_content") is False


def test_evidence_bundle_accepts_multiple_observations_without_contract_changes():
    bundle = _bundle(_evidence(1, "obstacle"), _evidence(2, "obstacle", 0.9, "camera"))
    assert len(bundle.evidence) == 2
    assert isinstance(bundle.evidence, tuple)
    assert set(TruthVerdict) == {TruthVerdict.TRUE, TruthVerdict.FALSE, TruthVerdict.UNKNOWN}


def test_verdict_ignores_claim_source_trust_and_provenance():
    verifier = RobotTruthVerifier()
    claim = _claim(source_id="untrusted-claim-origin")
    bundle = _bundle(_evidence(1, "obstacle", source_id="sensor-with-failed-provenance"))
    assert verifier.verify(claim, bundle) is TruthVerdict.TRUE


def test_lidar_and_camera_relevant_readings_return_true():
    lidar = _evidence(1, "obstacle", 0.9, "lidar")
    camera = _evidence(2, "obstacle", 0.9, "camera")
    assert RobotTruthVerifier().verify(_claim(), _bundle(lidar, camera)) is TruthVerdict.TRUE


def test_irrelevant_low_confidence_imu_makes_unfiltered_bundle_unknown():
    imu = Evidence({
        "observation_id": "robot-imu-3",
        "source_id": "imu",
        "source_kind": "SENSOR",
        "observed_sequence": 3,
        "content_type": "robot.imu.v1",
        "content": {"acceleration": (0.01, 0.02, 0.03)},
        "declared_confidence": 0.6,
    })
    bundle = _bundle(_evidence(1, "obstacle", 0.9, "lidar"),
                     _evidence(2, "obstacle", 0.9, "camera"), imu)
    assert RobotTruthVerifier().verify(_claim(), bundle) is TruthVerdict.UNKNOWN


def test_equal_sequence_agreeing_robot_observations_return_true():
    # Robot evaluates every reading, rather than selecting a latest item.
    # Equal sequence is not itself ambiguous when all readings agree.
    bundle = _bundle(
        _evidence(5, "obstacle", 0.95, "lidar"),
        _evidence(5, "obstacle", 0.95, "camera"),
    )
    assert RobotTruthVerifier().verify(_claim(), bundle) is TruthVerdict.TRUE


def test_equal_sequence_conflicting_robot_observations_return_unknown():
    bundle = _bundle(
        _evidence(5, "obstacle", 0.95, "lidar"),
        _evidence(5, "empty", 0.95, "camera"),
    )
    assert RobotTruthVerifier().verify(_claim(), bundle) is TruthVerdict.UNKNOWN
