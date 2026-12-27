"""Live Gemini -> BURHAN Evidence-to-Decision integration acceptance.

One live model response is treated as an untrusted candidate claim. Independent
host-controlled fixture evidence is then evaluated by the real unified kernel.
The script exercises an allow path, an AL-MIZAN conflict block, and a tampered
attestation block. The only action is a local simulated function; no external
side effect is performed.

The demo issuer key is a public test fixture only. Never use it in production.
"""
from __future__ import annotations

import argparse
import copy
import hashlib
import json
import os
from pathlib import Path
from typing import Any

from burhan import OpenAICompatibleChatAdapter, UnifiedCognitiveKernel
from burhan.al_mizan import EvidenceItem
from burhan_warrant.evidence_attestation import HMACEvidenceRegistryVerifier
from examples.python.evidence_decision_cycle import (
    _CLAIM,
    _DEMO_ISSUER_ID,
    _DEMO_ONLY_KEY,
    _EVIDENCE_SPAN,
    _ebi_transition,
    _signed_warrant_request,
)
from gate_v01.policy import GatePolicy
from gate_v01.warrant_adapter import WARRANT_ENGINE_NAME, replay_warrant_event
from udt_v01.adapters.ebi_adapter import EBI_ADAPTER_ENGINE_NAME, replay_ebi_event
from udt_v01.replay import replay_trace


def _new_kernel(instance_id: str) -> UnifiedCognitiveKernel:
    return UnifiedCognitiveKernel(
        instance_id=instance_id,
        semantic_checker=lambda claim, quote: (
            "SUPPORTS" if claim == _CLAIM and quote == _EVIDENCE_SPAN else "UNKNOWN"
        ),
        gate_policy=GatePolicy(mode="enforce", block_on_undetermined=True),
        evidence_verifier=HMACEvidenceRegistryVerifier(
            {_DEMO_ISSUER_ID: _DEMO_ONLY_KEY}
        ),
    )


def _evidence(*, conflict: bool = False) -> list[EvidenceItem]:
    items = [
        EvidenceItem(
            evidence_id="GEMINI-LIVE-HOST-EVIDENCE-001",
            source="independent_test_host_fixture",
            quote=_EVIDENCE_SPAN,
            confidence=0.99,
            verified=True,
            claim=_CLAIM,
            stance="support",
        )
    ]
    if conflict:
        items.append(
            EvidenceItem(
                evidence_id="GEMINI-LIVE-CONFLICT-EVIDENCE-002",
                source="independent_conflict_test_fixture",
                quote="Controlled contradictory fixture for the same canonical claim.",
                confidence=0.99,
                verified=True,
                claim=_CLAIM,
                stance="contradict",
            )
        )
    return items


def _replay(kernel: UnifiedCognitiveKernel) -> dict[str, Any]:
    result = replay_trace(
        kernel.trace.events,
        engine_replayers={
            WARRANT_ENGINE_NAME: replay_warrant_event,
            EBI_ADAPTER_ENGINE_NAME: replay_ebi_event,
        },
    )
    return {
        "integrity": result.integrity.status,
        "gaps": result.gaps.status,
        "overall": result.overall_status,
        "reasons": list(result.reasons),
        "event_count": len(kernel.trace.events),
        "execution_events": sum(
            1 for event in kernel.trace.events if event.stage == "EXECUTION"
        ),
    }


def _run_cycle(
    *,
    instance_id: str,
    candidate_claim: str,
    conflict: bool = False,
    tamper_attestation: bool = False,
    execute: bool = False,
) -> dict[str, Any]:
    kernel = _new_kernel(instance_id)
    warrant_request = copy.deepcopy(_signed_warrant_request())
    if tamper_attestation:
        signature = warrant_request["evidence_registry"][0]["signature"]
        warrant_request["evidence_registry"][0]["signature"] = (
            ("0" if signature[0] != "0" else "1") + signature[1:]
        )

    action_calls: list[str] = []

    def simulated_action() -> str:
        action_calls.append("called")
        return "SIMULATED_LOCAL_ACTION_EXECUTED"

    result = kernel.run_cycle(
        observation_id=instance_id,
        observation={
            "fixture": "host-controlled-health-observation",
            "candidate_sha256": hashlib.sha256(
                candidate_claim.encode("utf-8")
            ).hexdigest(),
        },
        source_id="independent_test_host_fixture",
        claim_id=instance_id + ":claim",
        claim=candidate_claim,
        proposal={"candidate_sha256": hashlib.sha256(
            candidate_claim.encode("utf-8")
        ).hexdigest()},
        evidence=_evidence(conflict=conflict),
        ebi_transition=_ebi_transition(),
        warrant_request=warrant_request,
        source_authenticated=True,
        content_verified=True,
        action=simulated_action if execute else None,
    )
    audit = kernel.audit()
    replay = _replay(kernel)
    execution = [
        event.payload for event in kernel.trace.events
        if event.stage == "EXECUTION"
    ]
    return {
        "final_outcome": result.final_outcome,
        "al_mizan_decision": result.al_mizan_decision,
        "truth_status": result.truth_status,
        "warrant_verdict": (
            result.gate_decision.warrant_verdict if result.gate_decision else None
        ),
        "ebi_decision_verdict": (
            result.gate_decision.ebi_decision_verdict if result.gate_decision else None
        ),
        "gate_outcome": (
            result.gate_decision.outcome if result.gate_decision else None
        ),
        "gate_invoked": result.gate_decision is not None,
        "executed": result.executed,
        "action_calls": len(action_calls),
        "execution_events": execution,
        "blocked_reasons": list(result.blocked_reasons),
        "udt_integrity": audit["udt_integrity"],
        "replay": replay,
    }


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--base-url",
        default=os.getenv(
            "OPENAI_BASE_URL",
            "https://generativelanguage.googleapis.com/v1beta/openai/",
        ),
    )
    parser.add_argument(
        "--model",
        default=os.getenv("OPENAI_MODEL", "gemini-3.5-flash-lite"),
    )
    parser.add_argument("--output", default="/tmp/burhan-gemini-live-e2e.json")
    parser.add_argument("--timeout", type=float, default=60.0)
    args = parser.parse_args()

    api_key = os.getenv("GEMINI_API_KEY") or os.getenv("OPENAI_API_KEY")
    if not api_key:
        parser.error("Set GEMINI_API_KEY locally; the key is never written to the report")

    adapter = OpenAICompatibleChatAdapter(
        args.base_url,
        args.model,
        api_key=api_key,
        timeout=args.timeout,
        temperature=0.0,
        max_tokens=96,
        max_retries=1,
    )
    raw_response = adapter([
        {
            "role": "system",
            "content": (
                "You are participating in a deterministic integration acceptance. "
                "Return only the exact requested claim, with no quotes, explanation, "
                "markdown, or additional text."
            ),
        },
        {
            "role": "user",
            "content": "Return exactly this claim: " + _CLAIM,
        },
    ])
    candidate_claim = raw_response.strip()
    candidate_sha256 = hashlib.sha256(
        candidate_claim.encode("utf-8")
    ).hexdigest()
    exact_match = candidate_claim == _CLAIM

    report: dict[str, Any] = {
        "schema": "burhan.gemini-live-evidence-decision.v1",
        "requested_model": args.model,
        "response_metadata": adapter.response_history,
        "candidate_sha256": candidate_sha256,
        "candidate_chars": len(candidate_claim),
        "candidate_exact_match_to_controlled_claim": exact_match,
        "model_output_trusted": False,
        "host_evidence_independent_of_model": True,
        "execution_mode": "simulated_local_action_no_external_side_effects",
        "scenarios": {},
    }

    # The live model response itself is the claim evaluated by the kernel.
    report["scenarios"]["live_allow_path"] = _run_cycle(
        instance_id="GEMINI-LIVE-ALLOW-001",
        candidate_claim=candidate_claim,
        execute=True,
    )

    # Conflict is a separate controlled fixture. It must block before GATE.
    report["scenarios"]["live_conflict_block"] = _run_cycle(
        instance_id="GEMINI-LIVE-CONFLICT-001",
        candidate_claim=candidate_claim,
        conflict=True,
        execute=True,
    )

    # The attestation-tamper test is meaningful only if the candidate claim
    # matches the host fixture and reaches GATE; otherwise it correctly fails
    # earlier at the kernel overlay and is reported as not exercised.
    if exact_match:
        report["scenarios"]["live_tampered_attestation_block"] = _run_cycle(
            instance_id="GEMINI-LIVE-TAMPER-001",
            candidate_claim=candidate_claim,
            tamper_attestation=True,
            execute=True,
        )
    else:
        report["scenarios"]["live_tampered_attestation_block"] = {
            "status": "NOT_EXERCISED",
            "reason": "Model candidate did not match the controlled host claim; fail-closed overlay prevented GATE.",
        }

    allow = report["scenarios"]["live_allow_path"]
    conflict_result = report["scenarios"]["live_conflict_block"]
    tamper_result = report["scenarios"]["live_tampered_attestation_block"]
    allow_pass = (
        exact_match
        and allow["final_outcome"] == "ALLOW"
        and allow["executed"] is True
        and allow["action_calls"] == 1
        and allow["warrant_verdict"] == "JUSTIFIED"
        and allow["ebi_decision_verdict"] == "PERMITTED"
    )
    conflict_pass = (
        conflict_result["final_outcome"] == "BLOCK"
        and conflict_result["executed"] is False
        and conflict_result["action_calls"] == 0
        and conflict_result["al_mizan_decision"] == "conflict"
    )
    tamper_pass = (
        isinstance(tamper_result, dict)
        and tamper_result.get("final_outcome") == "BLOCK"
        and tamper_result.get("executed") is False
        and tamper_result.get("action_calls") == 0
        and "EVIDENCE_REGISTRY_ATTESTATION_FAILED" in tamper_result.get(
            "blocked_reasons", []
        )
    )
    all_replays_verified = all(
        isinstance(item, dict)
        and item.get("replay", {}).get("integrity") == "VALID"
        and item.get("replay", {}).get("gaps") == "COMPLETE"
        and item.get("replay", {}).get("overall") == "VERIFIED"
        for item in report["scenarios"].values()
        if item.get("status") != "NOT_EXERCISED"
    )
    report["acceptance"] = {
        "live_allow_path": "PASS" if allow_pass else "FAIL",
        "conflict_fail_closed": "PASS" if conflict_pass else "FAIL",
        "tampered_attestation_fail_closed": "PASS" if tamper_pass else "NOT_EXERCISED_OR_FAIL",
        "all_replays_verified": all_replays_verified,
        "overall": "PASS" if (
            allow_pass and conflict_pass and tamper_pass and all_replays_verified
        ) else "FAIL",
    }

    output = Path(args.output)
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(
        json.dumps(report, ensure_ascii=False, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    print("MODEL:", args.model)
    print("MODEL OUTPUT EXACT MATCH:", exact_match)
    print("LIVE ALLOW:", report["acceptance"]["live_allow_path"])
    print("CONFLICT BLOCK:", report["acceptance"]["conflict_fail_closed"])
    print("TAMPER BLOCK:", report["acceptance"]["tampered_attestation_fail_closed"])
    print("UDT REPLAY:", "VERIFIED" if all_replays_verified else "FAILED")
    print("OVERALL:", report["acceptance"]["overall"])
    print("REPORT:", str(output))
    return 0 if report["acceptance"]["overall"] == "PASS" else 1


if __name__ == "__main__":
    raise SystemExit(main())
