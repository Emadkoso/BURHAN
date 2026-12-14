CXX := g++
CXXFLAGS := -O3 -std=c++17 -fPIC -Wall -Wextra -Werror=return-type -Iinclude
LDFLAGS := -shared

BUILD_DIR := build
TARGET := $(BUILD_DIR)/libsentience_core.so
TEST_TARGET := $(BUILD_DIR)/adapter_consumer
ASAN_TEST_OBJECT := $(BUILD_DIR)/adapter_consumer_asan.o
ASAN_TEST_TARGET := $(BUILD_DIR)/adapter_consumer_asan
BASELINE_RUNNER := $(BUILD_DIR)/native_baseline_runner
NO_FP_CONTRACT_RUNNER := $(BUILD_DIR)/native_baseline_runner_no_fp_contract
RESERVE256_RUNNER := $(BUILD_DIR)/native_baseline_runner_reserve256
RESERVE512_RUNNER := $(BUILD_DIR)/native_baseline_runner_reserve512
LOAD85_RUNNER := $(BUILD_DIR)/native_baseline_runner_load85
BASELINE_SOURCES := src/sentience_core.cpp tests/native_baseline.cpp tests/allocation_telemetry.cpp

all: $(TARGET)

$(BUILD_DIR):
	mkdir -p $(BUILD_DIR)

$(TARGET): src/sentience_core.cpp src/sentience_core.hpp include/sentience_c_api.h | $(BUILD_DIR)
	$(CXX) $(CXXFLAGS) $(LDFLAGS) src/sentience_core.cpp -o $(TARGET)

$(TEST_TARGET): tests/adapter_consumer.c $(TARGET)
	$(CC) -std=c99 -Wall -Wextra -Werror -pthread -Iinclude $< -L$(BUILD_DIR) -lsentience_core -o $@

test: $(TEST_TARGET)
	LD_LIBRARY_PATH=$(abspath $(BUILD_DIR)) $(TEST_TARGET)

$(ASAN_TEST_OBJECT): tests/adapter_consumer.c | $(BUILD_DIR)
	$(CC) -std=c99 -Wall -Wextra -Werror -pthread -fsanitize=address -fno-omit-frame-pointer -Iinclude -c $< -o $@

$(ASAN_TEST_TARGET): src/sentience_core.cpp src/sentience_core.hpp include/sentience_c_api.h $(ASAN_TEST_OBJECT)
	$(CXX) $(CXXFLAGS) -O1 -g -fsanitize=address -fno-omit-frame-pointer -pthread src/sentience_core.cpp $(ASAN_TEST_OBJECT) -o $@

test-asan: $(ASAN_TEST_TARGET)
	ASAN_OPTIONS=detect_leaks=1:halt_on_error=1 $(ASAN_TEST_TARGET)

$(BASELINE_RUNNER): $(BASELINE_SOURCES) src/sentience_core.hpp include/sentience_c_api.h tests/allocation_telemetry.h | $(BUILD_DIR)
	$(CXX) $(CXXFLAGS) -DSENTIENCE_ENABLE_CACHE_DIAGNOSTICS=1 -pthread $(BASELINE_SOURCES) -o $@

baseline-runner: $(BASELINE_RUNNER)

$(NO_FP_CONTRACT_RUNNER): $(BASELINE_SOURCES) src/sentience_core.hpp include/sentience_c_api.h tests/allocation_telemetry.h | $(BUILD_DIR)
	$(CXX) $(CXXFLAGS) -ffp-contract=off -DSENTIENCE_ENABLE_CACHE_DIAGNOSTICS=1 -pthread $(BASELINE_SOURCES) -o $@

baseline-runner-no-fp-contract: $(NO_FP_CONTRACT_RUNNER)

$(RESERVE256_RUNNER): $(BASELINE_SOURCES) src/sentience_core.hpp include/sentience_c_api.h tests/allocation_telemetry.h | $(BUILD_DIR)
	$(CXX) $(CXXFLAGS) -DSENTIENCE_BELIEF_MAP_INITIAL_SLOTS=512 -DSENTIENCE_BELIEF_MAP_LOAD_PERCENT=70 -DSENTIENCE_ENABLE_CACHE_DIAGNOSTICS=1 -pthread $(BASELINE_SOURCES) -o $@

$(RESERVE512_RUNNER): $(BASELINE_SOURCES) src/sentience_core.hpp include/sentience_c_api.h tests/allocation_telemetry.h | $(BUILD_DIR)
	$(CXX) $(CXXFLAGS) -DSENTIENCE_BELIEF_MAP_INITIAL_SLOTS=1024 -DSENTIENCE_BELIEF_MAP_LOAD_PERCENT=70 -DSENTIENCE_ENABLE_CACHE_DIAGNOSTICS=1 -pthread $(BASELINE_SOURCES) -o $@

$(LOAD85_RUNNER): $(BASELINE_SOURCES) src/sentience_core.hpp include/sentience_c_api.h tests/allocation_telemetry.h | $(BUILD_DIR)
	$(CXX) $(CXXFLAGS) -DSENTIENCE_BELIEF_MAP_INITIAL_SLOTS=256 -DSENTIENCE_BELIEF_MAP_LOAD_PERCENT=85 -DSENTIENCE_ENABLE_CACHE_DIAGNOSTICS=1 -pthread $(BASELINE_SOURCES) -o $@

reserve-sizing-runners: $(RESERVE256_RUNNER) $(RESERVE512_RUNNER) $(LOAD85_RUNNER)

clean:
	rm -rf $(BUILD_DIR)

.PHONY: all clean test test-asan baseline-runner baseline-runner-no-fp-contract reserve-sizing-runners
