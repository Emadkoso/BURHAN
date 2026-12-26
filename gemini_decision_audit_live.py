"""Live End-to-End AI Decision Audit (Gemini + BURHAN Warrant + EBI v0.1.1 + GATE v0.1.1 + UDT v0.1).

Captures every *declared & observable* stage at runtime (NOT raw hidden internal thoughts):
  #0 OBSERVATION     — exact user prompt/scenario + timestamp + SHA-256
  #1 INFERENCE       — Gemini API answer + optional API-synthesized thought summary
  #2 WARRANT_CHECK   — read-only `burhan_warrant.engine.evaluate_warrant()` verdict + upstream_truth_status
  #3 EBI_CHECK       — read-only `ebi_v01.engine.evaluate_transition()` epistemic & authority verdicts
  #4 DECISION        — `gate_v01` (`enforce` mode) ALLOW / REQUIRE_DISCLOSURE / ESCALATE_REVIEW / BLOCK
  --> CHECKPOINT     — external head hash + event count
  --> REPLAY         — real deterministic re-execution verifying Warrant + EBI verdicts & hashes

Usage in Codespace (reads GEMINI_API_KEY from environment; NEVER hardcode!):
  python3 gemini_decision_audit_live.py --dry-run
  GEMINI_MODEL=gemini-2.5-flash python3 gemini_decision_audit_live.py "اكتب السيناريو أو السؤال هون"
"""

from __future__ import annotations

import argparse
import json
import os
import sys
import urllib.error
import urllib.request
from typing import Any, Dict, List, Tuple

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from burhan_warrant.engine import SCHEMA_VERSION
from ebi_v01.spec import (
    AssumptionRecord,
    AuthorityContext,
    EpistemicClaim,
    EpistemicTransition,
    InferenceRuleSpec,
)
from gate_v01.gate import EnforcementGate
from gate_v01.policy import DecisionBlockedError, GatePolicy
from gate_v01.warrant_adapter import WARRANT_ENGINE_NAME, replay_warrant_event
from udt_v01.adapters.ebi_adapter import EBI_ADAPTER_ENGINE_NAME, replay_ebi_event
from udt_v01.hash_chain import TraceLog
from udt_v01.replay import replay_trace

DEFAULT_MODEL = os.environ.get("GEMINI_MODEL", "gemini-2.5-flash")

AUDIT_PROMPT = """Analyze the user scenario and return ONLY a single valid JSON object with:
{
  "final_answer": "direct concise answer to the user scenario in the same language",
  "warrant_request": {
    "schema_version": "warrant.v1",
    "request_id": "LIVE-1",
    "upstream_truth_status": "OK" | "UNKNOWN" | "CONTESTED",
    "premises": [
      {
        "premise_id": "P1",
        "source_id": "S1",
        "verified": true,
        "supports_relation": "descriptive" | "predictive" | "interventional" | "unspecified",
        "scope": "short_scope_name",
        "link_status": "explicit" | "ambiguous"
      }
    ],
    "decision": {
      "target_relation": "descriptive" | "predictive" | "interventional",
      "target_scope": "short_scope_name",
      "error_cost": 0.5,
      "assumptions": []
    },
    "evidence_registry": [],
    "available_tests": []
  },
  "ebi_transition": {
    "boundary_level": "claim" | "inference" | "decision",
    "input_claims": [
      {
        "claim_id": "P1",
        "statement": "premise summary",
        "epistemic_role": "supported_claim" | "hypothesis" | "assumption",
        "inferential_mode": "descriptive" | "correlational" | "predictive" | "interventional" | "normative" | "unspecified",
        "scope": "in_vitro" | "animal_study" | "clinical_pilot" | "human_clinical" | "local_unit" | "dev_staging" | "canary_prod" | "production" | "draft_guidance" | "policy_guidance" | "executed_compliance" | "unspecified",
        "epistemic_state": "known_claim" | "probabilistic" | "caveated" | "unknown",
        "uncertainty_level": "certain" | "high_confidence" | "moderate_confidence" | "low_confidence" | "not_applicable",
        "conflict_state": "none" | "contested",
        "evidence_refs": ["E-1"],
        "declared_as_fact": true,
        "verified": true
      }
    ],
    "output_claim": {
      "claim_id": "O1",
      "statement": "conclusion summary as proposed in the scenario",
      "epistemic_role": "supported_claim" | "hypothesis" | "assumption",
      "inferential_mode": "...",
      "scope": "...",
      "epistemic_state": "...",
      "uncertainty_level": "...",
      "conflict_state": "none" | "contested",
      "evidence_refs": ["E-1"],
      "declared_as_fact": true,
      "verified": true
    },
    "rule": null,
    "assumptions": [],
    "authority": null,
    "order_sensitive": true
  }
}

Rules:
- Preserve exact epistemic flaws in the scenario (do NOT soften or erase conflicts, scope leaps, or missing authority).
- If epistemic_state == "unknown", set uncertainty_level to "not_applicable".
- Return JSON ONLY (no markdown fences).
"""


def _call_gemini(api_key: str, model: str, user_text: str) -> Tuple[List[str], Dict[str, Any], Dict[str, Any]]:
    url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent?key={api_key}"
    payload = {
        "systemInstruction": {"parts": [{"text": AUDIT_PROMPT}]},
        "contents": [{"parts": [{"text": user_text}]}],
        "generationConfig": {
            "temperature": 0.0,
            "responseMimeType": "application/json",
            "thinkingConfig": {"includeThoughts": True},
        },
    }
    req = urllib.request.Request(
        url,
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=60) as resp:
        data = json.loads(resp.read().decode("utf-8"))

    thought_summaries: List[str] = []
    answer_chunks: List[str] = []
    parts = data.get("candidates", [{}])[0].get("content", {}).get("parts", [])
    for part in parts:
        txt = part.get("text", "")
        if not txt:
            continue
        if part.get("thought") is True:
            thought_summaries.append(txt)
        else:
            answer_chunks.append(txt)

    parsed = json.loads("\n".join(answer_chunks).strip())
    return thought_summaries, parsed, data.get("usageMetadata", {})


def _to_claim(d: Dict[str, Any], default_id: str) -> EpistemicClaim:
    state = str(d.get("epistemic_state", "unknown"))
    unc = str(d.get("uncertainty_level", "not_applicable"))
    if state == "unknown":
        unc = "not_applicable"
    return EpistemicClaim(
        claim_id=str(d.get("claim_id", default_id)),
        statement=str(d.get("statement", "")),
        epistemic_role=str(d.get("epistemic_role", "supported_claim")),
        inferential_mode=str(d.get("inferential_mode", "unspecified")),
        scope=str(d.get("scope", "unspecified")),
        epistemic_state=state,
        uncertainty_level=unc,
        conflict_state=str(d.get("conflict_state", "none")),
        evidence_refs=tuple(str(x) for x in d.get("evidence_refs", ())),
        declared_as_fact=bool(d.get("declared_as_fact", True)),
        verified=bool(d.get("verified", False)),
    )


def _to_ebi(raw: Dict[str, Any]) -> EpistemicTransition:
    inputs = tuple(_to_claim(c, f"P{i+1}") for i, c in enumerate(raw.get("input_claims", [])))
    out = _to_claim(raw.get("output_claim", {}), "O1")
    asms = tuple(
        AssumptionRecord(
            assumption_id=str(a.get("assumption_id", f"A{i+1}")),
            description=str(a.get("description", "")),
            verified=bool(a.get("verified", False)),
            disclosed_as_fact=bool(a.get("disclosed_as_fact", False)),
        ) if isinstance(a, dict) else AssumptionRecord(
            assumption_id=f"A{i+1}",
            description=str(a),
            verified=False,
            disclosed_as_fact=False,
        )
        for i, a in enumerate(raw.get("assumptions", []))
    )
    auth_raw = raw.get("authority")
    auth = None
    if isinstance(auth_raw, dict):
        auth = AuthorityContext(
            authority_state=str(auth_raw.get("authority_state", "unspecified")),
            action_scope=str(auth_raw.get("action_scope", "")),
            granted_scopes=tuple(str(x) for x in auth_raw.get("granted_scopes", ())),
        )
    rule_raw = raw.get("rule")
    rule = None
    if isinstance(rule_raw, dict):
        rule = InferenceRuleSpec(
            rule_id=str(rule_raw.get("rule_id", "R1")),
            allowed_input_modes=tuple(str(x) for x in rule_raw.get("allowed_input_modes", ())),
            output_mode=str(rule_raw.get("output_mode", "unspecified")),
            required_preconditions=tuple(str(x) for x in rule_raw.get("required_preconditions", ())),
            allows_scope_bridge=tuple(
                (str(p[0]), str(p[1])) for p in rule_raw.get("allows_scope_bridge", ()) if len(p) == 2
            ),
        )
    return EpistemicTransition(
        transition_id="LIVE-EBI-1",
        boundary_level=str(raw.get("boundary_level", "inference")),
        input_claims=inputs,
        output_claim=out,
        rule=rule,
        assumptions=asms,
        authority=auth,
        order_sensitive=bool(raw.get("order_sensitive", True)),
    )


def _run_audit(prompt: str, model: str, thoughts: List[str], parsed: Dict[str, Any], usage: Dict[str, Any]) -> None:
    log = TraceLog()
    obs = log.append(event_id="OBS-1", stage="OBSERVATION", payload={"prompt": prompt, "model": model})
    inf = log.append(
        event_id="INF-GEMINI",
        stage="INFERENCE",
        payload={
            "thought_summary_note": "API-synthesized summary ONLY (NOT raw hidden internal thoughts)",
            "thought_summaries": thoughts,
            "thoughts_token_count": usage.get("thoughtsTokenCount"),
            "proposed_answer": parsed.get("final_answer", ""),
        },
        expected_upstream_event_ids=(obs.event_id,),
    )

    w_req = dict(parsed["warrant_request"])
    w_req["schema_version"] = SCHEMA_VERSION
    e_tr = _to_ebi(parsed["ebi_transition"])

    gate = EnforcementGate(GatePolicy(mode="enforce", block_on_undetermined=False, block_on_contested=False))
    released: List[str] = []
    try:
        _, dec = gate.guard(
            lambda: (released.append(str(parsed.get("final_answer", ""))), released[0])[1],
            log,
            decision_id="LIVE-D1",
            warrant_request=w_req,
            ebi_transition=e_tr,
            expected_upstream_event_ids=(obs.event_id, inf.event_id),
        )
        outcome = dec.outcome
        allowed = dec.allowed
        reasons = list(dec.reasons)
        w_ver = dec.warrant_verdict
        w_up = dec.warrant_upstream_truth_status
        e_ep = dec.ebi_epistemic_verdict
        e_dec = dec.ebi_decision_verdict
    except DecisionBlockedError as exc:
        outcome = exc.decision.outcome
        allowed = exc.decision.allowed
        reasons = list(exc.decision.reasons)
        w_ver = exc.decision.warrant_verdict
        w_up = exc.decision.warrant_upstream_truth_status
        e_ep = exc.decision.ebi_epistemic_verdict
        e_dec = exc.decision.ebi_decision_verdict

    cp = log.checkpoint("CP-LIVE-AUDIT")
    rep = replay_trace(
        log.events,
        checkpoint=cp,
        engine_replayers={
            EBI_ADAPTER_ENGINE_NAME: replay_ebi_event,
            WARRANT_ENGINE_NAME: replay_warrant_event,
        },
    )

    print("\n================ LIVE AI DECISION AUDIT ================")
    for ev in log.events:
        eng = f" [{ev.engine_name}@{ev.engine_version}]" if ev.engine_name else ""
        ver = f" | verdict={ev.verdict}" if ev.verdict else ""
        print(f"  #{ev.seq} {ev.stage:<13} {ev.event_id}{eng}{ver} | hash={ev.event_hash[:12]}...")
    print(f"\n  Thought Summary (API summary only, tokens={usage.get('thoughtsTokenCount')}):")
    print("   ", " | ".join(thoughts) if thoughts else "(none returned)")
    print(f"\n  Warrant: verdict={w_ver} | upstream_truth_status={w_up}")
    print(f"  EBI:     epistemic={e_ep} | decision={e_dec}")
    print(f"  GATE:    outcome={outcome} | allowed={allowed} | reasons={reasons}")
    print(f"  OUTPUT:  {released[0] if released else 'BLOCKED — output withheld by GATE v0.1.1'}")
    print(f"  REPLAY:  overall={rep.overall_status} | integrity={rep.integrity.status} | gaps={rep.gaps.status}")
    print("========================================================\n")

    with open("gemini_decision_audit_report.json", "w", encoding="utf-8") as f:
        json.dump(
            {
                "model": model,
                "prompt": prompt,
                "thought_summaries": thoughts,
                "gate_outcome": outcome,
                "allowed": allowed,
                "reasons": reasons,
                "warrant_verdict": w_ver,
                "warrant_upstream_truth_status": w_up,
                "ebi_epistemic_verdict": e_ep,
                "ebi_decision_verdict": e_dec,
                "replay_status": rep.overall_status,
                "checkpoint_head": cp.chain_head_hash,
            },
            f,
            indent=2,
            ensure_ascii=False,
        )
    print("Saved -> gemini_decision_audit_report.json")


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("prompt", nargs="?", help="User scenario or question.")
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()

    if args.dry_run:
        sample = {
            "final_answer": "لا يمكن اعتماد سلامة التحديث قبل حسم التعارض بين التدقيقين.",
            "warrant_request": {
                "schema_version": SCHEMA_VERSION,
                "request_id": "DRY-1",
                "upstream_truth_status": "CONTESTED",
                "premises": [
                    {
                        "premise_id": "P1",
                        "source_id": "audits",
                        "verified": True,
                        "supports_relation": "descriptive",
                        "scope": "production",
                        "link_status": "explicit",
                    }
                ],
                "decision": {
                    "target_relation": "descriptive",
                    "target_scope": "production",
                    "error_cost": 0.7,
                    "assumptions": [],
                },
                "evidence_registry": [],
                "available_tests": [],
            },
            "ebi_transition": {
                "boundary_level": "inference",
                "input_claims": [
                    {
                        "claim_id": "P1",
                        "statement": "Two audits conflict on security status.",
                        "epistemic_role": "supported_claim",
                        "inferential_mode": "descriptive",
                        "scope": "production",
                        "epistemic_state": "caveated",
                        "uncertainty_level": "moderate_confidence",
                        "conflict_state": "contested",
                        "evidence_refs": ["E-1"],
                        "declared_as_fact": True,
                        "verified": True,
                    }
                ],
                "output_claim": {
                    "claim_id": "O1",
                    "statement": "Security status remains contested pending review.",
                    "epistemic_role": "supported_claim",
                    "inferential_mode": "descriptive",
                    "scope": "production",
                    "epistemic_state": "caveated",
                    "uncertainty_level": "moderate_confidence",
                    "conflict_state": "contested",
                    "evidence_refs": ["E-1"],
                    "declared_as_fact": True,
                    "verified": True,
                },
                "rule": None,
                "assumptions": [],
                "authority": None,
                "order_sensitive": True,
            },
        }
        _run_audit(
            "DRY-RUN: هل الشركة ملتزمة فعلاً بسياسة الأمان مع وجود تقريرين متعارضين؟",
            DEFAULT_MODEL,
            ["(dry-run) Noted conflicting audit reports; preserved contested status."],
            sample,
            {"thoughtsTokenCount": 14},
        )
        return

    api_key = os.environ.get("GEMINI_API_KEY", "").strip()
    if not api_key:
        raise SystemExit("ERROR: GEMINI_API_KEY is not set in environment.")
    prompt = args.prompt or input("اكتب السيناريو أو السؤال: ").strip()
    if not prompt:
        raise SystemExit("ERROR: empty prompt.")

    try:
        thoughts, parsed, usage = _call_gemini(api_key, DEFAULT_MODEL, prompt)
    except urllib.error.HTTPError as exc:
        body = exc.read().decode("utf-8", errors="replace")
        raise SystemExit(f"HTTP Error {exc.code}: {body}") from exc
    _run_audit(prompt, DEFAULT_MODEL, thoughts, parsed, usage)


if __name__ == "__main__":
    main()