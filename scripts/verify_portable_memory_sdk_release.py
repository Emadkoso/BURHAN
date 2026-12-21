#!/usr/bin/env python3
"""Build and verify the BURHAN distribution in an isolated environment.

Run from the repository root:
    python scripts/verify_portable_memory_sdk_release.py

This is an executable release gate. It does not publish artifacts or contact a
model provider. It requires the 'build' package to be installed beforehand.
"""
from __future__ import annotations

import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import venv
import zipfile


ROOT = Path(__file__).resolve().parents[1]


def run(command: list[str], *, cwd: Path, env: dict[str, str] | None = None) -> str:
    completed = subprocess.run(
        command,
        cwd=str(cwd),
        env=env,
        text=True,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        check=False,
    )
    if completed.returncode:
        raise RuntimeError(
            "Command failed (exit %d): %r\n%s"
            % (completed.returncode, command, completed.stdout)
        )
    return completed.stdout


def python_in(venv_dir: Path) -> Path:
    if os.name == "nt":
        return venv_dir / "Scripts" / "python.exe"
    return venv_dir / "bin" / "python"


def main() -> int:
    with tempfile.TemporaryDirectory(prefix="burhan-sdk-release-") as temporary:
        work = Path(temporary)
        dist = work / "dist"
        dist.mkdir()
        build_output = run(
            [sys.executable, "-m", "build", "--wheel", "--outdir", str(dist)],
            cwd=ROOT,
        )
        wheels = sorted(dist.glob("*.whl"))
        if len(wheels) != 1:
            raise RuntimeError("Expected exactly one wheel; found: %r" % wheels)
        wheel = wheels[0]

        with zipfile.ZipFile(wheel) as archive:
            names = set(archive.namelist())
            required = {
                "burhan/__init__.py",
                "burhan/portable_memory.py",
                "burhan/fact_lifecycle.py",
                "burhan/universal_agent.py",
            }
            missing = sorted(required - names)
            if missing:
                raise RuntimeError("Wheel is missing required package files: %r" % missing)

        isolated = work / "venv"
        venv.EnvBuilder(with_pip=True, clear=True).create(isolated)
        isolated_python = python_in(isolated)
        run(
            [str(isolated_python), "-m", "pip", "install", "--no-deps", str(wheel)],
            cwd=work,
        )

        store = work / "restart-memory.json"
        first = """
import json, sys
from burhan import PortableMemorySDK
class Model:
    def __call__(self, messages):
        return json.dumps({"response": "offline", "tool_call": None})
sdk = PortableMemorySDK(Model(), agent_id="release-smoke-agent", storage_path=sys.argv[1])
result = sdk.remember("site-1", "operating_mode", "active")
assert result["status"] == "recorded", result
print("WRITE_OK")
"""
        second = """
import json, sys
from burhan import PortableMemorySDK
class Model:
    def __call__(self, messages):
        return json.dumps({"response": "offline", "tool_call": None})
sdk = PortableMemorySDK(Model(), agent_id="release-smoke-agent", storage_path=sys.argv[1])
before = sdk.recall("site-1", "operating_mode", include_history=True)
assert before["facts"] and before["facts"][0]["value"] == "active", before
sdk.remember("site-1", "operating_mode", "maintenance", update=True)
print("RESTART_READ_AND_CORRECTION_OK")
"""
        third = """
import json, sys
from burhan import PortableMemorySDK
class Model:
    def __call__(self, messages):
        return json.dumps({"response": "offline", "tool_call": None})
sdk = PortableMemorySDK(Model(), agent_id="release-smoke-agent", storage_path=sys.argv[1])
result = sdk.recall("site-1", "operating_mode", include_history=True)
fact = result["facts"][0]
assert fact["value"] == "maintenance", result
assert fact["history"] and fact["history"][0]["value"] == "active", result
print("SECOND_RESTART_HISTORY_OK")
"""
        for source in (first, second, third):
            run([str(isolated_python), "-c", source, str(store)], cwd=work)

        version = run(
            [
                str(isolated_python),
                "-c",
                "from importlib.metadata import version; "
                "import burhan; "
                "print(version('burhan')); "
                "print(burhan.PortableMemorySDK.__name__)",
            ],
            cwd=work,
        ).strip().splitlines()

        print("BUILD: PASS")
        print("WHEEL CONTENTS: PASS")
        print("ISOLATED INSTALL: PASS")
        print("PROCESS RESTART PERSISTENCE: PASS")
        print("CORRECTION HISTORY AFTER RESTART: PASS")
        print("DISTRIBUTION METADATA: %s" % version[0])
        print("PUBLIC SDK IMPORT: %s" % version[1])
        print("WHEEL: %s" % wheel.name)
        print("BUILD OUTPUT:\n%s" % build_output)
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except Exception as exc:
        print("RELEASE VERIFICATION: FAIL", file=sys.stderr)
        print(str(exc), file=sys.stderr)
        raise SystemExit(1)
