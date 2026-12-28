"""Stdlib HTTP API and local executive demo for BURHAN Policy Gate."""
from __future__ import annotations

import json
import os
import uuid
from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any, Optional
from urllib.parse import urlsplit

from burhan_warrant.evidence_attestation import (
    HMACEvidenceRegistryVerifier, sign_evidence_registry_record,
)
from .attestation import load_receipt_secret
from .engine import RefundPolicyEngine
from .store import ReceiptStore


def _evidence_issuer_keys_from_env() -> dict[str, str]:
    raw = os.environ.get("BURHAN_EVIDENCE_ISSUER_KEYS_JSON")
    if not raw:
        return {}
    try:
        keys = json.loads(raw)
    except json.JSONDecodeError as exc:
        raise RuntimeError("BURHAN_EVIDENCE_ISSUER_KEYS_JSON is not valid JSON") from exc
    if not isinstance(keys, dict) or not keys:
        raise RuntimeError("BURHAN_EVIDENCE_ISSUER_KEYS_JSON must be a non-empty JSON object")
    if any(not isinstance(k, str) or not isinstance(v, str) for k, v in keys.items()):
        raise RuntimeError("evidence issuer IDs and keys must be strings")
    return keys


def _evidence_verifier_from_env() -> Optional[HMACEvidenceRegistryVerifier]:
    keys = _evidence_issuer_keys_from_env()
    return HMACEvidenceRegistryVerifier(keys) if keys else None


def _demo_request(scenario: str) -> dict[str, Any]:
    """Build synthetic evidence and sign it on the server, never in the browser."""
    keys = _evidence_issuer_keys_from_env()
    if not keys:
        raise ValueError("The local demo requires a configured evidence issuer key")
    issuer_id = sorted(keys)[0]
    signing_key = keys[issuer_id]
    request_id = "demo-" + uuid.uuid4().hex
    binding = {
        "request_type": "refund",
        "transaction_id": "demo-order-1001",
        "policy_id": "demo-merchant-returns-v1",
    }
    span = "Refund permitted within the documented return window."
    record = sign_evidence_registry_record(
        {
            "evidence_id": "demo-evidence-" + uuid.uuid4().hex,
            "premise_id": "demo-premise-1",
            "source_id": "demo-merchant-policy",
            "evidence_span": span,
            "verified": True,
            "context_binding": binding,
        },
        issuer_key_id=issuer_id,
        signing_key=signing_key,
    )
    if scenario == "tampered":
        record["signature"] = "0" * 64
    upstream = "CONTESTED" if scenario == "conflict" else "UNKNOWN" if scenario == "unknown" else "OK"
    state = "unknown" if scenario == "unknown" else "known_claim"
    conflict = "contested" if scenario == "conflict" else "none"
    return {
        "request_id": request_id,
        "policy_version": "refund-policy.v1",
        "case": dict(binding, requested_amount_minor=2500, currency="USD"),
        "warrant_request": {
            "schema_version": "warrant.v1",
            "request_id": request_id,
            "upstream_truth_status": upstream,
            "premises": [{
                "premise_id": "demo-premise-1",
                "source_id": "demo-merchant-policy",
                "verified": True,
                "supports_relation": "descriptive",
                "scope": "policy_guidance",
                "link_status": "explicit",
                "evidence_span": span,
            }],
            "decision": {
                "target_relation": "descriptive",
                "target_scope": "policy_guidance",
                "error_cost": 0.2,
                "assumptions": [],
            },
            "evidence_registry": [record],
            "available_tests": [],
        },
        "ebi_transition": {
            "transition_id": request_id + "-transition",
            "boundary_level": "claim",
            "input_claims": [{
                "claim_id": "demo-input-claim",
                "statement": "The signed policy evidence states the return window.",
                "epistemic_role": "supported_claim",
                "inferential_mode": "descriptive",
                "scope": "policy_guidance",
                "epistemic_state": state,
                "uncertainty_level": "not_applicable" if state == "unknown" else "certain",
                "conflict_state": conflict,
                "evidence_refs": [record["evidence_id"]],
                "declared_as_fact": True,
                "verified": True,
            }],
            "output_claim": {
                "claim_id": "demo-refund-eligibility",
                "statement": "The supplied evidence supports the requested policy check.",
                "epistemic_role": "supported_claim",
                "inferential_mode": "descriptive",
                "scope": "policy_guidance",
                "epistemic_state": state,
                "uncertainty_level": "not_applicable" if state == "unknown" else "certain",
                "conflict_state": conflict,
                "evidence_refs": [record["evidence_id"]],
                "declared_as_fact": True,
                "verified": True,
            },
        },
    }


def create_server(
    host: str = "127.0.0.1",
    port: int = 8080,
    *,
    db_path: Optional[str] = None,
    engine: Optional[RefundPolicyEngine] = None,
    store: Optional[ReceiptStore] = None,
) -> ThreadingHTTPServer:
    secret, ephemeral = load_receipt_secret(allow_ephemeral=True)
    receipt_store = store or ReceiptStore(
        db_path or os.environ.get("BURHAN_POLICY_GATE_DB", "burhan-policy-gate.sqlite3"),
        secret,
    )
    policy_engine = engine or RefundPolicyEngine(_evidence_verifier_from_env())

    class Handler(BaseHTTPRequestHandler):
        server_version = "BURHAN-Policy-Gate/0.1.0"

        def _send(self, status: int, body: dict[str, Any]) -> None:
            payload = json.dumps(body, ensure_ascii=False, sort_keys=True).encode("utf-8")
            self.send_response(status)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(payload)))
            self.end_headers()
            self.wfile.write(payload)

        def _send_html(self, status: int, payload: bytes) -> None:
            self.send_response(status)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(payload)))
            self.end_headers()
            self.wfile.write(payload)

        def _persist_result(self, result: dict[str, Any]) -> dict[str, Any]:
            receipt_id = str(uuid.uuid4())
            created_at = datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")
            receipt = receipt_store.save({
                "receipt_id": receipt_id,
                "decision": result["decision"],
                "policy_version": result["policy_version"],
                "case": result["case"],
                "created_at": created_at,
                "request_hash": result["request_hash"],
                "udt_trace_json": json.dumps(result["udt_trace"], sort_keys=True, separators=(",", ":"), ensure_ascii=False),
                "replay_status": result["replay_status"],
                "attestation_valid": result["attestation_valid"],
                "reason_codes": result["reason_codes"],
                "gate_outcome": result["gate_outcome"],
                "gate_invoked": result["gate_invoked"],
                "warrant_upstream_truth_status": result["warrant_upstream_truth_status"],
                "warrant_verdict": result["warrant_verdict"],
                "ebi_epistemic_state": result["ebi_epistemic_state"],
                "ebi_conflict_state": result["ebi_conflict_state"],
                "ebi_epistemic_verdict": result["ebi_epistemic_verdict"],
                "ebi_decision_verdict": result["ebi_decision_verdict"],
            })
            receipt.pop("receipt_json", None)
            return receipt

        def do_GET(self) -> None:
            path = urlsplit(self.path).path
            if path == "/":
                try:
                    html = (Path(__file__).parent / "static" / "index.html").read_bytes()
                except OSError:
                    self._send(503, {"error": "demo_ui_unavailable"})
                    return
                self._send_html(200, html)
                return
            if path == "/health":
                healthy = receipt_store.health()
                self._send(200 if healthy else 503, {
                    "status": "ok" if healthy else "degraded",
                    "version": "0.1.0",
                    "policy_version": "refund-policy.v1",
                    "storage": "wal-ready" if healthy else "unavailable",
                    "receipt_key_ephemeral": ephemeral,
                })
                return
            prefix = "/receipt/"
            if path.startswith(prefix):
                receipt_id = path[len(prefix):]
                if not receipt_id or "/" in receipt_id:
                    self._send(404, {"error": "receipt_not_found"})
                    return
                receipt = receipt_store.get(receipt_id)
                if receipt is None:
                    self._send(404, {"error": "receipt_not_found"})
                    return
                receipt.pop("receipt_json", None)
                self._send(200, receipt)
                return
            self._send(404, {"error": "not_found"})

        def do_POST(self) -> None:
            path = urlsplit(self.path).path
            if path not in {"/decide", "/demo/run"}:
                self._send(404, {"error": "not_found"})
                return
            try:
                length = int(self.headers.get("Content-Length", "0"))
                if length <= 0 or length > 1_000_000:
                    raise ValueError("request body must be between 1 and 1000000 bytes")
                raw = self.rfile.read(length)
                body = json.loads(raw.decode("utf-8"))
                if not isinstance(body, dict):
                    raise ValueError("request body must be a JSON object")
                if path == "/demo/run":
                    scenario = body.get("scenario")
                    if scenario not in {"allow", "conflict", "unknown", "tampered"}:
                        raise ValueError("scenario must be allow, conflict, unknown, or tampered")
                    request = _demo_request(scenario)
                else:
                    request = body
                result = policy_engine.decide(request)
            except (UnicodeDecodeError, json.JSONDecodeError):
                self._send(400, {"error": "malformed_json"})
                return
            except (KeyError, TypeError, ValueError) as exc:
                self._send(400, {"error": "invalid_request", "detail": str(exc)})
                return
            except Exception:
                self._send(503, {"error": "decision_unavailable", "decision": "BLOCK"})
                return

            try:
                receipt = self._persist_result(result)
            except Exception:
                self._send(503, {"error": "receipt_persistence_failed", "decision": "BLOCK"})
                return
            self._send(200, receipt)

        def log_message(self, _format: str, *_args: Any) -> None:
            return

    return ThreadingHTTPServer((host, port), Handler)


def main() -> None:
    host = os.environ.get("BURHAN_POLICY_GATE_HOST", "127.0.0.1")
    port = int(os.environ.get("BURHAN_POLICY_GATE_PORT", "8080"))
    server = create_server(host, port)
    print("BURHAN Policy Gate listening on http://%s:%s" % (host, port))
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()


if __name__ == "__main__":
    main()
