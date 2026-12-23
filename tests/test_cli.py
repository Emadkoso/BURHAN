"""Contract tests for the BURHAN developer CLI."""
import json
from burhan.cli import main

def test_demo_command_passes(capsys):
    assert main(["demo"]) == 0
    assert "PASS (3/3)" in capsys.readouterr().out

def test_doctor_json_reports_platform_and_quickstart(capsys):
    assert main(["doctor", "--json"]) == 0
    report = json.loads(capsys.readouterr().out)
    assert report["product"] == "BURHAN"
    assert report["version"]
    assert report["python"]
    assert report["platform"]
    assert report["quickstart"]["passed"] is True
    assert report["quickstart"]["passed_checks"] == 3
    assert report["quickstart"]["total_checks"] == 3
    assert isinstance(report["native_core_available"], bool)

def test_doctor_text_is_clear_when_native_core_is_optional(capsys, monkeypatch):
    import burhan.cli as cli
    monkeypatch.setattr(cli, "is_native_available", lambda: False)
    assert main(["doctor"]) == 0
    output = capsys.readouterr().out
    assert "Native core: not detected" in output
    assert "Python mode remains available" in output
    assert "Quickstart: PASS (3/3)" in output