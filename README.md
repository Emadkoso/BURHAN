# SENTIENCE (v1.5.2)
**Local cognitive runtime for game NPCs and structured agents.**

SENTIENCE adds evidence-aware state, source-trust tracking, temporal memory, planning components, and inspectable decision records. Your game or application remains responsible for validating and executing actions.

## Install

Requires Python 3.9+. This first-user preview installs directly from GitHub main; it is not yet published to PyPI.

```bash
python -m pip install "git+https://github.com/Emadkoso/Npc-brain-.git@main"
```

## Run in seconds

```bash
python -c "from sentience.quickstart import run_demo; print(run_demo())"
```

Expected result:

```text
SENTIENCE quickstart: PASS (3/3); checks: deception-feedback, temporal-memory, decision-audit
```

The quickstart runs locally, uses only the Python standard library, and requires no API key. It is a smoke demonstration—not the Spy Navigation benchmark and not a claim of 78/100 navigation performance.

## Use the NPC runtime

```python
from sentience import NPCBrain

brain = NPCBrain(ticks_per_game_day=86400, seed=0)
# Adapt your game's structured observations to the NPC runtime.
# Inspect the returned command; your game remains the action executor.
```

See [API Reference](docs/API_REFERENCE.md), [Architecture](docs/ARCHITECTURE.md), and [Known Limitations](docs/KNOWN_LIMITATIONS.md).

## Evidence and limitations

Benchmark results are workload-specific. The reported synthetic Spy Navigation comparison (78/100 for SENTIENCE versus 62/100 for Smart A*) is not a general performance guarantee. Trust-calibration results are episode-level threshold outcomes, not a universal source-trust accuracy score. Live-LLM acceptance and real-hardware safety certification have not been established.

## Covenant reference implementation status

`sentience/covenant.py` is a **partial Python reference implementation**, not the completed Covenant ABI or a production execution-control system. It currently records observations and decision proposals, checks configured provenance conditions, and maintains an in-memory audit chain.

A returned `ALLOW` verdict means only that the configured provenance checks passed for that proposal. It does **not** establish semantic truth, calibrated trust, action safety, policy compliance beyond the checks actually implemented, or authorization to execute the action. The host application remains responsible for its own validation and execution controls.

The current audit chain is in memory and is not durable storage or an immutable/compliance-grade record. Durable persistence and recovery, externally anchored signed checkpoints, the complete Decision/Safety/Trust/Tabayyun contracts, a stable C ABI, and an enforced host execution gateway are not yet implemented. Do not treat this reference implementation as tamper-proof, compliance-ready, or production-certified.

## License and services

SENTIENCE follows an **open-source + paid-services** business model. The root project and Python package declare MIT for project-owned materials, while third-party components and separately noticed files retain their own terms. Important: the Unity package currently contains a separate proprietary notice whose relationship to the root MIT grant and historical grants remains unresolved; do not assume the entire repository or Unity package is uniformly open source until the rights review is complete. Planned paid services include integration, custom adapters, engineering, maintenance/support, training, and consulting—not exclusive access to MIT-covered code. Services are not yet commercially launched. See [LICENSE](LICENSE), [NOTICE](NOTICE), [Service Business Model](docs/SERVICE_BUSINESS_MODEL.md), [Service Intake Checklist](docs/SERVICE_INTAKE_CHECKLIST.md), [Service Scope Template](docs/SERVICE_SCOPE_TEMPLATE.md), and [Rights Audit](docs/RIGHTS_AUDIT.md).
