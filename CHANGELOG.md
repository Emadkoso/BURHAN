## Unreleased — synchronize project documentation with main evidence baseline (2026-12-17)
- Refresh the root README, Agent Brain overview, project status, known limitations, commercial plan, rights audit, and release checklist against main commit `f4a88f338222b75896f88c523aa60b43e2dbc2a9`.
- Record main CI run #961 accurately: eight executed jobs passed; live GPT acceptance was skipped.
- Record open PR #110 as unmerged with failed inspected validation jobs and unresolved root cause; do not attribute failures to repository privacy without evidence.
- Reconcile license descriptions with the current root MIT license/Python metadata and the separate Unity package notice.
- Preserve historical benchmark and experiment records; distinguish them from current validation evidence.
- Documentation-only change; no runtime code, license grant, package artifact, or release status is changed.

 
## Unreleased — Commercial rights audit clarification
- Correct the rights audit to reflect the current root MIT license and Python package metadata, separately from the Unity package's proprietary notice.
- Document compiled-only Unity distribution constraints and the outstanding chain-of-title, historical-license, native-binary provenance, SBOM, clean-machine validation, and legal-review gates.
- No product code, license grant, source header, or commercial release artifact is changed by this documentation update.
- Do not describe the entire public repository or Python distribution as closed-source, and do not treat this change as authorization for paid commercial distribution.

## Unreleased — first-user quickstart and package validation
- Add a dependency-free three-check local quickstart for deception feedback, temporal memory, and decision auditing.
- Add a Git-installable Python package preview and align release metadata to v1.5.2.
- Keep the release in validation until the full Python matrix and first-user workflow pass.

 
## Unreleased — source-trust drift detection and Spy diagnostic
- Add a domain-local consecutive-contradiction detector to the existing Beta source-trust model.
- After five consecutive verified contradictions following a posterior peak above 0.60, reset only that claim domain to alpha=0.1 and beta=5.0 while retaining cumulative observation count.
- Add deterministic tests for drift detection, four-observation recovery, and non-triggering short contradiction runs.
- Add a 100-seed Spy calibration and per-source state-trace workflow using the production trust path and NPCBrain decision selector.
- Keep the existing 0.45 decision threshold and Beta decay=0.85 unchanged.

 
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
- Preserve prior evidence and source provenance when stronger observations replace a d