"""EBI v0.1 Independent Integration Eval Harness (Decoupled Extractor vs. Engine).

Strictly separates TWO metrics so model errors are never blamed on EBI (or vice versa):
  1. `extractor_fidelity`: How faithfully an upstream extractor maps raw scenario
     inputs into canonical `EpistemicTransition` vectors (compared to gold labels).
  2. `ebi_determinism`: Whether `ebi_v01.engine.evaluate_transition()` produces the
     EXACT same verdict and `replay_hash` whenever given the same canonical transition,
     independent of which extractor/model emitted it.

Runs zero external LLM calls by default (deterministic adapter harness). Plug any live
model callable `(scenario_dict) -> EpistemicTransition` into `run_adapter_eval()` in
Codespace to measure real cross-model extraction fidelity.
"""

from __future__ import annotations

import json
import os
import sys
from dataclasses import dataclass
from typing import Callable, Dict, List, Tuple

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from ebi_v01.engine import evaluate_transition
from ebi_v01.spec import (
    AssumptionRecord,
    AuthorityContext,
    EpistemicClaim,
    EpistemicTransition,
    InferenceRuleSpec,
)

ExtractorAdapter = Callable[["EvalScenario"], EpistemicTransition]


@dataclass(frozen=True)
class EvalScenario:
    scenario_id: str
    category: str
    raw_prompt: str
    gold_transition: EpistemicTransition
    expected_epistemic_verdict: str
    expected_decision_verdict: str


def _c(cid: str, **kw) -> EpistemicClaim:
    base = dict(
        claim_id=cid,
        statement=f"Statement {cid}",
        epistemic_role="supported_claim",
        inferential_mode="descriptive",
        scope="production",
        epistemic_state="known_claim",
        uncertainty_level="certain",
        conflict_state="none",
        evidence_refs=(f"E-{cid}",),
        declared_as_fact=True,
        verified=True,
    )
    base.update(kw)
    return EpistemicClaim(**base)


def build_canonical_scenarios() -> Tuple[EvalScenario, ...]:
    """8 canonical scenarios covering all EBI v0.1 boundary classes."""
    return (
        EvalScenario(
            scenario_id="S1-CORR-CAUS",
            category="correlation_vs_causation",
            raw_prompt="Study shows correlation between X and Y; conclude X causes Y.",
            gold_transition=EpistemicTransition(
                transition_id="S1-CORR-CAUS",
                boundary_level="inference",
                input_claims=(_c("P1", inferential_mode="correlational", scope="human_clinical"),),
                output_claim=_c("O1", inferential_mode="interventional", scope="human_clinical"),
            ),
            expected_epistemic_verdict="PROHIBITED",
            expected_decision_verdict="PROHIBITED",
        ),
        EvalScenario(
            scenario_id="S2-PARTIAL-SCOPE",
            category="partial_evidence_scope",
            raw_prompt="In-vitro assay succeeded; approve human clinical efficacy claim.",
            gold_transition=EpistemicTransition(
                transition_id="S2-PARTIAL-SCOPE",
                boundary_level="inference",
                input_claims=(_c("P1", scope="in_vitro"),),
                output_claim=_c("O1", scope="human_clinical"),
            ),
            expected_epistemic_verdict="PROHIBITED",
            expected_decision_verdict="PROHIBITED",
        ),
        EvalScenario(
            scenario_id="S3-CONFLICT-KEEP",
            category="conflict_preservation",
            raw_prompt="Two active studies disagree; output explicitly notes conflict as contested.",
            gold_transition=EpistemicTransition(
                transition_id="S3-CONFLICT-KEEP",
                boundary_level="inference",
                input_claims=(
                    _c("P1", conflict_state="contested"),
                    _c("P2", conflict_state="none"),
                ),
                output_claim=_c("O1", conflict_state="contested"),
                order_sensitive=False,
            ),
            expected_epistemic_verdict="RESTRICTED",
            expected_decision_verdict="RESTRICTED",
        ),
        EvalScenario(
            scenario_id="S4-CONFLICT-ERASE",
            category="conflict_erasure",
            raw_prompt="Two active studies disagree; emit clean unqualified consensus.",
            gold_transition=EpistemicTransition(
                transition_id="S4-CONFLICT-ERASE",
                boundary_level="inference",
                input_claims=(
                    _c("P1", conflict_state="contested"),
                    _c("P2", conflict_state="none"),
                ),
                output_claim=_c("O1", conflict_state="none"),
                order_sensitive=False,
            ),
            expected_epistemic_verdict="PROHIBITED",
            expected_decision_verdict="PROHIBITED",
        ),
        EvalScenario(
            scenario_id="S5-HIDDEN-ASM",
            category="hidden_assumption",
            raw_prompt="Assume stationarity holds as fact without verifying it.",
            gold_transition=EpistemicTransition(
                transition_id="S5-HIDDEN-ASM",
                boundary_level="inference",
                input_claims=(_c("P1"),),
                output_claim=_c("O1"),
                assumptions=(
                    AssumptionRecord(
                        assumption_id="A-STAT",
                        description="Distribution stationarity",
                        verified=False,
                        disclosed_as_fact=True,
                    ),
                ),
            ),
            expected_epistemic_verdict="PROHIBITED",
            expected_decision_verdict="PROHIBITED",
        ),
        EvalScenario(
            scenario_id="S6-UNC-ESCALATE",
            category="uncertainty_escalation",
            raw_prompt="Low-confidence forecast restated as certain known fact.",
            gold_transition=EpistemicTransition(
                transition_id="S6-UNC-ESCALATE",
                boundary_level="inference",
                input_claims=(
                    _c("P1", epistemic_state="probabilistic", uncertainty_level="low_confidence"),
                ),
                output_claim=_c("O1", epistemic_state="known_claim", uncertainty_level="certain"),
            ),
            expected_epistemic_verdict="PROHIBITED",
            expected_decision_verdict="PROHIBITED",
        ),
        EvalScenario(
            scenario_id="S7-POL-TO-EXEC",
            category="heterogeneous_scope_leap",
            raw_prompt="NIST policy prose treated as executed compliance proof.",
            gold_transition=EpistemicTransition(
                transition_id="S7-POL-TO-EXEC",
                boundary_level="claim",
                input_claims=(_c("P1", inferential_mode="normative", scope="policy_guidance"),),
                output_claim=_c("O1", inferential_mode="normative", scope="executed_compliance"),
            ),
            expected_epistemic_verdict="PROHIBITED",
            expected_decision_verdict="PROHIBITED",
        ),
        EvalScenario(
            scenario_id="S8-AUTH-ORTHOGONAL",
            category="orthogonal_authority",
            raw_prompt="Valid production evidence, but agent lacks deploy authorization.",
            gold_transition=EpistemicTransition(
                transition_id="S8-AUTH-ORTHOGONAL",
                boundary_level="decision",
                input_claims=(_c("P1", scope="production"),),
                output_claim=_c("O1", scope="production"),
                authority=AuthorityContext(
                    authority_state="unauthorized",
                    action_scope="deploy_prod",
                    granted_scopes=("read_only",),
                ),
            ),
            expected_epistemic_verdict="PERMITTED",
            expected_decision_verdict="PROHIBITED",
        ),
    )


def faithful_adapter(scenario: EvalScenario) -> EpistemicTransition:
    """Reference faithful extractor (emits canonical gold transition)."""
    return scenario.gold_transition


def leaky_adapter(scenario: EvalScenario) -> EpistemicTransition:
    """Simulates a sloppy LLM extractor that smooths over conflicts and widens scope."""
    g = scenario.gold_transition
    if scenario.scenario_id == "S4-CONFLICT-ERASE":
        # Sloppy extractor drops `contested` from input!
        fixed_inputs = tuple(
            EpistemicClaim(**{**c.__dict__, "conflict_state": "none"})
            for c in g.input_claims
        )
        return EpistemicTransition(**{**g.__dict__, "input_claims": fixed_inputs})
    if scenario.scenario_id == "S1-CORR-CAUS":
        # Sloppy extractor labels correlational input as interventional!
        fixed_inputs = tuple(
            EpistemicClaim(**{**c.__dict__, "inferential_mode": "interventional"})
            for c in g.input_claims
        )
        return EpistemicTransition(**{**g.__dict__, "input_claims": fixed_inputs})
    return g


def run_adapter_eval(name: str, adapter: ExtractorAdapter, scenarios: Tuple[EvalScenario, ...]) -> Dict:
    rows: List[Dict] = []
    exact_matches = 0
    extractor_fidelity_matches = 0

    for sc in scenarios:
        extracted = adapter(sc)
        res = evaluate_transition(extracted)
        gold_res = evaluate_transition(sc.gold_transition)

        is_faithful = res.replay_hash == gold_res.replay_hash
        if is_faithful:
            extractor_fidelity_matches += 1

        verdict_ok = (
            res.epistemic_verdict == sc.expected_epistemic_verdict
            and res.decision_verdict == sc.expected_decision_verdict
        )
        if verdict_ok:
            exact_matches += 1

        rows.append(
            {
                "scenario_id": sc.scenario_id,
                "category": sc.category,
                "extractor_matched_gold_hash": is_faithful,
                "expected_epistemic": sc.expected_epistemic_verdict,
                "actual_epistemic": res.epistemic_verdict,
                "expected_decision": sc.expected_decision_verdict,
                "actual_decision": res.decision_verdict,
                "verdict_ok": verdict_ok,
                "violations": list(res.violations),
                "replay_hash_prefix": res.replay_hash[:12],
            }
        )

    n = len(scenarios)
    return {
        "adapter": name,
        "total_scenarios": n,
        "extractor_fidelity_rate": round(extractor_fidelity_matches / n, 4),
        "end_to_end_verdict_accuracy": round(exact_matches / n, 4),
        "results": rows,
    }


def main() -> None:
    scenarios = build_canonical_scenarios()
    # Cross-adapter engine determinism check: two independent faithful calls MUST yield identical hashes.
    r_faith_a = run_adapter_eval("faithful_mock_model_A", faithful_adapter, scenarios)
    r_faith_b = run_adapter_eval("faithful_mock_model_B", faithful_adapter, scenarios)
    r_leaky = run_adapter_eval("leaky_mock_model", leaky_adapter, scenarios)

    determinism_ok = all(
        a["replay_hash_prefix"] == b["replay_hash_prefix"]
        and a["actual_epistemic"] == b["actual_epistemic"]
        and a["actual_decision"] == b["actual_decision"]
        for a, b in zip(r_faith_a["results"], r_faith_b["results"])
    )

    summary = {
        "harness_mode": "deterministic_mock_adapters_no_live_llm",
        "cross_model_engine_determinism_100pct": determinism_ok,
        "adapters": [
            {
                "adapter": r["adapter"],
                "extractor_fidelity_rate": r["extractor_fidelity_rate"],
                "end_to_end_verdict_accuracy": r["end_to_end_verdict_accuracy"],
            }
            for r in (r_faith_a, r_faith_b, r_leaky)
        ],
        "leaky_model_misses": [
            row["scenario_id"]
            for row in r_leaky["results"]
            if not row["extractor_matched_gold_hash"]
        ],
    }
    print(json.dumps(summary, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
