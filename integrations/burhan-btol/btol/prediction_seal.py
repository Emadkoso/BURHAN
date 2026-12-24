"""Ed25519 prediction sealing with explicit time-trust metadata."""
from __future__ import annotations
import base64
import hashlib
import json
from typing import Any, Dict
from .clock_provider import ClockProvider

def _canonical(value: Dict[str, Any]) -> bytes:
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False, allow_nan=False).encode("utf-8")

def seal_prediction(*, turn_id: str, n: int, prediction: Any, model_version: str,
                    input_hash: str, previous_state_hash: str, monotonic_sequence: int,
                    private_key: Any, clock: ClockProvider) -> Dict[str, Any]:
    reading = clock.now()
    record = {
        "schema": "btol.prediction-seal.v1", "turn_id": turn_id, "n": n,
        "prediction": prediction, "model_version": model_version,
        "input_hash": input_hash, "previous_state_hash": previous_state_hash,
        "monotonic_sequence": monotonic_sequence,
        "seal_monotonic_ns": reading.monotonic_ns,
        "seal_timestamp_utc": reading.timestamp_utc,
        "timestamp_trusted": reading.trusted,
    }
    payload = _canonical(record)
    signature = private_key.sign(payload)
    return {"record": record, "record_sha256": hashlib.sha256(payload).hexdigest(),
            "signature_ed25519": base64.b64encode(signature).decode("ascii")}

def verify_prediction_seal(sealed: Dict[str, Any], public_key: Any) -> bool:
    try:
        payload = _canonical(sealed["record"])
        if hashlib.sha256(payload).hexdigest() != sealed["record_sha256"]:
            return False
        public_key.verify(base64.b64decode(sealed["signature_ed25519"], validate=True), payload)
        return True
    except Exception:
        return False
