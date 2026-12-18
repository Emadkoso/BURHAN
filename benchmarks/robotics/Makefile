PYTHON ?= python3
ROOT := ../..
NATIVE_DIR := $(ROOT)/sentience/core/native

.PHONY: reproduce native test

native:
	$(MAKE) -C $(NATIVE_DIR) clean all

test:
	cd $(ROOT) && $(PYTHON) -m pytest tests/test_ground_robot_sim.py benchmarks/robotics/test_planners.py benchmarks/robotics/test_native_adapter.py benchmarks/robotics/test_ambiguous_corridor.py -q

reproduce: native test
	cd $(ROOT) && PYTHONPATH=. $(PYTHON) -m benchmarks.robotics.run_benchmark
	cd $(ROOT) && PYTHONPATH=. $(PYTHON) -m benchmarks.robotics.ambiguous_corridor
