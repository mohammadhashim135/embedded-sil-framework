CC := gcc
CXX := g++
CFLAGS := -std=c11 -O2 -Wall -Wextra -Werror -pedantic -Iembedded/include
CXXFLAGS := -std=c++17 -O2 -Wall -Wextra -Werror -Iembedded/include
LDFLAGS := -lm

BUILD_DIR := build
LIB_SRCS := \
	embedded/src/sensor_interface.c \
	embedded/src/state_manager.c \
	embedded/src/fault_manager.c \
	embedded/src/engine_monitor.c \
	embedded/src/sil_protocol.c
LIB_OBJS := $(patsubst embedded/src/%.c,$(BUILD_DIR)/%.o,$(LIB_SRCS))

TARGET := $(BUILD_DIR)/diesel_ecu
TEST_BIN := $(BUILD_DIR)/test_c_units

.PHONY: all test clean

all: $(TARGET)

$(BUILD_DIR):
	mkdir -p $(BUILD_DIR)

$(BUILD_DIR)/%.o: embedded/src/%.c | $(BUILD_DIR)
	$(CC) $(CFLAGS) -c $< -o $@

$(TARGET): embedded/src/main.c $(LIB_OBJS) | $(BUILD_DIR)
	$(CC) $(CFLAGS) $< $(LIB_OBJS) -o $@ $(LDFLAGS)

$(TEST_BIN): tests/unit/test_c_modules.cpp $(LIB_OBJS) | $(BUILD_DIR)
	$(CXX) $(CXXFLAGS) $< $(LIB_OBJS) -o $@ $(LDFLAGS)

test: $(TARGET) $(TEST_BIN)
	./$(TEST_BIN)

clean:
	rm -rf $(BUILD_DIR)
