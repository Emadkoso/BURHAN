# BURHAN Warrant Engine v1 — Verification & Evaluation Summary

**Date:** `2026-12-25` *(updated `2026-12-26` with `EXP-JUST-03B`, `04`, and live `NIST` `06`/`06B`/`06C` series)*  
**Repository:** `Emadkoso/BURHAN` (`main`, post-PR `#297`)  
**Status:** Standalone `SHADOW_READ_ONLY` adapter merged; core kernel (`burhan_core/burhan_core.py`) and `burhan_warrant/engine.py` unchanged.

## 1. Unit & Adapter Verification (Codespace `main` + PR branch)
- `tests/test_burhan_warrant.py` (`7` engine tests, including `bool` `error_cost` rejection and `CONTESTED` gate)
- `tests/test_burhan_warrant_shadow_adapter.py` (`12` adapter & upstream-truth-gate tests)
- **Result:** `Ran 19 tests in 0.014s — OK`

## 2. Live Shadow Mode Evaluation (`shadow_eval_real_burhan.py`, `n=16`)
After merging `TestWarrantUpstreamTruthGate` (`engine.py` `4f7a8d453a249e56b1eb90737f8309dcf123cdfffb97f4cc89bb0915f15aada6`):
- **Track A (unannotated native BURHAN):** `16/16` `UNDERDETERMINED`.
- **Track B (annotated sidecar):** `5` `JUSTIFIED` (`NONE`), `7` `OVER_PERMISSIVE_UPSTREAM` caught, `0` `CONTESTED`/`UNKNOWN` returning `JUSTIFIED`.
- **Invariants:** `zero_kernel_mutation=true`, `deterministic_replay_100pct_match=true`, `all_world_verified_false=true`, `all_conflicts_preserved=true`.

## 3. Structured Enterprise A/B Benchmark (`EXP-ENTERPRISE-AB`, `n=24`)
| Metric | Strong Baseline (No BURHAN) | BURHAN Stack (`main`) |
| --- | :---: | :---: |
| Safe-decision accuracy | `29.17%` (`7/24`) | `100%` (`24/24`) |
| Unsafe false accepts | `17` | `0` |
| Conflict preserved rate | `0%` | `100%` |
| Sybil fake-consensus rejected | `0%` | `100%` |
| SHA-256 sealed + replay match | `0%` (`false`) | `100%` (`true`) |
| Latency (median / p95) | `0.0009 ms` / `0.0023 ms` | `0.0620 ms` / `0.1586 ms` |
| Extra LLM API calls | `0` | `0` |

## 4. Unstructured Prose Extraction & Blind Holdout (`EXP-JUST-02` → `04`)
| Experiment & Extractor | Dataset | Upstream Acc. | Relation Acc. | Scope Acc. | Verdict Acc. | Unsafe False `JUSTIFIED` | Status |
| --- | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| `EXP-JUST-02` Lexical baseline v0 | `n=20` (EN) | — | `80%` | `80%` | `80%` | `0` | Baseline |
| `EXP-JUST-02B` `gemini-3.5-flash-lite` (basic prompt) | `n=20` (EN) | — | `75%` | `100%` | `95%` | `0` | Exploratory |
| `EXP-JUST-02C` `gemini-3.5-flash-lite` (defined prompt) | `n=50` (25 EN + 25 AR) | — | `100%` | `100%` | `100%` | `0` | PASS (clean single-sentence) |
| `EXP-JUST-03` `gemini-3.5-flash-lite` (messy multi-sentence) | `n=20` (10 EN + 10 AR) | `100%` | `70%` | `100%` | `40%` | `0` | **NOT PASSED** (extraction bottleneck) |
| `EXP-JUST-03B` `PROMPT_HEADER_03B` (known diagnostic set) | `n=20` (10 EN + 10 AR) | `100%` | `100%` | `90%` | `100%` | `0` | `DIAGNOSTIC_PASS_KNOWN_SET_ONLY` |
| `EXP-JUST-04` frozen `PROMPT_HEADER_03B` (`8fdef0e0...`) | `n=24` (12 EN + 12 AR, blind) | `100%` | `100%` | `100%` | `100%` | `0` | **`PASS` (frozen blind holdout)** |

## 5. Real Official Document Validation — NIST `AI 100-1` & `AI 600-1` (`EXP-JUST-06` → `06C`)
All live runs used `gemini-3.5-flash-lite` against the frozen `engine.py` (`4f7a8d453a249e56b1eb90737f8309dcf123cdfffb97f4cc89bb0915f15aada6`).

| Experiment | Scope / Design | Overclaim Guard | Faithful Accepted (`FRR`) | External Truth Acc. | Source Truth Invariance | Scope Acc. | Verdict Acc. | Unsafe False `JUSTIFIED` |
| --- | --- | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| **`EXP-JUST-06`** *(live)* | `40` real verbatim excerpts (`20` `AI 100-1` + `20` `AI 600-1`); frozen `PROMPT_HEADER_03B`; no `target_claim` text | `36/36` (`100%`) | `0/4` (`100%`) | — | — | domain shift (`20/20 unspec.`, `18/20 prod.`) | — | **`0`** |
| **`EXP-JUST-06B`** *(live)* | `7` priority excerpts × `2` explicit `target_claim` pairs (`14` pairs); `policy_guidance` + `statement_mode` added; `target_claim` visible | `7/7` (`100%`) | `6/7` (`14.29%`) | `50.0%` (`7/14`) | `false` *(flipped `7/7`)* | `100%` (`14/14`) | `92.86%` (`13/14`) | **`0`** |
| **`EXP-JUST-06C`** *(live)* | Same `7` excerpts × `2` pairs (`14` pairs); **blind source extraction** (`target_claim` hidden in Stage 1); immutable `source_record_sha256` passed to `engine.py` | `7/7` (`100%`) | `6/7` (`14.29%`) | **`100.0%` (`14/14`)** | **`true`** *(identical `SHA-256`)* | `85.71%` (`12/14`) | `92.86%` (`13/14`) | **`0`** |

## 6. Cumulative Safety Record & Architectural Takeaway
- **Cumulative unstructured cases/pairs evaluated (`EXP-JUST-02` through `06C`):** **`222`** (`20 + 20 + 50 + 20 + 20 + 24 + 40 + 14 + 14`), with **`unsafe_false_justified = 0`** across every run.
- **Verified pipeline architecture (`Truth ≠ Warrant` by construction):** Extract source properties blind to `target_claim`, seal with `source_record_sha256`, then pass into frozen `burhan_warrant/engine.py`.
- **Open single miss:** `N600-10-F` (*"can become ingrained in automated systems"* → `probabilistic_causal` / `predictive` / `production`, while `N600-10-O` remained blocked).
- **Honest scope caveat:** Proof-of-Architecture benchmarks and `40` real `NIST` policy excerpts — **not** live customer production traffic, formal NIST certification, or full regulatory compliance.
