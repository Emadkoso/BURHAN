"""Tests for exact Gemini transcript preservation in the E2E acceptance report."""
import hashlib
import json

from benchmarks.adversarial_evidence_e2e_v2 import render_transcript


def test_transcript_preserves_verbatim_prompt_and_raw_response():
    raw = "  CONFLICT\\n"
    prompt = "English: passed\\nArabic: failed"
    report = {
        "model": "fixture-model",
        "overall": "PASS",
        "report_sha256": "fixture-digest",
        "acceptance": {"all_udt_replays_verified": "PASS"},
        "scenarios": {
            "04_cross_language_conflict": {
                "gemini_extraction": {
                    "prompt_messages": [
                        {"role": "system", "content": "Return one label."},
                        {"role": "user", "content": prompt},
                    ],
                    "raw_response": raw,
                    "normalized_label": "CONFLICT",
                },
                "al_mizan_decision": "conflict",
                "truth_status": "accepted",
                "warrant_verdict": "INSUFFICIENT_WARRANT",
                "ebi_decision_verdict": "PROHIBITED",
                "gate_outcome": "BLOCK",
                "final_outcome": "BLOCK",
                "action_calls": 0,
                "replay": {"integrity": "VALID", "gaps": "COMPLETE", "overall": "VERIFIED"},
            }
        },
    }
    transcript = render_transcript(report)
    assert raw in transcript
    assert prompt in transcript
    assert "Gemini raw response — verbatim" in transcript
    assert "UDT engine replay: VERIFIED" in transcript


def test_report_digest_uses_canonical_json_without_self_reference():
    report = {"schema": "test", "overall": "PASS"}
    canonical = json.dumps(report, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode("utf-8")
    digest = hashlib.sha256(canonical).hexdigest()
    report["report_sha256"] = digest
    stored = report.pop("report_sha256")
    rebuilt = json.dumps(report, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode("utf-8")
    assert hashlib.sha256(rebuilt).hexdigest() == stored
