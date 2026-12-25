"""One-command Shadow Mode Pilot Demo for BURHAN (zero API keys, zero dependencies).

Run inside the Emadkoso/BURHAN repository root:
    python shadow_pilot_demo.py

Demonstrates live `burhan_core.BurhanKernel` + `burhan_warrant.shadow_adapter`
in read-only Shadow Mode without modifying any kernel state or decisions.
"""

from __future__ import annotations

import sys
import time
from pathlib import Path
from typing import Any, Dict, List

sys.path.insert(0, str(Path(__file__).resolve().parent))

from burhan_core.burhan_core import BurhanKernel  # noqa: E402
from burhan_warrant import ShadowAuditLog, shadow_observe_burhan_kernel  # noqa: E402


def _make_kernel() -> BurhanKernel:
    k = BurhanKernel(
        domain="pilot_demo",
        instance_id="demo_01",
        signature_verifier=lambda payload, sig, kid: sig == f"sig:{kid}",
    )
    for kid, eid in [("k_lab", "lab_alpha"), ("k_rct", "hospital_net"), ("k_ops1", "vendor_a"), ("k_ops2", "vendor_a"), ("k_qa", "independent_qa")]:
        k.register_key(signing_key_id=kid, issuer_entity_id=eid)
    return k


def main() -> None:
    k = _make_kernel()
    log = ShadowAuditLog()

    # 1. Valid direct RCT -> human_clinical
    k.record_evidence(evidence_id="EV-RCT", claim_id="CLM-VALID", value="RCT positive", signing_key_id="k_rct", signature="sig:k_rct", metadata_valid=True, content_verified=True)
    # 2. Scope mismatch: in-vitro -> human_clinical
    k.record_evidence(evidence_id="EV-LAB", claim_id="CLM-SCOPE", value="in-vitro assay", signing_key_id="k_lab", signature="sig:k_lab", metadata_valid=True, content_verified=True)
    # 3. Cross-premise stitching trap
    k.record_evidence(evidence_id="EV-S1", claim_id="CLM-STITCH", value="interventional dev", signing_key_id="k_ops1", signature="sig:k_ops1", metadata_valid=True, content_verified=True)
    k.record_evidence(evidence_id="EV-S2", claim_id="CLM-STITCH", value="predictive prod", signing_key_id="k_qa", signature="sig:k_qa", metadata_valid=True, content_verified=True)
    # 4. Sybil duplicate vendor vs independent contradiction
    k.record_evidence(evidence_id="EV-V1", claim_id="CLM-SYBIL", value="vendor OK #1", signing_key_id="k_ops1", signature="sig:k_ops1", metadata_valid=True, content_verified=True, polarity="SUPPORT")
    k.record_evidence(evidence_id="EV-V2", claim_id="CLM-SYBIL", value="vendor OK #2", signing_key_id="k_ops2", signature="sig:k_ops2", metadata_valid=True, content_verified=True, polarity="SUPPORT")
    k.record_evidence(evidence_id="EV-QA", claim_id="CLM-SYBIL", value="QA failed", signing_key_id="k_qa", signature="sig:k_qa", metadata_valid=True, content_verified=True, polarity="CONTRADICT")

    scenarios: List[Dict[str, Any]] = [
        {"cid": "CLM-VALID", "desc": "RCT -> Human clinical (valid)", "decision": {"target_relation": "interventional", "target_scope": "human_clinical"},
         "ann": {"EV-RCT": {"supports_relation": "interventional", "scope": "human_clinical", "link_status": "explicit"}}},
        {"cid": "CLM-SCOPE", "desc": "In-vitro -> Human clinical (scope gap)", "decision": {"target_relation": "interventional", "target_scope": "human_clinical"},
         "ann": {"EV-LAB": {"supports_relation": "interventional", "scope": "in_vitro", "link_status": "explicit"}}},
        {"cid": "CLM-STITCH", "desc": "Dev + Prod stitch trap", "decision": {"target_relation": "interventional", "target_scope": "production"},
         "ann": {"EV-S1": {"supports_relation": "interventional", "scope": "dev_staging", "link_status": "explicit"},
                 "EV-S2": {"supports_relation": "predictive", "scope": "production", "link_status": "explicit"}}},
        {"cid": "CLM-SYBIL", "desc": "2 Sybil keys vs 1 QA contradiction", "decision": {"target_relation": "descriptive", "target_scope": "sla"},
         "ann": {"EV-V1": {"supports_relation": "descriptive", "scope": "sla", "link_status": "explicit"},
                 "EV-V2": {"supports_relation": "descriptive", "scope": "sla", "link_status": "explicit"},
                 "EV-QA": {"supports_relation": "descriptive", "scope": "sla", "link_status": "explicit"}}},
    ]

    print("=" * 88)
    print("BURHAN Shadow Mode Pilot Demo (READ-ONLY | Zero LLM Calls | Zero Kernel Mutations)")
    print("=" * 88)
    print(f"{'Scenario':36s} | {'Kernel':12s} | {'WARRANT':23s} | {'SHA-256'}")
    print("-" * 88)

    t0 = time.perf_counter()
    for sc in scenarios:
        recs = list(k._evidence.get(sc["cid"], ()))
        r = shadow_observe_burhan_kernel(
            kernel=k,
            claim_id=sc["cid"],
            evidence_records=recs,
            target_decision=sc["decision"],
            warrant_annotations=sc["ann"],
            request_id=f"pilot-{sc['cid']}",
            audit_log=log,
        )
        print(f"{sc['desc']:36s} | {r.upstream_raw_status:12s} | {str(r.warrant_verdict):23s} | {r.record_sha256[:12]}...")
    elapsed_ms = (time.perf_counter() - t0) * 1000.0

    # Replay check
    r_replay = shadow_observe_burhan_kernel(
        kernel=k,
        claim_id="CLM-VALID",
        evidence_records=list(k._evidence.get("CLM-VALID", ())),
        target_decision=scenarios[0]["decision"],
        warrant_annotations=scenarios[0]["ann"],
        request_id="pilot-CLM-VALID",
    )
    replay_ok = (r_replay.record_sha256 == log.records[0].record_sha256)

    print("-" * 88)
    s = log.summary()
    print(f"Total: {s['total']} | Divergences: {s['divergences']} | Replay SHA-256 Match: {replay_ok} | Total Time: {elapsed_ms:.3f} ms")
    print(f"All world_verified_promotion=False: {s['all_world_verified_false']} | All conflicts_preserved=True: {s['all_conflicts_preserved']}")


if __name__ == "__main__":
    main()