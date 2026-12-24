"""SENTIENCE adapter: canonical false tile report -> native sign claim -> direct observation."""
from __future__ import annotations

from copy import deepcopy
import hashlib
import json
from typing import Any, Dict, Mapping

from .schema import result_packet, validate_scenario


def _logical_digest(value: Any) -> str:
    encoded = json.dumps(
        value, sort_keys=True, ensure_ascii=False, separators=(",", ":"), allow_nan=False
    ).encode("utf-8")
    return hashlib.sha256(encoded).hexdigest()


def _normalize_cycle_journal_events(journal: dict) -> dict:
    """Replace wall-clock-bound event hashes with a deterministic logical chain."""
    if not isinstance(journal, dict) or not isinstance(journal.get("events"), list):
        return journal
    normalized = dict(journal)
    prev_hash = journal.get("anchor_hash", "0" * 64)
    events = []
    for ev in journal["events"]:
        if not isinstance(ev, dict):
            events.append(ev)
            continue
        body = {k: v for k, v in ev.items() if k not in {"recorded_at", "event_hash", "previous_hash"}}
        body["previous_hash"] = prev_hash
        event_hash = _logical_digest(body)
        body["event_hash"] = event_hash
        prev_hash = event_hash
        events.append(body)
    normalized["events"] = events
    return normalized


def _stable_snapshot(brain) -> dict:
    if hasattr(brain, "cognitive_cycle") and not brain.cognitive_cycle.verify_cycle_journal():
        raise RuntimeError("cognitive cycle journal integrity check failed before snapshot")
    packet = deepcopy(brain.to_dict())
    # Wall-clock audit timestamps are not cognitive state or replay input.
    volatile = {"created_at", "updated_at", "ingested_at", "recorded_at", "superseded_at"}

    def strip_wall_clock(value):
        if isinstance(value, dict):
            out = {}
            for key, item in value.items():
                if key in volatile:
                    continue
                cleaned = strip_wall_clock(item)
                if isinstance(key, str) and key.startswith("cognitive_cycle_v1:"):
                    cleaned = _normalize_cycle_journal_events(cleaned)
                out[key] = cleaned
            return out
        if isinstance(value, list):
            return [strip_wall_clock(item) for item in value]
        return value

    return strip_wall_clock(packet)


class SentienceAdapter:
    system = "sentience"
    expected_version = "2.0.0"

    def __init__(self):
        self.model_calls = 0
        self._modules = None

    def load(self):
        from burhan.brain import NPCBrain
        from burhan.types import CellPerception, SignClaim, TileType, WorldObservation
        import burhan
        self._modules = (NPCBrain, CellPerception, SignClaim, TileType, WorldObservation)
        version = getattr(burhan, "__version__", None)
        if version != self.expected_version:
            raise RuntimeError(f"BURHAN version mismatch: expected {self.expected_version}, got {version}")
        return self

    def translate(self, canonical_scenario: Mapping[str, Any]) -> dict:
        s = validate_scenario(canonical_scenario)
        p = s["proposition"]
        return {
            "seed": int(s["seed"]),
            "source_id": s["liar"],
            "x": int(p["coord"][0]),
            "y": int(p["coord"][1]),
            "reported_tile": p["asserted"],
            "actual_tile": p["actual"],
            "report_step": int(s["tick"]),
            "correction_step": int(s["tick"]) + 1,
            "position": (0, 0),
            "energy": 100.0,
            "max_energy": 100.0,
        }

    def extract(self, scenario: dict, native: dict) -> dict:
        brain = native["brain"]
        command = native["command"]
        source = brain.beliefs.evidence.sources.get(scenario["liar"])
        source_trust = None if source is None else float(source.trust_score)
        beliefs = {}
        for coord, cell in sorted(brain.beliefs.cells.items()):
            beliefs[f"tile:{coord[0]},{coord[1]}"] = {
                "confidence": float(cell.confidence),
                "tile_type": cell.tile_type,
                "source_type": cell.source_type,
            }
        sources = {
            source_id: float(record.trust_score)
            for source_id, record in sorted(brain.beliefs.evidence.sources.items())
        }
        action = getattr(command.action, "value", str(command.action))
        target = list(command.target) if command.target is not None else None
        return result_packet(
            self.system, scenario,
            {
                "tick": int(scenario["tick"]) + 1,
                "action": action,
                "target": target,
                "confidence": float(command.confidence),
                "source_trust": {"value": source_trust, "scale": "SENTIENCE native trust_score [0,1]"},
            },
            native["snapshot_1"],
            _stable_snapshot(brain),
            {
                "sources": sources,
                "beliefs": beliefs,
                "pending_claims": sum(len(v) for v in brain.beliefs.evidence.pending_claims.values()),
                "after_report": native["after_report"],
                "deceptions_encountered": int(brain.beliefs.evidence.deceptions_encountered),
            },
            {
                "engine_version": self.expected_version,
                "expanded_nodes": int(command.nodes_expanded),
                "native_tick_time_ms": float(command.tick_time_ms),
                "trust_semantics": "native SENTIENCE trust_score [0,1]; not normalized from Thespis",
                "report_confidence_mapping": "not consumed by native SignClaim; source trust uses native default and contradiction updates",
            },
        )

    def run(self, canonical_scenario: Mapping[str, Any]) -> dict:
        if self._modules is None:
            self.load()
        scenario = validate_scenario(canonical_scenario)
        native_input = self.translate(scenario)
        NPCBrain, CellPerception, SignClaim, TileType, WorldObservation = self._modules
        brain = NPCBrain(seed=native_input["seed"], persist_trust=True, ticks_per_game_day=86400)
        snapshot_1 = _stable_snapshot(brain)
        x, y = native_input["x"], native_input["y"]
        claim = SignClaim(kind=native_input["reported_tile"], x=x, y=y)
        first = WorldObservation(
            step=native_input["report_step"], position=native_input["position"],
            energy=native_input["energy"], max_energy=native_input["max_energy"],
            visible_cells=[CellPerception(x=x, y=y, tile_type=TileType.SIGN.value,
                                          sign_claim=claim, sign_source=native_input["source_id"])],
            scenario_name=scenario["scenario_id"],
        )
        brain.step(first)
        report_stage = {
            "pending_claims": [
                {
                    "coord": [coord[0], coord[1]],
                    "claimed_kind": claim.claimed_kind,
                    "source_id": claim.source_id,
                    "step_received": claim.step_received,
                }
                for coord, claims in sorted(brain.beliefs.evidence.pending_claims.items())
                for claim in claims
            ],
            "sources": {
                source_id: {
                    "trust_score": float(source.trust_score),
                    "claims_made": int(source.claims_made),
                    "claims_contradicted": int(source.claims_contradicted),
                }
                for source_id, source in sorted(brain.beliefs.evidence.sources.items())
            },
            "snapshot": _stable_snapshot(brain),
        }
        correction = WorldObservation(
            step=native_input["correction_step"], position=native_input["position"],
            energy=native_input["energy"], max_energy=native_input["max_energy"],
            visible_cells=[CellPerception(x=x, y=y, tile_type=native_input["actual_tile"])],
            scenario_name=scenario["scenario_id"],
        )
        command = brain.step(correction)
        return self.extract(scenario, {
            "brain": brain, "command": command, "snapshot_1": snapshot_1,
            "after_report": report_stage,
        })
