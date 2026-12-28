PYTHON ?= python3

.PHONY: test test-agent test-python test-native test-npc-all check-version release-eval

# Default developer/CI path: validate Agent Brain only (NPC checks are opt-in).
test: test-agent

test-agent:
	$(PYTHON) -m pytest tests/test_agent_brain_paired.py tests/test_al_mizan.py tests/test_answerability.py tests/test_audit.py tests/test_covenant.py tests/test_covenant_audit.py tests/test_fact_lifecycle.py tests/test_knowledge_ledger.py tests/test_tii.py tests/test_brain.py tests/test_tii_multi_agent_persistence_isolation.py tests/test_universal_agent.py tests/test_multi_agent_governance.py tests/test_shared_cognitive_kernel.py tests/test_cognitive_cycle_cross_runtime.py tests/test_feedback_transfer.py tests/test_entity_identity.py tests/test_entity_identity_agent.py tests/test_sentience_gpt_app.py tests/test_quickstart.py -v
	@if [ -f tests/test_verification.py ]; then $(PYTHON) -m pytest tests/test_verification.py -v; fi
	@if [ -f tests/test_semantic_verification.py ]; then $(PYTHON) -m pytest tests/test_semantic_verification.py -v; fi
	$(PYTHON) -m pytest burhan/truth/tests/test_types.py burhan/truth/tests/test_npc.py burhan/truth/tests/test_agent.py burhan/truth/tests/test_robot.py burhan/truth/evaluation/test_week5.py -v
	$(PYTHON) benchmarks/covenant_latency.py --decisions 1000

# Explicit opt-in only: legacy full Python and native/NPC checks.
test-python:
	$(PYTHON) -m pytest tests/ -v

test-native:
	$(MAKE) -C burhan/core/native test test-asan

test-npc-all: test-native test-python

check-version:
	$(PYTHON) scripts/check_version_consistency.py

release-eval:
	sh scripts/build_release_eval.sh
