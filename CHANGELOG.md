- Refine calibration aggregates to group death energy by forensic class and measure remaining uncollected known-cache count plus Manhattan distance at death; distinguish this from the controller's safe-path distance, which may be unavailable.

- Extend the unchanged 60-seed NPC trace replay to measure first-seen cache discovery intervals, unique newly revealed cells per step, gross energy expenditure, and death-time cache statistics across all episodes; retain detailed JSONL only for failures plus one successful control. No decision logic or benchmark fixture changes.

## Unreleased — Survival-Bet Protocol
- Replace the no-cache energy ratchet with a strategy-based reserve: reachable-cache hard reserve, five-unit exploration reserve, and one-unit bounded GAMBLE reserve.
- Add deterministic top-five frontier scoring and three-move commitment when no known cache or win route is feasible at low energy.
- Add cache/win/blocked/exhausted gamble exits and a final anti-freeze command-boundary fallback that only selects legal non-hazard moves.
- Extend per-tick traces with gamble mode, reserve, burst, frontier score, wait streak, anti-freeze trigger, and exit reason.
- Preserve the unchanged hardest benchmark, seed set, node budget, hazard-cost thresholds, Safety Gate, Goal Commitment, and native/Unity bridge. Acceptance remains pending.

## Unreleased — NPC goal commitment and hysteresis
- Persist the active NPC subgoal and select a replacement only on goal completion, invalidation, explicit world-state events, newly observed goals, or the defined low-energy cache emergency.
- Add category-priority hysteresis, a four-step same-category improvement requirement, and a 30-step lock after three goal switches within 20 steps.
- Version observed map changes and bind cached paths to both destination and map version; reuse a valid committed path until a replanning event.
- Extend decision traces with active-goal, switch-rejection, thrash-lock, map-version, path-reuse, and plan-length diagnostics.
- Add deterministic regression tests for goal commitment, hysteresis, thrash lock, and map-version invalidation. Benchmark acceptance remains pending.

## Unreleased — Unified NPC hazard safety gate
- Register directly observed hazards before planning and retain confirmed hazard locations for the episode, including damage feedback under fog.
- Enforce one final command-boundary safety gate across planned, cached, fallback, escape, and exploration movement.
- Redirect away from known hazards where a legal non-hazard move exists; restrict blind moves adjacent to known hazards.
- Add an auditable forced-crossing exception requiring no non-hazard legal neighbor, sufficient post-crossing energy reserve, and strict progress toward a goal, key, or door.
- Extend per-tick decision JSONL diagnostics and add safety-gate regression tests.
- Add a separate diagnostic runner that preserves traces for three failing seeds and one successful seed without changing the benchmark itself. Benchmark acceptance remains pending.

## Unreleased — Hardest NPC benchmark resilience fixes
- Align the NPC learned hazard cost with the benchmark's 15-point hazard damage.
- Invalidate blocked paths immediately, blacklist the failed next cell for five steps, and force replanning after blocks or observed map-boundary changes.
- Prefer a known door after key acquisition when the goal remains hidden.
- Add focused policy tests and a reproducible 60-seed headless benchmark with paired exact sign-test output.

## Unreleased — Consolidated humanoid simulation CI coverage
- Run the daily-life simulation regression suite whenever its test module is present, including the consolidated ground-robot PR.
- Run the optional MuJoCo physics suite on Python 3.12 whenever its test module is present, rather than relying on a historical PR number.

## Unreleased — Optional 3-D humanoid physics sandbox
- Add an optional MuJoCo-backed 3-D articulated-body scene with gravity, floor contact geometry, and a bounded fixed-step simulation API.
- Keep MuJoCo outside the dependency-free core through a dedicated `physics3d` extra; add finite-state, contact, bounded-step, and same-build replay checks.
- Explicitly scope validation to a simplified offline rigid-body sandbox; do not claim walking autonomy, calibrated biomechanics, hardware support, or human-robot safety.

## Unreleased — Humanoid Daily-Life Simulation v1
- Add an offline multi-room household task simulator with a 16-landmark humanoid kinematic proxy, moving simulated people, furniture, object pickup/place, and deterministic daily schedules.
- Add fail-closed host checks for stale perception, energy reserve, balance margin, room boundaries, furniture clearance, and human personal space.
- Add task lifecycle, replay digest, path/time metrics, and regression coverage.
- Explicitly classify the model as a 2-D task/kinematic proxy, not a validated 3-D humanoid physics model or real-world safety demonstration.

## Unreleased — Continuous Ground Robot Simulation v1
- Add a deterministic fixed-step 2-D differential-drive host simulator with bounded wheel dynamics, circular footprint collision checks, moving obstacles, and ray-cast LiDAR.
- Add explicit host safety gates for stale sensor frames, degraded LiDAR coverage, near obstacles, and battery reserve; expose observations through the Universal Embodied Adapter.
- Add stable state digests, deterministic replay, and long-run regression coverage.
- Explicitly classify the model as a simplified software simulator, not validated physical dynamics, real-world navigation, or safety certification.

## Unreleased — Universal Embodied Adapter v1
- Add a transport-neutral, bounded Observe/Decide/Feedback contract for simulated embodied agents; keep host validation and all actuation outside SENTIENCE.
- Add lifecycle, sequence, immediate stale-decision invalidation, immutable-payload, bounded-feedback, and payload-validation regression tests plus the adapter contract document.
- Add a deterministic offline grid-world host simulator with strict intent validation, obstacle/bounds rejection, replayable traces, and CI coverage.

## Unreleased — Bounded NPC semantic fact history
- Preserve prior evidence and source provenance when stronger observations replace a different value or corroborate the same value; distinguish corroborating history from superseded claims, and record successor source and step for superseded claims.
- Bound retained superseded history per entity/predicate while preserving the existing deterministic authority ordering and abstention on equal-authority independent conflicts.
- Add Unity EditMode regression coverage plus a standalone .NET harness that compiles and exercises the production C# store in CI; keep the native C ABI and Agent Brain memory lifecycle unchanged.

## Unreleased — Explicit bilingual fact-correction patterns
- Recognize additional subject-bound Arabic and English corrections for the existing pet-name fact lifecycle, including negated-old-value/replacement forms and explicit correct-name forms.
- Reject bare, subject-ambiguous correction phrases rather than silently changing the canonical value.
- Add regressions proving corrected values supersede prior evidence while preserving the prior value in history.

## Unreleased — Optional local multilingual embeddings for SENTIENCE chat
- Wire an optional sentence-transformers embedding callback into the local chat app using an existing local model directory.
- Load the encoder lazily with local-only resolution; never download model weights or require the optional package for the default lexical path.
- Preserve lexical fallback and diagnostics when the local model directory, package, or encoder is unavailable; add focused configuration and lazy-loading tests.

## Unreleased — Semantic claim-evidence verdicts and evaluation draft
- Add a strict four-verdict semantic relation contract (SUPPORTS, CONTRADICTS, UNRELATED, INSUFFICIENT) behind the existing claim-level evidence gate.
- Permit accepted only for SUPPORTS after AL-MIZAN metadata checks; reject CONTRADICTS/UNRELATED, return uncertain for INSUFFICIENT, and fail closed on missing or invalid checker output.
- Add an optional OpenAI-compatible LLM semantic-checker adapter that treats quotes as untrusted data and does not claim source authenticity or objective truth verification.
- Add a balanced 100-case bilingual evaluation draft (25 per verdict), structural regression tests, a runner gated on independent human review, and a review protocol; labels are pending and are not benchmark results.

## Unreleased — Explicit capability limit for claim verification
- Return `capability_limited` rather than `accepted` when evidence passes metadata checks but no semantic entailment checker is available.
- Add a regression case for a lexically similar quote that does not support the claim.
- Document that metadata acceptance is not semantic or factual verification.

## Unreleased — Claim verification MVP
- Add a fail-closed `verify(claim, evidence)` API that rejects claims without current, independently host-verified evidence bound to the exact claim.
- Preserve AL-MIZAN's existing evidence assessment API; add focused tests for missing/mismatched, unverified, superseded, low-confidence, and conflicting evidence.
- Document the trust boundary: the gate does not independently retrieve sources, prove authenticity, or establish objective truth.

## Unreleased — SENTIENCE for GPT local prototype
- Add a local-only chat UI that wraps an OpenAI-compatible language model with the existing UniversalAgentBrain and persistent TII memory.
- Add server-side provider selection for OpenRouter, Gemini's OpenAI-compatible endpoint, OpenAI, and a generic compatible endpoint; credentials remain in process environment and are never shipped to the browser.
- Isolate persisted memory by random browser session ID, expose memory-retrieval diagnostics, disable agent tools in the first prototype, and bind the HTTP server to localhost only.
- Add provider configuration tests, a four-case live acceptance harness, and a PR-specific OpenRouter acceptance gate for acknowledgement, restart persistence, session isolation, and Arabic-to-English recall.

## Unreleased — Isolated Godot GDExtension CI
- Move Godot GDExtension builds into a dedicated workflow scheduled weekly and manually dispatchable, with pull-request runs limited to Godot/native-core changes.
- Give the Godot build step a 30-minute timeout and serialize CMake compilation to reduce runner memory pressure; keep native-core and Unity checks in the regular cross-platform workflow.

## Unreleased — Canonical fact authority and versioned TII evidence
- Make FactLifecycle the sole authority for current fact values; retain each accepted version as a distinct TII evidence node.
- Mark superseded evidence nodes with successor IDs while preserving their original values and provenance; exclude historical fact nodes from current recall by exact evidence-node identity.
- Bind canonical recall candidate IDs to their exact TII evidence-node IDs so AL-MIZAN can resolve provenance and evaluate the supporting evidence.
- Add reverse-correction, old-node preservation, and latest-value-only recall regression tests.

## Unreleased — Conservative Agent Brain fact lifecycle
- Add provenance-aware storage for explicit user-authored cat-name facts, including confidence, timestamps, correction type, and superseded-value history.
- Integrate conservative Arabic/English extraction before memory recall; contrast/negation is not treated as a correction, and model output is never promoted to user facts.
- Add focused tests for Arabic negation, explicit corrections, conflicting assertions, persistence, recall, and instance isolation.
- Scope this initial implementation to a narrow pet-name fact key; no embedding or general semantic-retrieval capability is claimed.

## Unreleased — Windows and macOS native builds
- Add a CMake build for the native core (`sentience/core/native/CMakeLists.txt`) producing `sentience_core.dll` (Windows, static MSVC runtime), `libsentience_core.dylib` (macOS, universal arm64 + x86_64) and `libsentience_core.so` (Linux), exporting only the 19 C ABI functions. The Makefile stays the Linux/GCC path for `make test`.
- Make the C ABI consumer test portable to Windows (Win32 threads in place of pthreads) and include `<functional>`/`<cstdlib>` explicitly in the core for MSVC and libc++.
- Add the `Native core cross-platform builds` workflow: builds and tests the core on Ubuntu, Windows and macOS (C consumer test plus Python ctypes tests against each build), assembles a Unity package tarball with all three CI-built libraries, and builds the Godot GDExtension on each platform.
- Add `.meta` files for every Unity package asset, per-platform PluginImporter settings for the Linux, Windows and macOS libraries, and `scripts/unity_package.py` to check metas and assemble the package. Without metas Unity ignores package files installed from a git URL or tarball.
- Godot GDExtension: fix the initializer signatures and missing `GDE_EXPORT` include so it compiles against godot-cpp 4.3, default the platform suffix to the host, add macOS entries to `sentience_native.gdextension`, and keep Visual Studio/Xcode builds out of per-config subfolders.
- Add `httpx` and `scipy` to the `dev` extra so `pip install -e ".[dev]"` (used by the release workflow) runs the full test suite.
- Still open (not code changes): the proprietary core remains public in this repository and its history, and the rights/provenance audit (including the committed Linux binary) is unresolved.

## Unreleased — Enterprise evaluation packaging and rights audit
- Add a preliminary IP/license inventory with explicit ownership, binary-provenance, dependency, historical-distribution, and legal-review release blockers.
- Remove superseded archive pages, the transient audit log, and the obsolete draft commercial-license file from the working tree while preserving Git history; exclude historical/generated result artifacts from release packaging.
- Record that the private-core/public-SDK split remains a release blocker because proprietary source is still present in the public repository and its history.
- Add a five-minute local evaluator covering deception filtering, TII temporal history, and decision/execution audit records.
- Add `make release-eval` to compile the native C++17 library and create a manifest-backed public evaluation bundle; explicitly classify the bundle as Python-source evaluation material, not a binary-only commercial SDK.

## Unreleased — Full-world adversarial NPC scenario gate
- Add a deterministic mutable-world integration simulation covering conflicting witnesses, direct evidence correction, resource/cache priority, costly hazards, and a mid-episode navigation blockage.
- Run four fixed seeds and require goal completion, cache collection, zero hazard damage/collisions, resolved claims, and reproducible semantic traces.
- Explicitly scope the result to the Python NPCBrain and synthetic grid-world harness; it is not Unity runtime evidence or a commercial competitor benchmark.

## Unreleased — Maximum adversarial evidence stress gate
- Add deterministic 20,000-operation hostile evidence fuzzing with per-operation boundedness and trust invariants.
- Add duplicate-claim flooding, 4,096-claim eviction/expiry, exact replay, and 2,000-cell update-budget stress regressions.
- Add 32 interleaved NPCBrain instances × 256 ticks (8,192 total steps) to stress per-agent isolation under false reports, direct corrections, and blocked-motion pressure.
- Scope the gate to deterministic cognitive-core stress; do not present it as full game-level or competitor superiority evidence.

## Unreleased — TII Schema v3 logical time
- Replace wall-clock-dependent TII memory eviction and Agent Brain retrieval decay with persisted logical tick and sequence metadata.
- Require an explicit positive `ticks_per_game_day` for TIIEngine and NPCBrain; advance the NPC clock exactly once per `step()` or `step_cached_fast()` call.
- Introduce TII `schema_version=3` and NPCBrain `state_version=3`; reject v1/v2 snapshots rather than silently converting incompatible Unix timestamps.
- Keep Agent Brain Preview outside SR-2, with a documented 86400-ticks-per-game-day default and real-time approval timeouts.

## Unreleased — SENTIENCE SR-2 checkpoint continuation gate
- Add a SENTIENCE-only test for JSON checkpoint restoration into a fresh NPCBrain followed by an identical continuation suffix; compare serialized cognitive state and runtime subsystems without normalizing behavioral fields.
- Keep Thespis and Ghost SR-2 blocked until SENTIENCE passes this gate.

## Unreleased — Comparative benchmark guard positive validation\n- Add a live loopback mock-Ollama/httpx positive test proving Python network guard rejection; extend strace auditing to openat and execve, rejecting common model-weight files and child execs.\n\n## Unreleased\n- Hardened comparative benchmark offline isolation against localhost listeners, raw network syscalls, and local model runtimes; added mandatory model-call assertions and pre-registered liar-behavior criteria.\n\n## Unreleased — Head-to-head scope and offline audit hardening
- Reclassify Ghost / GhoCentric CMI as an epistemic state layer, not a standalone NPC decision engine; host-score action selection is reported only as protocol-level replay.
- Expand the comparison to eight measurement dimensions, with State Replay split into SR-1 sequence replay and SR-2 restore-and-continue, yielding nine separately reported results.
- Add latency, memory footprint, scalability, and Unity integration-time definitions with explicit non-comparable and out-of-scope handling.
- Extend offline guards to block subprocess creation and process replacement APIs; run CI under a Linux network namespace with strace auditing and a ctypes/libc syscall-detection self-test.
- Keep competitor adapters and head-to-head experiments out of scope until the protocol and CI foundation are validated.

## Unreleased — Three-engine head-to-head foundation
- Document a neutral field mapping and measurement-availability audit for SENTIENCE, Thespis, and GhoCentric CMI; explicitly mark non-equivalent fields out of scope.
- Define separate Liar-behavior, state-replay, decision-replay, and cross-platform-parity report rows, with Ghost host-score action replay labelled separately from native NPC decision quality.
- Add a fail-closed Python socket/DNS guard and regression tests so swallowed network exceptions still fail an offline benchmark.

## Unreleased — Agent Brain focused validation

- Make the default `make test` target run the Agent Brain-focused suite only.
- Preserve the full legacy Python and native/NPC validation behind the explicit `make test-npc-all` target.
- Remove NPC/game-scale and head-to-head adapter checks from the default Agent Brain CI path; retain package build and release-install checks.

## Unreleased — NPC resource viability kernel
- Add bounded safe-distance search over known terrain, treating unknown cells as one energy unit and known hazards, walls, pits, closed doors, and closed gates as impassable.
- Apply resource-aware win, key-door-goal sequence, reachable-cache, and frontier-exploration selection at goal-selection events.
- Revalidate committed goals every five ticks and invalidate commitments when energy or newly observed map state makes them infeasible, bypassing the goal-thrash lock only for viability loss.
- Apply feasibility checks to escape and fallback exploration targets; add per-tick strategy, distance, reserve, feasibility, and rejection diagnostics.
- Add deterministic regression coverage for safe distance, distant cache rejection, reachable-cache priority, win-first selection, and viability-loss recovery. Benchmark acceptance remains pending.
