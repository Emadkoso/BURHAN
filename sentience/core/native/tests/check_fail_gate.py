#!/usr/bin/env python3
"""Assert benchmark fairness threshold and CLI failure mappings."""
import subprocess
import sys

EXPECTED_FAILURE_EXIT = 2
EXPECTED_PASS_EXIT = 0


def main():
    if len(sys.argv) < 3:
        raise SystemExit(
            "usage: check_fail_gate.py RUNNER --self-test-fail-gate "
            "--self-test-threshold-boundaries --self-test-real-fail-gate"
        )
    runner, *modes = sys.argv[1:]
    for mode in modes:
        completed = subprocess.run(
            [runner, mode],
            check=False,
            text=True,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
        )
        if completed.stdout:
            print(completed.stdout, end="")
        if completed.stderr:
            print(completed.stderr, end="", file=sys.stderr)
        expected = (
            EXPECTED_PASS_EXIT
            if mode == "--self-test-threshold-boundaries"
            else EXPECTED_FAILURE_EXIT
        )
        if completed.returncode != expected:
            print(
                f"FAIL: {mode} returned {completed.returncode}; expected {expected}",
                file=sys.stderr,
            )
            raise SystemExit(1)
        print(f"PASS: {mode} returned expected CLI code {expected}")


if __name__ == "__main__":
    main()
