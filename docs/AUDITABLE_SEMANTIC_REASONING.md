# Auditable Semantic Reasoning Engine

## Scope

`SemanticReasoner` is a bounded symbolic forward-chaining layer over validated
`SemanticFrame` objects. It is deliberately not presented as general intelligence,
a natural-language parser, or a complete theorem prover. A parser must first produce
the semantic frames; a domain owner must explicitly supply the inference rules.

## Rule contract

Rules are plain data. Variables use a `$` prefix and must be bound by premises.

```python
from burhan import SemanticReasoner

rules = [{
    "rule_id": "transitive-ownership",
    "premises": [
        {"subject": "$person", "predicate": "owns", "object": "$middle"},
        {"subject": "$middle", "predicate": "owns", "object": "$item"},
    ],
    "conclusion": {
        "subject": "$person", "predicate": "owns", "object": "$item",
    },
    "confidence": 0.9,
}]

result = SemanticReasoner(rules).reason([semantic_frame_a, semantic_frame_b])
```

## Evidence and confidence

- Only non-abstained frames with positive frame and relation confidence contribute facts.
- Only relations with `modality="asserted"` and known polarity are eligible.
- Every inferred fact includes the rule ID, premise snapshots, source IDs and evidence.
- The reported confidence is the minimum confidence along the proof path. It is a
  conservative score, **not** a calibrated probability.
- Original frame text and source provenance remain in the input frames; the reasoner
  reports source identifiers rather than rewriting source records.

## Contradictions and time

A positive and negative assertion about the same subject, predicate, object and
temporal scope creates an unresolved conflict. The conflicting triple is excluded
from inference and appears in `conflicts` and `abstentions`. The reasoner never
chooses a side based only on confidence.

Premises from different temporal scopes are not combined. Inferences retain the
shared scope of their premises. This avoids silently treating a past statement as
current. Temporal fact revision and domain-specific validity intervals remain
responsibilities of the upstream fact lifecycle layer.

## Bounds and safety

`max_facts`, `max_depth`, and `max_rule_applications` bound resource use. Rules
are declarative data; no Python expressions, eval, or arbitrary callbacks execute.
The output reports whether reasoning completed or hit a configured bound.

This engine does not authorize tools or external actions. Any action based on an
inference must pass the agent's existing tool allowlist, approval, and governance
checks independently.

## Current limitations

- No automatic causal discovery, probabilistic theorem proving, open-world ontology,
  or natural-language rule induction.
- No automatic entity coreference; entity labels are frame-local values.
- No automatic rule learning or confidence calibration.
- Rules must be independently validated for each domain.
- Contradictions are reported, not automatically resolved.

Evaluate soundness, completeness, conflict handling, temporal behavior, provenance,
and bounded execution against a domain-reviewed gold set before production use.
