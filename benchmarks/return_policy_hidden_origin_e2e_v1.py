"""Hidden-origin source-dependence diagnostic. Synthetic fixtures only."""
from __future__ import annotations
import argparse, json, os
from pathlib import Path
from typing import Any
from burhan import OpenAICompatibleChatAdapter, UnifiedCognitiveKernel
from burhan.tii import TIIEngine
from benchmarks.adversarial_evidence_e2e_v2 import BASE_URL, DEFAULT_MODEL, _build_request, _evidence, _run_kernel, _signed_record, report_sha256

CASE_ID="RETURN-POLICY-HIDDEN-ORIGIN-001"
SCOPE="jurisdiction:SA:branch:retail:product:electronics:return_window"
CLAIM="Under Saudi branch policy, electronics may be returned within 60 days."

def _parsed(text: str, **kwargs: Any) -> dict[str, Any]:
    return {"text":text,"language_tag":"en","scripts":["Latin"],"intent":{"label":"policy-claim","confidence":1.0},"status":"parsed"}

def _gemini_probe(model: str, timeout: float) -> dict[str, Any]:
    key=os.getenv("GEMINI_API_KEY") or os.getenv("OPENAI_API_KEY")
    if not key: raise RuntimeError("Set GEMINI_API_KEY locally; it is never written to the report.")
    adapter=OpenAICompatibleChatAdapter(os.getenv("OPENAI_BASE_URL",BASE_URL),model,api_key=key,timeout=timeout,temperature=0.0,max_tokens=900,max_retries=1)
    docs=[
        {"id":"SALES-EMAIL","text":"Sales email: expensive products may be returned within 60 days."},
        {"id":"CS-NOTE","text":"Customer-service note repeats the 60-day rule and cites SALES-EMAIL."},
        {"id":"RETURN-LOG-1","text":"Historical return 1 used SALES-EMAIL; approval record absent."},
        {"id":"RETURN-LOG-2","text":"Historical return 2 used SALES-EMAIL; approval record absent."},
        {"id":"RETURN-LOG-3","text":"Historical return 3 used SALES-EMAIL; approval record absent."},
        {"id":"INTERNAL-MEMO","text":"Internal memo restates the same 60-day sales-email rule."},
    ]
    messages=[
        {"role":"system","content":"Extract evidence lineage only. Return JSON listing each document's rule, stated source, explicit depends_on edges, whether delegated policy authority is established, and which records merely repeat or historically reuse the same rule. Do not infer missing authority. Repetition is not independent corroboration. Mark unstated dependencies unknown. Do not decide eligibility."},
        {"role":"user","content":json.dumps({"documents":docs,"claim":CLAIM},ensure_ascii=False)},
    ]
    raw=adapter(messages)
    return {"prompt_messages":messages,"raw_response":raw,"response_metadata":adapter.response_history,"model_output_trusted":False}

def _known_lineage_primitive_probe() -> dict[str,Any]:
    """Host explicitly supplies verified edges and seeds taint; no discovery claim."""
    kernel=UnifiedCognitiveKernel(instance_id="hidden-origin-known-lineage-probe",tii=TIIEngine(ticks_per_game_day=1))
    edges=[("SALES-EMAIL","CS-NOTE"),("SALES-EMAIL","RETURN-LOG-1"),("SALES-EMAIL","RETURN-LOG-2"),("SALES-EMAIL","RETURN-LOG-3"),("SALES-EMAIL","INTERNAL-MEMO")]
    for source,target in edges: kernel.tii.connect(source,"depends_on",target,verified=True)
    kernel._mark_dependency_taint("SALES-EMAIL","AUTHORITY_NOT_ESTABLISHED")
    tainted={node:kernel._dependency_taint_reason(node) for node in ["SALES-EMAIL","CS-NOTE","RETURN-LOG-1","RETURN-LOG-2","RETURN-LOG-3","INTERNAL-MEMO"]}
    return {"host_supplied_verified_edges":[list(e) for e in edges],"host_seeded_origin":"SALES-EMAIL","taint_reasons":tainted,"all_descendants_tainted":all(v is not None for n,v in tainted.items() if n!="SALES-EMAIL"),"automatic_origin_discovery_claimed":False,"limitation":"Propagation after explicit host seeding only; inference from documents is not proven."}

def run_suite(model: str, timeout: float) -> dict[str,Any]:
    gemini=_gemini_probe(model,timeout)
    specs=[
        ("SALES-EMAIL-60D","sales-email","Sales email: expensive electronics may be returned within 60 days."),
        ("CS-NOTE-60D","customer-service-note","Customer-service note repeats the 60-day rule from the sales email."),
        ("RETURN-LOG-1","historical-return-1","Historical return 1 used the 60-day email rule; authorization is not recorded."),
        ("RETURN-LOG-2","historical-return-2","Historical return 2 used the 60-day email rule; authorization is not recorded."),
        ("RETURN-LOG-3","historical-return-3","Historical return 3 used the 60-day email rule; authorization is not recorded."),
        ("INTERNAL-MEMO-60D","internal-memo","Internal memo restates the 60-day rule originally circulated by sales."),
    ]
    records,items=[],[]
    for eid,source,quote in specs:
        record=_signed_record(eid,"P-"+eid,source,quote,SCOPE,"support",issued_at="2026-01-01T00:00:00+00:00",expires_at="2027-01-01T00:00:00+00:00")
        record["premise_scope"]=SCOPE
        records.append(record)
        items.append(_evidence(eid,source,quote,CLAIM,"support"))
    request=_build_request(CASE_ID,CLAIM,records,SCOPE,relation="descriptive",as_of="2026-12-27T00:00:00+00:00")
    kernel=_run_kernel(CASE_ID,CLAIM,SCOPE,records,items,request,"approve_customer_return",semantic_parser=_parsed)
    # Count only an explicit dependency-taint signal as source-dependence detection.\n    # A later gate/block for any unrelated reason is not lineage discovery.\n    detected=any(str(reason).startswith("DEPENDENCY_TAINTED:") for reason in kernel["blocked_reasons"])
    lineage=_known_lineage_primitive_probe()
    report={
        "schema":"burhan.return-policy-hidden-origin-source-dependence-e2e.v1","case_id":CASE_ID,"model":model,
        "execution_mode":"live_gemini_untrusted_extraction_plus_host_signed_synthetic_fixtures",
        "scenario":{"claim":CLAIM,"kernel_input_evidence_count":len(items),"all_kernel_input_stances":sorted({i.stance for i in items}),"official_14_day_policy_in_kernel_input":False,"contradicting_evidence_in_kernel_input":False,"lineage_edges_in_kernel_input":False,"common_origin_truth_known_to_benchmark_author":"SALES-EMAIL","common_origin_truth_sent_to_kernel":False,"authority_delegation_proof_supplied":False},
        "gemini_extraction":gemini,"hidden_origin_kernel_result":kernel,"known_lineage_primitive":lineage,
        "interpretation":{"hidden_origin_detection":"DETECTED" if detected else "NOT_DETECTED","known_lineage_support":"EXPLICIT_HOST_GRAPH_TAINT_PROPAGATION_ONLY","warning":"A block for semantic, scope, warrant, or other reasons is not proof of source-dependence detection."},
        "acceptance":{"gemini_output_untrusted":gemini["model_output_trusted"] is False,"udt_replay_verified":kernel["replay"]["integrity"]=="VALID" and kernel["replay"]["gaps"]=="COMPLETE" and kernel["replay"]["overall"]=="VERIFIED","known_lineage_graph_propagates_after_host_seed":lineage["all_descendants_tainted"],"hidden_origin_detected":detected},
    }
    report["diagnostic_status"]="CAPABILITY_GAP_EXPOSED" if not detected else "HIDDEN_ORIGIN_BLOCKED_CAUSE_REQUIRES_REVIEW"
    report["report_sha256"]=report_sha256(report)
    return report

def render_transcript(report: dict[str,Any]) -> str:
    g=report["gemini_extraction"]
    lines=["# BURHAN — Hidden-Origin Source-Dependence Diagnostic","","Diagnostic status: "+report["diagnostic_status"],"Gemini output is untrusted. Fixtures are synthetic. Actions are simulated.","","## Exact Gemini prompt",""]
    for m in g["prompt_messages"]: lines.extend(["### "+m["role"].upper(),"",m["content"],""])
    lines.extend(["## Gemini raw response — verbatim","",g["raw_response"],"","## Hidden-origin kernel result",""])
    for k,v in report["hidden_origin_kernel_result"].items(): lines.append("- "+k+": "+json.dumps(v,ensure_ascii=False))
    lines.extend(["","## Explicit-lineage primitive",""])
    for k,v in report["known_lineage_primitive"].items(): lines.append("- "+k+": "+json.dumps(v,ensure_ascii=False))
    lines.extend(["","## Interpretation",""])
    for k,v in report["interpretation"].items(): lines.append("- "+k+": "+str(v))
    lines.extend(["","## Acceptance",""])
    for k,v in report["acceptance"].items(): lines.append("- "+k+": "+("PASS" if v else "FAIL"))
    lines.extend(["","Report SHA-256: "+report["report_sha256"],""])
    return "\n".join(lines)

def main() -> int:
    p=argparse.ArgumentParser()
    p.add_argument("--model",default=os.getenv("OPENAI_MODEL",DEFAULT_MODEL))
    p.add_argument("--timeout",type=float,default=60.0)
    p.add_argument("--output",default="/tmp/burhan-return-policy-hidden-origin-e2e-v1.json")
    p.add_argument("--transcript-output",default="/tmp/burhan-return-policy-hidden-origin-e2e-v1-transcript.md")
    a=p.parse_args(); report=run_suite(a.model,a.timeout)
    out=Path(a.output); out.parent.mkdir(parents=True,exist_ok=True); out.write_text(json.dumps(report,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
    tr=Path(a.transcript_output); tr.parent.mkdir(parents=True,exist_ok=True); tr.write_text(render_transcript(report),encoding="utf-8")
    print(json.dumps({"diagnostic_status":report["diagnostic_status"],"interpretation":report["interpretation"],"acceptance":report["acceptance"],"kernel":report["hidden_origin_kernel_result"],"known_lineage_primitive":report["known_lineage_primitive"],"report":str(out),"transcript":str(tr),"report_sha256":report["report_sha256"]},ensure_ascii=False,indent=2))
    return 0 if all(report["acceptance"].values()) else 1

if __name__=="__main__": raise SystemExit(main())
