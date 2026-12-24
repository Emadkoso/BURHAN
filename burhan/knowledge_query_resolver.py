"""Deterministic, offline resolver for explicitly configured knowledge aliases.

This module performs lexical identity resolution only. It does not infer facts,
learn aliases, rank memories, or decide truth. Hosts must supply the alias
registry; unresolved or multiply matched identities abstain.
"""
from __future__ import annotations

import re
import unicodedata
from typing import Dict, Iterable, Mapping, Optional, Tuple


_DIACRITICS = re.compile(r"[\u064B-\u065F\u0670]")
_NON_WORD = re.compile(r"[^\w]+", re.UNICODE)
_SPACE = re.compile(r"\s+")


def normalize_query_text(value: str) -> str:
    """Normalize Arabic/Latin spelling without semantic expansion."""
    if not isinstance(value, str):
        raise TypeError("query text must be a string")
    value = unicodedata.normalize("NFKC", value).casefold()
    value = _DIACRITICS.sub("", value.replace("\u0640", ""))
    value = value.translate(str.maketrans({
        "أ": "ا", "إ": "ا", "آ": "ا", "ٱ": "ا",
        "ى": "ي",
    }))
    value = _NON_WORD.sub(" ", value)
    return _SPACE.sub(" ", value).strip()


def _validated_aliases(registry: Mapping[str, Iterable[str]], label: str):
    if not isinstance(registry, Mapping):
        raise TypeError("%s aliases must be a mapping" % label)
    normalized = {}
    for canonical, aliases in registry.items():
        if not isinstance(canonical, str) or not canonical.strip():
            raise ValueError("canonical %s must be non-empty text" % label)
        if isinstance(aliases, str):
            aliases = (aliases,)
        try:
            values = tuple(aliases)
        except TypeError as exc:
            raise TypeError("%s aliases must be iterable" % label) from exc
        candidates = {normalize_query_text(alias) for alias in values}
        candidates.discard("")
        candidates.add(normalize_query_text(canonical))
        if not candidates:
            raise ValueError("%s requires at least one alias" % label)
        normalized[canonical.strip()] = tuple(sorted(candidates, key=lambda x: (-len(x), x)))
    return normalized


def _matches(text: str, aliases: Mapping[str, Tuple[str, ...]]) -> Dict[str, Tuple[str, ...]]:
    found = {}
    for canonical, values in aliases.items():
        hits = []
        for alias in values:
            # Normalized phrase matching with token boundaries; no substring
            # matches (e.g. "art" must not match "cartography").
            prefix = r"(?:[وفبكل])?" if re.search(r"[\u0600-\u06FF]", alias) else ""
            pattern = r"(?<!\w)" + prefix + re.escape(alias) + r"(?!\w)"
            if re.search(pattern, text, flags=re.UNICODE):
                hits.append(alias)
        if hits:
            found[canonical] = tuple(hits)
    return found


class DeterministicKnowledgeQueryResolver:
    """Resolve direct-fact identities from a host-owned bilingual alias map.

    The callable interface is compatible with KnowledgeQueryCompiler(resolver=).
    Exactly one entity and one predicate must match. Multiple matches abstain.
    """

    VERSION = "deterministic-alias-resolver-v1"

    def __init__(self, *, entity_aliases, predicate_aliases):
        self.entity_aliases = _validated_aliases(entity_aliases, "entity")
        self.predicate_aliases = _validated_aliases(predicate_aliases, "predicate")

    def __call__(self, source_text: str, context: Optional[Mapping[str, object]] = None):
        normalized = normalize_query_text(source_text)
        entities = _matches(normalized, self.entity_aliases)
        predicates = _matches(normalized, self.predicate_aliases)

        if len(entities) != 1 or len(predicates) != 1:
            return {
                "intent": "direct_fact",
                "temporal_scope": "current",
                "resolution_status": "ambiguous",
                "ambiguity": tuple(
                    ["entity:%s" % key for key in sorted(entities)]
                    + ["predicate:%s" % key for key in sorted(predicates)]
                    + (["entity:not_found"] if not entities else [])
                    + (["predicate:not_found"] if not predicates else [])
                ),
                "parser_provenance": {
                    "resolver": self.VERSION,
                    "matched_entity_count": len(entities),
                    "matched_predicate_count": len(predicates),
                },
            }

        entity = next(iter(entities))
        predicate = next(iter(predicates))
        temporal_scope = "current"
        if re.search(r"(?<!\w)(?:سابقا|سابقاً|تاريخيا|تاريخيًا|في الماضي|previously|historical|historically|history)(?!\w)", normalized):
            temporal_scope = "historical"
        elif re.search(r"(?<!\w)(?:كل|جميع|كافة|all|every)(?!\w)", normalized):
            temporal_scope = "all"

        return {
            "intent": "direct_fact",
            "entity": entity,
            "predicate": predicate,
            "temporal_scope": temporal_scope,
            "resolution_status": "resolved",
            "parser_provenance": {
                "resolver": self.VERSION,
                "normalization": "unicode_nfkc_arabic_diacritics_alef_ya_v1",
                "matched_entity_aliases": entities[entity],
                "matched_predicate_aliases": predicates[predicate],
                "semantic_model_used": False,
                "memory_search_used": False,
            },
        }
