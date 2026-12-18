# BURHAN — The Evidence Kernel (v2.0.0)

**Release notes:** [v2.0.0](release/v2.0.0.md)
**Local cognitive runtime for game NPCs and structured agents.**

BURHAN adds evidence-aware state, source-trust tracking, temporal memory, planning components, and inspectable decision records. Your game or application remains responsible for validating and executing actions.

## Install

Requires Python 3.9+. The v2.0.0 GitHub source release is published and can be installed directly from GitHub main; it is not published to PyPI.

```bash
python -m pip install "git+https://github.com/Emadkoso/BURHAN.git@main"
```

## Run in seconds

```bash
python -c "from burhan.quickstart import run_demo; print(run_demo())"
```

Expected result:

```text
BURHAN quickstart: PASS (3/3); checks: deception-feedback, temporal-memory, decision-audit
```

The quickstart runs locally, uses only the Python standard library, and requires no API key. It is a smoke demonstration—not the Spy Navigation benchmark and not a claim of 78/100 navigation performance.

## Use the NPC runtime

```python
from burhan import NPCBrain

brain = NPCBrain(ticks_per_game_day=86400, seed=0)
# Adapt your game's structured observations to the NPC runtime.
# Inspect the returned command; your game remains the action executor.
```

See [API Reference](docs/API_REFERENCE.md), [Architecture](docs/ARCHITECTURE.md), and [Known Limitations](docs/KNOWN_LIMITATIONS.md).

## Truth Verifier (synthetic validation; Week 6 pending)

The opt-in Truth Verifier evaluates a claim against the evidence explicitly supplied by its adapter. It does not independently establish that a source is authentic or reliable.

### Implemented adapter scope

- **NPC:** `cell_state`.
- **Agent:** `file_content`.
- **Robot:** `cell_state` and `obstacle_present`, using normalized claim-scoped readings.

### Verdicts

- `TRUE`: the supplied, supported evidence meets the adapter's support rule.
- `FALSE`: the supplied, supported evidence contradicts the claim.
- `UNKNOWN`: evidence is missing, insufficient, low-confidence, unsupported, or ambiguous.

NPC and Agent return `UNKNOWN` when more than one observation shares the highest `observed_sequence`, even if the tied observations agree. Robot evaluates all claim-scoped readings: agreement can support `TRUE`; disagreement returns `UNKNOWN`.

### Synthetic validation

The frozen Al-Mudarra'a regression matched all 400 expected verdicts (400/400), and all 7 scored subcases passed their predeclared gates. The post-fix timing-attack tie case returned `UNKNOWN` in 8/8 cases. A 30-case sample agreed 30/30 with one reviewer's judgments; 370/400 cases were not human-reviewed.

These are synthetic conformance results, not production accuracy, independent ground truth, or production certification. The confidence floor is not a universally calibrated probability. Week 6 runtime shadow evaluation remains pending, as does live GPT acceptance (skipped in CI because credentials were not configured).

### Out of scope

Compound partial-truth claims, context-shift detection, source authenticity, authority verification, and independent-consensus validation are not implemented by this verifier. Provenance checks origin/lineage conditions; semantic verification compares claims with supplied evidence. Source trust remains a separate concern.

## Evidence and limitations

Benchmark results are workload-specific. The reported synthetic Spy Navigation comparison (78/100 for BURHAN versus 62/100 for Smart A*) is not a general performance guarantee. Trust-calibration results are episode-level threshold outcomes, not a universal source-trust accuracy score. Live-LLM acceptance and real-hardware safety certification have not been established.

## Covenant reference implementation status

`burhan/covenant.py` is a **partial Python reference implementation**, not the completed Covenant ABI or a production execution-control system. It records observations and decision proposals, checks configured provenance conditions, and can persist audit-event metadata through the optional `SQLiteAuditStore`.

A returned `ALLOW` verdict means only that the configured provenance checks passed for that proposal. It does **not** establish semantic truth, calibrated trust, action safety, policy compliance beyond the checks actually implemented, or authorization to execute the action. The host application remains responsible for its own validation and execution controls.

SQLite persistence and hash-chain verification after reopening are implemented, with database triggers blocking ordinary updates/deletes. This is not tamper-proof: a party able to alter the database schema or replace the database can rewrite local history. Full payload persistence, kernel-state restoration and deterministic replay are not implemented. External signed checkpoints, the complete Decision/Safety/Trust/Tabayyun contracts, a stable C ABI, and an enforced host execution gateway are also not implemented. Do not treat this reference implementation as tamper-proof, compliance-ready, or production-certified.

## License and services

BURHAN follows an **open-source + paid-services** business model. The root project and Python package declare MIT for project-owned materials, while third-party components and separately noticed files retain their own terms. Important: the Unity package currently contains a separate proprietary notice whose relationship to the root MIT grant and historical grants remains unresolved; do not assume the entire repository or Unity package is uniformly open source until the rights review is complete. Planned paid services include integration, custom adapters, engineering, maintenance/support, training, and consulting—not exclusive access to MIT-covered code. Services are not yet commercially launched. See [LICENSE](LICENSE), [NOTICE](NOTICE), [Service Business Model](docs/SERVICE_BUSINESS_MODEL.md), [Service Intake Checklist](docs/SERVICE_INTAKE_CHECKLIST.md), [Service Scope Template](docs/SERVICE_SCOPE_TEMPLATE.md), and [Rights Audit](docs/RIGHTS_AUDIT.md).
