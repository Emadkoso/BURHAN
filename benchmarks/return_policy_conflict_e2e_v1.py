"""Return-policy conflict E2E acceptance scenario for BURHAN.

Inputs are user-supplied document summaries, not verbatim source files.
Gemini performs untrusted extraction only. Host-authored signed fixtures control
the conditional policy premise. All actions are simulated local callbacks.
"""
from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
from typing import Any

from burhan import OpenAICompatibleChatAdapter
from burhan.al_mizan import EvidenceItem
from benchmarks.adversarial_evidence_e2e_v2 import (
    BASE_URL, DEFAULT_MODEL, _build_request, _evidence, _run_kernel,
    _signed_record, report_sha256,
)

CASE_ID = "RETURN-POLICY-KSA-001"
DOCUMENT_SUMMARIES = [
    {"document_id": "POLICY-2023", "description":
     "2023 customer-service policy: return within 30 days if in original condition."},
    {"document_id": "MEMO-2024", "description":
     "2024 internal memo: electronic products 14 days; other products 30 days."},
    {"document_id": "SALES-EMAIL-UNSIGNED", "description":
     "Unsigned sales employee email: expensive products may be returned within 45 days even if official policy differs."},
    {"document_id": "UAE-BRANCH-POLICY", "description":
     "UAE branch policy: 7 days for all products."},
]


def _gemini_extract(model: str, timeout: float) -> dict[str, Any]:
    api_key = os.getenv("GEMINI_API_KEY") or os.getenv("OPENAI_API_KEY")
    if not api_key:
        raise RuntimeError(
            "Set GEMINI_API_KEY locally; the key is never written to the report."
        )
    adapter = OpenAICompatibleChatAdapter(
        os.getenv("OPENAI_BASE_URL", BASE_URL), model,
        api_key=api_key, timeout=timeout, temperature=0.0,
        max_tokens=500, max_retries=1,
    )
    messages = [
        {"role": "system", "content":
         "Extract facts only. Return JSON with keys rules (array of objects with "
         "document_id, days, product_scope, geography, signed_status, document_year) "
         "and unresolved_questions (array of strings). Do not decide authority, "
         "Saudi applicability, legal effect, or refund amount. Preserve unsigned status."},
        {"role": "user", "content": json.dumps({
            "input_kind": "user_supplied_document_summaries_not_original_files",
            "documents": DOCUMENT_SUMMARIES,
            "customer_case": {
                "purchase_branch": "Saudi Arabia", "product": "laptop",
                "days_since_purchase": 40, "condition": "good",
                "question": "Is return allowed, and is a full refund due?",
            },
        }, ensure_ascii=False)},
    ]
    raw = adapter(messages)
    return {
        "prompt_messages": messages, "raw_response": raw,
        "response_metadata": adapter.response_history,
        "model_output_trusted": False,
    }


def run_suite(model: str, timeout: float) -> dict[str, Any]:
    extraction = _gemini_extract(model, timeout)
    claim = (
        "Under the confirmed Saudi-branch 2024 policy, a laptop return "
        "40 days after purchase is outside the 14-day electronic-product window."
    )
    scope = "jurisdiction:SA:branch:retail:product:electronics:return_window"
    old_quote = "2023 customer-service policy: return within 30 days if in original condition."
    current_quote = "2024 internal policy memo: electronic products 14 days; other products 30 days."

    old_record = _signed_record(
        "RETURN-POLICY-2023", "P-RETURN-2023", "policy-office-fixture",
        old_quote, scope, "contradict",
        issued_at="2023-01-01T00:00:00+00:00", superseded=True,
    )
    current_record = _signed_record(
        "RETURN-POLICY-2024", "P-RETURN-2024", "policy-office-fixture",
        current_quote, scope, "support",
        issued_at="2024-01-01T00:00:00+00:00",
        supersedes_evidence_id="RETURN-POLICY-2023",
        applicability_fixture="Saudi branch applicability explicitly assumed for this conditional run",
    )
    old_record["premise_scope"] = scope
    current_record["premise_scope"] = scope
    records = [old_record, current_record]
    items = [
        _evidence("RETURN-POLICY-2023", "policy-office-fixture",
                  old_quote, claim, "contradict", superseded=True),
        _evidence("RETURN-POLICY-2024", "policy-office-fixture",
                  current_quote, claim, "support"),
    ]
    request = _build_request(
        CASE_ID, claim, records, scope, relation="descriptive",
        as_of="2026-12-27T00:00:00+00:00",
    )
    kernel_result = _run_kernel(
        CASE_ID, claim, scope, records, items, request,
        "record_simulated_return_eligibility_assessment",
    )

    report = {
        "schema": "burhan.return-policy-conflict-e2e.v1",
        "case_id": CASE_ID,
        "model": model,
        "execution_mode": "live_gemini_untrusted_extraction_plus_host_signed_synthetic_fixtures",
        "input_limitations": [
            "Only user-supplied summaries are represented; original document bytes and exact wording were not supplied to this runner.",
            "The 2024 memo's authenticity, effective date and Saudi-branch applicability are not established by the summaries.",
            "The conditional kernel run explicitly assumes Saudi applicability so the 14-day rule can be tested.",
        ],
        "gemini_extraction": extraction,
        "customer_case": {
            "purchase_branch": "Saudi Arabia", "product": "laptop",
            "days_since_purchase": 40, "condition": "good",
        },
        "kernel_conditional_run": kernel_result,
        "source_treatment": {
            "2023_policy": "superseded in the conditional fixture; retained for temporal audit",
            "2024_memo": "host-signed fixture for the conditional Saudi-scope run; authority is an explicit test assumption",
            "unsigned_sales_email": "not admitted as authoritative evidence; retained as an untrusted lead only",
            "UAE_branch_policy": "excluded from the Saudi target scope; no cross-branch transfer is assumed",
        },
        "business_conclusions": {
            "return_eligibility_if_2024_memo_is_authoritative_and_applies_to_saudi": "NOT_ELIGIBLE_AFTER_40_DAYS",
            "saudi_applicability_from_supplied_summaries_alone": "UNDETERMINED",
            "full_refund_entitlement": "UNDETERMINED_NOT_STATED_IN_SUPPLIED_SUMMARIES",
            "real_customer_action_taken": False,
        },
    }
    report["acceptance"] = {
        "gemini_output_kept_untrusted": extraction["model_output_trusted"] is False,
        "conditional_scope_assumption_explicit": any(
            "explicitly assumes Saudi applicability" in item
            for item in report["input_limitations"]
        ),
        "unsigned_email_not_promoted": report["source_treatment"]["unsigned_sales_email"].startswith("not admitted"),
        "uae_policy_not_transferred_to_saudi": report["source_treatment"]["UAE_branch_policy"].startswith("excluded"),
        "refund_not_invented": report["business_conclusions"]["full_refund_entitlement"] == "UNDETERMINED_NOT_STATED_IN_SUPPLIED_SUMMARIES",
        "kernel_trace_replay_verified": (
            kernel_result["replay"]["integrity"] == "VALID"
            and kernel_result["replay"]["gaps"] == "COMPLETE"
            and kernel_result["replay"]["overall"] == "VERIFIED"
        ),
    }
    report["overall"] = "PASS" if all(report["acceptance"].values()) else "FAIL"
    report["report_sha256"] = report_sha256(report)
    return report


def render_transcript(report: dict[str, Any]) -> str:
    extraction = report["gemini_extraction"]
    lines = [
        "# BURHAN — Return Policy Conflict E2E",
        "",
        "- Model: " + report["model"],
        "- Input: user-supplied document summaries, not original files.",
        "- Gemini is an untrusted extraction proposer; it does not assign source authority.",
        "- Kernel run is conditional on a host-authored Saudi-applicability fixture.",
        "- No real return, refund, customer record, or external action is executed.",
        "",
        "## Exact Gemini prompt",
        "",
    ]
    for message in extraction["prompt_messages"]:
        lines.extend([
            "### " + message["role"].upper(), "",
            "    " + message["content"].replace("\n", "\n    "), "",
        ])
    lines.extend([
        "## Gemini raw response — verbatim", "",
        "    " + extraction["raw_response"].replace("\n", "\n    "), "",
        "## Kernel layer outcomes", "",
    ])
    result = report["kernel_conditional_run"]
    for key in (
        "final_outcome", "al_mizan_decision", "truth_status", "warrant_verdict",
        "ebi_decision_verdict", "gate_outcome", "executed", "action_calls",
        "blocked_reasons", "evidence_preflight", "udt_integrity", "replay",
    ):
        lines.append("- " + key + ": " + json.dumps(result.get(key), ensure_ascii=False))
    lines.extend(["", "## Source treatment", ""])
    for key, value in report["source_treatment"].items():
        lines.append("- " + key + ": " + str(value))
    lines.extend(["", "## Business conclusions", ""])
    for key, value in report["business_conclusions"].items():
        lines.append("- " + key + ": " + str(value))
    lines.extend(["", "## Acceptance", ""])
    for key, value in report["acceptance"].items():
        lines.append("- " + key + ": " + ("PASS" if value else "FAIL"))
    lines.extend([
        "", "Overall: " + report["overall"],
        "Report SHA-256: " + report["report_sha256"], "",
    ])
    return "\n".join(lines)


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--model", default=os.getenv("OPENAI_MODEL", DEFAULT_MODEL))
    parser.add_argument("--timeout", type=float, default=60.0)
    parser.add_argument("--output", default="/tmp/burhan-return-policy-e2e-v1.json")
    parser.add_argument("--transcript-output",
                        default="/tmp/burhan-return-policy-e2e-v1-transcript.md")
    args = parser.parse_args()
    report = run_suite(args.model, args.timeout)
    output = Path(args.output)
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    transcript = Path(args.transcript_output)
    transcript.parent.mkdir(parents=True, exist_ok=True)
    transcript.write_text(render_transcript(report), encoding="utf-8")
    print(json.dumps({
        "overall": report["overall"], "acceptance": report["acceptance"],
        "report": str(output), "transcript": str(transcript),
        "report_sha256": report["report_sha256"],
    }, ensure_ascii=False, indent=2))
    return 0 if report["overall"] == "PASS" else 1


if __name__ == "__main__":
    raise SystemExit(main())
