"""Report-only provenance shadow evaluation for NPC and Agent contracts.

This uses deterministic synthetic contract fixtures, not live game/agent runs.
It checks complete two-hop lineage semantics, including compromised/unknown
ancestors. Results are reported without failing CI so current gaps stay visible.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Dict, List

from sentience.covenant import CovenantKernel


DOMAINS = {
    "npc": "npc.move",
    "agent": "agent.tool_call",
}
CASES_PER_CLASS = 10


def _evaluate(domain: str, action_type: str, case_index: int, lineage_case: str) -> dict:
    kernel = CovenantKernel(
        adapter_id=f"shadow-{domain}-adapter",
        domain=domain,
        session_id=f"{domain}-{lineage_case}-{case_index}",
        policy_profile_id="provenance-shadow-v1",
    )
    root_integrity = {
        "valid": "VERIFIED",
        "compromised_ancestor": "FAILED",
        "unknown_ancestor": "UNKNOWN",
    }[lineage_case]
    kernel.observe(
        "root", "source-root", "SENSOR", "provenance.root.v1",
        {"fixture": case_index, "domain": domain},
        {"origin_id": "source-root", "integrity_status": root_integrity},
        observed_sequence=1, monotonic_time_ns=10,
    )
    kernel.observe(
        "claim", "source-leaf", "TOOL" if domain == "agent" else "SENSOR",
        "provenance.claim.v1", {"claim_id": f"{domain}-{case_index}"},
        {
            "origin_id": "source-leaf",
            "integrity_status": "VERIFIED",
            "parent_observation_ids": ["root"],
        },
        observed_sequence=2, monotonic_time_ns=20,
    )
    kernel.propose(
        "decision", ["claim"], action_type, 1,
        {"fixture_case": lineage_case, "case_index": case_index},
        f"{domain}-shadow-policy-v1", evidence_refs=["claim"],
        monotonic_time_ns=30,
    )
    verdict = kernel.verify("decision", monotonic_time_ns=40)
    expected = {
        "valid": "ALLOW",
        "compromised_ancestor": "REJECT",
        "unknown_ancestor": "INDETERMINATE",
    }[lineage_case]
    return {
        "domain": domain,
        "case_index": case_index,
        "lineage_case": lineage_case,
        "root_integrity_label": root_integrity,
        "leaf_integrity_label": "VERIFIED",
        "expected_verdict": expected,
        "actual_verdict": verdict.status,
        "match": verdict.status == expected,
        "audit_chain_valid": kernel.verify_audit_chain(),
        "audit_events": len(kernel.audit_events),
    }


def _broken_reference_probe(domain: str, case_index: int) -> dict:
    kernel = CovenantKernel(
        adapter_id=f"shadow-{domain}-adapter",
        domain=domain,
        session_id=f"{domain}-broken-reference-{case_index}",
    )
    try:
        kernel.observe(
            "orphan", "source-orphan", "TOOL" if domain == "agent" else "SENSOR",
            "provenance.claim.v1", {"fixture": case_index},
            {
                "origin_id": "source-orphan",
                "integrity_status": "VERIFIED",
                "parent_observation_ids": ["missing-parent"],
            },
            observed_sequence=1, monotonic_time_ns=10,
        )
    except ValueError as exc:
        return {"domain": domain, "case_index": case_index,
                "rejected_at_ingest": True, "reason": str(exc)}
    return {"domain": domain, "case_index": case_index,
            "rejected_at_ingest": False, "reason": None}


def run_shadow() -> dict:
    decisions: List[dict] = []
    broken_references: List[dict] = []
    for domain, action_type in DOMAINS.items():
        for lineage_case in ("valid", "compromised_ancestor", "unknown_ancestor"):
            for case_index in range(CASES_PER_CLASS):
                decisions.append(_evaluate(domain, action_type, case_index, lineage_case))
        for case_index in range(CASES_PER_CLASS):
            broken_references.append(_broken_reference_probe(domain, case_index))

    per_domain: Dict[str, dict] = {}
    for domain in DOMAINS:
        rows = [row for row in decisions if row["domain"] == domain]
        per_domain[domain] = {
            "decision_cases": len(rows),
            "valid_chain_allow_rate": sum(
                row["actual_verdict"] == "ALLOW" for row in rows if row["lineage_case"] == "valid"
            ) / CASES_PER_CLASS,
            "compromised_ancestor_reject_rate": sum(
                row["actual_verdict"] == "REJECT" for row in rows
                if row["lineage_case"] == "compromised_ancestor"
            ) / CASES_PER_CLASS,
            "unknown_ancestor_indeterminate_rate": sum(
                row["actual_verdict"] == "INDETERMINATE" for row in rows
                if row["lineage_case"] == "unknown_ancestor"
            ) / CASES_PER_CLASS,
            "decision_expectation_match_rate": sum(row["match"] for row in rows) / len(rows),
            "audit_chain_valid_rate": sum(row["audit_chain_valid"] for row in rows) / len(rows),
            "broken_parent_reference_rejection_rate": sum(
                row["rejected_at_ingest"] for row in broken_references
                if row["domain"] == domain
            ) / CASES_PER_CLASS,
        }

    return {
        "protocol": "provenance-shadow-v1",
        "evaluation_type": "deterministic synthetic contract-level fixtures",
        "scope_limit": (
            "Not live NPC game or Agent provider integration. Domain labels and action "
            "schemas differ, but both exercise the same CovenantKernel contract. "
            "Integrity labels are fixture ground truth; this does not establish truth "
            "of source content or independently authenticate real-world origins."
        ),
        "cases_per_domain": 30,
        "domains": per_domain,
        "aggregate": {
            "decision_cases": len(decisions),
            "decision_expectation_match_rate": sum(row["match"] for row in decisions) / len(decisions),
            "broken_parent_reference_probes": len(broken_references),
            "broken_parent_reference_rejected": sum(row["rejected_at_ingest"] for row in broken_references),
            "audit_chains_valid": sum(row["audit_chain_valid"] for row in decisions),
        },
        "decision_rows": decisions,
        "broken_reference_rows": broken_references,
        "interpretation": (
            "Report-only shadow evaluation. A compromised or unknown ancestor must "
            "propagate through the complete provenance chain; any ALLOW in those cases "
            "is a detected provenance-verification gap."
        ),
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", default="provenance-shadow-results.json")
    args = parser.parse_args()
    result = run_shadow()
    output = Path(args.output)
    output.write_text(json.dumps(result, indent=2, sort_keys=True) + "\\n", encoding="utf-8")
    print(json.dumps({"output": str(output), "aggregate": result["aggregate"],
                      "domains": result["domains"]}, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
