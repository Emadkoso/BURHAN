"""Seeded differential stress test; failures are reported, not suppressed."""
import json
import random
import tempfile
from pathlib import Path
from benchmarks.epistemic_audit_v2.runner import SQLiteEpistemicReference, _apply_kae, _query_kae
from burhan.kae_evidence_kernel import KnowledgeAccountabilityKernel

def run():
    failures = []
    checks = 0
    for seed in range(40):
        rng = random.Random(seed)
        k = KnowledgeAccountabilityKernel()
        with tempfile.TemporaryDirectory() as tmp:
            sql = SQLiteEpistemicReference(str(Path(tmp)/"ref.db"))
            ids = []
            for i in range(24):
                eid = f"e{i}"
                parents = rng.sample(ids, min(len(ids), rng.choice([0,0,1,2])))
                op = dict(op="add_evidence", id=eid, claim=f"c{rng.randrange(6)}",
                          source=f"s{rng.randrange(8)}", polarity=rng.choice(["SUPPORT","REFUTE"]),
                          authenticated=rng.random()>.12, verified=rng.random()>.12,
                          scope=rng.choice([["a"],["b"],["a","b"]]), derived_from=parents)
                for target in (k, sql):
                    _apply_kae(target, op) if target is k else target.apply(op)
                ids.append(eid)
            for i in range(6):
                op = dict(op="add_justification", id=f"j{i}", claim=f"d{i}",
                          premises=[f"c{rng.randrange(6)}"], evidence_ids=[],
                          polarity="SUPPORT", scope=["a"])
                _apply_kae(k, op); sql.apply(op)
            for phase in range(3):
                if phase:
                    op = (dict(op="revoke_source", source="s0", reason="stress") if phase==1
                          else dict(op="revoke_evidence", id="e3", reason="stress"))
                    _apply_kae(k, op); sql.apply(op)
                restored = KnowledgeAccountabilityKernel.from_json(k.to_json())
                for claim in [f"c{i}" for i in range(6)]+[f"d{i}" for i in range(6)]:
                    for scope in [["a"],["b"],["a","b"]]:
                        q = dict(claim=claim, scope=scope)
                        a = _query_kae(restored,q)
                        b = sql.query(claim,set(scope))
                        checks += 1
                        if a != b:
                            failures.append(dict(seed=seed,phase=phase,query=q,kae=a,reference=b))
                if not restored.verify_ledger():
                    failures.append(dict(seed=seed,phase=phase,error="ledger invalid"))
            sql.close()
    report=dict(checks=checks,failures=len(failures),examples=failures[:20])
    Path("kae-stress.json").write_text(json.dumps(report,indent=2))
    print(json.dumps(report,indent=2))
    if failures: raise SystemExit(1)

if __name__ == "__main__":
    run()
