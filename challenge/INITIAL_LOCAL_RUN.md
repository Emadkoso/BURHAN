# BURHAN Grand Challenge — Initial Local Run

**Local execution completed — independent blind evaluation not run.**

This is the first reproducible local run of Grand Challenge protocol v1. It is an owner-controlled synthetic/software-contract evaluation, **not** the independent blind evaluation.

## Run identity

- Candidate commit: `784048d2048205fb498dc46995bda71af4375ad7`
- Workflow: [BURHAN Grand Challenge run #4](https://github.com/Emadkoso/BURHAN/actions/runs/50549982724)
- Artifact ID: `17334931488`
- Artifact SHA-256: `b439f4aae69bd842a7a2d066796a7e130fc51a185c6cc65ba740636bdd60a460`
- Runtime: Python 3.12.16, Ubuntu 22.04 runner
- Provider credentials/network model calls: none
- Result: all six local tracks completed successfully; independent blind evaluation remains `NOT_RUN`.

## Track results

### 1. NPC decision benchmark

- 3,360 episodes: 12 experiments × 40 seeds × 7 systems.
- Goal completion:
  - BURHAN NPC Brain: 480/480.
  - A* belief-only: 479/480.
  - A* oracle: 480/480 (full-map upper bound; not a fair information-parity baseline).
  - Behavior Tree: 325/480.
  - FSM: 352/480.
  - Reactive: 48/480.
  - Random: 9/480.
- BURHAN and A* belief-only had identical goal-completion rates in 11 of 12 experiments. The only difference was energy starvation (100% vs 97.5%); paired bootstrap (p=0.3637), Wilcoxon (p=0.76037), Holm-adjusted (p=1.0). This run does **not** establish statistically significant overall superiority over A* belief-only.
- Contradiction/liar diagnostics: precision 27.50%, recall 13.75%, F1 18.33%, false-trust rate 0.00%. The weak precision/recall are a negative finding and must remain visible; this track did not define a deception-accuracy acceptance gate.
- 200-NPC synthetic scale probe: 20 ticks, p50 0.1183 ms, p99 0.1595 ms, 0.8013 s total, 40.195 KB average memory/NPC. The harness's reported 24.96 value is not a Unity/game FPS measurement or a platform capacity guarantee.

### 2. Agent Brain deterministic runtime contracts

- 1,000 paired task IDs across memory, planning, tool execution, and evidence; 2,000 condition observations.
- Agent Brain: 1,000/1,000 (100%).
- Raw-model harness: 750/1,000 (75%).
- Memory stratum: Agent Brain 250/250 after persistence/restart; raw baseline 0/250 because it is deliberately given no prior context or durable memory.
- Planning, tool execution, and evidence: both conditions 250/250 in each stratum.
- The model is a transparent scripted test double. This validates runtime plumbing and persistence only; it does not measure LLM reasoning uplift.

### 3. Verified-feedback transfer

- 250 unique task instances across five domains, with three conditions (750 observations).
- Verified-feedback condition: 250/250.
- Transcript-only: 0/250.
- Raw model: 0/250.
- The benchmark harness supplies the verification decision and the scripted model is explicitly programmed to apply a retrieved lesson. This is evidence for the tested persistence/retrieval path, not autonomous learning or generalization by an LLM.

### 4. Truth Verifier synthetic conformance

- 1,500 synthetic cases; all three domains passed the predeclared point-estimate gates at confidence floor 0.75.
- Coverage point estimates: NPC 84.75%, Agent 86.00%, Robot 60.25%.
- Precision-on-decided point estimate: 100% in each domain; FPR point estimate: 0%.
- The stronger Wilson-bound gate did **not** pass for Robot coverage: its 95% lower bound was 55.38%, below the 60% target. NPC and Agent coverage lower bounds were 80.90% and 82.26%.
- The selected Week 6 point-estimate threshold was 0.65. This is a synthetic conformance result conditional on generated evidence, not independent real-world truth validation.

### 5. Adversarial fixture integrity

- 4 tests passed.
- These tests validate fixture generation and answer-key separation. They do not execute the adversarial cases against Truth Verifier and do not establish adversarial robustness.

### 6. Runtime/security regressions

- 118 focused tests passed across audit, Covenant, fact lifecycle, and Universal Agent Brain.
- This is regression evidence, not a penetration test, formal security verification, or certification.

## Interpretation

The run demonstrates that the existing local evaluators can be coordinated, executed without paid model calls, and archived with per-file SHA-256 hashes. It also exposes material limits: NPC deception precision/recall are weak; NPC navigation performance is close to the A* belief-only baseline with no statistically significant overall advantage in this run; Robot Truth Verifier coverage does not clear its Wilson lower-bound target; and Agent Brain/feedback results use scripted models.

**Grand Challenge status remains `INCOMPLETE_EXTERNAL_BLIND_REPLICATION_REQUIRED`.** No independent evaluator, sequestered holdout, pre-run cryptographic commitment, or independent replication has occurred. Do not advertise this local run as a blind test, universal benchmark win, production certification, or proof of general intelligence.
