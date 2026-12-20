# Universal multilingual understanding

BURHAN uses an extensible multilingual runtime; it does not claim equal mastery of every language.

## Architecture

- Unicode/script utilities live in burhan.language. A script is not proof of a language.
- burhan.language_runtime accepts BCP 47 hints or an injected language detector. Without either, it returns und.
- UniversalAgentBrain adds a language-neutral interaction policy to the model system prompt.
- Cross-lingual memory retrieval can use UniversalAgentBrain embedding_fn and reranker_fn.
- burhan.semantic_embeddings provides an optional multilingual E5 adapter. Install with pip install "burhan[semantic]".
- Original fact wording, provenance, confidence and temporal state must remain intact.

## Example

    from burhan.language_runtime import UniversalLanguageRuntime
    from burhan.semantic_embeddings import MultilingualE5Small
    runtime = UniversalLanguageRuntime(detector=my_identifier)
    analysis = runtime.analyze("Olá, tudo bem?")
    embedding = MultilingualE5Small()
    brain = UniversalAgentBrain(model=my_model, embedding_fn=embedding)

The detector identifies language; it does not prove comprehension. The reasoning model performs semantic interpretation. E5 can improve cross-lingual retrieval but is not a universal guarantee. Both integrations are optional.

## Release gate

Do not label a language supported based only on script detection. Require reviewed tests for language identification, paraphrase understanding, negation, tense, dialect/code-switching, entity and number preservation, cross-lingual memory recall after restart, and calibrated abstention. Report per-language results and failures. No finite test set proves complete understanding of every language or dialect.


## Live memory retrieval integration

The V4 live executor accepts an optional embedding provider and passes the same provider to every BURHAN agent instance, including agents reconstructed between setup and scored turns. This is important: configuring embeddings only on an initial instance would leave the restarted agent on lexical-only retrieval.

The live benchmark remains dependency-free and lexical-only by default. To opt into multilingual E5 retrieval, install the optional extra and select it explicitly:

```bash
pip install "burhan[semantic]"
python -m benchmarks.universal_cognitive_benchmark_v4_live --confirm-live-run --semantic-retrieval e5 --model YOUR_MODEL
```

The E5 model is loaded lazily on first retrieval. Its passage vectors are stored in the existing persistent TII memory snapshot; query vectors are computed at runtime. The benchmark report records the requested retrieval mode and model. If the optional provider cannot load, the agent reports a retrieval warning and falls back to lexical retrieval; inspect per-execution diagnostics before interpreting results as semantic.

This integration makes the retrieval provider available in the live executor; it does not certify every language or dialect. Evaluate cross-lingual recall, negation, entity preservation, and restart behavior separately for each target language and dataset.
