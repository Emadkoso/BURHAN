from sentience.evaluator_demo import main


def test_five_minute_evaluator_demo_runs(capsys):
    main()
    output = capsys.readouterr().out
    assert "[1/3] Deception filtering" in output
    assert "[2/3] Temporal memory" in output
    assert "[3/3] Decision and audit trail" in output
    assert "PASS: all three evaluation checks completed." in output
