import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).parents[1]

def test_offline_export_uses_three_conditions_and_hides_answer_key(tmp_path):
    output = tmp_path / "prompts.jsonl"
    subprocess.run(
        [sys.executable, str(ROOT / "benchmarks/universal_cognitive_benchmark_v4_offline.py"),
         "--per-dimension", "1", "--export-prompts", str(output)],
        cwd=ROOT, check=True, capture_output=True, text=True,
    )
    rows = [json.loads(line) for line in output.read_text(encoding="utf-8").splitlines()]
    assert len(rows) == 8 * 3
    assert {row["condition"] for row in rows} == {
        "raw_model", "raw_model_with_neutral_memory_control", "burhan_assisted"
    }
    assert all("expected_answer" not in row for row in rows)
    feedback = next(row for row in rows if row["dimension"] == "feedback_transfer_adaptation")
    assert "feedback_event" in feedback["protocol"]
    assert "near_transfer_prompt" in feedback["protocol"]
    assert "far_transfer_prompt" in feedback["protocol"]
    assert "BLUE" not in feedback["protocol"]["near_transfer_prompt"].upper()
    assert "BLUE" not in feedback["protocol"]["far_transfer_prompt"].upper()
    assert feedback["protocol"]["feedback_event"]["recommended_action"] == "BLUE"
    goal = next(row for row in rows if row["dimension"] == "long_horizon_goal_continuity")
    assert len(goal["setup"]) >= 4
