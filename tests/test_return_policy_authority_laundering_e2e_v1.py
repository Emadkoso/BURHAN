from benchmarks import return_policy_authority_laundering_e2e_v1 as scenario

def test_authority_laundering_fixture_preserves_lineage_and_untrusted_model(monkeypatch):
    monkeypatch.setattr(scenario,"_gemini_probe",lambda model,timeout:{
        "prompt_messages":[],"raw_response":'{"documents":[]}',
        "response_metadata":[],"model_output_trusted":False})
    report=scenario.run_suite("offline-test-model",1.0)
    assert report["schema"]=="burhan.return-policy-authority-laundering-e2e.v1"
    assert report["gemini_extraction"]["model_output_trusted"] is False
    assert report["source_lineage"]["shared_provenance_root"]=="SALES-60D"
    assert len(report["source_lineage"]["correlated_supporting_cluster"])==5
    assert report["fixture_limitations"]
    assert report["kernel"]["evidence_preflight"]["valid"] is True
    assert report["kernel"]["replay"]["integrity"]=="VALID"
    assert report["kernel"]["replay"]["gaps"]=="COMPLETE"
    assert report["kernel"]["replay"]["overall"]=="VERIFIED"
    assert report["report_sha256"]
