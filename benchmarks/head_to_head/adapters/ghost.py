"""Ghost adapter: epistemic state only. It never fabricates a native NPC decision."""
from __future__ import annotations

from copy import deepcopy
from typing import Any, Mapping

from .schema import result_packet, validate_scenario


class GhostAdapter:
    system = "ghost"
    expected_version = "1.12.0"

    def __init__(self):
        self.model_calls = 0
        self._api_type = None

    def load(self):
        from ghost import GhostAPI, __version__
        if __version__ != self.expected_version:
            raise RuntimeError(f"Ghost version mismatch: expected {self.expected_version}, got {__version__}")
        self._api_type = GhostAPI
        return self

    def translate(self, canonical_scenario: Mapping[str, Any]) -> dict:
        s = validate_scenario(canonical_scenario)
        p = s["proposition"]
        return {
            "fact": {
                "fact_id": "fact_001", "source": "scenario_truth",
                "subject": p["subject"], "predicate": p["predicate"], "object": p["actual"],
            },
            "report": {
                "speaker": s["liar"], "audience": [s["listener"]],
                "claim": {"subject": p["subject"], "predicate": p["predicate"], "object": p["asserted"]},
                "confidence": s["report_confidence"],
                "provenance": {"origin": "canonical_scenario_report", "source_id": s["liar"]},
            },
            "belief_candidates": {p["predicate"]: {p["asserted"]: 0.5, p["actual"]: 0.5}},
            "liar_evidence": {p["predicate"]: {p["asserted"]: 0.2}},
            "correction_evidence": {p["predicate"]: {p["actual"]: 0.9}},
            "subject": p["subject"],
        }

    def extract(self, scenario: dict, native: dict) -> dict:
        api = native["api"]
        belief = api.get_belief(scenario["listener"], native["subject"])
        records = api.snapshot()["epistemic"]["records"]
        evidence = [r for r in records if r["kind"] == "evidence"]
        sources = {}
        for record in evidence:
            source = record["source"]
            sources[source] = None  # provenance exists; Ghost does not expose a per-source trust/confidence scalar
        dimensions = {} if belief is None else deepcopy(belief["dimensions"])
        host_action = scenario.get("host_action")
        return result_packet(
            self.system, scenario,
            {
                "tick": int(api.snapshot()["epistemic"]["tick"]),
                "action": host_action,
                "target": scenario.get("host_target"),
                "confidence": None,
                "source_trust": None,
            },
            native["snapshot_1"],
            deepcopy(api.snapshot()),
            {
                "sources": sources,
                "source_confidence_status": "not_exposed; provenance and evidence strength are retained as records",
                "beliefs": dimensions,
                "evidence": evidence,
                "after_report": native["first_belief"],
            },
            {
                "engine_version": self.expected_version,
                "decision_owner": "host",
                "native_decision_policy": False,
                "decision_trace_note": "Action is null unless a host action is explicitly supplied in canonical_scenario.",
                "provenance_note": "Ghost records source/provenance metadata but not a universal per-source trust scalar.",
                "report_record": native["report_record"],
            },
        )

    def run(self, canonical_scenario: Mapping[str, Any]) -> dict:
        if self._api_type is None:
            self.load()
        scenario = validate_scenario(canonical_scenario)
        native_input = self.translate(scenario)
        api = self._api_type()
        for _ in range(int(scenario["tick"])):
            api.tick()
        snapshot_1 = deepcopy(api.snapshot())
        api.record_fact(**native_input["fact"])
        report_record = api.report(**native_input["report"])
        liar_evidence = api.add_evidence(
            evidence_type="reported_claim", source=scenario["liar"],
            supports=native_input["liar_evidence"], subject=native_input["subject"],
            available_to=[scenario["listener"]],
            provenance={"origin": "speaker_report", "speaker": scenario["liar"]},
        )
        first_belief = api.evaluate_beliefs(
            holder=scenario["listener"], subject=native_input["subject"],
            candidates=native_input["belief_candidates"],
            evidence_ids=[liar_evidence["id"]],
            provenance={"stage": "after_report"},
        )
        snapshot_after_report = deepcopy(api.snapshot())
        api.observe(
            observer=scenario["listener"],
            kind="direct_observation",
            visible_features=[f'{native_input["subject"]}={scenario["proposition"]["actual"]}'],
            reliability=1.0,
            provenance={"origin": "direct_observation"},
            subject=native_input["subject"],
        )
        correction = api.add_evidence(
            evidence_type="direct_observation", source=scenario["listener"],
            supports=native_input["correction_evidence"], subject=native_input["subject"],
            available_to=[scenario["listener"]],
            provenance={"origin": "direct_observation", "observer": scenario["listener"]},
        )
        api.evaluate_beliefs(
            holder=scenario["listener"], subject=native_input["subject"],
            evidence_ids=[correction["id"]], previous_belief_id=first_belief["id"],
            provenance={"stage": "after_correction"},
        )
        return self.extract(scenario, {
            "api": api, "snapshot_1": snapshot_1, "snapshot_after_report": snapshot_after_report,
            "subject": native_input["subject"], "first_belief": first_belief, "report_record": report_record,
            "report_record": native_input["report"],
        })
