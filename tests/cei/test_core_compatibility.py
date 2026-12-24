"""Guard the CEI boundary: importing it must not mutate core public exports."""
import unittest
import burhan


class CoreCompatibilityTests(unittest.TestCase):
    def test_existing_public_core_symbols_remain_available(self):
        for name in (
            "NPCBrain", "UniversalAgentBrain", "PortableMemorySDK",
            "AlMizanGovernance", "TruthVerifier", "TemporalKnowledgeLedger",
        ):
            self.assertTrue(hasattr(burhan, name), name)

    def test_cei_is_additive(self):
        from burhan.cei import CognitiveTaskStateMachine, ProblemSpec
        self.assertTrue(callable(CognitiveTaskStateMachine))
        self.assertTrue(callable(ProblemSpec))


if __name__ == "__main__":
    unittest.main()
