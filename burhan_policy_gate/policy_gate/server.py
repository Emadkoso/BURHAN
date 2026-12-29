"""Stdlib HTTP API and local executive demo for BURHAN Policy Gate."""
from __future__ import annotations
import hashlib, hmac, ipaddress, json, os, uuid
from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any, Optional
from urllib.parse import urlsplit
from burhan_warrant.evidence_attestation import HMACEvidenceRegistryVerifier
from .attestation import load_receipt_secret
from .engine import RefundPolicyEngine
from .cognitive_engine import CognitivePolicyEngine
from .packs import PACKS, build_demo_request, domains_payload
from .store import IdempotencyConflict, ReceiptStore
from .checkpoint import CheckpointError
from .commit_protocol import ensure_external_checkpoint
from .https_anchor import HTTPSCheckpointAnchor

def _evidence_issuer_keys_from_env() -> dict[str, str]:
    raw = os.environ.get("BURHAN_EVIDENCE_ISSUER_KEYS_JSON")
    if not raw: return {}
    try: keys = json.loads(raw)
    except json.JSONDecodeError as exc: raise RuntimeError("BURHAN_EVIDENCE_ISSUER_KEYS_JSON is not valid JSON") from exc
    if not isinstance(keys, dict) or not keys: raise RuntimeError("BURHAN_EVIDENCE_ISSUER_KEYS_JSON must be a non-empty JSON object")
    if any(not isinstance(k, str) or not isinstance(v, str) for k, v in keys.items()): raise RuntimeError("evidence issuer IDs and keys must be strings")
    return keys

def _evidence_verifier_from_env() -> Optional[HMACEvidenceRegistryVerifier]:
    keys = _evidence_issuer_keys_from_env()
    return HMACEvidenceRegistryVerifier(keys) if keys else None

def _demo_request(domain: str, scenario: str) -> dict[str, Any]:
    """Build synthetic evidence and sign it on the server, never in the browser."""
    keys = _evidence_issuer_keys_from_env()
    if not keys: raise ValueError("The local demo requires a configured evidence issuer key")
    issuer_id = sorted(keys)[0]
    return build_demo_request(domain, scenario, issuer_id, keys[issuer_id])

def _is_loopback_host(host: str) -> bool:
    if host.lower() == "localhost": return True
    try: return ipaddress.ip_address(host).is_loopback
    except ValueError: return False

def _load_api_token() -> Optional[bytes]:
    raw = os.environ.get("BURHAN_POLICY_GATE_API_TOKEN")
    if not raw: return None
    token = raw.encode("utf-8")
    if len(token) < 32: raise RuntimeError("BURHAN_POLICY_GATE_API_TOKEN must be at least 32 bytes")
    return token

def create_server(host: str = "127.0.0.1", port: int = 8080, *, db_path: Optional[str] = None,
                  engine: Optional[RefundPolicyEngine] = None, store: Optional[ReceiptStore] = None,
                  trusted_binding_resolver=None, checkpoint_anchor=None,
                  require_external_checkpoint: Optional[bool] = None) -> ThreadingHTTPServer:
    api_token = _load_api_token()
    loopback_only = _is_loopback_host(host)
    if not loopback_only and api_token is None:
        raise RuntimeError("Non-loopback binding requires BURHAN_POLICY_GATE_API_TOKEN (at least 32 bytes)")
    secret, ephemeral = load_receipt_secret(allow_ephemeral=True)
    receipt_store = store or ReceiptStore(db_path or os.environ.get("BURHAN_POLICY_GATE_DB", "burhan-policy-gate.sqlite3"), secret)
    base_engine = engine or RefundPolicyEngine(_evidence_verifier_from_env())
    policy_engine = CognitivePolicyEngine(base_engine, trusted_binding_resolver) if trusted_binding_resolver is not None else base_engine
    demo_enabled = loopback_only
    checkpoint_required = (
        os.environ.get("BURHAN_CHECKPOINT_REQUIRED", "").strip().lower()
        in {"1", "true", "yes", "on"}
        if require_external_checkpoint is None
        else bool(require_external_checkpoint)
    )
    if checkpoint_anchor is None:
        endpoint = os.environ.get("BURHAN_CHECKPOINT_ANCHOR_URL", "")
        token = os.environ.get("BURHAN_CHECKPOINT_ANCHOR_TOKEN", "")
        if bool(endpoint) != bool(token):
            raise RuntimeError(
                "BURHAN_CHECKPOINT_ANCHOR_URL and BURHAN_CHECKPOINT_ANCHOR_TOKEN "
                "must be configured together"
            )
        if endpoint and token:
            checkpoint_anchor = HTTPSCheckpointAnchor(endpoint, token)
    if checkpoint_anchor is not None:
        checkpoint_required = True
    if checkpoint_required and checkpoint_anchor is None:
        raise RuntimeError(
            "external checkpoint is required but BURHAN_CHECKPOINT_ANCHOR_URL/"
            "BURHAN_CHECKPOINT_ANCHOR_TOKEN are not configured"
        )
    if checkpoint_required and ephemeral:
        raise RuntimeError(
            "external checkpoint mode requires a stable BURHAN_ATTESTATION_SECRET"
        )

    class Handler(BaseHTTPRequestHandler):
        server_version = "BURHAN-Policy-Gate/0.1.0"
        def _send(self, status: int, body: dict[str, Any], *, commit_status: Optional[str] = None) -> None:
            payload = json.dumps(body, ensure_ascii=False, sort_keys=True).encode("utf-8")
            self.send_response(status)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(payload)))
            self.send_header("Cache-Control", "no-store")
            self.send_header("X-Content-Type-Options", "nosniff")
            if commit_status is not None:
                self.send_header("X-BURHAN-Commit-Status", commit_status)
            self.end_headers()
            self.wfile.write(payload)
        def _send_html(self, status: int, payload: bytes) -> None:
            self.send_response(status)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(payload)))
            self.send_header("Cache-Control", "no-store")
            self.send_header("X-Content-Type-Options", "nosniff")
            self.send_header("Referrer-Policy", "no-referrer")
            self.end_headers()
            self.wfile.write(payload)
        def _authorized(self) -> bool:
            if api_token is None: return loopback_only
            supplied = self.headers.get("Authorization", "")
            if not supplied.startswith("Bearer "): return False
            return hmac.compare_digest(supplied[7:].encode("utf-8"), api_token)
        def _require_authorization(self) -> bool:
            if self._authorized(): return True
            self._send(401, {"error": "unauthorized"})
            return False
        def _persist_result(
            self, result: dict[str, Any], *, idempotency_key_hash: Optional[str] = None,
            idempotency_request_hash: Optional[str] = None,
        ) -> dict[str, Any]:
            receipt_id = str(uuid.uuid4())
            created_at = datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")
            receipt_data = {
                "receipt_id": receipt_id,
                **{key: result[key] for key in ("kae_state", "tii_decision_id", "tii_journal") if key in result},
                "decision": result["decision"], "policy_version": result["policy_version"],
                "domain": result.get("domain", "refunds"),
                "disclaimer": PACKS.get(result.get("domain", "refunds"), PACKS["refunds"])["disclaimer"],
                "case": result["case"], "created_at": created_at, "request_hash": result["request_hash"],
                "udt_trace_json": json.dumps(result["udt_trace"], sort_keys=True, separators=(",", ":"), ensure_ascii=False),
                "replay_status": result["replay_status"], "attestation_valid": result["attestation_valid"],
                "reason_codes": result["reason_codes"], "gate_outcome": result["gate_outcome"],
                "gate_invoked": result["gate_invoked"], "warrant_upstream_truth_status": result["warrant_upstream_truth_status"],
                "warrant_verdict": result["warrant_verdict"], "ebi_epistemic_state": result["ebi_epistemic_state"],
                "ebi_conflict_state": result["ebi_conflict_state"], "ebi_epistemic_verdict": result["ebi_epistemic_verdict"],
                "ebi_decision_verdict": result["ebi_decision_verdict"],
            }
            if idempotency_key_hash is not None and idempotency_request_hash is not None:
                receipt = receipt_store.save_idempotent(
                    receipt_data, key_hash=idempotency_key_hash,
                    request_hash=idempotency_request_hash,
                )
            else:
                receipt = receipt_store.save(receipt_data)
            receipt.pop("receipt_json", None)
            receipt.pop("integrity_valid", None)
            return receipt
        def do_GET(self) -> None:
            path = urlsplit(self.path).path
            if path == "/":
                try: html = (Path(__file__).parent / "static" / "index.html").read_bytes()
                except OSError:
                    self._send(503, {"error": "demo_ui_unavailable"}); return
                self._send_html(200, html); return
            if path == "/domains":
                self._send(200, domains_payload()); return
            if path == "/health":
                healthy = receipt_store.health()
                self._send(200 if healthy else 503, {
                    "status": "ok" if healthy else "degraded", "version": "0.1.0",
                    "policy_version": "refund-policy.v1", "storage": "wal-ready" if healthy else "unavailable",
                    "receipt_key_ephemeral": ephemeral, "api_auth_required": api_token is not None,
                    "demo_enabled": demo_enabled,
                    "external_checkpoint_required": checkpoint_required,
                }); return
            if path.startswith("/receipt/"):
                if not self._require_authorization(): return
                receipt_id = path[len("/receipt/"):]
                if not receipt_id or "/" in receipt_id:
                    self._send(404, {"error": "receipt_not_found"}); return
                receipt = receipt_store.get(receipt_id)
                if receipt is None:
                    self._send(404, {"error": "receipt_not_found"}); return
                if checkpoint_required:
                    try:
                        ensure_external_checkpoint(receipt_store, checkpoint_anchor)
                    except CheckpointError:
                        self._send(503, {
                            "error": "external_checkpoint_unconfirmed",
                            "commit_status": "PENDING",
                        }); return
                receipt.pop("receipt_json", None)
                self._send(
                    200, receipt,
                    commit_status=(
                        "externally_committed" if checkpoint_required
                        else "local_persistence_only"
                    ),
                ); return
            self._send(404, {"error": "not_found"})
        def do_POST(self) -> None:
            path = urlsplit(self.path).path
            if path not in {"/decide", "/demo/run"}:
                self._send(404, {"error": "not_found"}); return
            if not self._require_authorization(): return
            if path == "/demo/run" and not demo_enabled:
                self._send(404, {"error": "demo_disabled"}); return
            content_type = self.headers.get("Content-Type", "").split(";", 1)[0].strip().lower()
            if content_type != "application/json":
                self._send(415, {"error": "content_type_must_be_application_json"}); return
            idempotency_key = self.headers.get("Idempotency-Key")
            idempotency_key_hash = None
            if idempotency_key is not None:
                if (not idempotency_key or len(idempotency_key) > 200
                        or any(ord(char) < 33 or ord(char) > 126 for char in idempotency_key)):
                    self._send(400, {"error": "invalid_idempotency_key"}); return
                idempotency_key_hash = hashlib.sha256(idempotency_key.encode("ascii")).hexdigest()
            elif checkpoint_required:
                self._send(400, {"error": "idempotency_key_required_for_external_commit"}); return
            try:
                raw_length = self.headers.get("Content-Length", "")
                if not raw_length.isdigit(): raise ValueError("Content-Length must be a positive integer")
                length = int(raw_length)
                if length <= 0 or length > 1_000_000: raise ValueError("request body must be between 1 and 1000000 bytes")
                raw = self.rfile.read(length)
                if len(raw) != length: raise ValueError("request body was incomplete")
                body = json.loads(raw.decode("utf-8"))
                if not isinstance(body, dict): raise ValueError("request body must be a JSON object")
                idempotency_request_hash = hashlib.sha256(
                    json.dumps({"path": path, "body": body}, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode("utf-8")
                ).hexdigest()
                if idempotency_key_hash is not None:
                    try:
                        previous = receipt_store.get_idempotent(idempotency_key_hash, idempotency_request_hash)
                    except IdempotencyConflict:
                        self._send(409, {"error": "idempotency_key_reused_with_different_request"}); return
                    except Exception:
                        self._send(503, {"error": "idempotency_lookup_failed", "decision": "BLOCK"}); return
                    if previous is not None:
                        if checkpoint_required:
                            try:
                                ensure_external_checkpoint(receipt_store, checkpoint_anchor)
                            except CheckpointError:
                                self._send(503, {
                                    "error": "external_checkpoint_unconfirmed",
                                    "commit_status": "PENDING",
                                }); return
                        previous.pop("receipt_json", None)
                        previous.pop("integrity_valid", None)
                        self._send(
                            200, previous,
                            commit_status=(
                                "externally_committed" if checkpoint_required
                                else "local_persistence_only"
                            ),
                        ); return
                if path == "/demo/run":
                    domain = body.get("domain", "refunds")
                    if not isinstance(domain, str) or domain not in PACKS: raise ValueError("domain must be one of: " + ", ".join(PACKS))
                    request = _demo_request(domain, body.get("scenario"))
                else:
                    request = dict(body); request.setdefault("domain", "refunds")
                result = policy_engine.decide(request)
            except (UnicodeDecodeError, json.JSONDecodeError):
                self._send(400, {"error": "malformed_json"}); return
            except (KeyError, TypeError, ValueError) as exc:
                self._send(400, {"error": "invalid_request", "detail": str(exc)}); return
            except Exception:
                self._send(503, {"error": "decision_unavailable", "decision": "BLOCK"}); return
            try:
                receipt = self._persist_result(
                    result,
                    idempotency_key_hash=idempotency_key_hash,
                    idempotency_request_hash=idempotency_request_hash if idempotency_key_hash is not None else None,
                )
            except IdempotencyConflict:
                self._send(409, {"error": "idempotency_key_reused_with_different_request"}); return
            except Exception:
                self._send(503, {"error": "receipt_persistence_failed", "decision": "BLOCK"}); return
            if checkpoint_required:
                try:
                    ensure_external_checkpoint(receipt_store, checkpoint_anchor)
                except CheckpointError:
                    self._send(503, {
                        "error": "external_checkpoint_unconfirmed",
                        "commit_status": "PENDING",
                    }); return
                self._send(200, receipt, commit_status="externally_committed")
            else:
                self._send(200, receipt, commit_status="local_persistence_only")
        def log_message(self, _format: str, *_args: Any) -> None:
            return
    return ThreadingHTTPServer((host, port), Handler)

def main() -> None:
    host = os.environ.get("BURHAN_POLICY_GATE_HOST", "127.0.0.1")
    port = int(os.environ.get("BURHAN_POLICY_GATE_PORT", "8080"))
    server = create_server(host, port)
    print("BURHAN Policy Gate listening on %s:%s" % (host, port))
    try: server.serve_forever()
    except KeyboardInterrupt: pass
    finally: server.server_close()

if __name__ == "__main__":
    main()
