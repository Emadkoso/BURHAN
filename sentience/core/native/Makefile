CXX := g++
SENTIENCE_DISABLE_FMA ?= 1
# This compile factor toggles all ordering fixes: A* heap, consolidate/nth_element,
# cache selection, and canonical serialization. The batch-sliced tick benchmark
# measures A* (Full) and A* + cache selection (Cached); consolidate is not forced
# under pressure, and serialization is outside the per-tick timing path.
SENTIENCE_DISABLE_ORDERING_FIXES ?= 0
FP_CONTRACT := $(if $(filter 1,$(SENTIENCE_DISABLE_FMA)),off,fast)
CXXFLAGS := -O3 -std=c++17 -fPIC -Wall -Wextra -Werror=return-type -Iinclude \
	-DSENTIENCE_DISABLE_FMA=$(SENTIENCE_DISABLE_FMA) \
	-DSENTIENCE_DISABLE_ORDERING_FIXES=$(SENTIENCE_DISABLE_ORDERING_FIXES) \
	-ffp-contract=$(FP_CONTRACT)
LDFLAGS := -shared

BUILD_DIR := build
TARGET := $(BUILD_DIR)/libsentience_core.so
TEST_TARGET := $(BUILD_DIR)/adapter_consumer
ASAN_TEST_OBJECT := $(BUILD_DIR)/adapter_consumer_asan.o
ASAN_TEST_TARGET := $(BUILD_DIR)/adapter_consumer_asan
CONSOLIDATE_STRESS_TARGET := $(BUILD_DIR)/consolidate_stress
CACHE_TIEBREAK_TARGET := $(BUILD_DIR)/cache_ordering_fixes_stress
NATIVE_PARITY_TARGET := $(BUILD_DIR)/native_parity_runner
STATE_MIGRATION_TARGET := $(BUILD_DIR)/state_migration_cross_platform
NATIVE_PERF_TARGET := $(BUILD_DIR)/native_perf_runner
BATCH_SLICED_PERF_TARGET := $(BUILD_DIR)/batch_sliced_perf_runner
BELIEF_BUDGET_TARGET := $(BUILD_DIR)/belief_update_budget

all: $(TARGET)

$(BUILD_DIR):
	mkdir -p $(BUILD_DIR)

$(TARGET): src/sentience_core.cpp src/sentience_core.hpp include/sentience_c_api.h | $(BUILD_DIR)
	$(CXX) $(CXXFLAGS) $(LDFLAGS) src/sentience_core.cpp -o $(TARGET)

$(TEST_TARGET): tests/adapter_consumer.c $(TARGET)
	$(CC) -std=c99 -Wall -Wextra -Werror -pthread -Iinclude $< -L$(BUILD_DIR) -lsentience_core -o $@

test: $(TEST_TARGET) $(BELIEF_BUDGET_TARGET) test-self-fail-gate
	LD_LIBRARY_PATH=$(abspath $(BUILD_DIR)) $(TEST_TARGET)
	$(BELIEF_BUDGET_TARGET)

# CLI-only exit code 2 is deliberately distinct in meaning from SentienceStatus;
# this target verifies both synthetic mapping and a real 200-cycle 1 us run.
test-self-fail-gate: $(BATCH_SLICED_PERF_TARGET)
	@set +e; ./$(BATCH_SLICED_PERF_TARGET) --self-test-fail-gate; status=$?; set -e; \\
	if [ "$status" -ne 2 ]; then echo "FAIL: synthetic self-test returned $status, expected 2"; exit 1; fi
	@set +e; ./$(BATCH_SLICED_PERF_TARGET) --self-test-real-fail-gate; status=$?; set -e; \\
	if [ "$status" -ne 2 ]; then echo "FAIL: real 200-cycle self-test returned $status, expected 2"; exit 1; fi

$(ASAN_TEST_OBJECT): tests/adapter_consumer.c | $(BUILD_DIR)
	$(CC) -std=c99 -Wall -Wextra -Werror -pthread -fsanitize=address -fno-omit-frame-pointer -Iinclude -c $< -o $@

$(ASAN_TEST_TARGET): src/sentience_core.cpp src/sentience_core.hpp include/sentience_c_api.h $(ASAN_TEST_OBJECT)
	$(CXX) $(CXXFLAGS) -O1 -g -fsanitize=address -fno-omit-frame-pointer -pthread src/sentience_core.cpp $(ASAN_TEST_OBJECT) -o $@

test-asan: $(ASAN_TEST_TARGET)
	ASAN_OPTIONS=detect_leaks=1:halt_on_error=1 $(ASAN_TEST_TARGET)

$(CONSOLIDATE_STRESS_TARGET): tests/consolidate_stress.cpp src/sentience_core.cpp src/sentience_core.hpp include/sentience_c_api.h | $(BUILD_DIR)
	$(CXX) $(CXXFLAGS) -pthread src/sentience_core.cpp tests/consolidate_stress.cpp -o $@

test-consolidate-stress: $(CONSOLIDATE_STRESS_TARGET)
	$(CONSOLIDATE_STRESS_TARGET)

$(CACHE_TIEBREAK_TARGET): tests/cache_ordering_fixes_stress.cpp src/sentience_core.cpp src/sentience_core.hpp include/sentience_c_api.h | $(BUILD_DIR)
	$(CXX) $(CXXFLAGS) -pthread src/sentience_core.cpp tests/cache_ordering_fixes_stress.cpp -o $@

test-cache-ordering_fixes: $(CACHE_TIEBREAK_TARGET)
	$(CACHE_TIEBREAK_TARGET)

$(NATIVE_PARITY_TARGET): tests/native_parity.cpp src/sentience_core.cpp src/sentience_core.hpp include/sentience_c_api.h | $(BUILD_DIR)
	$(CXX) $(CXXFLAGS) -pthread src/sentience_core.cpp tests/native_parity.cpp -o $@

native-parity-runner: $(NATIVE_PARITY_TARGET)

$(STATE_MIGRATION_TARGET): tests/state_migration_cross_platform.cpp src/sentience_core.cpp src/sentience_core.hpp include/sentience_c_api.h | $(BUILD_DIR)
	$(CXX) $(CXXFLAGS) -Isrc -pthread src/sentience_core.cpp tests/state_migration_cross_platform.cpp -o $@

state-migration-tool: $(STATE_MIGRATION_TARGET)

$(NATIVE_PERF_TARGET): tests/native_perf.cpp src/sentience_core.cpp src/sentience_core.hpp include/sentience_c_api.h | $(BUILD_DIR)
	$(CXX) $(CXXFLAGS) -pthread src/sentience_core.cpp tests/native_perf.cpp -o $@

$(BELIEF_BUDGET_TARGET): tests/belief_update_budget.cpp src/sentience_core.cpp src/sentience_core.hpp include/sentience_c_api.h | $(BUILD_DIR)
	$(CXX) $(CXXFLAGS) -Isrc -pthread src/sentience_core.cpp tests/belief_update_budget.cpp -o $@

native-perf-runner: $(NATIVE_PERF_TARGET)

$(BATCH_SLICED_PERF_TARGET): tests/batch_sliced_perf.cpp src/sentience_core.cpp src/sentience_core.hpp include/sentience_c_api.h | $(BUILD_DIR)
	$(CXX) $(CXXFLAGS) -pthread src/sentience_core.cpp tests/batch_sliced_perf.cpp -o $@

batch-sliced-perf-runner: $(BATCH_SLICED_PERF_TARGET)

clean:
	rm -rf $(BUILD_DIR)

.PHONY: all clean test test-self-fail-gate test-asan test-consolidate-stress test-cache-ordering_fixes state-migration-tool native-perf-runner batch-sliced-perf-runner
