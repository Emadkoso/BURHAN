# Conflict stress v3 — results
Run: https://github.com/Emadkoso/BURHAN/actions/runs/53112779137
Artifact: https://github.com/Emadkoso/BURHAN/actions/runs/53112779137/artifacts/18391330831

50/50 completed, no API errors. Qwen via Cerebras, temperature 0.

| Subtype | LLM only | Keyword | BURHAN pipeline |
|---|---:|---:|---:|
| Direct contradiction | 10/10 | 10/10 | 10/10 |
| Semantic paraphrase | 10/10 | 3/10 | 10/10 |
| Numeric threshold | 5/10 | 3/10 | 10/10 |
| Temporal amendment | 2/10 | 2/10 | 10/10 |
| Circular vs independent | 0/10 | 3/10 | 10/10 |
| Total | 27/50 (54%) | 21/50 (42%) | 50/50 (100%) |

## Interpretation
These are controlled synthetic fixtures with author-defined gold labels, not a general intelligence evaluation. The BURHAN arm includes a hand-coded semantic adapter (lexicon, arithmetic, provenance and version rules); results cannot be attributed to the gate alone. The keyword baseline lacks arithmetic and provenance. The gate is independent of the LLM prediction, so this is not an LLM+gate improvement measurement. Temporal fixtures amend both amount and days, not a single clause: add partial-amendment tests before claiming that capability. Independent blind cases and stronger baselines are needed. See artifact for case rows and prompt/raw reply audit samples.
