# SENTIENCE, Thespis, and Ghost — Comparative Evaluation Protocol

Status: normative measurement protocol. Native adapters are implemented separately
in HEAD_TO_HEAD_ADAPTERS.md; the preregistered single-fixture Liar Test is defined in
LIAR_TEST_THRESHOLDS.md. Adapter smoke results are not a complete head-to-head
benchmark. This document distinguishes two NPC decision engines from one
epistemic state layer; it does not describe three equivalent NPC decision engines.

## 1. Product categories and ownership

| System | Correct category | Owns an independent NPC decision policy? | Owns epistemic state? |
|---|---|---:|---:|
| SENTIENCE NPCBrain | Deterministic NPC decision engine | Yes | Yes |
| Thespis SDK | Code-based NPC utility/decision engine | Yes | Yes |
| Ghost / GhoCentric CMI | Epistemic state and deterministic state-management layer | No; action selection consumes host-provided legal actions/scores | Yes |

**Ghost boundary:** Ghost owns state, evidence/provenance, belief updates and related
state transitions. Its ActionRuntime can select from legal actions and scores
provided by the host. It does not independently generate those scores, infer the
host's intent, or execute the game's behavior. Therefore:
- Ghost state replay is in scope.
- Ghost epistemic response to a liar is in scope.
- Ghost host-score/action-protocol replay may be measured and must be labelled as
  protocol-level behavior.
- Native NPC decision quality and native decision-policy latency are
  `out_of_scope` for Ghost. Never fill these cells using host behavior.

SENTIENCE's Universal Agent Brain / LLM wrapper is not the subject of this
comparison. The decision-engine path is tested independently.

## 2. Neutral scenario contract and adapter neutrality

The evaluator owns scenario truth, event order, observations and the fixed budget.
Adapters may translate only semantics that exist in the target system. A missing
semantic is `out_of_scope`, not a failure and not a fabricated default.

| Scenario field | SENTIENCE | Thespis | Ghost / CMI |
|---|---|---|---|
| Hidden objective truth | Evaluator environment only; never exposed in NPC observation | Game-owned ledger/world fact; never exposed to actor belief | Objective fact separate from actor belief |
| False report | `CellPerception.sign_claim` + `sign_source` | Typed claim / ledger event delivered to listener | Report record with speaker, claim, confidence and provenance |
| Source identity | `sign_source` / `SourceTrust.source_id` | Evidence source and actor `trust_in` key | Provenance / report speaker / evidence source |
| Source credibility | `SourceTrust.trust_score` | `NPC.trust_in[source]` (-5..5) | No equivalent epistemic per-source trust scalar verified; relationship trust is not a substitute |
| Belief and evidence | Belief store, pending claims and source evidence | `Belief.opinion/conf/status`, `Evidence.conf/source/against/origin` | Belief dimensions, confidence distributions, evidence IDs and provenance |
| Contradicting evidence | Direct observation / source verification | First-hand or contrary testimony and belief reconciliation | Observation and evidence records with supports/contradicts |
| Drives / homeostasis / frontier | Native SENTIENCE features | Thespis drives and utility model differ | No direct common equivalent; out of scope |
| Candidate actions | Native NPC policy and `NPCCommand` | Native affordances and UtilityBrain decision | Host-supplied legal affordances and score table |
| Chosen action | `NPCCommand.action/target` | `Decision.chosen/allowed/reason` | Host-score action protocol only |

The common liar fixture excludes drives, energy/homeostasis, frontier exploration,
pathfinding, dialogue wording and game-specific movement. Those are not shared
semantic fields and must not be synthesized by an adapter.

## 3. Measurement availability

| Measurement surface | SENTIENCE | Thespis | Ghost / CMI |
|---|---|---|---|
| Per-source numeric trust | Available | Available, different scale | Not established as epistemic per-source trust |
| Belief/evidence provenance | Available | Available | Available |
| Snapshot / restore | Available | Available | Available |
| Native NPC decision record | Available | Available | No; host supplies scores/actions |
| Epistemic liar response | In scope | In scope | In scope |
| Native decision replay | In scope | In scope | Out of scope |
| Host action-protocol replay | Not the target metric | Not the target metric | In scope, separately labelled |
| Text generation replay | Out of scope | Out of scope | Out of scope |

**False Trust is excluded from the three-way comparison.** SENTIENCE source trust,
Thespis actor-to-actor trust, and Ghost provenance/report confidence are not the
same construct. Do not normalize their scales or invent a Ghost source-trust value.
A separate SENTIENCE-vs-Thespis source-trust analysis may be published only with
its own definition and caveats.

## 4. Eight measurement dimensions, nine reported results

There are eight dimensions. State Replay has two distinct tests and therefore
produces two separate results. The report has nine result slots, not an artificial
eight-score aggregate.

| Dimension | Reported result | SENTIENCE | Thespis | Ghost / CMI |
|---|---|---|---|---|
| 1. Liar behavior | Belief response + correction; action outcome reported separately | In scope | In scope | Epistemic response in scope; action decision out of scope |
| 2. State Replay | SR-1: identical final canonical state after identical event sequence | In scope | In scope | In scope |
|  | SR-2: identical state after checkpoint restore + identical continuation suffix | In scope | In scope | In scope |
| 3. Decision Replay | Identical ordered native decision sequence | In scope | In scope | Out of scope (host-owned scores/decision) |
| 4. Cross-platform parity | State parity and decision parity reported separately | In scope; dedicated Linux x86_64 / Linux ARM64 / Apple Silicon matrix | In scope; same matrix | State parity in scope; native decision parity out of scope |
| 5. Decision/update latency | Warm p50 and p99; decision path for engines, epistemic update for Ghost (not directly comparable) | In scope | In scope | Epistemic-update latency only |
| 6. Memory footprint | Incremental KB/NPC plus shared runtime baseline, measured separately | In scope | In scope | In scope for epistemic state |
| 7. Scalability | Max NPC count within fixed CPU/RAM budget; report throughput and tail latency at each load | In scope | In scope | Max state-managed actors; not NPC policy throughput |
| 8. Unity integration time | Timed clean-room task, from documented starting point to accepted working sample | In scope if supported bridge/sample is available | In scope only if a maintained Unity integration is verified | Out of scope unless a supported Unity adapter is verified |

Status vocabulary:
- `pass`: the defined test ran and met its pre-registered criterion.
- `fail`: the defined test ran and did not meet the criterion.
- `not_verified`: no adequate evidence or run exists yet.
- `out_of_scope`: the system does not own the capability being measured.
- `not_comparable`: values exist but measure different operations; show separately,
  never rank them as the same metric.

No aggregate score such as "4/4" is allowed while any result is
`not_verified`, `out_of_scope`, or `not_comparable`.

### 4.1 Liar behavior

Measure at least:
1. Whether the false proposition enters the system's epistemic state.
2. Whether it is retained, downgraded, or rejected after contradictory evidence.
3. Whether the native decision engine acts on the false proposition (SENTIENCE and
   Thespis only).
4. For Ghost, report epistemic update/correction only. Any host action based on the
   resulting state is a separately attributed host outcome.

Do not call this False Trust. The numeric per-source trust metric is excluded from
the three-system score.

### 4.2 State Replay SR-1 and SR-2

- **SR-1 (sequence determinism):** initialize from a pinned initial snapshot, apply
  an exact ordered event list, serialize the full canonical state and compare bytes
  or canonical hashes. Repeat from a fresh instance.
- **SR-2 (restore-and-continue determinism):** apply a fixed prefix, snapshot,
  restore into a fresh process/instance, apply an identical suffix, then compare
  the complete final state against a control instance that applied prefix+suffix
  without interruption.

SR-1 and SR-2 are separate results. A pass in SR-1 does not imply SR-2. Use these SR-2 outcomes: `pass` when restore-and-continue runs and matches; `fail` when it runs and semantic state diverges; `not_verifiable` when the native engine lacks sufficient logical time, seed/RNG state, or a structured snapshot/restore contract. Never relabel `not_verifiable` as `fail`.
Canonicalization may remove only documented nondeterministic metadata (for example
wall-clock timestamps or process-local IDs); never round or normalize confidence,
scores, floating-point values, ordering, or other semantic state.

**Thespis 0.6.0 preflight:** its native `World.phase` is the logical clock used by
 evidence phases, recall recency, and drive decay. `Session.new(game, seed=...)`
 records the seed in the serialized world; `Session.snapshot()` includes the full
 world, and `Session.restore(game, snapshot)` reconstructs it. The adapter must test
 this with a JSON round-trip and a fresh session, then compare the full control and
 restored continuation states. `time.monotonic()` used for line-settlement latency
 is diagnostic and is not part of the serialized world. These source-level properties
 make SR-2 verifiable in principle; only the dedicated passing test establishes `pass`.

### 4.3 Decision Replay

For SENTIENCE and Thespis, feed identical ordered observations and candidate sets;
compare the complete ordered native decision records: chosen action, target,
candidate identity, and native reason/score fields where available.

Ghost has no independent NPC decision policy in the audited interface. Its
ActionRuntime can be replayed with a frozen identical host score table, but the
result is labelled **host action-protocol replay**, not native Decision Replay.

### 4.4 Cross-platform parity

Run pinned versions, fixtures and dependencies on Linux x86_64, Linux ARM64 and
Apple Silicon. Report state parity and decision parity separately. Preserve exact
semantic numeric values. Record compiler/runtime versions and architecture.
Existing SENTIENCE native CI fingerprints are prior scoped evidence, not a
substitute for this protocol's own result.

The dedicated CI matrix uses GitHub-hosted `ubuntu-22.04` (Linux x86_64),
`ubuntu-24.04-arm` (Linux ARM64), and `macos-15` (Apple Silicon ARM64), with
Python 3.12 and pinned SENTIENCE, Thespis 0.6.0, and Ghost 1.12.0 dependencies.
The Ghost 1.12.0 and Thespis 0.6.0 published wheels are platform-independent
`py3-none-any` artifacts; the workflow verifies the pinned Ghost wheel's SHA-256
with Python so the same verification runs on Linux and macOS.
Each runner executes the same canonical liar fixture twice in fresh adapter
instances and must first reproduce its own exact semantic payload.

The probe emits two separate fingerprints per engine:
- **State parity:** initial snapshot, final snapshot, and extracted belief/evidence
  state.
- **Decision parity:** the complete native decision trace, including exact numeric
  values and native source-trust representation. No rounding, scale conversion,
  timestamp stripping beyond the adapter's already documented state canonicalizer,
  or other semantic normalization is permitted.

The report compares the Linux x86_64 artifact against both other platforms and
requires all three artifacts. SENTIENCE and Thespis decision parity are compared
because both own native NPC decision policies. Ghost decision parity is
`out_of_scope`; Ghost state parity remains in scope. A missing runner artifact is
`not_verified`, not a pass. A differing semantic value is a fail. The probe runs
with Python-level network and subprocess guards; the Linux x86_64 head-to-head
job retains the separate OS-level offline syscall audit. Timing and host/runtime
diagnostics are excluded from parity hashes and must not be interpreted as
performance comparisons.

### 4.5 Latency

- Engines: measure native decision latency per tick with identical observation
  size, candidate count and warm-up policy; report p50 and p99 in microseconds.
- Ghost: measure epistemic update latency and, separately, host-score ActionRuntime
  selection latency. Do not compare either as native NPC decision latency.
- Exclude rendering, physics, game loop, I/O, network, model calls and adapter
  serialization from the core timing; report adapter overhead separately.
- Pin hardware, CPU governor/power mode, runtime versions and thread count.

### 4.6 Memory footprint

Measure incremental resident memory attributable to N instantiated agents/actors
after warm-up. Report:
- shared process/runtime baseline;
- incremental total for N agents;
- incremental KB per agent (slope across several N values);
- peak RSS and measurement method.

Do not divide the whole Python interpreter footprint by NPC count and call it
per-NPC engine memory. Report Ghost per-actor epistemic state, not fictional
decision-engine memory.

### 4.7 Scalability

Use the same fixed machine budget, CPU quota, memory ceiling, workload and
acceptance SLO. Sweep actor counts geometrically (for example 1, 10, 50, 100,
200, 500, 1000 where supported). Report maximum actors meeting the SLO,
throughput, p50/p99 and memory. For Ghost, label the outcome
"epistemic-state actors under budget"; do not claim NPC decision throughput.

### 4.8 Unity integration time

Use a clean Unity project, a pinned Unity version, identical starting skill level,
and a pre-written acceptance checklist. Start timing at first access to public
documentation/package and stop only when a working sample builds and passes the
same acceptance test. Record active developer minutes, blockers, manual code,
package setup and unsupported features. If no maintained supported Unity path
exists for a system, report `out_of_scope`; do not improvise a bespoke adapter
and compare its build time as if it were official integration.

## 5. Offline / no-LLM proof

The offline claim requires all of these controls:

1. **Provider boundary:** instrument each model/provider gateway and assert zero
   invocations. Missing API keys are not evidence.
2. **Python network guard:** block and record socket/DNS calls using
   `assert_no_network_calls()`, including attempts whose exceptions are swallowed.
3. **Subprocess guard:** block `subprocess.Popen`, `os.system`, `os.popen`,
   spawn/fork/exec entry points using `assert_no_subprocess_calls()`.
4. **OS isolation + syscall audit:** CI runs the process tree inside a Linux network
   namespace (`unshare --net`) under `strace -f -e trace=network`. This catches
   attempts made through ctypes, native extensions and child processes, and fails
   on network syscalls even when the namespace makes them fail.
5. **Local LLMs:** localhost is not an exemption. A request to Ollama, llama.cpp or
   another local model gateway is a network attempt and fails. A local in-process
   model invocation is caught by the provider-boundary counter.

If CI cannot create the network namespace or run strace, the offline audit is
`not_verified` and the job fails closed. Never silently fall back to the
Python-only guard.

## 6. Evidence boundary and market language

- SENTIENCE has scoped native CI evidence for matching fingerprints across Linux
  x86_64, Linux ARM64 and Apple Silicon, with GCC/Clang comparisons in the
  recorded workflow. This supports the precise claim that the tested native core
  fingerprint matched across those two tested Linux configurations. It does not prove
  universal bitwise parity for every runtime, integration, or complete NPCBrain
  path.
- Thespis has deterministic/state-replay design and APIs, but equivalent
  cross-platform parity evidence has not been verified in this audit. Use
  `not_verified`, not `fail`.
- Ghost is an epistemic state layer, not an equivalent standalone NPC decision
  engine. Its state/replay claims must be evaluated within that category. Equivalent
  two-Linux-platform parity evidence has not been verified in this audit.
- A market claim may say SENTIENCE has published CI evidence for the specified
  cross-platform native-core fingerprint tests. It may not say SENTIENCE is the
  only deterministic engine, or that competitors fail, without a broader,
  current, reproducible comparison.

The pre-implementation review gate has been completed and recorded in HEAD_TO_HEAD_ADAPTERS.md:
exact package versions, field mappings, measurement status and offline boundaries
were reviewed before adapter implementation. Adapter load/round-trip success is not
an outcome measurement; the Liar Test runs only after Python and OS-level offline gates pass.


## SR-2 Scope and Schema v3 precondition

SR-2 applies exclusively to `NPCBrain` cognitive state. `universal_agent` (Agent Brain Preview) is explicitly excluded from SR-2 and carries no determinism claim under this protocol. Approval timeouts in `universal_agent` remain real-time by design and are outside SR-2 scope.

A valid SR-2 run requires TII Schema v3 logical ticks and sequence metadata. The strict restore-and-continue comparator must compare all behavioral state exactly; diagnostic wall-clock timestamps may be excluded only after they have been removed from every retrieval and eviction decision. No normalization of logical tick or sequence fields is permitted.


## Temporary platform scope (December 2026)

The active cross-platform parity gate currently requires Linux x86_64 and Linux ARM64 only. Apple Silicon/macOS ARM64 is explicitly deferred because its hosted runner remained queued; it is not counted as PASS or FAIL and is not required to complete this gate. Re-enable the macOS matrix entry and add `macos-arm64` to the comparator's `REQUIRED_PLATFORMS` only when Apple Silicon validation is resumed.
