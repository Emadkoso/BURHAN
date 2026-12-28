"""Three local refund-policy signatures; no paid API or external network dependency."""
from __future__ import annotations

import json
import os
import secrets
import sys
import tempfile
import threading
from pathlib import Path
from urllib.request import Request, urlopen

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "burhan_policy_gate"))
sys.path.insert(0, str(ROOT))

from burhan_warrant.evidence_attestation import HMACEvidenceRegistryVerifier, sign_evidence_registry_record
from policy_gate.engine import RefundPolicyEngine
from policy_gate.server import create_server
from policy_gate.store import ReceiptStore

ISSUER = "demo-merchant"
ISSUER_KEY = secrets.token_hex(32)


def make_request(request_id: str) -> dict:
    binding = {"request_type": "refund", "transaction_id": "demo-order-1001", "policy_id": "merchant-returns-v1"}
    evidence = sign_evidence_registry_record(
        {
            "evidence_id": "refund-policy-evidence",
            "premise_id": "refund-window",
            "source_id": "merchant-policy",
            "evidence_span": "Refunds are accepted within the published return window.",
            "verified": True,
            "context_binding": binding,
        },
        issuer_key_id=ISSUER,
        signing_key=ISSUER_KEY,
    )
    claim = {
        "claim_id": "return-window",
        "statement": "The published policy contains a return window.",
        "epistemic_role": "supported_claim",
        "inferential_mode": "descriptive",
        "scope": "policy_guidance",
        "epistemic_state": "known_claim",
        "uncertainty_level": "certain",
        "conflict_state": "none",
        "evidence_refs": ["refund-policy-evidence"],
        "declared_as_fact": True,
        "verified": True,
    }
    return {
        "request_id": request_id,
        "policy_version": "refund-policy.v1",
        "case": dict(binding, requested_amount_minor=2500, currency="USD"),
        "warrant_request": {
            "schema_version": "warrant.v1",
            "request_id": request_id,
            "upstream_truth_status": "OK",
            "premises": [{
                "premise_id": "refund-window",
                "source_id": "merchant-policy",
                "verified": True,
                "supports_relation": "descriptive",
                "scope": "policy_guidance",
                "link_status": "explicit",
                "evidence_span": "Refunds are accepted within the published return window.",
            }],
            "decision": {
                "target_relation": "descriptive",
                "target_scope": "policy_guidance",
                "error_cost": 0.2,
                "assumptions": [],
            },
            "evidence_registry": [evidence],
            "available_tests": [],
        },
        "ebi_transition": {
            "transition_id": request_id + "-transition",
            "boundary_level": "claim",
            "input_claims": [dict(claim)],
            "output_claim": dict(claim, claim_id="refund-eligibility"),
        },
    }


def post(base: str, payload: dict) -> dict:
    request = Request(
        base + "/decide",
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    with urlopen(request, timeout=5) as response:
        return json.loads(response.read().decode("utf-8"))


def main() -> int:
    os.environ.setdefault("BURHAN_ATTESTATION_SECRET", secrets.token_hex(32))
    with tempfile.TemporaryDirectory() as tmp:
        verifier = HMACEvidenceRegistryVerifier({ISSUER: ISSUER_KEY})
        engine = RefundPolicyEngine(verifier)
        store = ReceiptStore(str(Path(tmp) / "demo.sqlite3"), os.environ["BURHAN_ATTESTATION_SECRET"].encode("utf-8"))
        server = create_server("127.0.0.1", 0, engine=engine, store=store)
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        base = "http://127.0.0.1:%s" % server.server_address[1]
        try:
            allow = post(base, make_request("demo-allow"))
            conflict_request = make_request("demo-conflict")
            conflict_request["warrant_request"]["upstream_truth_status"] = "CONTESTED"
            conflict_request["ebi_transition"]["input_claims"][0]["conflict_state"] = "contested"
            conflict_request["ebi_transition"]["output_claim"]["conflict_state"] = "contested"
            conflict = post(base, conflict_request)
            tampered_request = make_request("demo-tampered")
            tampered_request["warrant_request"]["evidence_registry"][0]["signature"] = "0" * 64
            tampered = post(base, tampered_request)
            print("ALLOW:", allow["decision"], "| replay:", allow["replay_status"])
            print("BLOCK (conflict/unknown):", conflict["decision"], "| reasons:", ",".join(conflict["reason_codes"]))
            print("BLOCK (tampered attestation at GATE):", tampered["decision"], "| gate:", tampered["gate_outcome"])
        finally:
            server.shutdown()
            server.server_close()
            thread.join(timeout=2)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
