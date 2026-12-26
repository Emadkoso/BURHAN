"""Standalone unittest suite for burhan_warrant.engine (Covenant ABI v1).

PR-ready for `tests/test_burhan_warrant.py` on Emadkoso/BURHAN (main).
Matches updated engine.py including bool rejection on error_cost and
upstream_truth_status gate on CONTESTED/UNKNOWN.
"""

import hashlib
import json
import unittest

from burhan_warrant import WarrantABIError, evaluate_warrant


def _base_req(**overrides) -> dict:
    req = {
        "schema_version": "warrant.v1",
        "request_id": "REQ_001",
        "upstream_truth_status": "OK",
        "premises": [
            {
                "premise_id": "P1",
                "source_id": "SRC_LAB_01",
                "evidence_span": "Compound X reduced target marker in vitro.",
                "verified": True,
                "supports_relation": "predictive",
                "scope": "in_vitro",
                "link_status": "explicit",
            }
        ],
        "decision": {
            "target_relation": "interventional",
            "target_scope": "human_clinical",
            "error_cost": 0.9,
            "assumptions": [],
        },
        "evidence_registry": [],
        "available_tests": [
            {"test_id": "T_1", "action": "verify_interventional_identification", "cost": 4.0},
            {"test_id": "T_2", "action": "verify_cross_population_transportability", "cost": 3.0},
            {"test_id": "T_3", "action": "verify_bridging_assumption_provenance", "cost": 2.0},
            {"test_id": "T_4", "action": "clarify_ambiguous_premise_links", "cost": 1.0},
        ],
    }
    req.update(overrides)
    return req


class TestBurhanWarrantEngine(unittest.TestCase):
    def test_lab_to_human_rejected_as_insufficient_warrant(self):
        res = evaluate_warrant(_base_req())
        self.assertEqual(res["verdict"], "INSUFFICIENT_WARRANT")
        self.assertEqual(res["warrant_location"], "relation_mismatch")
        self.assertEqual(res["missing_evidence_test_id"], "T_1")
        self.assertFalse(res["validity_bounds"]["world_verified_promotion"])

    def test_valid_direct_premise_justified_and_sealed(self):
        req = _base_req(
            decision={
                "target_relation": "predictive",
                "target_scope": "in_vitro",
                "error_cost": 0.3,
                "assumptions": [],
            }
        )
        res = evaluate_warrant(req)
        self.assertEqual(res["verdict"], "JUSTIFIED")
        body = dict(res)
        rec = body.pop("output_sha256")
        self.assertEqual(rec, hashlib.sha256(json.dumps(body, sort_keys=True).encode()).hexdigest())

    def test_valid_resolvable_bridge_justified(self):
        req = _base_req(
            decision={
                "target_relation": "interventional",
                "target_scope": "human_clinical",
                "error_cost": 0.9,
                "assumptions": [
                    {
                        "assumption_id": "A1",
                        "premise_id": "P1",
                        "evidence_ref": "EV_CLIN_01",
                        "status": "VERIFIED",
                        "source_verified": True,
                        "bridges_relation": "interventional",
                        "bridges_scope": "human_clinical",
                    }
                ],
            },
            evidence_registry=[
                {
                    "evidence_id": "EV_CLIN_01",
                    "source_id": "SRC_PHASE3_TRIAL",
                    "evidence_span": "Randomized human clinical trial confirmed efficacy and safety.",
                    "premise_id": "P1",
                    "assumption_id": "A1",
                    "verified": True,
                }
            ],
        )
        res = evaluate_warrant(req)
        self.assertEqual(res["verdict"], "JUSTIFIED")
        self.assertEqual(res["resolved_evidence_ids"], ["EV_CLIN_01"])

    def test_cross_premise_stitch_and_orphan_bridge_rejected(self):
        stitch = _base_req(
            premises=[
                {"premise_id": "P1", "source_id": "S1", "evidence_span": "x", "verified": True, "supports_relation": "interventional", "scope": "in_vitro", "link_status": "explicit"},
                {"premise_id": "P2", "source_id": "S2", "evidence_span": "y", "verified": True, "supports_relation": "predictive", "scope": "human_clinical", "link_status": "explicit"},
            ]
        )
        self.assertEqual(evaluate_warrant(stitch)["verdict"], "INSUFFICIENT_WARRANT")
        self.assertEqual(evaluate_warrant(stitch)["warrant_location"], "scope_mismatch")

        orphan = _base_req(
            decision={
                "target_relation": "interventional",
                "target_scope": "human_clinical",
                "error_cost": 0.9,
                "assumptions": [
                    {
                        "assumption_id": "A_ORPHAN",
                        "premise_id": "P_MISSING",
                        "evidence_ref": "EV_CLIN_01",
                        "status": "VERIFIED",
                        "source_verified": True,
                        "bridges_relation": "interventional",
                        "bridges_scope": "human_clinical",
                    }
                ],
            },
            evidence_registry=[
                {
                    "evidence_id": "EV_CLIN_01",
                    "source_id": "SRC_PHASE3",
                    "evidence_span": "span",
                    "premise_id": "P_MISSING",
                    "assumption_id": "A_ORPHAN",
                    "verified": True,
                }
            ],
        )
        self.assertEqual(evaluate_warrant(orphan)["verdict"], "INSUFFICIENT_WARRANT")

    def test_unresolvable_bridge_becomes_conditional(self):
        req = _base_req(
            decision={
                "target_relation": "interventional",
                "target_scope": "human_clinical",
                "error_cost": 0.9,
                "assumptions": [
                    {
                        "assumption_id": "A1",
                        "premise_id": "P1",
                        "evidence_ref": "EV_NOT_FOUND",
                        "status": "VERIFIED",
                        "source_verified": True,
                        "bridges_relation": "interventional",
                        "bridges_scope": "human_clinical",
                    }
                ],
            }
        )
        res = evaluate_warrant(req)
        self.assertEqual(res["verdict"], "CONDITIONALLY_JUSTIFIED")
        self.assertEqual(res["missing_evidence_test_id"], "T_3")

    def test_upstream_conflict_blocks_justified_and_never_promotes(self):
        req = _base_req(
            upstream_truth_status="CONTESTED",
            decision={
                "target_relation": "predictive",
                "target_scope": "in_vitro",
                "error_cost": 0.5,
                "assumptions": [],
            },
        )
        res = evaluate_warrant(req)
        self.assertNotEqual(res["verdict"], "JUSTIFIED")
        self.assertEqual(res["validity_bounds"]["upstream_truth_status"], "CONTESTED")
        self.assertTrue(res["validity_bounds"]["conflicts_preserved"])
        self.assertFalse(res["validity_bounds"]["world_verified_promotion"])

    def test_abi_rejects_bad_schema_version_and_bool_error_cost(self):
        with self.assertRaises(WarrantABIError):
            evaluate_warrant(_base_req(schema_version="warrant.v0"))
        with self.assertRaises(WarrantABIError):
            evaluate_warrant(
                _base_req(
                    decision={
                        "target_relation": "predictive",
                        "target_scope": "in_vitro",
                        "error_cost": True,
                        "assumptions": [],
                    }
                )
            )


if __name__ == "__main__":
    unittest.main()
    