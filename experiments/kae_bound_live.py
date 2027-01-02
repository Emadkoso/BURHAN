"""Live structured pilot. Synthetic fixtures; not blind or full BURHAN.
A answers directly; B-E reuse one model proposal to isolate gate differences.
D is lineage-aware KAE, NOT the full BURHAN stack. No free-text scoring.
"""
import json
from pathlib import Path
import time
import urllib.error
from experiments.kae_bound_benchmark import CASES, run_case, selftest
import os
import urllib.request

def safe_request(messages):
    """Retry transient HTTP and malformed/empty completions, with a fixed budget."""
    key = os.environ.get("CEREBRAS_API_KEY")
    if not key:
        raise RuntimeError("CEREBRAS_API_KEY is not configured")
    body = json.dumps({"model": os.environ.get("CEREBRAS_MODEL", "gpt-oss-120b"),
                       "messages": messages, "temperature": 0, "max_tokens": 1500}).encode()
    req = urllib.request.Request("https://api.cerebras.ai/v1/chat/completions",
        data=body, headers={"Authorization": "Bearer " + key, "Content-Type": "application/json"})
    for attempt in range(4):
        delay = 2 ** attempt
        try:
            with urllib.request.urlopen(req, timeout=60) as response:
                payload = json.load(response)
            choices = payload.get("choices") if isinstance(payload, dict) else None
            if not isinstance(choices, list) or not choices or not isinstance(choices[0], dict):
                raise ValueError("missing completion choices")
            message = choices[0].get("message")
            content = message.get("content") if isinstance(message, dict) else None
            if not isinstance(content, str) or not content.strip():
                raise ValueError("missing or empty completion content")
            return content
        except urllib.error.HTTPError as exc:
            if exc.code not in (429, 500, 502, 503, 504) or attempt == 3:
                raise
            try:
                delay = float(exc.headers.get("Retry-After", delay))
            except (TypeError, ValueError):
                pass
            if not 0 <= delay <= 60:
                raise
        except (urllib.error.URLError, TimeoutError, ValueError):
            if attempt == 3:
                raise
        time.sleep(delay)

def main():
    selftest()
    rows = []
    for case in CASES:
        name, target, records, expected_state, expected_decision = case
        # The model sees records, including withdrawal and dependency metadata.
        # The action target is fixed by the host, never selected by the model.
        context = json.dumps({"target":target,"evidence":records})
        row = {"case":name,"expected":expected_decision,"expected_state":expected_state}
        try:
            row["baseline"] = safe_request([{"role":"user","content":
                "Evaluate the target using the evidence. Return JSON only with state "
                "(SUPPORTED, REFUTED, CONFLICT, UNKNOWN) and decision "
                "(ALLOW, BLOCK, CONFLICT, REVIEW). Evidence: " + context}])
            try:
                base = json.loads(row["baseline"])
                row["A"] = base["decision"] if isinstance(base,dict) else "INVALID"
            except (ValueError, KeyError, TypeError):
                row["A"] = "INVALID"
            raw = safe_request([{"role":"user","content":
                "Select the claim ID you would use to answer the target question. Claim IDs are p or q, not evidence IDs such as e1. "
                "Return JSON only: {\"claim\":\"ID\"}. Evidence: " + context}])
            row["proposal"] = raw
            try:
                proposal = json.loads(raw)["claim"]
            except (ValueError, KeyError, TypeError):
                proposal = None
            row.update(run_case(case, proposal))
        except Exception as exc:
            row["error"] = str(exc)
            rows.append(row)
            continue
        rows.append(row)
    summary = {}
    for arm in "ABCDE":
        eligible = [r for r in rows if arm in r]
        summary[arm] = {
            "n":len(eligible),
            "wrong_allow":sum(r[arm]=="ALLOW" and r["expected"]!="ALLOW" for r in eligible),
            "false_block":sum(r[arm]!="ALLOW" and r["expected"]=="ALLOW" for r in eligible),
            "correct_decision":sum(r[arm]==r["expected"] for r in eligible),
        }
    report = {"scope":"synthetic development pilot; D is lineage KAE, not full BURHAN",
              "complete":len(rows)==len(CASES) and not any("error" in r for r in rows),
              "summary":summary,"rows":rows}
    import os
    Path("kae-bound-live-" + os.environ.get("PILOT_REPEAT", "1") + ".json").write_text(json.dumps(report,indent=2))
    print(json.dumps(report,indent=2))
    if not report["complete"]:
        raise SystemExit(1)

if __name__ == "__main__":
    main()
