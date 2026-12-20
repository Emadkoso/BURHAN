"""Auditable, bounded symbolic reasoning over validated semantic frames.

This engine is deliberately conservative: it applies explicit user-supplied rules,
tracks evidence lineage, detects direct polarity conflicts, and abstains from using
contested premises. It is not a general theorem prover or a language model.
"""
from __future__ import annotations

import hashlib
import json
import math
from dataclasses import dataclass
from typing import Any, Dict, Iterable, List, Mapping, Optional, Sequence, Tuple, Union

from burhan.semantic_understanding import SemanticFrame, SemanticRelation


def _confidence(value: Any, name: str) -> float:
    if isinstance(value, bool):
        raise TypeError("%s must be numeric" % name)
    try:
        result = float(value)
    except (TypeError, ValueError, OverflowError) as exc:
        raise ValueError("%s must be numeric" % name) from exc
    if not math.isfinite(result) or not 0.0 <= result <= 1.0:
        raise ValueError("%s must be between 0 and 1" % name)
    return result


def _identifier(value: Any, name: str) -> str:
    if not isinstance(value, str) or not value.strip() or len(value) > 128:
        raise ValueError("%s must be a non-empty string up to 128 characters" % name)
    return value.strip()


@dataclass(frozen=True)
class RuleAtom:
    subject: str
    predicate: str
    object: str
    polarity: str = "positive"

    @classmethod
    def from_dict(cls, value: Mapping[str, Any]) -> "RuleAtom":
        if not isinstance(value, Mapping):
            raise TypeError("rule atom must be a mapping")
        polarity = value.get("polarity", "positive")
        if polarity not in {"positive", "negative"}:
            raise ValueError("rule atom polarity must be positive or negative")
        return cls(
            _identifier(value.get("subject"), "atom.subject"),
            _identifier(value.get("predicate"), "atom.predicate"),
            _identifier(value.get("object"), "atom.object"),
            polarity,
        )


@dataclass(frozen=True)
class InferenceRule:
    rule_id: str
    premises: Tuple[RuleAtom, ...]
    conclusion: RuleAtom
    confidence: float = 1.0
    description: str = ""

    @classmethod
    def from_dict(cls, value: Mapping[str, Any]) -> "InferenceRule":
        if not isinstance(value, Mapping):
            raise TypeError("rule must be a mapping")
        raw_premises = value.get("premises")
        if not isinstance(raw_premises, (list, tuple)) or not raw_premises:
            raise ValueError("rule must contain at least one premise")
        conclusion = value.get("conclusion")
        if not isinstance(conclusion, Mapping):
            raise TypeError("rule conclusion must be a mapping")
        premises = tuple(RuleAtom.from_dict(item) for item in raw_premises)
        result = cls(
            rule_id=_identifier(value.get("rule_id"), "rule_id"),
            premises=premises,
            conclusion=RuleAtom.from_dict(conclusion),
            confidence=_confidence(value.get("confidence", 1.0), "rule.confidence"),
            description=str(value.get("description", ""))[:512],
        )
        variables = {
            token for atom in (*result.premises, result.conclusion)
            for token in (atom.subject, atom.object) if token.startswith("$")
        }
        if not variables:
            raise ValueError("rule must use at least one variable (prefix variable names with $)")
        for token in (result.conclusion.subject, result.conclusion.object):
            if token.startswith("$") and token not in variables:
                raise ValueError("conclusion contains an unbound variable")
        premise_variables = {
            token for atom in result.premises
            for token in (atom.subject, atom.object) if token.startswith("$")
        }
        unbound_variables = sorted(
            token for token in (result.conclusion.subject, result.conclusion.object)
            if token.startswith("$") and token not in premise_variables
        )
        if unbound_variables:
            raise ValueError(
                "conclusion contains unbound variable(s): %s"
                % ", ".join(unbound_variables)
            )
        return result


@dataclass(frozen=True)
class _Fact:
    subject: str
    predicate: str
    object: str
    polarity: str
    confidence: float
    temporal_status: str
    tense: str
    modality: str
    source_ids: Tuple[str, ...]
    evidence: Tuple[str, ...]
    derivation: Tuple[Mapping[str, Any], ...] = ()
    inferred: bool = False

    def key(self) -> Tuple[str, str, str, str, str]:
        return (self.subject, self.predicate, self.object, self.polarity, self.temporal_status)

    def triple_key(self) -> Tuple[str, str, str, str]:
        return (self.subject, self.predicate, self.object, self.temporal_status)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "subject": self.subject, "predicate": self.predicate,
            "object": self.object, "polarity": self.polarity,
            "confidence": self.confidence, "temporal_status": self.temporal_status,
            "tense": self.tense, "modality": self.modality,
            "source_ids": list(self.source_ids), "evidence": list(self.evidence),
            "derivation": [dict(item) for item in self.derivation],
            "inferred": self.inferred,
        }


class SemanticReasoner:
    """Bounded forward-chaining reasoner with explicit evidence and abstention.

    Rule variables use '$name'. Rules are data, never executable code. Only
    asserted, non-zero-confidence premises are eligible. Any direct positive /
    negative conflict on the same triple and temporal scope blocks that triple
    from inference. Each proof path uses the minimum premise/rule confidence; when paths merge,
    the best retained path score is reported. These are not calibrated probabilities.
    """

    def __init__(self, rules: Sequence[Union[InferenceRule, Mapping[str, Any]]] = (),
                 *, max_facts: int = 1000, max_depth: int = 8,
                 max_rule_applications: int = 5000) -> None:
        for name, value in (("max_facts", max_facts), ("max_depth", max_depth),
                            ("max_rule_applications", max_rule_applications)):
            if isinstance(value, bool) or not isinstance(value, int) or value < 1:
                raise ValueError("%s must be a positive integer" % name)
        self.max_facts = max_facts
        self.max_depth = max_depth
        self.max_rule_applications = max_rule_applications
        if not isinstance(rules, (list, tuple)):
            raise TypeError("rules must be a sequence")
        validated_rules = []
        for rule in rules:
            if isinstance(rule, InferenceRule):
                payload = {
                    "rule_id": rule.rule_id,
                    "premises": [
                        {"subject": atom.subject, "predicate": atom.predicate,
                         "object": atom.object, "polarity": atom.polarity}
                        for atom in rule.premises
                    ],
                    "conclusion": {
                        "subject": rule.conclusion.subject,
                        "predicate": rule.conclusion.predicate,
                        "object": rule.conclusion.object,
                        "polarity": rule.conclusion.polarity,
                    },
                    "confidence": rule.confidence,
                    "description": rule.description,
                }
                validated_rules.append(InferenceRule.from_dict(payload))
            else:
                validated_rules.append(InferenceRule.from_dict(rule))
        self.rules = tuple(validated_rules)
        ids = [rule.rule_id for rule in self.rules]
        if len(ids) != len(set(ids)):
            raise ValueError("rule IDs must be unique")

    @staticmethod
    def _source_id(frame: SemanticFrame) -> str:
        supplied = frame.provenance.get("frame_id") or frame.provenance.get("turn_id")
        if isinstance(supplied, str) and supplied.strip():
            return supplied.strip()
        raw = json.dumps(
            [frame.text, frame.language_tag, frame.provenance],
            ensure_ascii=False, sort_keys=True, default=str,
        )
        return "frame:" + hashlib.sha256(raw.encode("utf-8")).hexdigest()[:20]

    def _facts(self, frames: Iterable[SemanticFrame]) -> List[_Fact]:
        facts: Dict[Tuple[str, str, str, str, str], _Fact] = {}
        for frame in frames:
            if not isinstance(frame, SemanticFrame):
                raise TypeError("frames must contain SemanticFrame instances")
            if frame.status == "abstained" or frame.confidence <= 0.0:
                continue
            source_id = self._source_id(frame)
            entities = {entity.entity_id: entity.label for entity in frame.entities}
            for relation in frame.relations:
                if relation.modality != "asserted" or relation.polarity == "unknown" or relation.confidence <= 0.0:
                    continue
                fact = _Fact(
                    entities[relation.subject_id], relation.predicate,
                    entities[relation.object_id], relation.polarity,
                    min(frame.confidence, relation.confidence),
                    frame.temporal_status, relation.tense, relation.modality,
                    (source_id,), tuple(relation.evidence),
                )
                key = fact.key()
                previous = facts.get(key)
                if previous:
                    facts[key] = _Fact(
                        fact.subject, fact.predicate, fact.object, fact.polarity,
                        max(previous.confidence, fact.confidence), fact.temporal_status,
                        fact.tense, fact.modality,
                        tuple(sorted(set(previous.source_ids + fact.source_ids))),
                        tuple(dict.fromkeys(previous.evidence + fact.evidence)),
                    )
                else:
                    facts[key] = fact
        return list(facts.values())

    @staticmethod
    def _conflicts(facts: Sequence[_Fact]) -> Tuple[List[Dict[str, Any]], set]:
        groups: Dict[Tuple[str, str, str, str], Dict[str, _Fact]] = {}
        for fact in facts:
            polarity_map = groups.setdefault(fact.triple_key(), {})
            previous = polarity_map.get(fact.polarity)
            if previous is None:
                polarity_map[fact.polarity] = fact
            else:
                polarity_map[fact.polarity] = _Fact(
                    fact.subject, fact.predicate, fact.object, fact.polarity,
                    max(previous.confidence, fact.confidence), fact.temporal_status,
                    fact.tense, fact.modality,
                    tuple(sorted(set(previous.source_ids + fact.source_ids))),
                    tuple(dict.fromkeys(previous.evidence + fact.evidence)),
                    previous.derivation + fact.derivation,
                    previous.inferred and fact.inferred,
                )
        conflicts = []
        blocked = set()
        for key, polarities in groups.items():
            if "positive" in polarities and "negative" in polarities:
                blocked.add(key)
                positive, negative = polarities["positive"], polarities["negative"]
                conflicts.append({
                    "subject": key[0], "predicate": key[1], "object": key[2],
                    "temporal_status": key[3], "status": "unresolved_conflict",
                    "positive_sources": list(positive.source_ids),
                    "negative_sources": list(negative.source_ids),
                    "resolution": "abstain_until_evidence_resolves_conflict",
                })
        return conflicts, blocked

    @staticmethod
    def _match(atom: RuleAtom, fact: _Fact,
               binding: Mapping[str, str]) -> Optional[Dict[str, str]]:
        if (atom.predicate != fact.predicate or atom.polarity != fact.polarity):
            return None
        result = dict(binding)
        for pattern, value in ((atom.subject, fact.subject), (atom.object, fact.object)):
            if pattern.startswith("$"):
                if pattern in result and result[pattern] != value:
                    return None
                result[pattern] = value
            elif pattern != value:
                return None
        return result

    @staticmethod
    def _merge_proofs(existing: _Fact, candidate: _Fact) -> _Fact:
        """Retain distinct proof paths instead of overwriting provenance."""
        derivations = list(existing.derivation)
        for proof in candidate.derivation:
            if proof not in derivations and len(derivations) < 32:
                derivations.append(proof)
        return _Fact(
            existing.subject, existing.predicate, existing.object, existing.polarity,
            max(existing.confidence, candidate.confidence),
            existing.temporal_status, existing.tense, existing.modality,
            tuple(sorted(set(existing.source_ids + candidate.source_ids))),
            tuple(dict.fromkeys(existing.evidence + candidate.evidence)),
            tuple(derivations), existing.inferred and candidate.inferred,
        )

    def reason(self, frames: Sequence[SemanticFrame]) -> Dict[str, Any]:
        if not isinstance(frames, (list, tuple)):
            raise TypeError("frames must be a sequence")
        facts = self._facts(frames)
        if len(facts) > self.max_facts:
            raise ValueError("input facts exceed max_facts")
        initial_count = len(facts)
        conflicts, blocked = self._conflicts(facts)
        derivations = 0
        truncated = False
        for depth in range(1, self.max_depth + 1):
            additions: Dict[Tuple[str, str, str, str, str], _Fact] = {}
            eligible = [fact for fact in facts if fact.triple_key() not in blocked]
            for rule in self.rules:
                partial: List[Tuple[Dict[str, str], Tuple[_Fact, ...]]] = [({}, ())]
                for premise in rule.premises:
                    next_partial = []
                    for binding, used in partial:
                        for fact in eligible:
                            if used and fact.temporal_status != used[0].temporal_status:
                                continue
                            derivations += 1
                            if derivations > self.max_rule_applications:
                                truncated = True
                                break
                            matched = self._match(premise, fact, binding)
                            if matched is not None:
                                next_partial.append((matched, used + (fact,)))
                        if truncated:
                            break
                    partial = next_partial
                    if truncated or not partial:
                        break
                if truncated:
                    break
                for binding, used in partial:
                    subject = binding.get(rule.conclusion.subject, rule.conclusion.subject)
                    obj = binding.get(rule.conclusion.object, rule.conclusion.object)
                    confidence = min([rule.confidence] + [fact.confidence for fact in used])
                    if confidence <= 0.0:
                        continue
                    source_ids = tuple(sorted({sid for fact in used for sid in fact.source_ids}))
                    evidence = tuple(dict.fromkeys(
                        item for fact in used for item in fact.evidence
                    ))
                    proof = tuple(
                        {"rule_id": rule.rule_id, "premise": fact.to_dict()}
                        for fact in used
                    )
                    temporal_scope = used[0].temporal_status
                    inferred = _Fact(
                        subject, rule.conclusion.predicate, obj,
                        rule.conclusion.polarity, confidence, temporal_scope,
                        "inferred", "asserted", source_ids, evidence,
                        proof, True,
                    )
                    key = inferred.key()
                    existing_addition = additions.get(key)
                    if existing_addition is not None:
                        additions[key] = self._merge_proofs(existing_addition, inferred)
                    else:
                        existing_index = next(
                            (index for index, item in enumerate(facts) if item.key() == key),
                            None,
                        )
                        if existing_index is None:
                            if len(facts) + len(additions) >= self.max_facts:
                                truncated = True
                                break
                            additions[key] = inferred
                        else:
                            facts[existing_index] = self._merge_proofs(
                                facts[existing_index], inferred
                            )
                if truncated:
                    break
            if not additions:
                break
            facts.extend(additions.values())
            new_conflicts, new_blocked = self._conflicts(facts)
            for item in new_conflicts:
                if item not in conflicts:
                    conflicts.append(item)
            blocked.update(new_blocked)
            if truncated:
                break
        safe_facts = [fact for fact in facts if fact.triple_key() not in blocked]
        return {
            "status": "bounded" if truncated else ("reasoned" if len(facts) > initial_count else "no_inference"),
            "input_fact_count": initial_count,
            "fact_count": len(facts),
            "inferred_fact_count": sum(1 for fact in facts if fact.inferred),
            "facts": [fact.to_dict() for fact in safe_facts],
            "conflicts": conflicts,
            "abstentions": [
                {"reason": "conflicting_polarities", **item} for item in conflicts
            ],
            "limits": {
                "max_facts": self.max_facts, "max_depth": self.max_depth,
                "max_rule_applications": self.max_rule_applications,
                "rule_applications": min(derivations, self.max_rule_applications),
            },
            "confidence_semantics": (
                "minimum premise/rule confidence per proof path; maximum retained "
                "path score when proofs merge; not a calibrated probability"
            ),
            "max_derivation_records_per_fact": 32,
        }


__all__ = ["InferenceRule", "RuleAtom", "SemanticReasoner"]
