CXX := g++
CXXFLAGS := -O3 -std=c++17 -fPIC -Wall -Wextra -Werror=return-type -Iinclude
LDFLAGS := -shared

BUILD_DIR := build
TARGET := $(BUILD_DIR)/libburhan_core.so
TEST_TARGET := $(BUILD_DIR)/adapter_consumer
ASAN_TEST_OBJECT := $(BUILD_DIR)/adapter_consumer_asan.o
ASAN_TEST_TARGET := $(BUILD_DIR)/adapter_consumer_asan

all: $(TARGET)

$(BUILD_DIR):
	mkdir -p $(BUILD_DIR)

$(TARGET): src/burhan_core.cpp src/burhan_core.hpp include/burhan_c_api.h | $(BUILD_DIR)
	$(CXX) $(CXXFLAGS) $(LDFLAGS) src/burhan_core.cpp -o $(TARGET)

$(TEST_TARGET): tests/adapter_consumer.c $(TARGET)
	$(CC) -std=c99 -Wall -Wextra -Werror -pthread -Iinclude $< -L$(BUILD_DIR) -lburhan_core -o $@

test: $(TEST_TARGET)
	LD_LIBRARY_PATH=$(abspath $(BUILD_DIR)) $(TEST_TARGET)

$(ASAN_TEST_OBJECT): tests/adapter_consumer.c | $(BUILD_DIR)
	$(CC) -std=c99 -Wall -Wextra -Werror -pthread -fsanitize=address -fno-omit-frame-pointer -Iinclude -c $< -o $@

$(ASAN_TEST_TARGET): src/burhan_core.cpp src/burhan_core.hpp include/burhan_c_api.h $(ASAN_TEST_OBJECT)
	$(CXX) $(CXXFLAGS) -O1 -g -fsanitize=address -fno-omit-frame-pointer -pthread src/burhan_core.cpp $(ASAN_TEST_OBJECT) -o $@

test-asan: $(ASAN_TEST_TARGET)
	ASAN_OPTIONS=detect_leaks=1:halt_on_error=1 $(ASAN_TEST_TARGET)

clean:
	rm -rf $(BUILD_DIR)

.PHONY: all clean test test-asan
