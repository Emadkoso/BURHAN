"""Language-independent, auditable semantic representation.

This module provides a validated *representation contract*, not a language
understanding model. A host parser/model may propose semantics; BURHAN validates
the structure, preserves source text/provenance, and abstains when no parser is
configured. Embedding similarity is candidate retrieval, never proof of meaning.
"""
from __future__ import annotations

import math
from dataclasses import asdict, dataclass, field
from typing import Any, Callable, Dict, List, Mapping, Optional, Sequence, Tuple

from burhan.language_runtime import UniversalLanguageRuntime


def _text(value: Any, name: str, *, allow_empty: bool = False, limit: int = 4096) -> str:
    if not isinstance(value, str):
        raise TypeError("%s must be a string" % name)
    result = value.strip()
    if not allow_empty and not result:
        raise ValueError("%s must not be empty" % name)
    if len(result) > limit:
        raise ValueError("%s exceeds %d characters" % (name, limit))
    return result


def _confidence(value: Any, name: str = "confidence") -> float:
    if isinstance(value, bool):
        raise TypeError("%s must be numeric, not bool" % name)
    try:
        result = float(value)
    except (TypeError, ValueError, OverflowError) as exc:
        raise ValueError("%s must be numeric" % name) from exc
    if not math.isfinite(result) or not 0.0 <= result <= 1.0:
        raise ValueError("%s must be finite and between 0 and 1" % name)
    return result


def _mapping(value: Any, name: str) -> Dict[str, Any]:
    if value is None:
        return {}
    if not isinstance(value, Mapping):
        raise TypeError("%s must be a mapping" % name)
    return dict(value)


@dataclass(frozen=True)
class SemanticEntity:
    """An entity mention with a stable frame-local ID and source provenance."""
    entity_id: str
    label: str
    entity_type: str = "unknown"
    normalized_label: Optional[str] = None
    attributes: Mapping[str, Any] = field(default_factory=dict)
    source_span: Optional[Tuple[int, int]] = None

    @classmethod
    def from_dict(cls, value: Mapping[str, Any]) -> "SemanticEntity":
        if not isinstance(value, Mapping):
            raise TypeError("entity must be a mapping")
        span = value.get("source_span")
        if span is not None:
            if (not isinstance(span, (list, tuple)) or len(span) != 2
                    or any(isinstance(x, bool) or not isinstance(x, int) for x in span)
                    or span[0] < 0 or span[1] < span[0]):
                raise ValueError("entity source_span must be a non-negative [start, end]")
            span = (span[0], span[1])
        return cls(
            entity_id=_text(value.get("entity_id"), "entity_id", limit=128),
            label=_text(value.get("label"), "entity.label", limit=512),
            entity_type=_text(value.get("entity_type", "unknown"), "entity_type", limit=128),
            normalized_label=(
                _text(value["normalized_label"], "normalized_label", limit=512)
                if value.get("normalized_label") is not None else None
            ),
            attributes=_mapping(value.get("attributes"), "entity.attributes"),
            source_span=span,
        )


@dataclass(frozen=True)
class SemanticRelation:
    """A directed relation; polarity, tense and modality are first-class."""
    relation_id: str
    subject_id: str
    predicate: str
    object_id: str
    polarity: str = "positive"
    tense: str = "unspecified"
    modality: str = "asserted"
    confidence: float = 0.0
    evidence: Tuple[str, ...] = ()

    @classmethod
    def from_dict(cls, value: Mapping[str, Any]) -> "SemanticRelation":
        if not isinstance(value, Mapping):
            raise TypeError("relation must be a mapping")
        polarity = _text(value.get("polarity", "positive"), "polarity", limit=32).lower()
        if polarity not in {"positive", "negative", "unknown"}:
            raise ValueError("polarity must be positive, negative, or unknown")
        evidence = value.get("evidence", ())
        if not isinstance(evidence, (list, tuple)) or any(not isinstance(x, str) for x in evidence):
            raise TypeError("relation evidence must be a sequence of strings")
        return cls(
            relation_id=_text(value.get("relation_id"), "relation_id", limit=128),
            subject_id=_text(value.get("subject_id"), "subject_id", limit=128),
            predicate=_text(value.get("predicate"), "predicate", limit=256),
            object_id=_text(value.get("object_id"), "object_id", limit=128),
            polarity=polarity,
            tense=_text(value.get("tense", "unspecified"), "tense", limit=32).lower(),
            modality=_text(value.get("modality", "asserted"), "modality", limit=64).lower(),
            confidence=_confidence(value.get("confidence", 0.0), "relation.confidence"),
            evidence=tuple(evidence),
        )


@dataclass(frozen=True)
class SemanticIntent:
    """A parser-proposed communicative intent; not an executable authorization."""
    label: str
    action: Optional[str] = None
    target: Optional[str] = None
    slots: Mapping[str, Any] = field(default_factory=dict)
    confidence: float = 0.0

    @classmethod
    def from_dict(cls, value: Mapping[str, Any]) -> "SemanticIntent":
        if not isinstance(value, Mapping):
            raise TypeError("intent must be a mapping")
        return cls(
            label=_text(value.get("label"), "intent.label", limit=128),
            action=(_text(value["action"], "intent.action", limit=128)
                    if value.get("action") is not None else None),
            target=(_text(value["target"], "intent.target", limit=256)
                    if value.get("target") is not None else None),
            slots=_mapping(value.get("slots"), "intent.slots"),
            confidence=_confidence(value.get("confidence", 0.0), "intent.confidence"),
        )


@dataclass(frozen=True)
class SemanticFrame:
    """Validated meaning record with original text and auditable evidence."""
    text: str
    language_tag: str
    scripts: Tuple[str, ...]
    language_confidence: float = 0.0
    language_source: str = "unknown"
    dialect: Optional[str] = None
    entities: Tuple[SemanticEntity, ...] = ()
    relations: Tuple[SemanticRelation, ...] = ()
    intent: Optional[SemanticIntent] = None
    context_refs: Tuple[str, ...] = ()
    temporal_status: str = "unspecified"
    confidence: float = 0.0
    confidence_basis: Mapping[str, Any] = field(default_factory=dict)
    provenance: Mapping[str, Any] = field(default_factory=dict)
    status: str = "parsed"
    schema_version: str = "1.0"

    def __post_init__(self) -> None:
        _text(self.text, "text", limit=12000)
        _text(self.language_tag, "language_tag", limit=255)
        _confidence(self.confidence)
        _confidence(self.language_confidence, "language_confidence")
        _text(self.language_source, "language_source", limit=64)
        if self.dialect is not None:
            _text(self.dialect, "dialect", limit=128)
        if self.status not in {"parsed", "partial", "abstained"}:
            raise ValueError("status must be parsed, partial, or abstained")
        if self.temporal_status not in {
            "past", "current", "future", "timeless", "unspecified", "unknown"
        }:
            raise ValueError("invalid temporal_status")
        entity_ids = [item.entity_id for item in self.entities]
        if len(entity_ids) != len(set(entity_ids)):
            raise ValueError("entity IDs must be unique within a frame")
        known = set(entity_ids)
        relation_ids = [item.relation_id for item in self.relations]
        if len(relation_ids) != len(set(relation_ids)):
            raise ValueError("relation IDs must be unique within a frame")
        for relation in self.relations:
            if relation.subject_id not in known or relation.object_id not in known:
                raise ValueError("relation references an unknown entity ID")
        for start_end in (item.source_span for item in self.entities if item.source_span):
            if start_end[1] > len(self.text):
                raise ValueError("entity source_span exceeds original text")
        if any(not isinstance(ref, str) or not ref.strip() for ref in self.context_refs):
            raise ValueError("context_refs must contain non-empty IDs")
        _mapping(self.confidence_basis, "confidence_basis")
        _mapping(self.provenance, "provenance")

    @classmethod
    def from_dict(cls, value: Mapping[str, Any]) -> "SemanticFrame":
        if not isinstance(value, Mapping):
            raise TypeError("semantic frame must be a mapping")
        analysis = _mapping(value.get("language_analysis"), "language_analysis")
        language_tag = value.get("language_tag") or analysis.get("language_tag", "und")
        scripts = value.get("scripts", analysis.get("scripts", ()))
        if not isinstance(scripts, (list, tuple)) or any(not isinstance(x, str) for x in scripts):
            raise TypeError("scripts must be a sequence of strings")
        entities = value.get("entities", ())
        relations = value.get("relations", ())
        context_refs = value.get("context_refs", ())
        if not isinstance(entities, (list, tuple)) or not isinstance(relations, (list, tuple)):
            raise TypeError("entities and relations must be sequences")
        if not isinstance(context_refs, (list, tuple)):
            raise TypeError("context_refs must be a sequence")
        intent_value = value.get("intent")
        source_text = value.get("text")
        if not isinstance(source_text, str) or not source_text.strip() or len(source_text) > 12000:
            raise ValueError("text must be a non-empty string within 12000 characters")
        return cls(
            text=source_text,
            language_tag=_text(language_tag, "language_tag", limit=255),
            scripts=tuple(scripts),
            language_confidence=_confidence(analysis.get("confidence", value.get("language_confidence", 0.0)), "language_confidence"),
            language_source=_text(analysis.get("source", value.get("language_source", "unknown")), "language_source", limit=64),
            dialect=(analysis.get("dialect", value.get("dialect")) if analysis.get("dialect", value.get("dialect")) is None else _text(analysis.get("dialect", value.get("dialect")), "dialect", limit=128)),
            entities=tuple(SemanticEntity.from_dict(x) for x in entities),
            relations=tuple(SemanticRelation.from_dict(x) for x in relations),
            intent=SemanticIntent.from_dict(intent_value) if intent_value is not None else None,
            context_refs=tuple(context_refs),
            temporal_status=_text(value.get("temporal_status", "unspecified"), "temporal_status", limit=32).lower(),
            confidence=_confidence(value.get("confidence", 0.0)),
            confidence_basis=_mapping(value.get("confidence_basis"), "confidence_basis"),
            provenance=_mapping(value.get("provenance"), "provenance"),
            status=_text(value.get("status", "parsed"), "status", limit=32).lower(),
            schema_version=_text(value.get("schema_version", "1.0"), "schema_version", limit=32),
        )

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


class UniversalSemanticUnderstanding:
    """Validated adapter around an optional host semantic parser.

    Parser contract: parser(text, language_analysis=<dict>, context=<mapping>)
    returns a mapping accepted by SemanticFrame.from_dict. If absent, the
    engine explicitly abstains rather than inventing entities or relations.
    """
    def __init__(self, parser: Optional[Callable[..., Mapping[str, Any]]] = None,
                 language_runtime: Optional[UniversalLanguageRuntime] = None) -> None:
        if parser is not None and not callable(parser) and not callable(getattr(parser, "parse", None)):
            raise TypeError("parser must be callable or expose parse()")
        self.parser = parser
        self.language_runtime = language_runtime or UniversalLanguageRuntime()

    def understand(self, text: str, *, language_hint: Optional[str] = None,
                   context: Optional[Mapping[str, Any]] = None,
                   provenance: Optional[Mapping[str, Any]] = None) -> SemanticFrame:
        if not isinstance(text, str) or not text.strip() or len(text) > 12000:
            raise ValueError("text must be a non-empty string within 12000 characters")
        source_text = text
        analysis = self.language_runtime.analyze(source_text, language_hint=language_hint)
        safe_context = _mapping(context, "context")
        source = _mapping(provenance, "provenance")
        if self.parser is None:
            return SemanticFrame(
                text=source_text, language_tag=analysis.language_tag,
                scripts=analysis.scripts, language_confidence=analysis.confidence,
                language_source=analysis.source, dialect=analysis.dialect, confidence=0.0,
                confidence_basis={"reason": "no_semantic_parser_configured"},
                provenance=source, status="abstained",
            )
        parse = self.parser if callable(self.parser) else self.parser.parse
        raw = parse(
            source_text, language_analysis=analysis.to_dict(), context=safe_context
        )
        if not isinstance(raw, Mapping):
            raise TypeError("semantic parser must return a mapping")
        payload = dict(raw)
        # Source text and detected language are authoritative; parser output
        # cannot silently replace the text being explained.
        payload["text"] = source_text
        if analysis.source != "script_only":
            payload["language_tag"] = analysis.language_tag
        else:
            payload.setdefault("language_tag", analysis.language_tag)
        payload.setdefault("scripts", list(analysis.scripts))
        payload["language_analysis"] = analysis.to_dict()
        payload["provenance"] = {**_mapping(payload.get("provenance"), "parser.provenance"), **source}
        frame = SemanticFrame.from_dict(payload)
        if frame.status == "parsed" and not (frame.entities or frame.relations or frame.intent):
            raise ValueError("parsed frame must contain entities, relations, or intent")
        return frame


class SemanticContextResolver:
    """Resolve only explicit, frame-declared context IDs; never guess coreference."""

    def resolve(self, frame: SemanticFrame,
                context: Mapping[str, Any]) -> Dict[str, Any]:
        if not isinstance(frame, SemanticFrame):
            raise TypeError("frame must be a SemanticFrame")
        if not isinstance(context, Mapping):
            raise TypeError("context must be a mapping")
        resolved = {}
        unresolved = []
        for reference in frame.context_refs:
            if reference in context:
                resolved[reference] = context[reference]
            else:
                unresolved.append(reference)
        return {
            "resolved": resolved,
            "unresolved": unresolved,
            "complete": not unresolved,
            "inferred_references": [],
        }


class CrossLingualSemanticBridge:
    """Embedding-based cross-lingual candidate retrieval with calibrated abstention.

    A high score is only a candidate for review. It does not prove equivalence,
    entailment, translation correctness, or factual identity.
    """
    def __init__(self, embedding_fn: Any, candidate_threshold: float = 0.78) -> None:
        if not callable(embedding_fn) and not (
            callable(getattr(embedding_fn, "embed_query", None))
            and callable(getattr(embedding_fn, "embed_passage", None))
        ):
            raise TypeError("embedding_fn must be callable or expose embed_query/embed_passage")
        self.embedding_fn = embedding_fn
        if isinstance(candidate_threshold, bool):
            raise TypeError("candidate_threshold must be a finite cosine value")
        try:
            threshold = float(candidate_threshold)
        except (TypeError, ValueError, OverflowError) as exc:
            raise ValueError("candidate_threshold must be numeric") from exc
        if not math.isfinite(threshold) or not -1.0 <= threshold <= 1.0:
            raise ValueError("candidate_threshold must be between -1 and 1")
        self.candidate_threshold = threshold

    def _embed(self, text: str, role: str) -> List[float]:
        method = getattr(self.embedding_fn, "embed_query" if role == "query" else "embed_passage", None)
        raw = method(text) if callable(method) else self.embedding_fn(text)
        if not isinstance(raw, Sequence) or isinstance(raw, (str, bytes)) or not raw:
            raise ValueError("embedding provider must return a non-empty numeric vector")
        vector = []
        for value in raw:
            if isinstance(value, bool):
                raise ValueError("embedding vector values must be finite numbers")
            number = float(value)
            if not math.isfinite(number):
                raise ValueError("embedding vector values must be finite numbers")
            vector.append(number)
        return vector

    def compare(self, left: str, right: str) -> Dict[str, Any]:
        left = _text(left, "left text", limit=12000)
        right = _text(right, "right text", limit=12000)
        a, b = self._embed(left, "query"), self._embed(right, "passage")
        if len(a) != len(b):
            raise ValueError("embedding dimensions do not match")
        norm_a = math.sqrt(sum(x * x for x in a))
        norm_b = math.sqrt(sum(x * x for x in b))
        if norm_a == 0.0 or norm_b == 0.0:
            raise ValueError("zero-norm embedding vectors are not comparable")
        similarity = sum(x * y for x, y in zip(a, b)) / (norm_a * norm_b)
        similarity = max(-1.0, min(1.0, similarity))
        score = similarity
        return {
            "similarity": similarity,
            "candidate_score": score,
            "candidate_threshold": self.candidate_threshold,
            "is_candidate": score >= self.candidate_threshold,
            "decision": "candidate_for_semantic_verification" if score >= self.candidate_threshold else "abstain",
            "equivalence_verified": False,
            "requires_semantic_verification": True,
        }


__all__ = [
    "CrossLingualSemanticBridge", "SemanticEntity", "SemanticFrame",
    "SemanticIntent", "SemanticRelation", "SemanticContextResolver",
    "UniversalSemanticUnderstanding",
]
