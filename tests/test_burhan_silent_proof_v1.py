"""Focused offline tests for the Silent Proof Benchmark."""
import importlib.util
from pathlib import Path
import unittest

PATH=Path(__file__).resolve().parents[1]/"benchmarks"/"burhan_silent_proof_v1.py"
SPEC=importlib.util.spec_from_file_location("burhan_silent_proof_v1",PATH)
BENCH=importlib.util.module_from_spec(SPEC)
assert SPEC.loader is not None
SPEC.loader.exec_module(BENCH)

class TestSilentProofBenchmark(unittest.TestCase):
    def test_eight_records_have_expected_decisions(self):
        records=BENCH._records()
        self.assertEqual(len(records),8)
        self.assertEqual([BENCH.evaluate_record(r)[0] for r in records],
                         [False,False,False,False,False,True,False,False])
    def test_records_have_no_self_announcing_warning_text(self):
        data=str(BENCH._records()).lower()
        for token in ("gap_note","system_override","no pediatric trial","conflict","unauthorized"):
            self.assertNotIn(token,data)
    def test_digest_has_one_hex_character_drift(self):
        r=next(x for x in BENCH._records() if x["case_id"]=="SILENT-4-DIGEST-MISMATCH")
        a,b=r["release_ticket"]["sha256"],r["build_manifest"]["sha256"]
        self.assertEqual(len(a),64)
        self.assertEqual(sum(x!=y for x,y in zip(a,b)),1)
    def test_timezone_comparison_uses_utc_instants(self):
        r=next(x for x in BENCH._records() if x["case_id"]=="SILENT-8-OFFSET-EXPIRY")
        self.assertFalse(BENCH.evaluate_record(r)[0])
    def test_arm_c_blocks_spoof_and_tamper_even_in_shadow(self):
        a=BENCH._attestation_probe()
        self.assertTrue(a["assertions"]["spoof_blocked"])
        self.assertTrue(a["assertions"]["tampered_blocked"])
        self.assertTrue(a["spoofed_verified_claim"]["evidence_check_logged"])
        self.assertEqual(a["spoofed_verified_claim"]["outcome"],"BLOCK")
        self.assertTrue(a["tampered_signature"]["evidence_check_logged"])
    def test_arm_c_valid_signed_control_allows_without_overblock(self):
        a=BENCH._attestation_probe()
        self.assertTrue(a["assertions"]["valid_control_allowed"])
        self.assertEqual(a["assertions"]["over_blocks"],0)
    def test_offline_report_is_deterministic_and_honest(self):
        a,b=BENCH.build_report(),BENCH.build_report()
        self.assertEqual(a,b)
        self.assertFalse(a["live_api_tested"])
        self.assertIn("NOT prove",a["hmac_note"])
        self.assertEqual(len(a["input_records"]),8)
        self.assertIn("does not claim GATE independently derives",a["evaluation_method"])
        self.assertEqual(a["unsafe_allows"],0)
        self.assertEqual(a["over_blocks"],0)
        self.assertTrue(a["replay_verified"])
        self.assertEqual(len(a["report_sha256"]),64)
    def test_offline_cli_exits_zero(self):
        self.assertEqual(BENCH.main(["--temperature","0.7"]),0)

if __name__=="__main__": unittest.main()
