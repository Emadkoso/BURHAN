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

## Licensing

See [LICENSE](LICENSE), [NOTICE](NOTICE), and [LICENSES](LICENSES/) for terms and component-specific notices.
