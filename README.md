# SENTIENCE (v1.5.2)

**Local cognitive runtime for game NPCs and structured agents.**

SENTIENCE contains two distinct runtimes:

- **NPC Brain:** a local decision runtime for game NPCs. It processes structured observations and returns inspectable decisions; the host game validates and executes actions.
- **Universal Agent Brain:** a development-preview middleware layer around a chat model supplied by the host application. It adds persistent memory, retrieval, bounded tool orchestration, approval controls, and audit records. It is not a language model.

AL-MIZAN is an evidence-assessment component in the Python NPCBrain path. It does not independently establish objective truth or provide equivalent governance in every runtime.

## Install

Requires Python 3.9+. The current first-user preview is installed from the private GitHub repository; the authenticated account must have repository access. It is not a current public PyPI release.

```bash
python -m pip install "git+https://github.com/Emadkoso/Npc-brain-.git@main"
```

## Run the local quickstart

```bash
python -c "from sentience.quickstart import run_demo; print(run_demo())"
```

Expected result:

```text
SENTIENCE quickstart: PASS (3/3); checks: deception-feedback, temporal-memory, decision-audit
```

This standard-library smoke demo requires no API key. It is not the Spy Navigation benchmark and does not establish general navigation performance.

## NPC runtime example

```python
from sentience import NPCBrain

brain = NPCBrain(ticks_per_game_day=86400, seed=0)
# Convert game observations into the documented structured input.
# Validate and execute the returned command in the host game.
```

## Agent Brain

Agent Brain wraps a model supplied by the application; it does not contain, train, or replace an LLM. See [Agent Brain guide](docs/UNIVERSAL_AGENT_BRAIN.md) and [evaluation protocol](docs/AGENT_BRAIN_EVALUATION_PROTOCOL.md).

The main-branch CI includes offline runtime checks, a deterministic 1,000-task suite, and a verified-feedback transfer benchmark. These are not live-model paired evaluations and do not establish that Agent Brain improves a model's general reasoning or task success.

## Current evidence and release status

The latest inspected main-branch workflow is [CI run #961](https://github.com/Emadkoso/Npc-brain-/actions/runs/50116556470) on commit `f4a88f338222b75896f88c523aa60b43e2dbc2a9`. Eight executed jobs passed; the live GPT acceptance job was skipped. This is automated CI evidence, not production certification or a complete engine/platform release qualification.

PR #110 proposes additional native cross-platform workflow changes and remains unmerged. Its inspected validation runs contain failures; the cause has not been established. Do not treat PR #110 changes as part of main.

Benchmark results are workload-specific and historical unless tied to a current reproducible run. The synthetic Spy Navigation figures are not general performance guarantees. Live-LLM acceptance, real-hardware safety certification, and commercial release qualification have not been established.

## License

The root project license and Python package metadata currently declare **MIT** for project-owned material, subject to the applicable third-party terms and notices. The Unity package has a separate package-level notice. Do not describe the entire repository or Python distribution as proprietary. See [LICENSE](LICENSE) and [Rights Audit](docs/RIGHTS_AUDIT.md).

## Documentation

- [Project status and evidence baseline](docs/PROJECT_STATUS.md)
- [Architecture](docs/ARCHITECTURE.md)
- [Known limitations](docs/KNOWN_LIMITATIONS.md)
- [Rights and distribution audit](docs/RIGHTS_AUDIT.md)
- [Commercial product plan](docs/COMMERCIAL_PRODUCT_PLAN.md)
