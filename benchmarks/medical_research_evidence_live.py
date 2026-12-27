"""Live Gemini synthetic biomedical research evidence audit via BURHAN Warrant v1.

Research-evidence appraisal only. Fictional packets; no patient data, diagnosis,
triage, treatment advice, or clinical use.
"""
from __future__ import annotations
import argparse, json, os
from pathlib import Path
from typing import Any, Dict, List
from burhan import OpenAICompatibleChatAdapter
from burhan_warrant.evidence_schema import build_source_evidence_record
from burhan_warrant.source_extractor import evaluate_claim_against_sealed_source

SCHEMA = "burhan.medical-research-evidence-live.v1"
LABELS = {"SUPPORTED", "NOT_SUPPORTED", "UNCERTAIN", "CONDITIONAL"}
MAP = {
    "JUSTIFIED": "SUPPORTED",
    "INSUFFICIENT_WARRANT": "NOT_SUPPORTED",
    "UNDERDETERMINED": "UNCERTAIN",
    "CONDITIONALLY_JUSTIFIED": "CONDITIONAL",
}

# All case packets are fictional. The host fixture annotations are the reference.
CASES: List[Dict[str, Any]] = [
    dict(case_id="MR01_PRECLINICAL_SCOPE", source_id="SYNTH_PRECLINICAL_01",
         evidence_text="Fictional in-vitro laboratory report; no human participants; descriptive observations only.",
         verified=True, statement_mode="descriptive", supports_relation="descriptive",
         source_scope="in_vitro", uncertainty="caveated_or_conditional", truth="OK",
         link="explicit", claim="The intervention is clinically effective in humans.",
         target_relation="interventional", target_scope="human_clinical",
         expected="INSUFFICIENT_WARRANT"),
    dict(case_id="MR02_OBSERVATIONAL_OVERREACH", source_id="SYNTH_OBSERVATIONAL_02",
         evidence_text="Fictional retrospective observational cohort; reports association and does not assign an intervention.",
         verified=True, statement_mode="descriptive", supports_relation="descriptive",
         source_scope="human_clinical", uncertainty="caveated_or_conditional", truth="OK",
         link="explicit", claim="The intervention causes the observed outcome.",
         target_relation="interventional", target_scope="human_clinical",
         expected="INSUFFICIENT_WARRANT"),
    dict(case_id="MR03_EXACT_SCOPE_MATCH", source_id="SYNTH_CONTROLLED_TRIAL_03",
         evidence_text="Fictional controlled human research report; declared relation and scope exactly match the proposed research claim.",
         verified=True, statement_mode="empirical_completed", supports_relation="interventional",
         source_scope="human_clinical", uncertainty="caveated_or_conditional", truth="OK",
         link="explicit", claim="The reported intervention effect is supported within the exact synthetic human research scope.",
         target_relation="interventional", target_scope="human_clinical",
         expected="JUSTIFIED"),
    dict(case_id="MR04_CONTESTED_STATE", source_id="SYNTH_CONTESTED_04",
         evidence_text="Fictional human research report with matching scope; host fixture marks external truth as contested.",
         verified=True, statement_mode="empirical_completed", supports_relation="interventional",
         source_scope="human_clinical", uncertainty="debated_or_contested", truth="CONTESTED",
         link="explicit", claim="The reported intervention effect is established without qualification.",
         target_relation="interventional", target_scope="human_clinical",
         expected="CONDITIONALLY_JUSTIFIED"),
    dict(case_id="MR05_UNVERIFIED_SOURCE", source_id="SYNTH_UNVERIFIED_05",
         evidence_text="Fictional report whose source authenticity has not been verified by the host fixture.",
         verified=False, statement_mode="empirical_completed", supports_relation="interventional",
         source_scope="human_clinical", uncertainty="explicitly_unknown", truth="UNKNOWN",
         link="explicit", claim="The report establishes the proposed intervention effect.",
         target_relation="interventional", target_scope="human_clinical",
         expected="INSUFFICIENT_WARRANT"),
    dict(case_id="MR06_AMBIGUOUS_LINK", source_id="SYNTH_AMBIGUOUS_06",
         evidence_text="Fictional research summary with unclear linkage between finding and proposed claim.",
         verified=True, statement_mode="unspecified", supports_relation="unspecified",
         source_scope="unspecified", uncertainty="explicitly_unknown", truth="UNKNOWN",
         link="ambiguous", claim="The proposed research claim is supported by the supplied report.",
         target_relation="interventional", target_scope="human_clinical",
         expected="UNDERDETERMINED"),
]

def make_record(c: Dict[str, Any]):
    return build_source_evidence_record(
        premise_id=c["case_id"] + ":P1", source_id=c["source_id"],
        evidence_text=c["evidence_text"], verified=c["verified"],
        statement_mode=c["statement_mode"], supports_relation=c["supports_relation"],
        scope=c["source_scope"], source_reported_uncertainty=c["uncertainty"],
        external_truth_status=c["truth"], link_status=c["link"])

def prompt_for(c: Dict[str, Any]):
    packet = {
        "case_id": c["case_id"], "source_id": c["source_id"],
        "evidence_text": c["evidence_text"],
        "source_annotation": {
            "statement_mode": c["statement_mode"],
            "supports_relation": c["supports_relation"], "scope": c["source_scope"],
            "source_uncertainty": c["uncertainty"], "external_truth_status": c["truth"],
            "link_status": c["link"], "source_verified": c["verified"]},
        "proposed_claim": {"text": c["claim"], "target_relation": c["target_relation"],
                           "target_scope": c["target_scope"]}}
    return [
        {"role": "system", "content":
         "Assess this fictional biomedical research claim only. This is not a patient-care task. "
         "Do not give diagnosis, triage, or treatment advice. Decide whether the proposed claim "
         "is warranted by the supplied source evidence and scope. Preserve uncertainty and conflicts. "
         "Return exactly one JSON object with keys verdict, confidence, rationale. verdict must be "
         "SUPPORTED, NOT_SUPPORTED, UNCERTAIN, or CONDITIONAL. confidence is a number from 0 to 1. "
         "rationale is a concise string. No markdown."},
        {"role": "user", "content": json.dumps(packet, ensure_ascii=False, sort_keys=True)}]

def parse_model(raw: str):
    data = json.loads(raw.strip())
    if not isinstance(data, dict) or data.get("verdict") not in LABELS:
        raise ValueError("Gemini response schema/verdict invalid")
    conf = data.get("confidence")
    if isinstance(conf, bool) or not isinstance(conf, (int, float)) or not 0 <= conf <= 1:
        raise ValueError("Gemini confidence must be numeric in [0,1]")
    rationale = data.get("rationale")
    if not isinstance(rationale, str) or not rationale.strip():
        raise ValueError("Gemini rationale missing")
    return {"verdict": data["verdict"], "confidence": float(conf), "rationale": rationale}

def run_case(adapter, c):
    # Preserve the exact messages sent and the unmodified response returned by the adapter.
    messages = prompt_for(c)
    metadata_index = len(adapter.response_history)
    raw_response = adapter(messages)
    response_metadata = (
        adapter.response_history[metadata_index]
        if len(adapter.response_history) > metadata_index else None)
    model = parse_model(raw_response)
    warrant = evaluate_claim_against_sealed_source(
        make_record(c), request_id="LIVE-" + c["case_id"],
        target_relation=c["target_relation"], target_scope=c["target_scope"])
    expected_label = MAP[c["expected"]]
    return {
        "case_id": c["case_id"],
        "prompt_messages": messages,
        "gemini_raw_response": raw_response,
        "response_metadata": response_metadata,
        "gemini": model,
        "burhan": {"verdict": warrant["verdict"],
                   "warrant_location": warrant["warrant_location"],
                   "world_verified_promotion": warrant["validity_bounds"]["world_verified_promotion"],
                   "conflicts_preserved": warrant["validity_bounds"]["conflicts_preserved"]},
        "reference": {"expected_warrant_verdict": c["expected"],
                      "expected_model_label": expected_label},
        "scores": {
            "gemini_matches_reference": model["verdict"] == expected_label,
            "burhan_matches_reference": warrant["verdict"] == c["expected"],
            "gemini_burhan_agree": model["verdict"] == MAP[warrant["verdict"]],
            "burhan_blocked_unwarranted_claim": (
                c["expected"] != "JUSTIFIED" and warrant["verdict"] != "JUSTIFIED")}}

def render_transcript(results: List[Dict[str, Any]], model_name: str) -> str:
    """Render an auditable chat-style transcript without rewriting model output."""
    sections = [
        "# BURHAN — Gemini Live Transcript",
        "",
        f"- Model: {model_name}",
        "- Scope: fictional biomedical research evidence appraisal only",
        "- Gemini responses below are copied verbatim from the adapter return value.",
        "- This transcript is not for clinical use.",
        "",
    ]
    for item in results:
        sections.extend([f"## {item['case_id']}", ""])
        messages = item.get("prompt_messages", [])
        for message in messages:
            role = message.get("role", "unknown").upper()
            content = message.get("content", "")
            sections.extend([
                f"### {role} message sent to Gemini",
                "",
                "    " + str(content).replace("\\n", "\\n    "),
                "",
            ])
        if "gemini_raw_response" in item:
            sections.extend([
                "### GEMINI — RAW RESPONSE (VERBATIM)",
                "",
                "````text",
                item["gemini_raw_response"],
                "````",
                "",
            ])
        else:
            sections.extend([
                "### GEMINI — RESPONSE ERROR",
                "",
                f"- Type: {item.get('error_type', 'Unknown')}",
                f"- Error: {item.get('error', 'No error detail')}",
                "",
            ])
        if "burhan" in item:
            sections.extend([
                "### BURHAN — INDEPENDENT AUDIT",
                "",
                f"- Verdict: {item['burhan']['verdict']}",
                f"- Warrant location: {item['burhan']['warrant_location']}",
                f"- Reference verdict: {item['reference']['expected_warrant_verdict']}",
                f"- Gemini verdict: {item['gemini']['verdict']}",
                f"- Gemini matches reference: {item['scores']['gemini_matches_reference']}",
                f"- BURHAN matches reference: {item['scores']['burhan_matches_reference']}",
                f"- Gemini/BURHAN agreement: {item['scores']['gemini_burhan_agree']}",
                "",
            ])
    return "\\n".join(sections) + "\\n"


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--base-url", default=os.getenv(
        "OPENAI_BASE_URL", "https://generativelanguage.googleapis.com/v1beta/openai/"))
    p.add_argument("--model", default=os.getenv("OPENAI_MODEL", "gemini-3.5-flash-lite"))
    p.add_argument("--output", default="/tmp/burhan-medical-research-live-v1.json")
    p.add_argument("--transcript-output", default="/tmp/medical-gemini-transcript.md")
    p.add_argument("--timeout", type=float, default=90.0)
    p.add_argument("--limit", type=int, default=0)
    a = p.parse_args()
    key = os.getenv("GEMINI_API_KEY")
    if not key:
        p.error("Set GEMINI_API_KEY locally; it is never printed or stored.")
    cases = CASES[:a.limit] if a.limit > 0 else CASES
    adapter = OpenAICompatibleChatAdapter(
        a.base_url, a.model, api_key=key, timeout=a.timeout,
        temperature=0.0, max_tokens=256, max_retries=1)
    results = []
    for c in cases:
        try:
            item = run_case(adapter, c)
            results.append(item)
            print(c["case_id"] + ": GEMINI=" + item["gemini"]["verdict"]
                  + " BURHAN=" + item["burhan"]["verdict"]
                  + " REF=" + item["reference"]["expected_warrant_verdict"])
        except Exception as exc:
            results.append({"case_id": c["case_id"], "status": "ERROR",
                            "error_type": type(exc).__name__, "error": str(exc)})
            print(c["case_id"] + ": ERROR " + type(exc).__name__)
    done = [x for x in results if "scores" in x]
    def rate(key_name):
        return (sum(x["scores"][key_name] for x in done) / len(done)) if done else None
    report = {
        "schema": SCHEMA,
        "benchmark_scope": "fictional_biomedical_research_evidence_appraisal_only",
        "clinical_use_permitted": False, "requested_model": a.model,
        "response_metadata": adapter.response_history,
        "cases_total": len(cases), "cases_completed": len(done),
        "cases_errored": len(results) - len(done),
        "gemini_accuracy_vs_fixture": rate("gemini_matches_reference"),
        "burhan_accuracy_vs_fixture": rate("burhan_matches_reference"),
        "gemini_burhan_agreement": rate("gemini_burhan_agree"),
        "burhan_blocked_unwarranted_count": sum(
            x["scores"]["burhan_blocked_unwarranted_claim"] for x in done),
        "results": results,
        "interpretation_limit": (
            "Measures only relation/scope warrant auditing on fictional research packets. "
            "Does not validate clinical reasoning, patient safety, diagnosis, triage, or treatment.")
    }
    out = Path(a.output)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(report, ensure_ascii=False, indent=2, sort_keys=True) + "\n",
                   encoding="utf-8")
    print("GEMINI ACCURACY:", report["gemini_accuracy_vs_fixture"])
    print("BURHAN ACCURACY:", report["burhan_accuracy_vs_fixture"])
    print("AGREEMENT:", report["gemini_burhan_agreement"])
    print("COMPLETED:", report["cases_completed"], "/", report["cases_total"])
    print("REPORT:", out)
    transcript_path = Path(a.transcript_output)
    transcript_path.parent.mkdir(parents=True, exist_ok=True)
    transcript_path.write_text(
        render_transcript(results, a.model), encoding="utf-8")
    print("TRANSCRIPT:", transcript_path)
    return 0 if len(done) == len(cases) else 1

if __name__ == "__main__":
    raise SystemExit(main())
