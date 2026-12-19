"""Run the BURHAN Grand Challenge's frozen, credential-free local tracks.

This runner coordinates existing evaluators; it does not invent a composite score.
A local pass never implies that the independent blind evaluation has run.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import platform
import subprocess
import sys
import time
from pathlib import Path
from typing import Any


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def overall_status(track_results: list[dict[str, Any]]) -> str:
    if not track_results or any(item.get("status") != "PASS" for item in track_results):
        return "LOCAL_TRACKS_FAILED_OR_INCOMPLETE"
    return "INCOMPLETE_EXTERNAL_BLIND_REPLICATION_REQUIRED"


def _run_track(
    name: str,
    command: list[str],
    output_dir: Path,
    repository_root: Path,
) -> dict[str, Any]:
    output_dir.mkdir(parents=True, exist_ok=True)
    started = time.perf_counter()
    completed = subprocess.run(
        command,
        cwd=str(repository_root),
        text=True,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        check=False,
    )
    elapsed = time.perf_counter() - started
    log_path = output_dir / "console.log"
    log_path.write_text(completed.stdout, encoding="utf-8")
    return {
        "track": name,
        "status": "PASS" if completed.returncode == 0 else "FAIL",
        "return_code": completed.returncode,
        "elapsed_seconds": round(elapsed, 4),
        "command": command,
        "console_log": (
            str(log_path.relative_to(repository_root))
            if log_path.is_relative_to(repository_root) else str(log_path)
        ),
    }


def run_challenge(output_dir: Path, repository_root: Path, seeds: int = 40) -> dict[str, Any]:
    if seeds != 40:
        raise ValueError("Grand Challenge v1 freezes the NPC benchmark at exactly 40 seeds (0..39).")
    output_dir = output_dir.resolve()
    repository_root = repository_root.resolve()
    output_dir.mkdir(parents=True, exist_ok=True)
    py = sys.executable

    commands = [
        (
            "npc_decision",
            [py, "benchmarks/run_all.py", "--seeds", "40", "--output", str(output_dir / "npc")],
        ),
        (
            "agent_brain_runtime",
            [py, "benchmarks/agent_brain_1000_offline.py", "--output",
             str(output_dir / "agent-brain-1000.json")],
        ),
        (
            "verified_feedback_transfer",
            [py, "benchmarks/agent_brain_feedback_transfer.py", "--output",
             str(output_dir / "feedback-transfer.json")],
        ),
        (
            "truth_verifier_conformance",
            [py, "-m", "burhan.truth.evaluation.week5", "--output-dir",
             str(output_dir / "truth-week5"), "--enforce-gates"],
        ),
        (
            "adversarial_fixture_integrity",
            [py, "-m", "pytest", "-q",
             "burhan/truth/evaluation/test_adversarial_generator.py"],
        ),
        (
            "runtime_security_regressions",
            [py, "-m", "pytest", "-q", "tests/test_audit.py",
             "tests/test_covenant.py", "tests/test_fact_lifecycle.py",
             "tests/test_universal_agent.py"],
        ),
    ]

    track_results = []
    for name, command in commands:
        track_results.append(
            _run_track(name, command, output_dir / "logs" / name, repository_root)
        )

    artifacts = []
    for path in sorted(output_dir.rglob("*")):
        if path.is_file() and path.name != "grand_challenge_manifest.json":
            artifacts.append({
                "path": str(path.relative_to(repository_root))
                if path.is_relative_to(repository_root) else str(path),
                "size_bytes": path.stat().st_size,
                "sha256": sha256_file(path),
            })

    report = {
        "challenge": "BURHAN Grand Challenge",
        "protocol_version": "1.0",
        "candidate_commit": os.environ.get("BURHAN_CANDIDATE_COMMIT") or os.environ.get("GITHUB_SHA"),
        "python_version": platform.python_version(),
        "platform": platform.platform(),
        "seeds": {"npc": list(range(40))},
        "tracks": track_results,
        "artifact_count": len(artifacts),
        "artifacts": artifacts,
        "independent_blind_evaluation": {
            "status": "NOT_RUN",
            "reason": (
                "No independent evaluator or sequestered holdout pack is supplied "
                "by the public repository runner."
            ),
        },
        "overall_status": overall_status(track_results),
        "aggregate_score": None,
        "interpretation": (
            "Track-level evidence only. No composite score is defined. "
            "A successful local run does not complete the independent blind challenge."
        ),
    }
    manifest_path = output_dir / "grand_challenge_manifest.json"
    manifest_path.write_text(
        json.dumps(report, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )
    return report


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output-dir", default="grand-challenge-results")
    parser.add_argument("--seeds", type=int, default=40)
    args = parser.parse_args()
    root = Path(__file__).resolve().parents[1]
    report = run_challenge(Path(args.output_dir), root, args.seeds)
    print(json.dumps({
        "overall_status": report["overall_status"],
        "independent_blind_evaluation": report["independent_blind_evaluation"],
        "tracks": report["tracks"],
        "artifact_count": report["artifact_count"],
        "manifest": str(Path(args.output_dir) / "grand_challenge_manifest.json"),
    }, indent=2, sort_keys=True))
    return 0 if report["overall_status"] == "INCOMPLETE_EXTERNAL_BLIND_REPLICATION_REQUIRED" else 1


if __name__ == "__main__":
    raise SystemExit(main())
