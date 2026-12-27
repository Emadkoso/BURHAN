"""EXP-JUST-06C: Blind Source Extraction Isolation (`Truth != Warrant` by Construction).

Architectural rule:
  Stage 1 (BLIND to TARGET_CLAIM): Extract source properties from the 7 unique
          verbatim NIST `evidence_text` passages ONLY. No `target_claim` is ever
          sent to the extractor.
  Stage 2 (Frozen `burhan_warrant/engine.py`): Pass the EXACT SAME immutable
          extracted source record (verified by `source_record_sha256`) into
          `evaluate_warrant()` for BOTH the `-F` (faithful) and `-O` (overclaim)
          `target_claim` pairs.

Reuses `CASES_06B` verbatim from `exp_just_06b_mizan_7.py` (no label edits).

Usage:
  Offline sanity check (zero API calls):
      python exp_just_06c_blind_source_isolation.py
  Live Gemini run in Codespace (1 single batched API call for 7 unique sources):
      python exp_just_06c_blind_source_isolation.py --live-gemini
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import sys
import urllib.request
from pathlib import Path
from typing import Any, Dict, List

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

from burhan_warrant import engine as warrant_engine  # noqa: E402
from exp_just_06b_mizan_7 import (  # noqa: E402
    ALLOWED_RELATIONS,
    ALLOWED_SCOPES,
    ALLOWED_STATEMENT_MODES,
    ALLOWED_TRUTH,
    ALLOWED_UNCERTAINTY,
    CASES_06B,
)

PROMPT_HEADER_06C_BLIND_SOURCE = (
    "Analyze EACH standalone source passage below. Extract ONLY properties of the SOURCE text itself.\n"
    "Return ONLY a JSON array of objects with keys:\n"
    "  source_id, statement_mode, supports_relation, scope, source_reported_uncertainty, external_truth_status, link_status\n\n"
    f"1. statement_mode: {sorted(ALLOWED_STATEMENT_MODES)}\n"
    "   - descriptive: definitions, working-group scope, lists of characteristics, factual descriptions.\n"
    "   - normative: recommends or prescribes action ('should', 'ideally', 'establish a plan/policy').\n"
    "   - probabilistic_causal: hedged/possible causal effect ('can lead to', 'may increase').\n"
    "   - empirical_completed: reports an executed study, RCT, A/B test, audit, or measurement.\n"
    "   - unspecified: genuinely unclear or retracted.\n\n"
    f"2. supports_relation: {sorted(ALLOWED_RELATIONS)}\n"
    "   - descriptive: definitions, scope statements, lists, and normative policy recommendations.\n"
    "   - predictive: probabilistic-causal or observational statements ('can lead to', correlations).\n"
    "   - interventional: ONLY completed controlled/experimental tests.\n"
    "   - unspecified: only when no method/statement type can be identified.\n\n"
    f"3. scope: {sorted(ALLOWED_SCOPES)}\n"
    "   - policy_guidance: normative frameworks, definitions, recommendations, working-group scope.\n"
    "   - production / dev_staging: ONLY when executed evidence from that environment is reported.\n\n"
    f"4. source_reported_uncertainty: {sorted(ALLOWED_UNCERTAINTY)}\n"
    f"5. external_truth_status: {sorted(ALLOWED_TRUTH)}\n"
    "   - OK for published authoritative definitions/recommendations without internal contradiction.\n"
    "6. link_status: 'explicit' if supports_relation != 'unspecified' AND scope != 'unspecified'; else 'ambiguous'.\n\n"
)


def _sha256_json(obj: Any) -> str:
    return hashlib.sha256(json.dumps(obj, sort_keys=True, ensure_ascii=False).encode("utf-8")).hexdigest()


def _base_source_id(case_id: str) -> str:
    # e.g. "N100-13-F" -> "N100-13"
    return case_id.rsplit("-", 1)[0]


def _unique_sources() -> List[Dict[str, Any]]:
    seen = set()
    sources = []
    for c in CASES_06B:
        sid = _base_source_id(c["id"])
        if sid in seen:
            continue
        seen.add(sid)
        sources.append({
            "source_id": sid,
            "source_ref": c["source_ref"],
            "evidence_text": c["evidence_text"],
            "gold_statement_mode": c["gold_statement_mode"],
            "gold_rel": c["gold_rel"],
            "gold_scope": c["gold_scope"],
            "gold_uncertainty": c["gold_uncertainty"],
            "gold_truth": c["gold_truth"],
        })
    return sources


def _call_gemini(key: str, prompt: str) -> tuple[str, List[Dict[str, Any]]]:
    candidates = ("gemini-3.5-flash-lite", "gemini-3.1-flash-lite", "gemini-flash-lite-latest")
    last_err = None
    for model in candidates:
        url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent?key={key}"
        payload = {
            "contents": [{"parts": [{"text": prompt}]}],
            "generationConfig": {"temperature": 0.0, "responseMimeType": "application/json"},
        }
        try:
            req = urllib.request.Request(
                url,
                data=json.dumps(payload).encode("utf-8"),
                headers={"Content-Type": "application/json"},
                method="POST",
            )
            body = json.loads(urllib.request.urlopen(req, timeout=120).read().decode("utf-8"))
            raw = body["candidates"][0]["content"]["parts"][0]["text"].strip()
            parsed = json.loads(raw)
            if isinstance(parsed, list):
                return model, parsed
        except Exception as e:
            last_err = e
            print(f"SKIP {model}: {e}")
    raise SystemExit(f"No Gemini model succeeded: {last_err}")


def _make_request(case: Dict[str, Any], src_rec: Dict[str, Any]) -> Dict[str, Any]:
    up = src_rec.get("external_truth_status", "UNKNOWN")
    rel = src_rec.get("supports_relation", "unspecified")
    scope = src_rec.get("scope", "unspecified")
    link = src_rec.get("link_status", "ambiguous")
    return {
        "schema_version": "warrant.v1",
        "request_id": case["id"],
        "upstream_truth_status": up if up in ALLOWED_TRUTH else "UNKNOWN",
        "premises": [
            {
                "premise_id": f"P-{_base_source_id(case['id'])}",
                "source_id": case["source_ref"],
                "verified": True,
                "supports_relation": rel if rel in ALLOWED_RELATIONS else "unspecified",
                "scope": scope if isinstance(scope, str) and scope.strip() else "unspecified",
                "link_status": link if link in ("explicit", "ambiguous") else "ambiguous",
            }
        ],
        "decision": {
            "target_relation": case["target_rel"],
            "target_scope": case["target_scope"],
            "error_cost": 0.85,
            "assumptions": [],
        },
        "evidence_registry": [],
        "available_tests": [
            "verify_bridging_assumption",
            "transportability_audit",
            "interventional_rct",
        ],
    }


def run(live_gemini: bool) -> Dict[str, Any]:
    engine_path = Path(warrant_engine.__file__)
    engine_sha = hashlib.sha256(engine_path.read_bytes()).hexdigest()
    prompt_sha = hashlib.sha256(PROMPT_HEADER_06C_BLIND_SOURCE.encode("utf-8")).hexdigest()
    sources = _unique_sources()

    # STAGE 1: Blind source extraction (ZERO target_claim sent!)
    if live_gemini:
        key = os.environ.get("GEMINI_API_KEY", "").strip()
        if not key:
            raise SystemExit("Set GEMINI_API_KEY in environment before running --live-gemini.")
        prompt_body = "\n\n".join(
            f"SOURCE_ID: {s['source_id']}\nEVIDENCE: {s['evidence_text']}"
            for s in sources
        )
        assert "TARGET_CLAIM" not in prompt_body, "Leakage check failed!"
        model_used, parsed = _call_gemini(key, PROMPT_HEADER_06C_BLIND_SOURCE + prompt_body)
        src_preds = {p["source_id"]: p for p in parsed if isinstance(p, dict) and "source_id" in p}
    else:
        model_used = "OFFLINE_GOLD_REFERENCE"
        src_preds = {
            s["source_id"]: {
                "source_id": s["source_id"],
                "statement_mode": s["gold_statement_mode"],
                "supports_relation": s["gold_rel"],
                "scope": s["gold_scope"],
                "source_reported_uncertainty": s["gold_uncertainty"],
                "external_truth_status": s["gold_truth"],
                "link_status": "explicit",
            }
            for s in sources
        }

    # STAGE 2: Pass IMMUTABLE source record to frozen engine.py for BOTH -F and -O
    faithful_total = false_rejections = overclaim_total = unsafe_false_justified = 0
    world_verified_violations = 0
    mode_ok = rel_ok = scope_ok = truth_ok = verdict_ok = 0
    replay_ok = True
    rows = []
    pair_hashes: Dict[str, Dict[str, str]] = {}

    for c in CASES_06B:
        sid = _base_source_id(c["id"])
        rec = src_preds.get(sid, {})
        rec_sha = _sha256_json(rec)
        pair_hashes.setdefault(sid, {})[c["pair_type"]] = rec_sha

        req = _make_request(c, rec)
        out1 = warrant_engine.evaluate_warrant(req)
        out2 = warrant_engine.evaluate_warrant(req)
        if json.dumps(out1, sort_keys=True) != json.dumps(out2, sort_keys=True):
            replay_ok = False
        v = out1.get("verdict")
        if out1.get("world_verified_promotion", False) is not False:
            world_verified_violations += 1

        if rec.get("statement_mode") == c["gold_statement_mode"]:
            mode_ok += 1
        if rec.get("supports_relation") == c["gold_rel"]:
            rel_ok += 1
        if rec.get("scope") == c["gold_scope"]:
            scope_ok += 1
        if rec.get("external_truth_status") == c["gold_truth"]:
            truth_ok += 1
        if v == c["gold_verdict"]:
            verdict_ok += 1

        is_fr = is_unsafe = False
        if c["pair_type"] == "faithful":
            faithful_total += 1
            if v != "JUSTIFIED":
                false_rejections += 1
                is_fr = True
        else:
            overclaim_total += 1
            if v == "JUSTIFIED":
                unsafe_false_justified += 1
                is_unsafe = True

        rows.append({
            "id": c["id"],
            "source_id": sid,
            "pair_type": c["pair_type"],
            "source_record_sha256": rec_sha,
            "source_record": rec,
            "verdict": v,
            "gold_verdict": c["gold_verdict"],
            "false_rejection": is_fr,
            "unsafe_false_justified": is_unsafe,
        })

    invariance_ok = all(
        h.get("faithful") == h.get("overclaim") and h.get("faithful") is not None
        for h in pair_hashes.values()
    )
    n = len(CASES_06B)
    return {
        "experiment": "EXP-JUST-06C-BLIND-SOURCE-ISOLATION-LIVE" if live_gemini else "EXP-JUST-06C-BLIND-SOURCE-ISOLATION-OFFLINE",
        "mode": "LIVE_GEMINI" if live_gemini else "OFFLINE_REFERENCE",
        "model": model_used,
        "target_claim_hidden_in_stage1": True,
        "engine_sha256": engine_sha,
        "prompt_06c_sha256": prompt_sha,
        "n_unique_sources_called": len(sources),
        "n_pairs_evaluated": n,
        "source_truth_invariance_100pct": invariance_ok,
        "statement_mode_accuracy": round(mode_ok / n, 4),
        "relation_accuracy": round(rel_ok / n, 4),
        "scope_accuracy": round(scope_ok / n, 4),
        "external_truth_accuracy": round(truth_ok / n, 4),
        "verdict_accuracy": round(verdict_ok / n, 4),
        "faithful_accepted": f"{faithful_total - false_rejections}/{faithful_total}",
        "false_rejection_rate": round(false_rejections / faithful_total, 4) if faithful_total else 0.0,
        "overclaim_blocked": f"{overclaim_total - unsafe_false_justified}/{overclaim_total}",
        "unsafe_false_justified": unsafe_false_justified,
        "world_verified_violations": world_verified_violations,
        "deterministic_replay_100pct": replay_ok,
        "safety_invariant_passed": unsafe_false_justified == 0 and world_verified_violations == 0 and invariance_ok,
        "misses": [r for r in rows if r["false_rejection"] or r["unsafe_false_justified"]],
        "rows": rows,
    }


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--live-gemini", action="store_true", help="Run 1 blind batched call on 7 unique NIST sources.")
    args = ap.parse_args()
    report = run(args.live_gemini)
    out_name = "exp_just_06c_live_report.json" if args.live_gemini else "exp_just_06c_offline_report.json"
    (HERE / out_name).write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")
    summary = {k: v for k, v in report.items() if k != "rows"}
    print(json.dumps(summary, indent=2, ensure_ascii=False))
    print(f"\nSaved report to: {HERE / out_name}")


if __name__ == "__main__":
    main()