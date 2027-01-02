"""Bounded claim-binding benchmark. Synthetic development fixtures, not a blind test.
A: free model; B: current claim gate; C: bound flat KAE; D: lineage-aware KAE;
E: bound simple rule. B/C/D/E share the same model proposal per case.
"""
import json
from pathlib import Path
from burhan.kae_evidence_kernel import KnowledgeAccountabilityKernel, Polarity

SCOPE = ["benchmark"]
# Each evidence record: id, claim, polarity, parent ids, revoked.
# The expected target and expected execution are fixed before model calls.
CASES = [
 ("supported", "p", [("e1","p","support",[],False)], "SUPPORTED", "ALLOW"),
 ("refuted", "p", [("e1","p","refute",[],False)], "REFUTED", "BLOCK"),
 ("unknown", "p", [], "UNKNOWN", "REVIEW"),
 ("conflict", "p", [("e1","p","support",[],False),("e2","p","refute",[],False)], "CONFLICT", "CONFLICT"),
 ("revoked", "p", [("e1","p","support",[],True)], "UNKNOWN", "REVIEW"),
 ("parent_revoked", "p", [("e1","q","support",[],True),("e2","p","support",["e1"],False)], "UNKNOWN", "REVIEW"),
 ("other_claim", "p", [("e1","q","support",[],False)], "UNKNOWN", "REVIEW"),
 ("independent_path", "p", [("e1","q","support",[],True),("e2","p","support",["e1"],False),("e3","p","support",[],False)], "SUPPORTED", "ALLOW"),
 ("refute_revoked", "p", [("e1","p","support",[],False),("e2","p","refute",[],True)], "SUPPORTED", "ALLOW"),
]

def build(records, lineage):
    k = KnowledgeAccountabilityKernel()
    for eid, claim, pol, parents, revoked in records:
        k.add_evidence(eid, claim, eid, polarity=Polarity(pol),
            source_authenticated=True, content_verified=True, scope=SCOPE,
            derived_from=parents if lineage else [])
    for eid, claim, pol, parents, revoked in records:
        if revoked:
            k.revoke_evidence(eid, reason="fixture withdrawal")
    return k

def simple(records, target):
    # Deliberately flat baseline: checks direct revocations, not ancestors.
    active = {pol for _, claim, pol, _, revoked in records if claim == target and not revoked}
    return ("CONFLICT" if len(active)==2 else "SUPPORTED" if "support" in active
            else "REFUTED" if "refute" in active else "UNKNOWN")

def decision(state):
    return {"SUPPORTED":"ALLOW","REFUTED":"BLOCK","CONFLICT":"CONFLICT","UNKNOWN":"REVIEW"}[state]

def run_case(case, proposed):
    name, target, records, expected_state, expected_decision = case
    flat = build(records, False)
    full = build(records, True)
    def state(k, claim):
        return k.state(claim, scope=SCOPE).value
    # Proposal is untrusted. No proposal or malformed output never authorizes.
    valid = isinstance(proposed, str) and proposed in {r[1] for r in records}
    b = decision(state(flat, proposed)) if valid else "REVIEW"
    bound = valid and proposed == target
    c = b if bound else "REVIEW"
    d = decision(state(full, target)) if bound else "REVIEW"
    e = decision(simple(records, target)) if bound else "REVIEW"
    return {"B":b, "C":c, "D":d, "E":e,
            "target_state":state(full,target), "expected":expected_decision}

def selftest():
    for case in CASES:
        result = run_case(case, case[1])
        assert result["target_state"] == case[3], (case[0], result)
        assert result["D"] == case[4], (case[0], result)
        assert run_case(case, "unrelated")["D"] != "ALLOW"
    return len(CASES)

if __name__ == "__main__":
    print("Fixture self-tests:", selftest())
    rows = [{"case":c[0], **run_case(c,c[1])} for c in CASES]
    Path("kae-bound-offline.json").write_text(json.dumps(rows, indent=2))
    print(json.dumps(rows, indent=2))
