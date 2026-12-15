# SENTIENCE / Thespis / Ghost — Head-to-Head Protocol

Status: protocol and measurement-surface audit only. No adapters or comparative runs
have been created by this document.

## 1. Product boundary

- **SENTIENCE NPCBrain** owns a local NPC decision path and emits `NPCCommand`.
  Do not substitute the separate Universal Agent Brain / host-supplied model path.
- **Thespis** owns a code-based utility decision and records `Decision`; its model
  gateway is optional and can be disabled. The offline fallback is part of its design.
- **Ghost / GhoCentric CMI** owns deterministic state and epistemic updates. Its
  v1.12 action protocol can select from host-supplied legal actions and scores, but
  it does not discover actions, generate the scores, infer intent, or execute behavior.
  Therefore its action-protocol replay is not evidence of a native NPC cognition policy.

## 2. Neutral scenario contract

The evaluator owns the scenario definition and hidden objective truth. Each adapter
must map only fields the target engine actually supports. Missing semantics are
`out_of_scope`, never synthesized or silently defaulted.

| Scenario field | SENTIENCE mapping | Thespis mapping | Ghost / CMI mapping |
|---|---|---|---|
| Hidden objective truth | Evaluator environment only; never put it in `WorldObservation` | Game-owned ledger/world fact; never expose it to the NPC's belief view | Objective `fact` record; keep separate from actor belief |
| False report | `CellPerception.sign_claim` + `sign_source` | Typed `Claim` / ledger event, reported to the listener | `report` record with speaker, claim, confidence and provenance |
| Source identity | `sign_source` / `SourceTrust.source_id` | Evidence `source` and NPC `trust_in` key | Provenance / report speaker / evidence source |
| Source credibility | `SourceTrust.trust_score` | `NPC.trust_in[source]` (-5..5) | No equivalent epistemic per-source trust scalar verified; relationship trust is not a substitute |
| Belief and evidence | Belief store, pending claims and source evidence | `Belief.opinion/conf/status`, `Evidence.conf/source/against/origin` | Belief dimensions, confidence distributions, evidence IDs and provenance |
| Contradicting evidence | Direct observation of the claimed cell / source verification | First-hand or contrary testimony; `against` evidence and belief reconciliation | `observation` and `evidence` records with supports/contradicts |
| Drives / homeostasis / frontier | Native SENTIENCE features | Thespis drives and utility model differ | No direct common equivalent; out of scope |
| Candidate actions | Native NPC policy and `NPCCommand` | Native declared affordances and UtilityBrain decision | Host-supplied legal affordances and score table only |
| Chosen action | `NPCCommand.action/target` | `Decision.chosen/allowed/reason` | ActionRuntime selected candidate, conditional on host scores |

The neutral scenario deliberately excludes drives, energy/homeostasis, pathfinding,
dialogue wording and game-specific movement. These are not common semantic fields.

## 3. Measurement availability and exclusions

| Measure | SENTIENCE | Thespis | Ghost / CMI |
|---|---|---|---|
| Per-source numeric trust | Available | Available, different scale | Not established as an epistemic source-trust field |
| Claim confidence / belief evidence | Available | Available | Available, dimension-based rather than one scalar |
| State snapshot and restore | Available | Available | Available |
| Native decision record | Available | Available | Host-score action protocol only |
| Text replay | Out of scope | Out of scope | Out of scope |

**False Trust is excluded from the three-way score.** SENTIENCE's source trust,
Thespis's actor-to-actor trust scale and Ghost's provenance/report confidence are
different constructs. Do not compare them by converting their values or thresholds.

A shared behavioral outcome may be reported only if all three adapters can expose
the same proposition-level belief status without changing native engine state.
If that equivalence cannot be demonstrated, mark it out of scope.

## 4. Four report rows (12 cells)

The requested 12-cell scorecard is four measures by three systems:

1. **Liar behavior:** did the system's native belief/decision path accept or act on
   the false report before contradictory evidence, and did it correct after evidence?
   Report the belief outcome and action outcome separately.
2. **State replay:** after a fixed ordered event sequence, compare the complete
   canonical state snapshot. Also restore from a checkpoint and continue the same
   suffix; compare the resulting state.
3. **Decision replay:** with identical observations and candidate sets, compare the
   full ordered decision sequence (chosen action, target/candidate ID, and native
   reason/score record where exposed). Do not infer a decision for Ghost from its
   state alone. Its host-score action protocol can be tested separately with a
   frozen, identical score table and must be labelled protocol-level replay.
4. **Cross-platform parity:** run the same fixture and pinned versions on Linux
   x86_64, Linux ARM64 and Apple Silicon. Compare state and decision outputs
   separately. Preserve exact numeric values; normalize only explicitly declared
   environmental metadata such as wall-clock timestamps, never confidence values
   or floating-point outputs.

State replay and decision replay are different outcomes. Text replay is excluded
because the base experiment disables language-model narration.

## 5. Offline / no-LLM proof

Every adapter must satisfy both gates:

- **No model invocation:** instrument the engine's model gateway / provider boundary
  and assert the invocation count is zero. A missing API key is not evidence.
- **No network attempt:** execute the adapter in an isolated subprocess under
  `assert_no_network_calls()`. The guard blocks and records socket/DNS attempts;
  a gateway that catches the exception and falls back still fails the test.

The Python socket guard is not an OS sandbox and cannot stop arbitrary native
extensions or subprocesses that issue raw syscalls. Where available, CI should also
deny outbound egress at the runner/container level. Keep this benchmark isolated
from the repository's ordinary tests that intentionally use a local HTTP server.

## 6. Evidence boundary before comparison

- SENTIENCE PR #53 / workflow run #84 reports a successful 16-case native command
  parity matrix and matching native fingerprints across Linux x86_64, Linux ARM64
  and Apple Silicon with GCC/Clang comparisons. PR #53 remains open; this is scoped
  native fingerprint evidence, not universal bitwise parity for every Python,
  Unity, Godot or full NPCBrain execution path.
- The SENTIENCE main README explicitly says cross-platform bitwise determinism is
  not claimed universally.
- Thespis and Ghost have state/snapshot and deterministic core claims, but no
  equivalent three-platform head-to-head artifact is included in this protocol.
  Absence of that evidence is `not_verified`, not a failure.

No adapter should be written until its field map above has been reviewed against
the exact installed package/version and the adapter can return raw native records.
