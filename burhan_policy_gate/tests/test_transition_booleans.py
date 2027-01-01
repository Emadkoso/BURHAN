"""JSON booleans must not be inferred from truthy strings or numbers."""
import unittest

from policy_gate.engine import parse_transition


def transition():
    return {
        "transition_id": "t1",
        "boundary_level": "claim",
        "input_claims": [{"claim_id": "a", "statement": "input"}],
        "output_claim": {"claim_id": "b", "statement": "output"},
        "assumptions": [{"assumption_id": "s"}],
    }


class TransitionBooleanTests(unittest.TestCase):
    def test_boolean_values_are_preserved(self):
        raw = transition()
        raw["input_claims"][0]["verified"] = False
        raw["output_claim"]["declared_as_fact"] = False
        raw["assumptions"][0]["verified"] = True
        parsed = parse_transition(raw)
        self.assertFalse(parsed.input_claims[0].verified)
        self.assertFalse(parsed.output_claim.declared_as_fact)
        self.assertTrue(parsed.assumptions[0].verified)

    def test_rejects_non_boolean_values(self):
        for section, key in (
            ("input", "verified"),
            ("output", "declared_as_fact"),
            ("assumption", "verified"),
            ("assumption", "disclosed_as_fact"),
            ("root", "bridging_evidence_verified"),
            ("root", "order_sensitive"),
        ):
            for value in ("false", "true", 0, 1, None, [], {}):
                with self.subTest(section=section, key=key, value=value):
                    raw = transition()
                    target = {
                        "input": raw["input_claims"][0],
                        "output": raw["output_claim"],
                        "assumption": raw["assumptions"][0],
                        "root": raw,
                    }[section]
                    target[key] = value
                    with self.assertRaises(ValueError):
                        parse_transition(raw)


if __name__ == "__main__":
    unittest.main()
