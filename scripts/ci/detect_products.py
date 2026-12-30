#!/usr/bin/env python3
"""Conservative path-to-product routing for BURHAN CI.

Input: newline-delimited changed repository paths on stdin.
Output: GitHub Actions boolean outputs and a human-readable routing summary.
Unknown paths intentionally fan out to every product to avoid missed coverage.
"""
from __future__ import annotations

import argparse
import os
import sys
from pathlib import PurePosixPath

PRODUCTS = (
    "npc",
    "agent_brain",
    "policy_gate",
    "warrant",
    "ebi",
    "evidence",
    "truth",
    "native",
    "dotnet",
    "research",
    "shared",
    "package",
)

MANUAL = {
    "npc-brain": "npc",
    "agent-brain": "agent_brain",
    "policy-gate": "policy_gate",
    "warrant": "warrant",
    "ebi": "ebi",
    "evidence-kernel": "evidence",
    "truth-evaluation": "truth",
    "native-core": "native",
    "dotnet-unity": "dotnet",
    "research": "research",
    "shared-runtime": "shared",
    "python-package": "package",
}


def is_documentation_path(p: str) -> bool:
    name = PurePosixPath(p).name
    return bool(
        p
        and (
            p.startswith(("docs/", "research/notes/"))
            or name.startswith(("README", "CHANGELOG"))
            or p.endswith((".md", ".rst"))
            or p in {"LICENSE", "NOTICE"}
        )
    )


def requires_changelog(path: str) -> bool:
    """Require release notes for product changes, not docs or CI plumbing."""
    p = path.strip().replace("\\", "/")
    while p.startswith("./"):
        p = p[2:]
    if not p or is_documentation_path(p):
        return False
    # CI orchestration and routing helpers do not change shipped products.
    return not p.startswith((".github/workflows/", "scripts/ci/"))


def route(path: str) -> set[str]:
    p = path.strip().replace("\\", "/")
    while p.startswith("./"):
        p = p[2:]
    if not p:
        return set()
    name = PurePosixPath(p).name

    # Documentation-only changes are deliberately test-free.
    if is_documentation_path(p):
        return set()

    # APP is validated by the Python package matrix (3.9 and 3.12).
    if p.startswith("burhan_app/"):
        return {"package"}

    # CI routing, dependency metadata and root build configuration affect all.
    if (
        p.startswith((".github/workflows/", "scripts/ci/"))
        or p in {
            "pyproject.toml", "setup.py", "setup.cfg", "tox.ini",
            "pytest.ini", "requirements.txt", "requirements-dev.txt",
            "Makefile", "MANIFEST.in",
        }
        or p.startswith(("runtime_vendor/", "LICENSES/"))
    ):
        return set(PRODUCTS)

    if p.startswith("burhan_policy_gate/"):
        return {"policy_gate"}
    if p.startswith("burhan_warrant/"):
        return {"warrant", "policy_gate"}
    if name.startswith("test_burhan_warrant"):
        return {"warrant"}
    if p.startswith("ebi_v01/"):
        return {"ebi", "policy_gate"}
    if p.startswith("udt_v01/"):
        return {"ebi", "policy_gate"}
    if p == "burhan/tii.py":
        return {"agent_brain", "policy_gate"}
    if p == "burhan/kae_evidence_kernel.py":
        return {"agent_brain", "evidence", "policy_gate"}
    if p == "burhan/evidence_bridge.py":
        return {"agent_brain", "evidence"}
    if p in {"burhan/cognitive_cycle.py", "burhan/cognitive_kernel.py"}:
        return {"agent_brain", "shared"}
    if p in {
        "burhan/agent_runtime.py", "burhan/agent_storage.py", "burhan/brain.py",
        "burhan/semantic_embeddings.py", "burhan/semantic_reasoning.py",
        "burhan/semantic_understanding.py", "burhan/universal_agent.py",
        "burhan/multi_agent_governance.py", "burhan/language_runtime.py",
        "burhan/fact_lifecycle.py", "burhan/al_mizan.py", "burhan/anti_stuck.py",
        "burhan/audit.py", "burhan/beliefs.py", "burhan/homeostasis.py",
        "burhan/meta.py", "burhan/navigator.py", "burhan/prediction.py",
        "burhan/self_model.py", "burhan/entity_identity.py",
    }:
        return {"agent_brain"}
    if p.startswith("burhan/core/native/") or p.startswith("burhan/native/") or p == "burhan/native_bridge.py":
        return {"native", "npc", "dotnet"}
    if p == "tests/test_v12_native_core.py":
        return {"native", "npc"}
    if p.startswith(("tests/csharp/", "burhan/bridges/unity/", "examples/unity/")) or p == "tests/test_unity_package.py":
        return {"dotnet", "npc"}
    if p.startswith("burhan/truth/") or p in {
        "tests/test_npc_fact_lifecycle.py",
        "tests/test_agent_npc_handoff.py",
    }:
        return {"truth", "npc"}
    if p.startswith("gate_v01/"):
        return {"evidence", "policy_gate"}
    if name.startswith("test_ebi_"):
        return {"ebi"}
    if name.startswith("test_kae") or p in {
        "tests/test_gate.py", "tests/test_adversarial_evidence_v2.py", "tests/test_burhan_silent_proof_v1.py",
        "tests/test_document_sources.py", "tests/test_evidence_bridge.py", "tests/test_evidence_ingestion_gateway.py",
        "tests/test_evidence_source_connectors.py", "tests/test_evidence_source_pipeline.py",
        "tests/test_evidence_store_runtime.py",
    }:
        return {"evidence"}
    if p.startswith("tests/cei/") or p in {
        "tests/test_cognitive_integration_sdk.py",
        "tests/test_shared_cognitive_kernel.py",
        "tests/test_cognitive_cycle_cross_runtime.py",
        "tests/integration/test_unified_cognitive_kernel.py",
        "tests/integration/test_full_kernel_interactions.py",
        "tests/test_unified_kernel_integration.py",
    }:
        return {"shared"}
    if p.startswith("benchmarks/agent_brain") or p == "benchmarks/covenant_latency.py":
        return {"agent_brain"}
    if p.startswith("benchmarks/kae") or p in {"benchmarks/burhan_silent_proof_v1.py", "benchmarks/provenance_shadow_mode.py"}:
        return {"evidence"}
    if p == "benchmarks/shared_cognitive_cycle_cross_runtime.py":
        return {"shared"}
    if p.startswith(("research/", "benchmarks/")) or name.startswith(("test_qms_", "test_ground_robot", "test_embodied", "test_humanoid")):
        return {"research"}
    if p.startswith(("burhan/semantic/", "burhan/understanding/")) or name.startswith(("test_semantic_understanding", "test_semantic_reasoning")):
        return {"agent_brain"}
    if name.startswith(("test_agent_brain", "test_agent_runtime", "test_agent_", "test_beliefs", "test_fact_lifecycle", "test_tii", "test_al_mizan")) or p in {
        "tests/test_brain.py", "tests/test_universal_agent.py",
        "tests/test_multi_agent_governance.py",
    }:
        return {"agent_brain"}
    if p in {"tests/test_cli.py", "tests/test_portable_memory_sdk.py", "tests/test_package_rename.py"}:
        return {"package"}
    if p == "examples/gate_demo.py":
        return {"evidence"}
    if p.startswith(("burhan/", "integrations/", "tests/")):
        # The remaining Python package/test tree has mixed ownership. Until
        # a path is explicitly classified, fail safe rather than skip tests.
        return set(PRODUCTS)
    if p.startswith(("examples/", "scripts/")):
        return {"package", "agent_brain"}
    return set(PRODUCTS)


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--manual-product", choices=("all", *MANUAL), default=None)
    parser.add_argument("--self-test", action="store_true")
    args = parser.parse_args()

    if args.self_test:
        cases = {
            "burhan_policy_gate/policy_gate/engine.py": {"policy_gate"},
            "burhan_warrant/engine.py": {"warrant", "policy_gate"},
            "ebi_v01/engine.py": {"ebi", "policy_gate"},
            "gate_v01/gate.py": {"evidence", "policy_gate"},
            "udt_v01/adapters/ebi_adapter.py": {"ebi", "policy_gate"},
            "burhan/tii.py": {"agent_brain", "policy_gate"},
            "burhan/kae_evidence_kernel.py": {"agent_brain", "evidence", "policy_gate"},
            "burhan/brain.py": {"agent_brain"},
            "burhan_app/protocol.py": {"package"},
            "burhan_app/tests/test_app.py": {"package"},
            "burhan/cognitive_cycle.py": {"agent_brain", "shared"},
            "burhan/evidence_bridge.py": {"agent_brain", "evidence"},
            "burhan/core/native/src/core.cpp": {"native", "npc", "dotnet"},
            "docs/architecture.md": set(),
            "unclassified/new_product/file.py": set(PRODUCTS),
            ".github/workflows/ci.yml": set(PRODUCTS),
            "requirements-dev.txt": set(PRODUCTS),
            "tests/test_semantic_understanding.py": {"agent_brain"},
            "burhan_policy_gate/tests/test_real_pdf_pipeline.py": {"policy_gate"},
            "tests/test_document_sources.py": {"evidence"},
            "ebi_v01/tests/test_ebi_invariants.py": {"ebi", "policy_gate"},
            "tests/test_burhan_silent_proof_v1.py": {"evidence"},
            "benchmarks/provenance_shadow_mode.py": {"evidence"},
            "tests/test_v12_native_core.py": {"native", "npc"},
            "docs/ci/overview.md": set(),
            "tests/cei/test_state_machine.py": {"shared"},
            "burhan/types.py": set(PRODUCTS),
        }
        for path, expected in cases.items():
            actual = route(path)
            if actual != expected:
                raise SystemExit(f"routing self-test failed for {path}: {actual} != {expected}")
        changelog_cases = {
            "docs/architecture.md": False,
            "burhan/brain.py": True,
            ".github/workflows/product-isolated-ci.yml": False,
            "scripts/ci/detect_products.py": False,
            "unclassified/new_product/file.py": True,
        }
        for path, expected in changelog_cases.items():
            actual = requires_changelog(path)
            if actual != expected:
                raise SystemExit(
                    f"changelog self-test failed for {path}: {actual} != {expected}"
                )
        manual_cases = {
            "npc-brain": {"npc"},
            "policy-gate": {"policy_gate"},
            "all": set(PRODUCTS),
        }
        for product, expected in manual_cases.items():
            actual = set(PRODUCTS) if product == "all" else {MANUAL[product]}
            if actual != expected:
                raise SystemExit(f"manual routing self-test failed for {product}: {actual} != {expected}")
        print(f"routing self-test: PASS ({len(cases)} path cases, {len(manual_cases)} manual cases)")
        return 0

    if args.manual_product:
        selected = set(PRODUCTS) if args.manual_product == "all" else {MANUAL[args.manual_product]}
        paths: list[str] = []
        changelog_required = False
    else:
        paths = [line.strip() for line in sys.stdin if line.strip()]
        selected: set[str] = set()
        for path in paths:
            selected.update(route(path))
        changelog_required = any(requires_changelog(path) for path in paths)

    output = os.environ.get("GITHUB_OUTPUT")
    if output:
        with open(output, "a", encoding="utf-8") as handle:
            for product in PRODUCTS:
                handle.write(f"{product}={'true' if product in selected else 'false'}\n")
            handle.write(
                f"changelog_required={'true' if changelog_required else 'false'}\n"
            )
    print("selected_products=" + (",".join(p for p in PRODUCTS if p in selected) or "none"))
    print("changelog_required=" + str(changelog_required).lower())
    print("changed_paths=" + str(len(paths)))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
