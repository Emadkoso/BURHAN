# SENTIENCE — NPC & Agent Cognitive Runtime (v1.5.1-rc.1)

> **Two specialized runtimes:** NPC Brain provides local, deterministic game-NPC decisions without an LLM. Universal Agent Brain is a model-agnostic middleware preview that wraps a model supplied by the application. The NPC path does not incur hosted inference costs; the Agent path inherits the configured model provider's latency and cost.

## Start here

For the current evidence baseline, supported targets, and validation limits, see [Project Status](docs/PROJECT_STATUS.md).

From a repository checkout, install the package locally:

```bash
pip install .
```

Then run the deterministic starter API:

```python
from sentience import Brain

brain = Brain(personality="cautious guard")
brain.observe("a player approaches with a sword drawn")
decision = brain.think()
brain.act(decision)
print(decision, brain.audit_trail())
```

The starter Brain API uses a small local keyword policy; it is not an LLM and does not provide general natural-language understanding. act() records that the application accepted the decision handoff; it does not move a character or execute a game action.

Interactive demo: `python -m sentience.demo`.

[Watch the 60-second quickstart](docs/media/quickstart.mp4) · [Raw terminal recording](docs/media/quickstart.cast) · [Video script](docs/VIDEO_SCRIPT.md)

[![SENTIENCE CI](https://github.com/Emadkoso/Npc-brain-/actions/workflows/ci.yml/badge.svg?branch=main)](https://github.com/Emadkoso/Npc-brain-/actions/workflows/ci.yml) [![License](https://img.shields.io/badge/license-AGPL--3.0%20%7C%20Commercial-blue)](LICENSE)

## Documentation

- **[Project status and evidence baseline](docs/PROJECT_STATUS.md)** — current CI, validation boundaries, and claim policy.
- **[Architecture](docs/ARCHITECTURE.md)** — NPC Brain and Universal Agent Brain system map.
- **[API Reference](docs/API_REFERENCE.md)** — Python, NPC, scheduler, and native bridge contracts.
- **[Universal Agent Brain](docs/UNIVERSAL_AGENT_BRAIN.md)** — model adapter, memory, tools, approvals, and persistence.
- **[Agent evaluation protocol](docs/AGENT_BRAIN_EVALUATION_PROTOCOL.md)** — paired evaluation methodology and acceptance gates.
- **[Compatibility matrix](docs/COMPATIBILITY_MATRIX.md)** — supported targets and validation evidence.
- **[Known limitations](docs/KNOWN_LIMITATIONS.md)** — current runtime, persistence, and integration boundaries.
- **[Performance report](docs/PERFORMANCE_SCALABILITY_REPORT.md)** — historical measurements and methodology.
- **[Production integration guide](docs/PRODUCTION_INTEGRATION.md)** — host/game integration responsibilities; not a production certification.
- **[Unity quickstart](docs/UNITY_QUICKSTART.md)** · [Python quickstart](docs/PYTHON_QUICKSTART.md)
- **[All documentation](docs/README.md)**

## NPC Brain

Use NPCBrain for the repository's structured observation, belief, planning, and decision path. The Python implementation exposes JSON-compatible to_dict()/from_dict() state save/load. The C# Unity core includes bounded structured semantic facts, but that store is currently in-process and has no persistence contract. Do not infer that Python persistence behavior applies to the C# implementation.

SENTIENCE proposes decisions. The game remains responsible for validating and executing movement, physics, collision, animation, combat, and other actions.

## Universal Agent Brain — Development Preview

UniversalAgentBrain wraps a model callable supplied by the host application. It adds TII-backed local persistence, lexical retrieval (optional embedding-assisted ranking when the host supplies an embedding callback), allowlisted tools, explicit approvals, budgets, and audit records.

It does not contain or train an LLM. No general improvement in model reasoning or task success is claimed without a controlled paired evaluation using the same model, prompts, tools, and held-out tasks. The Agent runtime remains a development preview, not a production-certified product.

See the [Agent Brain integration guide](docs/UNIVERSAL_AGENT_BRAIN.md).

## Official engine support

Unity is the only officially supported game-engine target. The portable C# core has CI validation, but Unity Editor and Play Mode remain unverified in the current evidence baseline. Unreal and Godot materials are community-maintained source examples only and are not runtime-verified.

## License

SENTIENCE is dual-licensed under **GNU AGPL-3.0-or-later OR the SENTIENCE Commercial License**. See [LICENSE](LICENSE), [LICENSE-AGPL-3.0.txt](LICENSE-AGPL-3.0.txt), and [LICENSE-COMMERCIAL.md](LICENSE-COMMERCIAL.md). Earlier revisions remain subject to the license terms under which they were distributed.
