#!/usr/bin/env python3
"""Assert benchmark CLI fail-gate modes return the documented CLI-only code 2."""
import subprocess
import sys

EXPECTED_EXIT = 2


def main():
    if len(sys.argv) < 3:
        raise SystemExit(
            "usage: check_fail_gate.py RUNNER --self-test-fail-gate "
            "--self-test-real-fail-gate"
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
        if completed.returncode != EXPECTED_EXIT:
            print(
                f"FAIL: {mode} returned {completed.returncode}; "
                f"expected CLI-only exit code {EXPECTED_EXIT}",
                file=sys.stderr,
            )
            raise SystemExit(1)
        print(f"PASS: {mode} returned CLI-only exit code {EXPECTED_EXIT}")


if __name__ == "__main__":
    main()
