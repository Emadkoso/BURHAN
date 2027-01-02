# BURHAN — project index

The original monorepo remains available as the source and audit archive. Existing paths, releases and history are retained. The standalone repositories are snapshot exports; see their CI results and READMEs for current validation status.

| Project | Standalone repository |
| --- | --- |
| Policy Gate | [BURHAN Policy Gate](https://github.com/Emadkoso/Burhan-policy-gate-) |
| NPC Brain | [BURHAN NPC Brain](https://github.com/Emadkoso/Burhan-NPC-Brain-) |
| Agent Brain | [BURHAN Agent Brain](https://github.com/Emadkoso/Burhan-Agent-Brain-) |

---

# BURHAN

BURHAN is a collection of local-first tools for evidence handling, decision policies, and agent integration.

The repository contains several components with different interfaces and maturity levels. Applications supply their own models, permissions, and execution environment.

## Getting started

- [Python quickstart](docs/PYTHON_QUICKSTART.md)
- [Policy Gate](burhan_policy_gate/README.md)
- [Architecture](docs/ARCHITECTURE.md)
- [Repository map](docs/REPOSITORY_MAP.md)
- [Known limitations](LIMITATIONS.md)

## Components

| Component | Purpose |
| --- | --- |
| [Core](burhan/) | Memory, evidence handling and decision primitives |
| [Policy Gate](burhan_policy_gate/) | Policy evaluation and decision receipts |
| [Warrant](burhan_warrant/) | Evaluation of structured premises and attestations |
| [EBI](ebi_v01/) | Claim state and uncertainty boundaries |
| [GATE](gate_v01/) | Policy requirements for structured actions |
| [UDT](udt_v01/) | Decision traces and replay |
| [Applications](apps/) | Application examples and integrations |
| [Experiments](experiments/) | Evaluation scripts and results |

## Development

See the [Makefile](Makefile), [development requirements](requirements-dev.txt), and [project configuration](pyproject.toml) for local checks and packaging.

## Evaluation

- [Benchmark documentation](docs/BENCHMARK.md)
- [Project status](docs/PROJECT_STATUS.md)
- [Conflict stress v3 results](experiments/results/conflict-stress-v3-summary.md)
- [Component portfolio and support boundaries](docs/PORTFOLIO.md)

Benchmark results apply to the datasets and configurations tested. Policy decisions do not execute actions on behalf of the host application.

## License

Project-owned code, updates and releases are dual-licensed under
**AGPL-3.0-or-later OR a separate commercial license** from Emad Koso,
to the extent he holds the necessary rights. See [LICENSE](LICENSE) for
the full AGPL v3 text and [NOTICE](NOTICE) for scope and exceptions.

The AGPL option permits commercial use subject to its terms, including
applicable source-code obligations for distribution and modified versions
used over a network. For commercial licensing, contact Emad Koso via
this repository's GitHub Issues or Discussions. Commercial terms require
a separate written agreement.

Earlier commits and releases retain their original MIT grants; those
grants are not retroactively revoked. Third-party, contributor-owned and
separately licensed components retain their applicable terms; see NOTICE.
