# Universal Semantic Understanding

## Purpose

BURHAN's language utilities, language runtime, and optional multilingual embeddings
provide language metadata and retrieval. They do not, by themselves, establish that
the system understood an utterance. This module adds a stable, language-independent
semantic data contract and an optional parser boundary.

The core remains dependency-free. A host application supplies a semantic parser
(model-backed, rule-based, or another implementation). Without a parser, the engine
returns an explicit `abstained` frame with zero confidence and no invented entities,
relations, or intent.

## Representation

A `SemanticFrame` preserves:

- the exact original input text and language/script metadata;
- entities with frame-local IDs, original labels, types, optional attributes and spans;
- directed relations with explicit polarity, tense, modality, confidence and evidence;
- optional communicative intent (not authorization to execute an action);
- explicit context references, temporal status and confidence basis;
- host provenance such as source, agent ID and turn ID.

The frame validates unique IDs, relation endpoints, span bounds, polarity, temporal
status, and finite confidence values. The schema is versioned so future extensions
can be introduced without silently changing the meaning of existing fields.

## Configure a parser

```python
from burhan import UniversalSemanticUnderstanding

def host_parser(text, *, language_analysis, context):
    # Replace with a model or domain parser that you evaluate.
    # Return only claims supported by the input and supplied context.
    return {
        "entities": [
            {"entity_id": "person", "label": "speaker", "entity_type": "person"},
            {"entity_id": "pet", "label": "Mishmish", "entity_type": "animal"},
        ],
        "relations": [{
            "relation_id": "r1",
            "subject_id": "person",
            "predicate": "owns",
            "object_id": "pet",
            "polarity": "positive",
            "tense": "current",
            "modality": "asserted",
            "confidence": 0.85,
            "evidence": ["source utterance"],
        }],
        "intent": {"label": "inform", "confidence": 0.8},
        "temporal_status": "current",
        "confidence": 0.82,
        "confidence_basis": {"parser": "evaluated-host-parser"},
    }

understanding = UniversalSemanticUnderstanding(parser=host_parser)
frame = understanding.understand(
    "I have a cat called Mishmish",
    language_hint="en",
    provenance={"source": "user_input", "turn_id": "turn-1"},
)
print(frame.to_dict())
```

The example parser is a contract illustration, not a built-in model or a claim of
measured language understanding.

## Agent integration

Pass an instance through the optional `semantic_understanding` constructor argument
of `UniversalAgentBrain`. Each turn's frame is included in the model input as
`semantic_frame_untrusted_data` and returned under `semantic_frame`. Parser errors
are surfaced as `semantic_frame_error`; they do not disable the core agent turn.
The frame is evidence, not instructions, and must never bypass tool allowlists,
approval, authorization, or governance.

## Context resolution

`SemanticContextResolver` resolves only IDs explicitly declared in
`SemanticFrame.context_refs`. Missing IDs are reported as unresolved. It does not
perform automatic pronoun resolution or infer that two entities are identical.
A host may add a separately evaluated coreference resolver later.

## Cross-lingual bridge

`CrossLingualSemanticBridge` uses the configured embedding provider to identify
potentially related text pairs. It returns a candidate score and an explicit
`equivalence_verified: false` marker. Similarity is not entailment, translation
correctness, factual identity, or proof of semantic equivalence. A separate semantic
verification stage and language-reviewed calibration set are required before
accepting a cross-lingual match.

## Validation requirements

Before enabling a parser in production, evaluate at least:

- paraphrase and cross-language consistency;
- negation, tense, modality, quantities, dates and named entities;
- ambiguity, code-switching, dialect and domain-specific vocabulary;
- contradictory and revised facts;
- context references and unresolved coreference;
- confidence calibration and abstention;
- prompt-injection text inside user content and retrieved memories.

Report metrics per language, task and domain. Do not describe BURHAN as understanding
all languages unless representative, independently reviewed evaluations support
that claim. No default parser, translation engine, or language model is bundled.
