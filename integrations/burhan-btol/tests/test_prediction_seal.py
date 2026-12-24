import pytest
pytest.importorskip("cryptography")
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from btol.clock_provider import ClockProvider
from btol.prediction_seal import seal_prediction, verify_prediction_seal

def test_prediction_is_signed_and_verifiable():
    private = Ed25519PrivateKey.generate()
    sealed = seal_prediction(turn_id="t1", n=1, prediction=0.7, model_version="m1",
        input_hash="a"*64, previous_state_hash="0"*64, monotonic_sequence=1,
        private_key=private, clock=ClockProvider())
    assert sealed["record"]["timestamp_trusted"] is False
    assert sealed["record"]["seal_timestamp_utc"] is None
    assert verify_prediction_seal(sealed, private.public_key())
    sealed["record"]["prediction"] = 0.8
    assert not verify_prediction_seal(sealed, private.public_key())
