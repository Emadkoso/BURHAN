# SENTIENCE (v1.5.2)
**Local cognitive runtime for game NPCs and structured agents.**

SENTIENCE adds evidence-aware state, source-trust tracking, temporal memory, planning components, and inspectable decision records. Your game or application remains responsible for validating and executing actions.

## Install

Requires Python 3.9+. This is a first-user preview installed directly from the validation branch; it is not yet a PyPI release.

```bash
python -m pip install "git+https://github.com/Emadkoso/Npc-brain-.git@release/v1.5.2-public-quickstart"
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

## License

MIT for project-owned materials. Third-party components, bundled binaries, assets, and files carrying separate notices remain under their respective terms. See [LICENSE](LICENSE) and [docs/RIGHTS_AUDIT.md](docs/RIGHTS_AUDIT.md).
