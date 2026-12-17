"""Deterministic provenance and revocation primitives for collective knowledge.

This module is intentionally independent of NPC action selection, trust propagation,
and consensus. It records claims/evidence, preserves an append-only hash-chained
event log, and re-evaluates dependent claims when a claim is revoked.
"""
from __future__ import annotations
import hashlib, json
from collections import defaultdict, deque
from typing import Any, Dict, Iterable, List, Optional, Set

CLAIM_STATES = {"TENTATIVE", "SUPPORTED", "CONTESTED", "REVOKED", "SUPERSEDED"}

def _canonical(value: Any) -> str:
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"))

def _digest(value: str) -> str:
    return hashlib.sha256(value.encode("utf-8")).hexdigest()

class KnowledgeCommons:
    """In-memory reference graph; deterministic JSON replay, no external dependencies."""
    VERSION = 1
    GENESIS = "0" * 64

    def __init__(self) -> None:
        self.claims: Dict[str, Dict[str, Any]] = {}
        self.evidence: Dict[str, Dict[str, Any]] = {}
        self.events: List[Dict[str, Any]] = []
        self._dependents: Dict[str, Set[str]] = defaultdict(set)

    def _append(self, event_type: str, payload: Dict[str, Any]) -> None:
        previous = self.events[-1]["hash"] if self.events else self.GENESIS
        body = {"seq": len(self.events), "type": event_type, "payload": payload, "prev_hash": previous}
        self.events.append(dict(body, hash=_digest(previous + _canonical(body))))

    def add_claim(self, claim_id: str, content: str, domain: str, scope: str = "",
                  context: str = "", derived_from: Iterable[str] = ()) -> Dict[str, Any]:
        if not claim_id or claim_id in self.claims:
            raise ValueError("claim_id must be non-empty and unique")
        if not content.strip() or not domain.strip():
            raise ValueError("content and domain are required")
        parents = sorted(set(derived_from))
        if claim_id in parents or any(p not in self.claims for p in parents):
            raise ValueError("derived_from must reference existing, different claims")
        payload = {"claim_id": claim_id, "content": content.strip(), "domain": domain.strip(),
                   "scope": scope, "context": context,
                   "identity": _digest(_canonical({"content": content.strip(), "domain": domain.strip(),
                                                  "scope": scope, "context": context})),
                   "derived_from": parents}
        self._apply_claim_added(payload)
        self._append("claim_added", payload)
        return dict(self.claims[claim_id])

    def _apply_claim_added(self, payload: Dict[str, Any]) -> None:
        cid = payload["claim_id"]
        self.claims[cid] = dict(payload, status="TENTATIVE", evidence_ids=[],
                                revoked_by=None, revocation_reason=None,
                                reinstated_by=None, reinstatement_reason=None)
        for parent in payload["derived_from"]:
            self._dependents[parent].add(cid)

    def add_evidence(self, evidence_id: str, claim_id: str, reporter_id: str, source_id: str,
                     evidence_kind: str = "observation", parent_evidence_ids: Iterable[str] = (),
                     observation_id: Optional[str] = None, outcome: str = "supports") -> Dict[str, Any]:
        if not evidence_id or evidence_id in self.evidence:
            raise ValueError("evidence_id must be non-empty and unique")
        if claim_id not in self.claims:
            raise KeyError("unknown claim_id")
        if not reporter_id or not source_id:
            raise ValueError("reporter_id and source_id are required")
        if outcome not in {"supports", "contradicts"}:
            raise ValueError("outcome must be supports or contradicts")
        parents = sorted(set(parent_evidence_ids))
        if any(p not in self.evidence for p in parents):
            raise ValueError("parent evidence must already exist")
        payload = {"evidence_id": evidence_id, "claim_id": claim_id, "reporter_id": reporter_id,
                   "source_id": source_id, "evidence_kind": evidence_kind,
                   "parent_evidence_ids": parents, "observation_id": observation_id, "outcome": outcome}
        self._apply_evidence_added(payload)
        self._append("evidence_added", payload)
        return dict(self.evidence[evidence_id])

    def _apply_evidence_added(self, payload: Dict[str, Any]) -> None:
        item = dict(payload)
        self.evidence[item["evidence_id"]] = item
        claim = self.claims[item["claim_id"]]
        claim["evidence_ids"].append(item["evidence_id"])
        if claim["status"] not in {"REVOKED", "SUPERSEDED"}:
            outcomes = {self.evidence[e]["outcome"] for e in claim["evidence_ids"]}
            claim["status"] = "CONTESTED" if len(outcomes) > 1 else (
                "SUPPORTED" if "supports" in outcomes else "TENTATIVE")

    def query_trust(self, source_id: str, claim_type: str) -> Dict[str, Any]:
        """Read-only source/domain summary with recency-aware evidence lineage.

        trust_score is a Beta(1,1)-smoothed support fraction over the latest
        20 matching evidence events, not a calibrated probability of truth.
        """
        if not source_id or not claim_type:
            raise ValueError("source_id and claim_type are required")
        matching = []
        for event in self.events:
            if event["type"] != "evidence_added":
                continue
            item = self.evidence[event["payload"]["evidence_id"]]
            claim = self.claims[item["claim_id"]]
            if claim["domain"] == claim_type and item["source_id"] == source_id:
                matching.append((claim, item))
        if not matching:
            return {
                "source_id": source_id, "claim_type": claim_type,
                "trust_score": None, "support_rate": None, "sample_size": 0,
                "recent_sample_size": 0, "claim_statuses": [], "isnad_chain": [],
                "score_semantics": "No matching evidence; no trust estimate.",
            }
        recent = matching[-20:]
        supports = sum(1 for _, item in recent if item["outcome"] == "supports")
        contradictions = len(recent) - supports
        score = (supports + 1.0) / (len(recent) + 2.0)
        chain = []
        for claim, item in matching:
            chain.append({
                "evidence_id": item["evidence_id"],
                "claim_id": item["claim_id"],
                "claim_identity": claim["identity"],
                "claim_status": claim["status"],
                "reporter_id": item["reporter_id"],
                "source_id": item["source_id"],
                "observation_id": item["observation_id"],
                "outcome": item["outcome"],
                "parent_evidence_ids": list(item["parent_evidence_ids"]),
                "root_evidence_ids": sorted(self._evidence_roots(item["evidence_id"])),
            })
        return {
            "source_id": source_id, "claim_type": claim_type,
            "trust_score": score,
            "support_rate": supports / float(len(recent)),
            "sample_size": len(matching), "recent_sample_size": len(recent),
            "supports": supports, "contradictions": contradictions,
            "claim_statuses": sorted({claim["status"] for claim, _ in matching}),
            "isnad_chain": chain,
            "score_semantics": "Beta(1,1)-smoothed support fraction over latest 20 matching evidence events; not a truth probability.",
        }

    def _evidence_roots(self, evidence_id: str, memo: Optional[Dict[str, Set[str]]] = None) -> Set[str]:
        memo = memo if memo is not None else {}
        if evidence_id in memo:
            return set(memo[evidence_id])
        parents = self.evidence[evidence_id]["parent_evidence_ids"]
        roots: Set[str] = set()
        if not parents:
            roots.add(evidence_id)
        else:
            for parent in parents:
                roots.update(self._evidence_roots(parent, memo))
        memo[evidence_id] = set(roots)
        return roots

    def evidence_independence(self, evidence_a: str, evidence_b: str,
                              agent_correlation: float = 0.0) -> float:
        """Calibrated design heuristic in [0, 1], not a probability or truth score.

        The rubric deliberately exposes reporter, source, observation and lineage
        dependence. Calibration fixtures document the chosen reference points.
        """
        if evidence_a not in self.evidence or evidence_b not in self.evidence:
            raise KeyError("unknown evidence id")
        if not 0.0 <= agent_correlation <= 1.0:
            raise ValueError("agent_correlation must be between 0 and 1")
        if evidence_a == evidence_b:
            return 0.0
        a, b = self.evidence[evidence_a], self.evidence[evidence_b]
        if (a["observation_id"] is not None
                and a["observation_id"] == b["observation_id"]):
            return 0.0
        ra, rb = self._evidence_roots(evidence_a), self._evidence_roots(evidence_b)
        union, overlap = ra | rb, ra & rb
        lineage_score = 1.0 - len(overlap) / float(len(union)) if union else 0.0
        if lineage_score <= 0.0:
            return 0.0
        if a["reporter_id"] == b["reporter_id"]:
            reference_score = 0.3
        elif a["source_id"] == b["source_id"]:
            reference_score = 0.4
        elif a["observation_id"] is not None and b["observation_id"] is not None:
            reference_score = 1.0
        else:
            reference_score = 0.7
        score = min(lineage_score, reference_score) * (1.0 - agent_correlation)
        return max(0.0, min(1.0, score))

    def revoke_claim(self, claim_id: str, evidence_id: str, reason: str) -> List[str]:
        if claim_id not in self.claims:
            raise KeyError("unknown claim_id")
        if evidence_id not in self.evidence or self.evidence[evidence_id]["claim_id"] != claim_id:
            raise ValueError("revocation evidence must belong to the revoked claim")
        if not reason.strip():
            raise ValueError("reason is required")
        claim = self.claims[claim_id]
        if claim["status"] == "REVOKED":
            return []
        payload = {"claim_id": claim_id, "evidence_id": evidence_id, "reason": reason.strip()}
        claim["status"], claim["revoked_by"], claim["revocation_reason"] = "REVOKED", evidence_id, reason.strip()
        self._append("claim_revoked", payload)
        return self._reevaluate_descendants(claim_id)  # all visited descendants, including unchanged claims

    def _active_revoked_roots(self) -> Set[str]:
        roots: Set[str] = set()
        for claim in self.claims.values():
            if claim["status"] == "REVOKED":
                for evidence_id in claim["evidence_ids"]:
                    roots.update(self._evidence_roots(evidence_id))
        return roots

    def _reevaluate_descendants(self, changed_claim_id: str) -> List[str]:
        queue = deque(sorted(self._dependents.get(changed_claim_id, set())))
        visited: Set[str] = set()
        affected: List[str] = []
        while queue:
            cid = queue.popleft()
            if cid in visited:
                continue
            visited.add(cid)
            dep = self.claims[cid]
            if dep["status"] != "REVOKED":
                invalid_parent = any(
                    self.claims[p]["status"] in {"REVOKED", "CONTESTED"}
                    for p in dep["derived_from"]
                )
                revoked_roots = self._active_revoked_roots()
                surviving = any(
                    self.evidence[e]["outcome"] == "supports"
                    and not (self._evidence_roots(e) & revoked_roots)
                    for e in dep["evidence_ids"]
                )
                if surviving:
                    new_status = "SUPPORTED"
                elif invalid_parent:
                    new_status = "CONTESTED"
                else:
                    outcomes = {self.evidence[e]["outcome"] for e in dep["evidence_ids"]}
                    new_status = ("CONTESTED" if len(outcomes) > 1 else
                                  "SUPPORTED" if "supports" in outcomes else "TENTATIVE")
                if new_status != dep["status"]:
                    old = dep["status"]
                    dep["status"] = new_status
                    self._append("claim_status_changed", {
                        "claim_id": cid, "from": old, "to": new_status, "cause": changed_claim_id})
                affected.append(cid)
            queue.extend(sorted(self._dependents.get(cid, set())))
        return affected

    def reinstate_claim(self, claim_id: str, evidence_id: str, reason: str) -> List[str]:
        """Reinstate a revoked claim only on new supporting evidence; retain revocation history."""
        if claim_id not in self.claims:
            raise KeyError("unknown claim_id")
        if evidence_id not in self.evidence or self.evidence[evidence_id]["claim_id"] != claim_id:
            raise ValueError("reinstatement evidence must belong to the claim")
        if self.evidence[evidence_id]["outcome"] != "supports":
            raise ValueError("reinstatement requires supporting evidence")
        if not reason.strip():
            raise ValueError("reason is required")
        claim = self.claims[claim_id]
        if claim["status"] != "REVOKED":
            raise ValueError("only a revoked claim can be reinstated")
        if evidence_id == claim["revoked_by"]:
            raise ValueError("reinstatement requires evidence distinct from revocation evidence")
        claim["status"] = "SUPPORTED"
        claim["reinstated_by"] = evidence_id
        claim["reinstatement_reason"] = reason.strip()
        self._append("claim_reinstated", {
            "claim_id": claim_id, "evidence_id": evidence_id, "reason": reason.strip()})
        return self._reevaluate_descendants(claim_id)

    def mark_superseded(self, claim_id: str, replacement_claim_id: str) -> None:
        if claim_id not in self.claims or replacement_claim_id not in self.claims:
            raise KeyError("unknown claim")
        if self.claims[claim_id]["status"] == "REVOKED":
            raise ValueError("a revoked claim cannot be superseded")
        self.claims[claim_id]["status"] = "SUPERSEDED"
        self._append("claim_superseded", {"claim_id": claim_id, "replacement_claim_id": replacement_claim_id})

    def verify_event_chain(self) -> bool:
        previous = self.GENESIS
        for seq, event in enumerate(self.events):
            body = {k: event[k] for k in ("seq", "type", "payload", "prev_hash")}
            if event["seq"] != seq or event["prev_hash"] != previous:
                return False
            if event["hash"] != _digest(previous + _canonical(body)):
                return False
            previous = event["hash"]
        return True

    def to_json(self) -> str:
        return _canonical({"version": self.VERSION, "events": self.events})

    @classmethod
    def from_json(cls, rendered: str) -> "KnowledgeCommons":
        data = json.loads(rendered)
        if data.get("version") != cls.VERSION:
            raise ValueError("unsupported KnowledgeCommons version")
        obj, previous = cls(), cls.GENESIS
        for seq, event in enumerate(data.get("events", [])):
            body = {k: event[k] for k in ("seq", "type", "payload", "prev_hash")}
            expected = _digest(previous + _canonical(body))
            if event.get("seq") != seq or event.get("prev_hash") != previous or event.get("hash") != expected:
                raise ValueError("event log integrity check failed")
            kind, p = event["type"], event["payload"]
            if kind == "claim_added":
                obj._apply_claim_added(p)
            elif kind == "evidence_added":
                obj._apply_evidence_added(p)
            elif kind == "claim_revoked":
                c = obj.claims[p["claim_id"]]
                c["status"], c["revoked_by"], c["revocation_reason"] = "REVOKED", p["evidence_id"], p["reason"]
            elif kind == "claim_status_changed":
                obj.claims[p["claim_id"]]["status"] = p["to"]
            elif kind == "claim_reinstated":
                c = obj.claims[p["claim_id"]]
                c["status"], c["reinstated_by"], c["reinstatement_reason"] = "SUPPORTED", p["evidence_id"], p["reason"]
            elif kind == "claim_superseded":
                obj.claims[p["claim_id"]]["status"] = "SUPERSEDED"
            else:
                raise ValueError("unknown event type: " + str(kind))
            obj.events.append(dict(event))
            previous = event["hash"]
        return obj


def evidence_independence(commons: KnowledgeCommons, evidence_a: str, evidence_b: str,
                          agent_correlation: float = 0.0) -> float:
    return commons.evidence_independence(evidence_a, evidence_b, agent_correlation)
