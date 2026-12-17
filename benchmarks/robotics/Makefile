PYTHON ?= python3
ROOT := ../..
NATIVE_DIR := $(ROOT)/sentience/core/native

.PHONY: reproduce native test

native:
	$(MAKE) -C $(NATIVE_DIR) clean all

test:
	$(PYTHON) -m pytest $(ROOT)/tests/test_ground_robot_sim.py -q

reproduce: native
	@echo "Protocol v1 is preregistered, but the paired benchmark runner is not yet qualified."
	@echo "No benchmark results have been generated. See PROTOCOL.md and README.md."
	@exit 2
