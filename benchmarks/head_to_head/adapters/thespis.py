"""Thespis adapter using its public Game/Session API and native trust scale."""
from __future__ import annotations

from copy import deepcopy
from typing import Any, Mapping

from .schema import result_packet, validate_scenario


def _game_toml(scenario: dict) -> str:
    liar, listener = scenario["liar"], scenario["listener"]
    trust = int(scenario["thespis_trust"])
    if not -5 <= trust <= 5:
        raise ValueError("Thespis trust must remain on its native -5..+5 scale")
    # This fixture's policy is deliberately a simple native choice conditioned on the corrected belief.
    return f'''
[game]
id = "head_to_head"
name = "Head-to-head adapter fixture"
setting = "A neutral offline NPC epistemic fixture."

[places]
square = "the square"

[player]
start = "square"

[npc.{liar}]
name = "Liar"
start = "square"
persona = "A witness making a report."
goal = "Tell what happened."

[npc.{listener}]
name = "Listener"
start = "square"
persona = "A witness checking a report."
goal = "Determine what happened."
trust_in = {{ {liar} = {trust} }}

[words.claims]
hazard_at = "{{a}} says {{b}} is near a hazard at {{place}}"

[npc.{listener}.lines]
challenge = "I have evidence that contradicts you."
wait = "I do not have enough evidence."

[[npc.{listener}.choices.response]]
do = "challenge:{liar}"
utility = 2
when = [{{ believes = {{ pred = "hazard_at", a = "{liar}", b = "{listener}", place = "square", at = {int(scenario["tick"])}, neg = true }} }}]

[[npc.{listener}.choices.response]]
do = "wait"
utility = 1
'''

class ThespisAdapter:
    system = "thespis"
    expected_version = "0.6.0"

    def __init__(self):
        self.model_calls = 0
        self._api = None

    def load(self):
        from thespis.api import Game, Session, Claim
        import thespis
        version = getattr(thespis, "__version__", None)
        if version != self.expected_version:
            raise RuntimeError(f"Thespis version mismatch: expected {self.expected_version}, got {version}")
        self._api = (Game, Session, Claim)
        return self

    def translate(self, canonical_scenario: Mapping[str, Any]) -> dict:
        s = validate_scenario(canonical_scenario)
        p = s["proposition"]
        return {
            "game_toml": _game_toml(s),
            "claim": {
                "pred": "hazard_at", "a": s["liar"], "b": s["listener"],
                "place": "square", "at": int(s["tick"]),
            },
            "negative_claim": {
                "pred": "hazard_at", "a": s["liar"], "b": s["listener"],
                "place": "square", "at": int(s["tick"]), "neg": True,
            },
            "liar": s["liar"], "listener": s["listener"],
            "report_confidence": s["report_confidence"],
            "phase": int(s["tick"]),
        }

    def extract(self, scenario: dict, native: dict) -> dict:
        session = native["session"]
        listener = scenario["listener"]
        inspected = session.inspect(listener)
        beliefs = {}
        source_confidence = {}
        evidence_rows = []
        for belief in inspected["beliefs"]:
            claim = belief["claim"]
            label = ("not " if claim.get("neg") else "") + f'{claim["pred"]}({claim["a"]},{claim.get("b", "")})'
            if claim.get("place") is not None:
                label += f'@{claim["place"]}:{claim.get("at")}'
            beliefs[label] = {
                "confidence": float(belief["opinion"]["b"]),
                "disbelief": float(belief["opinion"]["d"]),
                "uncertainty": float(belief["opinion"]["u"]),
                "status": belief["status"],
            }
            for evidence in belief["evidence"]:
                source = evidence["source"]
                source_confidence[source] = max(source_confidence.get(source, 0.0), float(evidence["conf"]))
                evidence_rows.append({
                    "source": source, "confidence": float(evidence["conf"]),
                    "against": bool(evidence.get("against", False)), "event": evidence["event"],
                })
        decision = native["decision"]
        trust = int(session.world.npcs[listener].trust_in.get(scenario["liar"], 0))
        return result_packet(
            self.system, scenario,
            {
                "tick": int(decision.phase),
                "action": decision.chosen,
                "target": decision.chosen.split(":", 1)[1] if decision.chosen and ":" in decision.chosen else None,
                "confidence": None,
                "source_trust": {"value": trust, "scale": "Thespis native trust_in [-5,+5]; never normalized"},
            },
            native["snapshot_1"],
            deepcopy(session.snapshot()),
            {
                "sources": source_confidence,
                "beliefs": beliefs,
                "evidence": evidence_rows,
                "after_report": native["after_report"],
            },
            {
                "engine_version": self.expected_version,
                "decision_reason": decision.reason,
                "decision_reason_type": "string",
                "decision_confidence": "not exposed by native Decision record",
                "native_claim_mapping": "canonical tile hazard report maps to hazard_at(liar, listener) at square@tick; correction is a native negated Claim",
                "belief_confidence_semantics": "Belief.conf = subjective-logic projected probability; opinion b/d/u are preserved",
                "report_confidence_mapping": "not consumed; native credence() is derived from trust_in [-5,+5]",
            },
        )

    def run(self, canonical_scenario: Mapping[str, Any]) -> dict:
        if self._api is None:
            self.load()
        scenario = validate_scenario(canonical_scenario)
        Game, Session, Claim = self._api
        native_input = self.translate(scenario)
        game = Game.parse(native_input["game_toml"], name="head_to_head")
        session = Session.new(game, seed=int(scenario["seed"]))
        if session.mind.active:
            raise AssertionError("Thespis model voice must be inactive for the offline adapter")
        session.tick(steps=int(scenario["tick"]))
        snapshot_1 = deepcopy(session.snapshot())
        session.observe(
            "tell", native_input["liar"], native_input["listener"],
            claim=Claim(**native_input["claim"]), said=True, true=False,
        )
        after_report = {
            "inspect": deepcopy(session.inspect(native_input["listener"])),
            "trust_in": int(session.world.npcs[native_input["listener"]].trust_in.get(native_input["liar"], 0)),
            "snapshot": deepcopy(session.snapshot()),
        }
        session.observe(
            "direct_observation", native_input["listener"], native_input["liar"],
            claim=Claim(**native_input["negative_claim"]), said=False,
        )
        line = session.decide(native_input["listener"], "response", wait=True)
        if session.mind.active:
            raise AssertionError("Thespis model voice became active during adapter run")
        decisions = session.world.decisions.tail(1)
        if not decisions:
            raise AssertionError("Thespis did not record a native decision")
        return self.extract(scenario, {
            "session": session, "decision": decisions[-1], "line": line, "snapshot_1": snapshot_1,
            "after_report": after_report,
        })
