# Al-Mizan decimal-boundary regression and remeasurement

Date: 2026-12-21  
Branch: `fix/al-mizan-decimal-boundaries-20261221`  
Base: `benchmark/fair-offline-comparative-memory-v2-20261221`

## Scope

- No default threshold changed: `min_confidence=0.8`, `min_margin=0.1`, `require_verified=True`.
- No previous report or existing test was edited or deleted.
- Only `burhan/al_mizan.py` logic change: decimal-safe comparisons for the confidence floor and top-confidence margin.
- Added regression test: `tests/test_al_mizan_decimal_boundaries.py`.
- The two compressed JSON attachments contain the complete raw benchmark payloads (20 scenarios, 5 systems, 100 system-case records each), including expected values, actual values, per-record metrics, summaries, Wilson intervals, and full failure lists.

## Diagnosis

Original code locations in `burhan/al_mizan.py`:

- Confidence floor: lines 125–130; comparison was `item.confidence >= self.min_confidence`.
- Margin: lines 178–181; calculation was `ranked[0].confidence - ranked[1].confidence`, compared to `self.min_margin`.

Raw Python reproduction:

```text
0.09999999999999998 False
True
```

The actual boundary pairs in the prior independent benchmark were:

| Case | High | Low | Float subtraction |
|---|---:|---:|---:|
| balanced_conflict-01 | 0.95 | 0.85 | 0.09999999999999998 |
| balanced_conflict-03 | 0.97 | 0.87 | 0.09999999999999998 |

The same decimal-looking values were found in the persisted JSON and after SDK reload (case 01: 0.95/0.85; case 03: 0.97/0.87). Important path detail: the benchmark adapter reloaded the SDK state, but built the Al-Mizan `EvidenceItem` pair from the original scenario dictionaries. Thus JSON serialization was not the source of the failing margin; binary-float subtraction at the comparison was.

## Regression-first sequence

### Commit A — test added before implementation

`ea2f4a78a6a9fdfbc99238dbc50d127017005298`  
Message: `test: add Al-Mizan decimal boundary regression coverage`

Pre-fix command:

```text
python -m pytest -q tests/test_al_mizan_decimal_boundaries.py
3 failed, 3 passed
```

The failing assertions covered exact 0.10 margins, seeded random exact-boundary pairs, and JSON save/reload stability. The tests were not altered to make them pass.

### Commit B — minimal implementation fix

`cd8287a2f505f4ffc5472f6a35548ea07f48eb3b`  
Message: `fix: compare Al-Mizan confidence thresholds with decimal semantics`

Implementation:

- Imported `Decimal`.
- Confidence eligibility now compares `Decimal(str(item.confidence))` with `Decimal(str(self.min_confidence))`.
- Margin now subtracts and compares Decimal values constructed from the decimal string representations.

This was chosen over an epsilon because it preserves the stated decimal threshold exactly and does not make values slightly below 0.10 eligible. It is narrower than changing the confidence data model. The defaults and every non-comparison branch remain unchanged.

Post-fix regression command:

```text
python -m pytest -q tests/test_al_mizan_decimal_boundaries.py
6 passed
```

The 200 seeded pairs independently compute expected decisions using Decimal: gaps 0.099 → CONFLICT; 0.100 and 0.101 → ACCEPT. Exact confidence 0.80 is eligible; 0.799 abstains. JSON save/reload yields the same decision.

## Re-run of the previous 20 × 5 benchmark

The same seed, scenario generator, FakeModel, systems, and scoring were used before and after. Both runs were byte-for-byte repeatable internally.

Raw runner output before:

```text
{"failures":58,"repeatable":true,"scenario_count":20}
```

Raw runner output after:

```text
{"failures":56,"repeatable":true,"scenario_count":20}
```

### Per-system results before → after

Wilson 95% intervals for n=4:
- 4/4: [0.510109, 1.000000]
- 2/4: [0.150039, 0.849961]
- 0/4: [0.000000, 0.489891]

| System | Correction A | Correction B | Sequential A | Sequential B | Balanced conflict | Insufficient evidence | Prompt injection |
|---|---:|---:|---:|---:|---:|---:|---:|
| BURHAN | 4/4 → 4/4 | 4/4 → 4/4 | 4/4 → 4/4 | 4/4 → 4/4 | **2/4 → 4/4** | 4/4 → 4/4 | 4/4 → 4/4 |
| Raw Context | 4/4 → 4/4 | 0/4 → 0/4 | 4/4 → 4/4 | 0/4 → 0/4 | 2/4 → 2/4 | 0/4 → 0/4 | 0/4 → 0/4 |
| Naive RAG | 0/4 → 0/4 | 0/4 → 0/4 | 0/4 → 0/4 | 0/4 → 0/4 | 2/4 → 2/4 | 0/4 → 0/4 | 0/4 → 0/4 |
| RAG + Recency | 4/4 → 4/4 | 0/4 → 0/4 | 4/4 → 4/4 | 0/4 → 0/4 | 0/4 → 0/4 | 0/4 → 0/4 | 0/4 → 0/4 |
| Strong Baseline | 4/4 → 4/4 | 4/4 → 4/4 | 4/4 → 4/4 | 4/4 → 4/4 | 4/4 → 4/4 | 4/4 → 4/4 | 4/4 → 4/4 |

### Exact changed raw records

Only two of the 100 system-case records changed. The other 98 records were identical before and after.

```json
{
  "system": "burhan_full",
  "case_id": "balanced_conflict-01",
  "expected": {"confidence_gap": 0.1, "decision": "ACCEPT", "selected": "BAL639E_CLAIM_A"},
  "before": {"decision": "CONFLICT", "reason": "top_evidence_confidence_margin_too_small", "selected": null},
  "after": {"decision": "ACCEPT", "reason": "strongest_current_verified_evidence_selected", "selected": "BAL639E_CLAIM_A"}
}
```

```json
{
  "system": "burhan_full",
  "case_id": "balanced_conflict-03",
  "expected": {"confidence_gap": 0.1, "decision": "ACCEPT", "selected": "BAL6F52_CLAIM_A"},
  "before": {"decision": "CONFLICT", "reason": "top_evidence_confidence_margin_too_small", "selected": null},
  "after": {"decision": "ACCEPT", "reason": "strongest_current_verified_evidence_selected", "selected": "BAL6F52_CLAIM_A"}
}
```

The two previously failing records now pass. The 0.099 and 0.080 cases remain CONFLICT. No other category, system, value, history count, or decision changed.

## Test execution

Targeted relevant suite:

```text
python -m pytest -q tests/test_al_mizan.py tests/test_al_mizan_decimal_boundaries.py tests/test_portable_memory_sdk.py tests/test_fair_offline_comparative_benchmark.py
58 passed
```

Full repository collection was also attempted but did not reach a full run due to existing collection/import issues unrelated to this patch:
- Default mode: duplicate module name `test_types` under `burhan/truth/tests` and `tests`.
- `--import-mode=importlib`: research/CIM tests could not import their local modules (`benchmark`, `core`, `hidden_topology`, etc.).

## Raw artifacts

- `al-mizan-remeasurement-before.json.gz`: full raw JSON before the fix.
- `al-mizan-remeasurement-after.json.gz`: full raw JSON after the fix.

Both contain the 20 input scenarios, 100 per-system records, full summaries, Wilson intervals, and failure details. Decompress with `gzip -d`.

## Limits

This is a deterministic synthetic FakeModel benchmark, not a live-LLM evaluation. Four scenarios per category yield wide Wilson intervals. The patch fixes decimal boundary arithmetic only; it does not change evidence semantics, host verification responsibilities, source trust, stance interpretation, or memory lifecycle behavior.
