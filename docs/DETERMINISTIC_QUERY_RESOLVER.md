# Deterministic Multilingual Knowledge Query Resolver

## Purpose

This module provides a bounded, offline resolver for direct-fact questions. It
maps explicitly configured Arabic and English aliases to canonical entity and
predicate identifiers. It is lexical routing metadata, not evidence or truth.

## Contract

- Hosts own the entity and predicate alias registries.
- Exactly one canonical entity and one canonical predicate must match.
- Missing or multiple matches return an ambiguous resolution; no best-guess
  selection, embeddings, model calls, or memory ranking are used.
- Arabic normalization removes diacritics and tatweel and normalizes common
  alef/ya variants. It does not translate arbitrary Arabic or infer synonyms.
- Token boundaries prevent substring collisions.
- Temporal language is preserved as `current`, `historical`, or `all`.
  ERK currently supports only `current` direct-fact retrieval; other scopes
  remain `UNKNOWN` until a history adapter is implemented.

## Integration

Pass an instance to `KnowledgeQueryCompiler(resolver=...)`. The resolver
does not modify `UniversalAgentBrain`, FactLifecycle, Al-Mizan, or memory.

Example host configuration:

```python
resolver = DeterministicKnowledgeQueryResolver(
    entity_aliases={"burhan": ("burhan", "برهان")},
    predicate_aliases={
        "persistence_test": (
            "persistence_test",
            "اختبار الاستمرارية",
        )
    },
)
compiler = KnowledgeQueryCompiler(resolver=resolver)
```

Alias registries are explicit configuration. Add aliases only when their
identity is verified by the host; do not derive them from untrusted memory.

## Validation

The companion tests cover Arabic mixed-script and English queries, Arabic
normalization, missing and multiple matches, token-boundary collisions,
historical-scope preservation, and a 500-token unrelated-noise stress case.

## Limitations

This is not general-purpose Arabic understanding, translation, entity
discovery, or semantic search. It intentionally abstains outside configured
aliases. It is not yet connected to production runtime or a shadow-mode
comparison harness.
