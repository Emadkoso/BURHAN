#!/usr/bin/env python3
"""Fail-closed validator for the Product CI gate GitHub Actions job."""
from __future__ import annotations

import os
import sys
from collections.abc import Mapping

SELECTIONS = {
    "NPC_SELECTED": ("NPC_NATIVE_RESULT", "NPC_PYTHON_RESULT"),
    "NATIVE_SELECTED": ("NPC_NATIVE_RESULT", "NPC_PYTHON_RESULT"),
    "AGENT_SELECTED": ("AGENT_RESULT",),
    "POLICY_SELECTED": ("POLICY_RESULT",),
    "WARRANT_SELECTED": ("WARRANT_RESULT",),
    "EBI_SELECTED": ("EBI_RESULT",),
    "EVIDENCE_SELECTED": ("EVIDENCE_RESULT",),
    "TRUTH_SELECTED": ("TRUTH_RESULT",),
    "DOTNET_SELECTED": ("DOTNET_RESULT",),
    "RESEARCH_SELECTED": ("RESEARCH_RESULT",),
    "SHARED_SELECTED": ("SHARED_RESULT",),
    "PACKAGE_SELECTED": ("PACKAGE_RESULT",),
}


def validate(env: Mapping[str, str]) -> list[str]:
    """Return every gate violation; an empty list means the gate may pass."""
    errors: list[str] = []
    for name in ("NPC_SELECTED", "NATIVE_SELECTED", "AGENT_SELECTED",
                 "POLICY_SELECTED", "WARRANT_SELECTED", "EBI_SELECTED",
                 "EVIDENCE_SELECTED", "TRUTH_SELECTED", "DOTNET_SELECTED",
                 "RESEARCH_SELECTED", "SHARED_SELECTED", "PACKAGE_SELECTED"):
        if env.get(name) not in ("true", "false"):
            errors.append(f"invalid or missing product selection: {name}")

    if env.get("CHANGELOG_REQUIRED") not in ("true", "false"):
        errors.append("invalid or missing changelog requirement: CHANGELOG_REQUIRED")

    for name, label in (("CHANGES_RESULT", "Change detection"),
                        ("ROUTER_RESULT", "Routing self-test")):
        if env.get(name) != "success":
            errors.append(f"{label} did not pass (result={env.get(name, '')!r})")

    if (
        env.get("EVENT_NAME") == "pull_request"
        and env.get("CHANGELOG_REQUIRED") == "true"
        and env.get("CHANGELOG_RESULT") != "success"
    ):
        errors.append(
            f"Changelog contract did not pass "
            f"(result={env.get('CHANGELOG_RESULT', '')!r})"
        )

    checked: set[str] = set()
    for selection, results in SELECTIONS.items():
        if env.get(selection) != "true":
            continue
        for result_name in results:
            if result_name in checked:
                continue
            checked.add(result_name)
            if env.get(result_name) != "success":
                errors.append(
                    f"{result_name} required by {selection} did not pass "
                    f"(result={env.get(result_name, '')!r})"
                )
    return errors


def main() -> int:
    errors = validate(os.environ)
    if errors:
        for error in errors:
            print(f"::error::{error}", file=sys.stderr)
        return 1
    print("Product CI gate: PASS")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
