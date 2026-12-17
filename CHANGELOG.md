## Unreleased — Semantic claim-evidence verdicts and evaluation draft
- Add a strict four-verdict semantic relation contract (SUPPORTS, CONTRADICTS, UNRELATED, INSUFFICIENT) behind the existing claim-level evidence gate.
- Permit accepted only for SUPPORTS after AL-MIZAN metadata checks; reject CONTRADICTS/UNRELATED, return uncertain for INSUFFICIENT, and fail closed on missing or invalid checker output.
- Add an optional OpenAI-compatible LLM semantic-checker adapter that treats quotes as untrusted data and does not claim source authenticity or objective truth verification.
- Add a balanced 100-case bilingual evaluation draft (25 per verdict), structural regression tests, and a human-review protocol; labels are pending independent review and are not benchmark results.

## Unreleased — Explicit capability limit for claim verification
- Return `capability_limited` rather than `accepted` when evidence passes metadata checks but no semantic entailment checker is available.
- Add a regression case for a lexically similar quote that does not support the claim.
- Document that metadata acceptance is not semantic or factual verification.

## Unreleased — Claim verification MVP
- Add a fail-closed `verify(claim, evidence)` API that rejects claims without current, independently host-verified evidence bound to the exact claim.
- Preserve AL-MIZAN's existing evidence assessment API; add focused tests for missing/mismatched, unverified, superseded, low-confidence, and conflicting evidence.
- Document the trust boundary: the gate does not independently retrieve sources, prove authenticity, or establish objective truth.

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

## Unreleased — Product truth and documentation unification
- Add a consolidated product and sales brief separating NPC Brain from the Universal Agent Brain preview.
- State evidence-backed claims, open PR boundaries, engine compatibility scope, performance limitations, commercial pilot positioning, and customer-facing answers.
- Align the documentation index, root README, project status, performance report, and known limitations with the current repository review without promoting unmerged PR work to released functionality.
- Add a pre-registered, reproducible NPC demo evaluation protocol with paired baseline comparisons, metrics, reporting rules, and a blank run sheet.

## Unreleased — TII per-agent persistence regression
- Add a 32-agent regression test that reloads all independent TII snapshots concurrently in one process, checks exact per-agent knowledge and working-memory boundaries across three restart cycles, and verifies the final durable snapshots.
- Document the persistence-isolation coverage in the changelog so the pull request satisfies the repository CI change-record requirement.

## Unreleased — Existing NPC NavMesh integration sample
- Add a Package Manager-importable Unity sample implementing both observation-source and action-executor contracts for a grid-aligned existing NavMeshAgent NPC.
- Demonstrate native observation mapping, destination validation, accepted/terminal feedback, cancellation, and failure/timeout handling while leaving navigation authority with the game.
- Document sample setup, layer-mask/grid assumptions, limitations, and Unity Editor/Play Mode acceptance checks; source presence is not runtime verification.

## Unreleased — Quality and documentation unification
- Replace the obsolete architecture overview with the current separation between deterministic NPC Brain and model-wrapping Universal Agent Brain.
- Add a canonical project-status page pinned to the current main commit and CI evidence, including an explicit record that the semantic-memory-holdout job was skipped in the baseline run.
- Align the root README, documentation index, compatibility matrix, known limitations, and Python quickstart with current support and validation boundaries.
- Clarify that the Unity C# semantic-memory store is bounded in-process state without a persistence/restore contract; keep this distinct from Python NPCBrain save/load and Agent Brain persistence.
- Update the project-level NOTICE to point to the current dual-license notice while preserving historical release and file-level license notices.

## Unreleased — Proprietary licensing policy
- Set the intended licensing policy for SENTIENCE-owned, rights-cleared material to proprietary and closed-source.
- Clarify that third-party components and files with independent license terms remain governed by their applicable terms.


## Unreleased — NPC Brain bounded semantic memory
- Add a dependency-free, per-NPC structured semantic fact store with bounded capacity and culture-invariant entity keys.
- Ingest direct world observations and unverified sign claims as separate evidence levels; direct observations supersede weaker claims.
- Preserve equal-authority disagreements as explicit conflicts and make lookups abstain until stronger evidence resolves them.
- Include semantic fact and conflict counts in the NPC memory-footprint estimate; add regression coverage for precedence, conflict abstention, capacity, and observation ingestion.

## Unreleased — NPC Brain AL-MIZAN evidence audit
- Reuse the deterministic AL-MIZAN evidence assessor in NPCBrain to audit the current world-observation provenance and confidence on each tick.
- Record ACCEPT/ABSTAIN/CONFLICT audit metadata in TII decision risks and expose the latest assessment in the debug snapshot without changing deterministic action selection.
- Add a regression test proving insufficient evidence is reported as ABSTAIN while the NPC action and TII decision are still produced.

## Unreleased — AL-MIZAN evidence governance
- Add a dependency-free, deterministic evidence assessment layer with explicit ACCEPT, ABSTAIN, and CONFLICT outcomes.
- Require non-empty provenance and quotes, finite confidence in [0, 1], current evidence, and independently verified evidence by default; reject malformed trust flags and ambiguous top-ranked evidence.
- Export the governance API from the package root and add focused regression tests. This policy evaluates host-supplied metadata; it does not independently establish truth.
- Integrate AL-MIZAN as the mandatory answerability gate in UniversalAgentBrain: trusted memory provenance is assessed before a recall is accepted; generated model output is not treated as verified evidence, and ambiguous evidence causes abstention.
- Resolve candidate ambiguity using the retrieval-score margin before evaluating evidence confidence; preserve host-verifier diagnostics while ensuring its result cannot override AL-MIZAN abstention.
- Align the verified-feedback transfer probe with the canonical `host_verified_feedback` provenance source so AL-MIZAN can recognize only the same host-verified records used by the runtime.

## Unreleased
- Reject non-finite observation times, relationship validity windows, and restored timestamps so NaN or infinity cannot enter temporal state.
- When a later observation changes a stored fact, set node confidence from that new evidence instead of keeping the superseded value's higher confidence.
- Validate meta-monitor inputs and self-model episode counters so malformed numeric values cannot silently suppress safety interventions or corrupt calibration statistics.
- Centralize finite numeric validation across TII, self-calibration, and NPC homeostasis; reject non-finite confidence, prediction, and control inputs before they can corrupt ranking or planning state.
- Reject non-finite confidence and probability values in TII evidence, knowledge nodes, relationships, and predictions; add regression tests to prevent malformed numeric values from being interpreted as full confidence.
- Bound live host-verifier diagnostics to 40 requests (30 answerable and 10 unanswerable) to fit free-tier API quotas while retaining full 100-query candidate-ranking diagnostics; report the verifier sample separately and keep it explicitly non-blind.
- Add an OpenAI-compatible host LLM semantic answerability verifier for memory recall, with evidence eligibility, strict JSON decisions, fail-closed abstention, and offline regression tests. The multilingual diagnostic can enable it through environment configuration and reports whether it was actually active; the published 100-question set remains diagnostic, not blind.

## Unreleased
- Separate candidate-ranking acceptance from raw-threshold filtering in the multilingual memory diagnostic; explicitly report that no semantic answerability verifier is measured.
- Add evidence-citing answerability decisions: host verifiers can select one memory candidate with an exact quote; structured acceptance fails closed for untrusted provenance or superseded evidence. Legacy explicit-True policies remain backward compatible.

## Unreleased

- When a host answerability policy is configured, preserve the cross-encoder-ranked shortlist for policy evaluation instead of pre-filtering it with the raw-logit cutoff; retain the cutoff-only behavior when no policy is supplied. Add regression coverage for below-cutoff candidates and `None` abstention.

- Separate semantic candidate-ranking metrics (candidate Recall@5 and top-1 accuracy) from accepted-answer recall and unanswerable false-positive rate; label the previously inspected 100-query set as diagnostic rather than blind holdout.

- Add an optional multilingual cross-encoder relevance verifier after semantic memory candidate scoring, with a configurable raw-logit threshold and lexical/embedding fallback if the verifier fails.
- Add an independent, optional answerability-policy hook receiving ranked candidate score/margin, evidence provenance/confidence, and superseded-history features; reject on policy failure or any return value other than exact `True`. Calibration remains the host application's responsibility.
- Add diagnostics for verifier scores and evaluate on the previously inspected 100-query Arabic/English/code-switching diagnostic set; it is not a blind holdout.
- Keep the cross-encoder opt-in in hosted deployments because it adds model download, startup latency, and memory use.

## Unreleased — Multilingual semantic memory retrieval

- Retrieve prior context before recording the current user turn, preventing a query from retrieving itself.
- Add Arabic orthographic normalization and hybrid lexical/optional multilingual E5 retrieval with a conservative semantic relevance gate; keep lexical-only fallback separately calibrated.
- Tighten semantic acceptance after the first real-model holdout exposed a 100% false-positive rate on unanswerable queries despite 98.75% Recall@5.
- Persist and reuse passage embeddings; deduplicate knowledge nodes against their corresponding episodic events.
- Prefer user-reported facts over generated responses, mark superseded temporal values, and expose a lexical-fallback warning.
- Use the same retrieval implementation in the vendored runtime and hosted API; add focused regression coverage.

## Unreleased — Gemini response compatibility

- Normalize fenced JSON and common tool-call argument aliases in the universal agent response decoder.
- Support function-call envelopes and JSON-encoded argument strings.
- Reuse the same decoder in the paired benchmark raw-model baseline.
- Add regression tests for Gemini-style Markdown JSON, parameter aliases, function envelopes, and plain-text fallbacks.

## Unreleased — Gemini free-tier paired probe

- Add a manually dispatched GitHub Actions workflow for the Gemini API OpenAI-compatible endpoint using the `GEMINI_API_KEY` Actions secret.
- Add configurable per-request pacing to the paired live-model benchmark; the Gemini workflow spaces requests by 12.5 seconds and defaults to two repetitions per scenario to stay within the observed 5 RPM / 20 RPD account limits.
- Retain the existing memory-persistence and local-tool-use paired scenarios; results remain exploratory and do not establish general reasoning improvement.

## Unreleased — Hosted SENTIENCE Personal runtime adapter

- Add a FastAPI adapter that invokes the vendored `UniversalAgentBrain` runtime using an AppDeploy-authenticated user identity and model callback.
- Scope runtime state by tenant, agent, and verified user ID; accept and return a bounded JSON snapshot so the AppDeploy backend can persist each account's state independently.
- Keep external tool execution disabled in the hosted personal assistant and enforce request, response, token-estimate, and memory-snapshot bounds.
- Add the runtime API deployment and health-check route; end-to-end account-isolation and live model behavior still require separate verification.

## Unreleased — Native host-verified feedback ingestion

- Add `UniversalAgentBrain.record_verified_feedback()` to validate structured lesson fields, require an application-supplied verifier to return exact boolean `True`, and persist an auditable `VerifiedLesson` node.
- Enforce existing host authorization policy for the `record_feedback` action, bound serialized feedback size, and make repeated submissions idempotent.
- Add tests for persistence across restart, retrieval into model context, verifier rejection, strict boolean verification, idempotency, and authorization.
- Explicitly keep evidence verification in the host application; this API does not autonomously determine truth or infer lessons from model errors.

## Unreleased — Verified-feedback transfer probe

- Add a deterministic, credential-free 250-task probe across five diagnostic domains.
- Compare verified structured feedback, transcript-only memory, and a raw no-memory baseline after a fresh Agent Brain instance reload.
- Reject unverified feedback in the benchmark harness and preserve task-level JSON results as CI artifacts.
- Explicitly scope the result to feedback persistence/retrieval plumbing; it is not evidence of autonomous learning or LLM reasoning uplift.
- Configure the Python version matrix to finish independent jobs after an individual runner failure, preserving diagnostics across supported versions.

## Unreleased — 1,000-task offline Agent Brain runtime suite

- Add a 1,000-task deterministic, credential-free suite with 250 tasks each for persistence after restart, planning orchestration, allowlisted tool execution, and evidence/contradiction handling.
- Compare Agent Brain with a raw-model harness using the same scripted test double for paired non-memory tasks; explicitly scope memory-baseline differences.
- Run the suite in the Python CI matrix and retain its JSON report as a workflow artifact.
- Label results as runtime-contract evidence only, not live-model reasoning uplift or production certification.

## Unreleased — Agent Brain evaluation protocol

- Add a pre-registered 1,000-task evaluation protocol that separates runtime-contract checks from live-model capability claims.
- Define four balanced task strata, three experimental conditions, paired randomization, restart and adversarial controls, metrics, exclusion rules, and release gates.
- Explicitly prohibit treating deterministic mock-model tests as evidence of improved reasoning or treating an unexecuted live benchmark as a result.

## 1.5.1-rc.1 — CI validation evidence

- The merged RC commit `4954f82906a537f3094d64473aa94f50b10d8191` passed all 8 main CI jobs (run 49095605172).
- Python 3.12 reported 120 passing tests; wheel/sdist and the versioned source archive were built, with archive installation and TestPyPI baseline checks passing.
- Retained distribution artifact: 16668456740. The RC has not been uploaded to TestPyPI or PyPI and has not been tagged as a GitHub prerelease.

## 1.5.1-rc.1 — Release candidate

- Release candidate includes the NPC coordinate correctness fix, bounded TII persistence, monotonic Agent Brain turn IDs, and bounded approval/cost history.
- No claim of production certification or broad competitor superiority is made; see the compatibility matrix and release checklist.

## 1.5.1-rc.1 — Bounded Agent Brain approval history

- Add a configurable cap for persisted approval history; evict the oldest terminal records while preserving pending and executing approvals.
- Reject new approval requests when the history cap is full of active or indeterminate records rather than allowing unbounded state growth.
- Keep the estimated daily-cost diagnostic ledger to the most recent 90 days.
- Add tests for history eviction, replay prevention, active-record saturation, and configuration validation.

## 1.5.1-rc.1 — Bounded TII persistence and monotonic Agent Brain turns

- Enforce the configured TII memory limit across knowledge nodes, relationships, evidence, predictions, decisions, procedures, and per-node evidence histories; prune dangling relationships when old nodes are evicted.
- Persist the TII memory limit in snapshots and enforce it when restoring existing state.
- Preserve the configured persistence path when restoring TII state through the constructor, so subsequent parameterless `save()` calls continue writing to the same file.
- Persist Agent Brain's monotonic turn sequence independently of retained conversation nodes and save each incoming turn before external model invocation.
- Add retention and restart regression tests for TII and Agent Brain.

## 1.5.1-rc.1 — Agent Brain runtime controls and NPC regression fix
- Correct local-uncertainty window lookup to offset both coordinates by the NPC position; add a large-memory regression test at non-zero world coordinates.

- Add opaque tenant/agent storage namespaces that require a trusted tenant identifier and stable agent ID, with optional user-level namespace isolation.
- Add an optional host-delegated authorization callback for run, approval, and rejection actions.
- Add advisory local OS file locking, latest-snapshot reload across cooperating processes, and atomic TII JSON snapshots.
- Add optional embedding-assisted cosine retrieval blended with lexical relevance, confidence, and recency.
- Add persisted rolling request limits, estimated per-run token limits, and optional estimated daily cost budgets.
- Resume the suspended model turn once after a successful human-approved tool execution, subject to the configured token and estimated daily cost budgets.
- Add regression tests and document the limits of local locks, estimated usage, and host-owned authorization.
- Link the Agent Brain development-preview guide from the main README.
- Record the prior three-repetition live paired probe and explicitly scope its results to the two tested memory/tool scenarios.

# SENTIENCE Changelog

## Unreleased — Agent Brain in-process concurrency safety

- Serialize concurrent turns, approvals, and rejections on a single `UniversalAgentBrain` instance to prevent overlapping state mutation and persistence writes.
- Document that separate instances or processes must not share a persistence file without external coordination; the lock is process-local.
- Add a concurrent-turn regression test covering unique turn IDs and persisted memory.

## Unreleased — Agent Brain paired benchmark v2

- Expand the live paired probe to up to 20 repetitions per scenario, with 10 as the default.
- Deterministically shuffle case and condition order to reduce fixed-order effects.
- Isolate condition failures so one side's exception does not suppress the paired trial.
- Add median, nearest-rank P95, recall-only and end-to-end latency, and per-pair deltas.
- Require successful allowlisted tool execution plus a matching final answer for tool-use success.
- Correct whitespace normalization and preserve explicit limitations around model identity and provider token/cost telemetry.

## Unreleased — OpenRouter paired benchmark workflow

- Normalize accidental CR/LF characters in the GitHub Actions OpenRouter secret before constructing the HTTP Authorization header; the credential is never printed.
- Switched the manual paired Agent Brain benchmark to OpenRouter's OpenAI-compatible API endpoint.
- Reads the credential only from the GitHub Actions repository secret `OPENROUTER_API_KEY`; the key is not stored in the repository.
- Requires an explicit OpenRouter model slug. A fixed model slug is recommended for controlled comparisons; the `openrouter/free` router alias may select different underlying models across requests.
- Uploads the JSON benchmark report as a workflow artifact.

## Unreleased — Benchmark statistics import fix

- Removed the ambiguous standard-library `statistics` import from the paired benchmark because the local `benchmarks/statistics.py` shadows it.
- Calculate mean latency directly without requiring NumPy or SciPy for this benchmark.

## Unreleased — Gemini paired benchmark workflow

- Configured the manual paired Agent Brain benchmark to use Google's OpenAI-compatible Gemini endpoint.
- Reads the credential from the GitHub Actions secret `GEMINI_API_KEY`, maps it only to the process environment, and uploads the JSON report as an artifact.
- Requires an explicit Gemini model ID and uses the same provider/model configuration for both comparison conditions.

## Unreleased — Credential-free paired probe correction

- Fixed the scripted probe model to inspect the current user turn and recalled-memory payload rather than matching tool names merely listed in the available-tools metadata.
- Added explicit handling of tool-result messages as untrusted data, preventing the fixture from confusing memory and tool-use scenarios.

## Unreleased — Credential-free paired probe

- Added a deterministic scripted-model probe to CI for persistent memory recall after reload and allowlisted tool execution against a raw no-memory baseline. This validates middleware behavior only, not live-model reasoning uplift.

## Unreleased — Paired live-model evaluation

- Added a manual GitHub Actions workflow and reproducible harness comparing the same live model with and without Agent Brain on persistent-memory and tool-use probes.
- Reports per-condition success and latency; provider token/cost usage is explicitly not claimed because it is not exposed by the current adapter.

## Unreleased — Agent tool argument budget

- Added an independent `max_tool_argument_chars` limit so serialized tool arguments are no longer coupled to the tool-result size limit.
- Added regression tests proving argument and result budgets can be configured independently.

## Unreleased — Documentation accuracy

- Corrected the Universal Agent Brain README to reflect that the prototype and hardening changes are merged into `main`.
- Clarified that Agent Brain remains a development preview, is not a separately released product, and has no live-provider paired benchmark demonstrating capability improvement.

## Unreleased — Universal Agent Brain hardening

- Added bounded input, model-response, tool-argument, tool-result, pending-approval, and approval-lifetime controls.
- Improved deterministic lexical recall ranking using match coverage, evidence confidence, and recency.
- Bound tool outputs before they enter persistent execution logs, including after human approval.
- Bound OpenAI-compatible adapter response bytes and reject non-finite timeout values.
- Bound pending approvals to a tool version so changing a registered handler invalidates stale approval requests.
- Added regression coverage for budgets, approval expiry/version drift, pending-approval limits, and adapter response limits.

## Unreleased — Universal Agent Brain prototype

- Added model-agnostic agent middleware with TII-backed persistent memory, lexical recall, a bounded allowlisted tool loop, and an OpenAI-compatible HTTP adapter.
- Added explicit approval and rejection APIs for pending tool requests, including persistence across restart and duplicate-execution prevention.
- Added focused agent tests and standalone integration and limitation documentation. No production release or package-version change is included.

## 1.5.0

- Added a C

## Unreleased — Live benchmark error diagnostics

- Print each failed live-provider trial's exception type and sanitized message to the Actions log.
- Include structured benchmark errors in the JSON report and summary output.
- Redact the configured API key from diagnostic text before writing logs or artifacts; failed trials continue to return a non-zero exit code.

## Unreleased — Unity runtime interaction handler lifecycle

- Make runtime interaction-handler registration idempotent and add explicit safe unregistration.
- Remove runtime listeners when the NavMesh executor is destroyed, without altering Inspector-persistent listeners.
- Add EditMode regression tests for duplicate registration, null handlers, repeated cleanup, and destruction cleanup.
- Document registration lifecycle and callback feedback semantics; Unity Editor/PlayMode validation remains separate from portable CI.

## Unreleased — Head-to-head adapters

- Added canonical JSON adapters for SENTIENCE, Thespis, and GhoCentric CMI.
- Added offline adapter load/round-trip tests and a dedicated CI lane.
- Documented native trust/provenance semantics and Ghost decision replay scope.

- Added preregistered Liar Test thresholds and a 27-cell report; the test runs only after adapter load, round-trip and OS-level offline gates pass.
