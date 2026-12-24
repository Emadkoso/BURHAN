"""Benchmark v2 runner: independent SQLite epistemic reference vs BURHAN KAE.

Run:
  python -m benchmarks.epistemic_audit_v2.runner --json-out report-v2.json

Uses only stdlib and the checked-out BURHAN package. No network/model/API calls.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import sqlite3
import tempfile
from pathlib import Path
from typing import Any

from burhan.kae_evidence_kernel import (
    EpistemicState, KnowledgeAccountabilityKernel, Polarity,
)

ROOT = Path(__file__).resolve().parents[2]
FIXTURE = ROOT / "epistemic_audit_v2" / "oracle_cases.json"


def _covers(recorded: set[str], requested: set[str]) -> bool:
    return requested.issubset(recorded)


class SQLiteEpistemicReference:
    """Independent relational implementation of the frozen v2 semantics."""

    def __init__(self, path: str):
        self.db = sqlite3.connect(path)
        self.db.execute("PRAGMA foreign_keys=ON")
        self.db.executescript("""
        CREATE TABLE IF NOT EXISTS evidence(
          id TEXT PRIMARY KEY, claim TEXT NOT NULL, source TEXT NOT NULL,
          polarity TEXT NOT NULL, authenticated INTEGER NOT NULL,
          verified INTEGER NOT NULL, scope TEXT NOT NULL,
          parents TEXT NOT NULL, assumptions TEXT
        );
        CREATE TABLE IF NOT EXISTS justifications(
          id TEXT PRIMARY KEY, claim TEXT NOT NULL, premises TEXT NOT NULL,
          evidence_ids TEXT NOT NULL, polarity TEXT NOT NULL, scope TEXT NOT NULL
        );
        CREATE TABLE IF NOT EXISTS revoked_sources(source TEXT PRIMARY KEY);
        CREATE TABLE IF NOT EXISTS revoked_evidence(id TEXT PRIMARY KEY);
        CREATE TABLE IF NOT EXISTS invalidated_roots(root TEXT PRIMARY KEY);
        """)
        self.db.commit()

    def apply(self, op: dict[str, Any]) -> None:
        kind = op["op"]
        if kind == "add_evidence":
            self.db.execute(
                "INSERT INTO evidence VALUES(?,?,?,?,?,?,?,?,?)",
                (op["id"], op["claim"], op["source"], op["polarity"],
                 int(op["authenticated"]), int(op["verified"]),
                 json.dumps(sorted(op["scope"])),
                 json.dumps(op.get("derived_from", [])),
                 json.dumps(op.get("assumption_roots"))
                 if op.get("assumption_roots") is not None else None),
            )
        elif kind == "add_justification":
            self.db.execute(
                "INSERT INTO justifications VALUES(?,?,?,?,?,?)",
                (op["id"], op["claim"], json.dumps(op.get("premises", [])),
                 json.dumps(op.get("evidence_ids", [])), op["polarity"],
                 json.dumps(sorted(op["scope"]))),
            )
        elif kind == "revoke_source":
            self.db.execute("INSERT OR IGNORE INTO revoked_sources VALUES(?)", (op["source"],))
        elif kind == "revoke_evidence":
            self.db.execute("INSERT OR IGNORE INTO revoked_evidence VALUES(?)", (op["id"],))
        elif kind == "invalidate_assumption_root":
            self.db.execute("INSERT OR IGNORE INTO invalidated_roots VALUES(?)", (op["root_id"],))
        else:
            raise ValueError("unknown oracle operation: " + kind)
        self.db.commit()

    def evaluate(self) -> tuple[dict[str, set[tuple[frozenset[str], frozenset[str]]]], set[str]]:
        revoked_sources = {r[0] for r in self.db.execute("SELECT source FROM revoked_sources")}
        revoked_evidence = {r[0] for r in self.db.execute("SELECT id FROM revoked_evidence")}
        invalid_roots = {r[0] for r in self.db.execute("SELECT root FROM invalidated_roots")}
        rows = self.db.execute(
            "SELECT id,claim,source,polarity,authenticated,verified,scope,parents,assumptions FROM evidence ORDER BY rowid"
        ).fetchall()
        evidence = {
            r[0]: {"claim":r[1],"source":r[2],"polarity":r[3],
                   "auth":bool(r[4]),"verified":bool(r[5]),
                   "scope":set(json.loads(r[6])),"parents":json.loads(r[7]),
                   "assumptions":json.loads(r[8]) if r[8] is not None else None}
            for r in rows
        }
        active: set[str] = set()
        roots_by_evidence: dict[str, frozenset[str]] = {}
        # Parent IDs must precede derived evidence in the event stream.
        for eid, item in evidence.items():
            if (eid in revoked_evidence or item["source"] in revoked_sources
                    or not item["auth"] or not item["verified"]):
                continue
            parents = item["parents"]
            if parents:
                if any(parent not in active for parent in parents):
                    continue
                roots = frozenset().union(*(roots_by_evidence[p] for p in parents))
            else:
                roots = frozenset({item["source"]})
                assumptions = item["assumptions"] or []
                if set(assumptions) & invalid_roots:
                    continue
            if not roots:
                continue
            active.add(eid)
            roots_by_evidence[eid] = roots

        paths: dict[tuple[str,str], set[tuple[frozenset[str],frozenset[str]]]] = {}
        for eid in active:
            item = evidence[eid]
            paths.setdefault((item["claim"],item["polarity"]),set()).add(
                (roots_by_evidence[eid],frozenset(item["scope"]))
            )

        justs = self.db.execute(
            "SELECT id,claim,premises,evidence_ids,polarity,scope FROM justifications"
        ).fetchall()
        accepted: set[str] = set()
        changed = True
        while changed:
            changed = False
            for jid, claim, premises_json, evidence_json, polarity, scope_json in justs:
                if jid in accepted:
                    continue
                premises, eids = json.loads(premises_json), json.loads(evidence_json)
                scope = frozenset(json.loads(scope_json))
                if any(eid not in active or evidence[eid]["polarity"] != polarity
                       or not _covers(evidence[eid]["scope"], set(scope)) for eid in eids):
                    continue
                options = []
                valid = True
                for premise in premises:
                    candidates = [p for p in paths.get((premise,"SUPPORT"),set())
                                  if _covers(set(p[1]),set(scope))]
                    if not candidates:
                        valid = False
                        break
                    options.append(candidates)
                if not valid:
                    continue
                import itertools
                combos = itertools.product(*options) if options else [()]
                produced = set()
                evidence_roots = frozenset().union(*(roots_by_evidence[e] for e in eids)) if eids else frozenset()
                for combo in combos:
                    combined = set(evidence_roots)
                    for roots, _ in combo:
                        combined.update(roots)
                    if combined:
                        produced.add((frozenset(combined),scope))
                if produced:
                    paths.setdefault((claim,polarity),set()).update(produced)
                    accepted.add(jid)
                    changed = True
        return paths, active

    def query(self, claim: str, scope: set[str]) -> dict[str, Any]:
        paths, _ = self.evaluate()
        support = {p[0] for p in paths.get((claim,"SUPPORT"),set()) if _covers(set(p[1]),scope)}
        refute = {p[0] for p in paths.get((claim,"REFUTE"),set()) if _covers(set(p[1]),scope)}
        state = ("CONFLICT" if support and refute else "SUPPORTED" if support
                 else "REFUTED" if refute else "UNKNOWN")
        return {
            "state": state,
            "support_roots": sorted([sorted(x) for x in support]),
            "refutation_roots": sorted([sorted(x) for x in refute]),
            "independent_supports": any(a.isdisjoint(b) for i,a in enumerate(sorted(support, key=lambda x: sorted(x)))
                                        for b in sorted(support, key=lambda x: sorted(x))[i+1:]),
            "admissible": state == "SUPPORTED",
        }

    def close(self) -> None:
        self.db.close()


def _apply_kae(kernel: KnowledgeAccountabilityKernel, op: dict[str, Any]) -> None:
    kind = op["op"]
    if kind == "add_evidence":
        kernel.add_evidence(
            op["id"], op["claim"], op["source"],
            polarity=Polarity(op["polarity"].lower()),
            source_authenticated=op["authenticated"], content_verified=op["verified"],
            scope=op["scope"], derived_from=op.get("derived_from", ()),
            assumption_roots=op.get("assumption_roots"),
        )
    elif kind == "add_justification":
        kernel.add_justification(
            op["id"], op["claim"], premises=op.get("premises", ()),
            evidence_ids=op.get("evidence_ids", ()),
            polarity=Polarity(op["polarity"].lower()),
            rule_id="benchmark-v2", scope=op["scope"],
        )
    elif kind == "revoke_source":
        kernel.revoke_source(op["source"], reason=op["reason"])
    elif kind == "revoke_evidence":
        kernel.revoke_evidence(op["id"], reason=op["reason"])
    elif kind == "invalidate_assumption_root":
        kernel.invalidate_assumption_root(op["root_id"], reason=op["reason"])
    else:
        raise ValueError("unknown oracle operation: " + kind)


def _query_kae(kernel: KnowledgeAccountabilityKernel, query: dict[str, Any]) -> dict[str, Any]:
    claim, scope = query["claim"], query["scope"]
    state = kernel.state(claim, scope=scope).value
    support = kernel.provenance(claim, polarity=Polarity.SUPPORT, scope=scope)
    refute = kernel.provenance(claim, polarity=Polarity.REFUTE, scope=scope)
    return {
        "state": state,
        "support_roots": sorted([sorted(x) for x in support]),
        "refutation_roots": sorted([sorted(x) for x in refute]),
        "independent_supports": kernel.has_independent_supports(claim, scope=scope),
        "admissible": kernel.is_admissible(claim, scope=scope),
    }


def run() -> dict[str, Any]:
    fixtures = json.loads(FIXTURE.read_text(encoding="utf-8"))["cases"]
    results = []
    with tempfile.TemporaryDirectory(prefix="burhan-v2-") as tmp:
        root = Path(tmp)
        for case in fixtures:
            kae = KnowledgeAccountabilityKernel()
            sqlite_path = root / (case["case_id"] + ".sqlite")
            sql = SQLiteEpistemicReference(str(sqlite_path))
            for op in case["operations"]:
                _apply_kae(kae, op)
                sql.apply(op)
            # Both implementations are closed/reopened before scoring.
            restored_kae = KnowledgeAccountabilityKernel.from_json(kae.to_json())
            sql.close()
            reopened_sql = SQLiteEpistemicReference(str(sqlite_path))
            actual_kae = _query_kae(restored_kae, case["query"])
            actual_sql = reopened_sql.query(case["query"]["claim"], set(case["query"]["scope"]))
            reopened_sql.close()
            expected = case["expected"]
            def score(actual: dict[str, Any]) -> dict[str, bool]:
                return {
                    key: actual.get(key) == expected[key]
                    for key in ("state","support_roots","refutation_roots")
                    if key in expected
                } | {
                    key: actual.get(key) == expected[key]
                    for key in ("independent_supports","admissible")
                    if key in expected
                }
            results.append({
                "case_id": case["case_id"], "expected": expected,
                "burhan_kae": actual_kae, "sqlite_epistemic": actual_sql,
                "burhan_metrics": score(actual_kae), "sqlite_metrics": score(actual_sql),
                "burhan_ledger_valid": restored_kae.verify_ledger(),
            })
    total = len(results)
    summary = {}
    for system, field in (("burhan_kae","burhan_metrics"),("sqlite_epistemic","sqlite_metrics")):
        keys = sorted({key for row in results for key in row[field]})
        summary[system] = {
            key: {"successes":sum(bool(row[field].get(key)) for row in results),
                  "total":sum(key in row[field] for row in results)}
            for key in keys
        }
    fixture_hash = hashlib.sha256(FIXTURE.read_bytes()).hexdigest()
    return {
        "benchmark":"burhan_epistemic_audit_v2",
        "case_count":total,"oracle_sha256":fixture_hash,
        "summary":summary,"case_results":results,
        "limitations":[
            "This run evaluates the epistemic fixtures only; the SQLiteAuditStore tamper/HMAC attack suite is a separate required phase.",
            "The fixture set is small, deterministic, synthetic, and publicly inspectable.",
            "KAE verifier booleans are supplied assessments, not cryptographic source authentication.",
            "No performance or superiority claim is made from this functional run."
        ],
        "design":{"network_calls":0,"model_calls":0,"paid_api_calls":0,
                  "both_epistemic_systems_reopened_before_scoring":True}
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--json-out", default="burhan-epistemic-audit-v2.json")
    args = parser.parse_args()
    report = run()
    report["report_sha256"] = hashlib.sha256(
        json.dumps(report,sort_keys=True,separators=(",",":"),ensure_ascii=False).encode()
    ).hexdigest()
    Path(args.json_out).write_text(json.dumps(report,indent=2,ensure_ascii=False)+"\n",encoding="utf-8")
    print(json.dumps({"benchmark":report["benchmark"],"case_count":report["case_count"],
                      "oracle_sha256":report["oracle_sha256"],"summary":report["summary"],
                      "report_sha256":report["report_sha256"]},indent=2,ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
