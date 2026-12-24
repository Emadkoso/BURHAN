from btol.idempotency_store import IdempotencyStore
from btol.observer import BTOLObserver

def test_phi_non_interference(tmp_path):
    a = BTOLObserver(IdempotencyStore(str(tmp_path / "a.sqlite")))
    b = BTOLObserver(IdempotencyStore(str(tmp_path / "b.sqlite")))
    record = {"prediction_error": 0.125, "outcome_status": "EVALUABLE"}
    low = a.observe_and_close(turn_id="same", n=1, active=True, phi=0.0, learning_record=record)
    high = b.observe_and_close(turn_id="same", n=1, active=True, phi=1.0, learning_record=record)
    assert low.accepted and high.accepted
    assert low.state == high.state
    assert low.telemetry["phi"] == 0.0 and high.telemetry["phi"] == 1.0

def test_inactive_window_does_not_store(tmp_path):
    observer = BTOLObserver(IdempotencyStore(str(tmp_path / "inactive.sqlite")))
    result = observer.observe_and_close(turn_id="t", n=1, active=False, phi=0.5, learning_record={"x": 1})
    assert result.status == "INACTIVE" and not result.accepted
    assert observer.store.get("t", 1) is None

def test_duplicate_closure_does_not_advance_state_chain(tmp_path):
    observer = BTOLObserver(IdempotencyStore(str(tmp_path / "duplicate.sqlite")))
    first = observer.observe_and_close(turn_id="t", n=1, active=True, phi=0.2, learning_record={"x": 1})
    sequence_after_first = observer.chain.monotonic_sequence
    duplicate = observer.observe_and_close(turn_id="t", n=1, active=True, phi=0.9, learning_record={"x": 1})
    assert first.accepted and duplicate.status == "REJECT_DUPLICATE"
    assert observer.chain.monotonic_sequence == sequence_after_first
