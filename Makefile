PYTHON ?= python3

.PHONY: test test-python test-native check-version release-eval

test: test-native test-python

test-native:
	$(MAKE) -C sentience/core/native test test-asan

test-python:
	$(PYTHON) -m pytest tests/ -v

check-version:
	$(PYTHON) scripts/check_version_consistency.py

release-eval:
	sh scripts/build_release_eval.sh
