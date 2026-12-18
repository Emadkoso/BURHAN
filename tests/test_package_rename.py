import importlib.util

from burhan import AgentBrain, NPCBrain, TruthVerifier, UniversalAgentBrain


def test_burhan_public_identity_imports():
    assert NPCBrain.__name__ == "NPCBrain"
    assert AgentBrain is UniversalAgentBrain
    assert TruthVerifier.__name__ == "TruthVerifier"
    assert importlib.util.find_spec("burhan") is not None


def test_legacy_top_level_package_is_not_provided():
    assert importlib.util.find_spec("sentience") is None
