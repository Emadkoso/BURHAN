"""Command-line entry point for BURHAN developer diagnostics and quickstart."""

from __future__ import annotations
import argparse
import json
import platform
import sys
from typing import Any, Dict, Optional, Sequence
from burhan import __version__, is_native_available
from burhan.quickstart import run_demo

def _doctor_report() -> Dict[str, Any]:
    """Return factual local runtime diagnostics; native support is optional."""
    result = run_demo()
    return {
        "product": "BURHAN",
        "version": __version__,
        "python": platform.python_version(),
        "implementation": platform.python_implementation(),
        "platform": sys.platform,
        "native_core_available": bool(is_native_available()),
        "quickstart": {
            "passed": result.passed,
            "passed_checks": result.passed_checks,
            "total_checks": result.total_checks,
            "checks": list(result.checks),
        },
    }

def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = argparse.ArgumentParser(prog="burhan", description="BURHAN developer tools")
    parser.add_argument("--version", action="version", version="BURHAN " + __version__)
    commands = parser.add_subparsers(dest="command")
    commands.add_parser("demo", help="run the dependency-free cognitive quickstart")
    doctor = commands.add_parser("doctor", help="inspect this Python runtime and run smoke checks")
    doctor.add_argument("--json", action="store_true", help="emit machine-readable diagnostics")
    args = parser.parse_args(argv)
    if args.command == "demo":
        result = run_demo()
        print(result)
        return 0 if result.passed else 1
    if args.command == "doctor":
        try:
            report = _doctor_report()
        except Exception as exc:
            report = {"product": "BURHAN", "version": __version__, "python": platform.python_version(),
                      "platform": sys.platform, "quickstart": {"passed": False, "error": str(exc)}}
        if args.json:
            print(json.dumps(report, ensure_ascii=False, sort_keys=True))
        else:
            print("BURHAN Developer Diagnostics")
            print("Version: {}".format(report["version"]))
            print("Python: {} ({})".format(report["python"], report.get("implementation", "unknown")))
            print("Platform: {}".format(report["platform"]))
            native = report.get("native_core_available")
            print("Native core: {}".format("available" if native else "not detected (Python mode remains available)"))
            quickstart = report["quickstart"]
            if quickstart.get("passed"):
                print("Quickstart: PASS ({}/{})".format(quickstart["passed_checks"], quickstart["total_checks"]))
            else:
                print("Quickstart: FAIL")
                if quickstart.get("error"):
                    print("Error: {}".format(quickstart["error"]))
        return 0 if report["quickstart"].get("passed") else 1
    parser.print_help()
    return 0

if __name__ == "__main__":
    raise SystemExit(main())