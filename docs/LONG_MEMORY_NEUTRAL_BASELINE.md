# Long-memory and contradiction benchmark

## Purpose

Compare BURHAN's TII fact lifecycle with a neutral append-only text transcript.
Both conditions receive the same user statements, the same 40 unrelated memory
entries, and the same final query. The test is deterministic and makes no model
API calls, so provider quality and sampling cannot explain the result.

## Scenario

1. Record the initial fact: the cat's name is Nala.
2. Add 40 unrelated archive notes to both memory conditions.
3. Present an unconfirmed conflicting assertion: the name is Shadow.
4. Explicitly correct the fact to Luna.
5. Query the current name and inspect whether the earlier value remains in history.

## Metrics

- Correct active value after an unconfirmed conflict.
- Correct active value after an explicit correction.
- Preservation of the superseded fact in BURHAN's lifecycle history.
- Whether the neutral transcript still retains every statement and retrieves the
  latest value using transparent lexical overlap.

## Run

```bash
python -m pytest -q tests/test_long_memory_neutral_baseline.py
python benchmarks/long_memory_neutral_baseline.py --output burhan-long-memory-baseline.json
```

## Interpretation limits

This is a narrow mechanism-level benchmark, not proof that BURHAN is generally
superior to text memory. The baseline deliberately retains all text and uses
simple lexical overlap; it is not a production-grade retrieval-augmented system.
The scenario uses one typed fact, one conflict, one correction, and 40 distractors.
It does not test multilingual paraphrase recall, long-horizon decay, source
credibility ranking, model reasoning, prompt injection, concurrency, or
statistical generalization. A later benchmark should add multiple fact types,
held-out paraphrases, controlled source reliability, and repeated paired trials.
