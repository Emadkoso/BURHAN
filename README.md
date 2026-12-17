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

## License and services

SENTIENCE follows an **open-source + paid-services** model. The root project and Python package declare MIT for project-owned materials; third-party components, bundled binaries, assets, and files carrying separate notices remain under their respective terms. Paid offerings are intended to cover integration, custom adapters, engineering, maintenance/support, training, and consulting—not exclusive access to MIT-covered code. Services are not yet commercially launched. See [LICENSE](LICENSE), [Service Business Model](docs/SERVICE_BUSINESS_MODEL.md), and [Rights Audit](docs/RIGHTS_AUDIT.md).
