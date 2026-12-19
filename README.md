# BURHAN — The Evidence Kernel (v2.0.0)

**Release notes:** [v2.0.0](release/v2.0.0.md)  
**Local-first cognitive runtime for game NPCs and structured agents.**

BURHAN (formerly SENTIENCE) adds evidence-aware state, source-trust tracking, temporal memory, planning components, and inspectable decision records. Legacy `sentience` package names, namespaces, and source paths may remain for compatibility. Your game or application remains responsible for validating and executing actions.

## Install

Requires Python 3.9+. The v2.0.0 GitHub source release is published and can be installed directly from GitHub:

```bash
python -m pip install "git+https://github.com/Emadkoso/BURHAN.git@main"
```

The package is not published to PyPI.

## Run in seconds

```bash
python -c "from burhan.quickstart import run_demo; print(run_demo())"
```

Expected result:

```text
BURHAN quickstart: PASS (3/3); checks: deception-feedback, temporal-memory, decision-audit
```

The quickstart runs locally, uses only the Python standard library, and requires no API key. It is a smoke demonstration—not the Spy Navigation benchmark and not a claim of 78/100 navigation performance.

## Unity and Godot integrations

BURHAN includes implemented integration code and owner-demonstrated runtime samples for both engines:

- **Unity:** the owner-provided Unity 2021.3.45f1 screenshot shows a 15-NPC stress-test run reporting 15/15 goals, 15/15 keys, and zero failures. The repository includes a Unity package, bridge, existing-NPC sample, and portable C# tests.
- **Godot:** the owner-provided Godot 4 screenshot shows a running three-NPC demo. The repository includes a GDExtension and GDScript bridge; the documented typed bridge is currently 2D-oriented (`Node2D` / `CharacterBody2D`).

These are meaningful runtime demonstrations, not blanket production certifications. Clean Editor/Play Mode, exported-player, target-platform, native loading/fallback, and reproducible performance qualification must be checked for the exact release target. See [Unity onboarding](docs/UNITY_DEVELOPER_ONBOARDING.md), [Godot integration](docs/community/GODOT_EXISTING_NPC_TUTORIAL.md), and [Compatibility Matrix](docs/COMPATIBILITY_MATRIX.md).

## Use the NPC runtime

```python
from burhan import NPCBrain

brain = NPCBrain(ticks_per_game_day=86400, seed=0)
# Adapt your game's structured observations to the NPC runtime.
# Inspect the returned command; your game remains the action executor.
```

See [API Reference](docs/API_REFERENCE.md), [Architecture](docs/ARCHITECTURE.md), and [Known Limitations](docs/KNOWN_LIMITATIONS.md).

## Truth Verifier (synthetic validation; runtime shadow evaluation pending)

The opt-in Truth Verifier evaluates a claim against evidence explicitly supplied by its adapter. It does not independently establish that a source is authentic or reliable.

### Implemented adapter scope

- **NPC:** `cell_state`.
- **Agent:** `file_content`.
- **Robot:** `cell_state` and `obstacle_present`, using normalized claim-scoped readings.

### Verdicts

- `TRUE`: supplied, supported evidence meets the adapter's support rule.
- `FALSE`: supplied, supported evidence contradicts the claim.
- `UNKNOWN`: evidence is missing, insufficient, low-confidence, unsupported, or ambiguous.

NPC and Agent return `UNKNOWN` when more than one observation shares the highest `observed_sequence`, even if tied observations agree. Robot evaluates all claim-scoped readings: agreement can support `TRUE`; disagreement returns `UNKNOWN`.

### Synthetic validation

The frozen Al-Mudarra'a regression matched all 400 expected verdicts (400/400), and all 7 scored subcases passed their predeclared gates. The post-fix timing-attack tie case returned `UNKNOWN` in 8/8 cases. A 30-case sample agreed 30/30 with one reviewer's judgments; 370/400 cases were not human-reviewed.

These are synthetic conformance results, not production accuracy, independent ground truth, or production certification. Week 6 runtime shadow evaluation remains pending, as does live GPT acceptance (skipped in CI when credentials are not configured).

### Out of scope

Compound partial-truth claims, context-shift detection, source authenticity, authority verification, and independent-consensus validation are not implemented by this verifier. Provenance checks origin/lineage conditions; semantic verification compares claims with supplied evidence. Source trust remains a separate concern.

## Reproducible Grand Challenge

BURHAN includes a credential-free local evaluation bundle that coordinates its existing NPC, Agent Brain, verified-feedback, and Truth Verifier tracks:

```bash
python -m benchmarks.grand_challenge --output-dir grand-challenge-results
```

See the [Grand Challenge protocol](challenge/GRAND_CHALLENGE_PROTOCOL.md) for frozen workloads, baselines, artifact hashing, and interpretation limits. The runner deliberately reports independent blind replication as `NOT_RUN` until an external evaluator supplies a sequestered holdout and publishes its pre-run commitment and results. Scripted-model tests are runtime-contract checks, not evidence of LLM reasoning uplift.

## Evidence and limitations

Benchmark results are workload-specific. The reported synthetic Spy Navigation comparison (78/100 for BURHAN versus 62/100 for Smart A*) is not a general performance guarantee. Trust-calibration results are episode-level threshold outcomes, not a universal source-trust accuracy score. Live-LLM acceptance and real-hardware safety certification have not been established.

## Covenant reference implementation status

`burhan/covenant.py` is a **partial Python reference implementation**, not the completed Covenant ABI or a production execution-control system. It records observations and decision proposals, checks configured provenance conditions, and can persist audit-event metadata through the optional `SQLiteAuditStore`.

A returned `ALLOW` verdict means only that the configured provenance checks passed for that proposal. It does **not** establish semantic truth, calibrated trust, action safety, policy compliance beyond the checks actually implemented, or authorization to execute the action. The host application remains responsible for its own validation and execution controls.

SQLite persistence and hash-chain verification after reopening are implemented, with database triggers blocking ordinary updates/deletes. This is not tamper-proof: a party able to alter the database schema or replace the database can rewrite local history. Full payload persistence, kernel-state restoration and deterministic replay are not implemented. External signed checkpoints, the complete Decision/Safety/Trust/Tabayyun contracts, a stable C ABI, and an enforced host execution gateway are also not implemented. Do not treat this reference implementation as a completed tamper-proof audit system.

## Licensing

The root project and Python package declare MIT for project-owned material. The Unity package has a separate proprietary notice whose relationship to root MIT and historical grants remains under review. Third-party components and separately noticed files retain their own terms. See [Rights Audit](docs/RIGHTS_AUDIT.md) before redistribution or commercial commitments.
