# SPDX-License-Identifier: GPL-2.0-or-later
CC ?= gcc
CXX ?= g++
AR ?= ar
CFLAGS ?= -std=c99 -Wall -Wextra -pedantic -Werror -O2
CXXFLAGS ?= -std=c++11 -Wall -Wextra -pedantic -Werror -O2
SANFLAGS ?= -fsanitize=address,undefined -fno-omit-frame-pointer -g

BUILD_DIR ?= /tmp/kcbs-build
VECTORS_DIR ?= ../vectors
SETS_DIR ?= /tmp/kcbs-sets-inputs
VEC_TMP ?= /tmp/kcbs-vec-tmp

INCS := -Iinclude -Isrc -Iharness

LIB_SRCS := src/kcbs_crc.c src/kcbs_pool.c src/kcbs_ctx.c
LIB_OBJS := $(BUILD_DIR)/kcbs_crc.o $(BUILD_DIR)/kcbs_pool.o $(BUILD_DIR)/kcbs_ctx.o
LIB_ARCH := $(BUILD_DIR)/libkcbs-core.a

HARNESS_BIN := $(BUILD_DIR)/kcbs_harness
TEST_ABI_BIN := $(BUILD_DIR)/test_abi
TEST_VEC_BIN := $(BUILD_DIR)/test_vectors
TEST_CPP_BIN := $(BUILD_DIR)/test_cpp11

.PHONY: all lib harness tests check-abi check-cpp check-vectors check-san clean

all: lib $(HARNESS_BIN)

lib: $(LIB_ARCH)

$(BUILD_DIR):
	mkdir -p $(BUILD_DIR)

$(BUILD_DIR)/kcbs_crc.o: src/kcbs_crc.c src/kcbs_internal.h include/kcbs.h | $(BUILD_DIR)
	$(CC) $(CFLAGS) -Iinclude -Isrc -c $< -o $@

$(BUILD_DIR)/kcbs_pool.o: src/kcbs_pool.c src/kcbs_internal.h include/kcbs.h | $(BUILD_DIR)
	$(CC) $(CFLAGS) -Iinclude -Isrc -c $< -o $@

$(BUILD_DIR)/kcbs_ctx.o: src/kcbs_ctx.c src/kcbs_internal.h include/kcbs.h | $(BUILD_DIR)
	$(CC) $(CFLAGS) -Iinclude -Isrc -c $< -o $@

$(LIB_ARCH): $(LIB_OBJS)
	$(AR) rcs $@ $^

$(BUILD_DIR)/sha256.o: harness/sha256.c harness/sha256.h | $(BUILD_DIR)
	$(CC) $(CFLAGS) -Iharness -c $< -o $@

$(HARNESS_BIN): harness/kcbs_harness.c $(BUILD_DIR)/sha256.o $(LIB_ARCH)
	$(CC) $(CFLAGS) $(INCS) harness/kcbs_harness.c $(BUILD_DIR)/sha256.o $(LIB_ARCH) -o $@

$(TEST_ABI_BIN): tests/test_abi.c $(LIB_ARCH)
	$(CC) $(CFLAGS) -Iinclude tests/test_abi.c $(LIB_ARCH) -o $@

$(TEST_VEC_BIN): tests/test_vectors.c $(BUILD_DIR)/sha256.o $(LIB_ARCH)
	$(CC) $(CFLAGS) $(INCS) tests/test_vectors.c $(BUILD_DIR)/sha256.o $(LIB_ARCH) -o $@

$(TEST_CPP_BIN): tests/test_cpp11.cpp include/kcbs.h $(LIB_ARCH)
	$(CXX) $(CXXFLAGS) -Iinclude tests/test_cpp11.cpp $(LIB_ARCH) -o $@

tests: $(HARNESS_BIN) $(TEST_ABI_BIN) $(TEST_VEC_BIN) $(TEST_CPP_BIN)

check-abi: $(TEST_ABI_BIN)
	$(TEST_ABI_BIN)

check-cpp: $(TEST_CPP_BIN)
	$(TEST_CPP_BIN)

check-vectors: $(HARNESS_BIN) $(TEST_VEC_BIN)
	mkdir -p $(VEC_TMP)
	$(TEST_VEC_BIN) --vectors $(VECTORS_DIR) --harness $(HARNESS_BIN) --tmp-dir $(VEC_TMP)

check-sets: $(HARNESS_BIN) $(TEST_VEC_BIN)
	mkdir -p $(VEC_TMP)
	$(TEST_VEC_BIN) --vectors $(VECTORS_DIR) --sets-dir $(SETS_DIR) --harness $(HARNESS_BIN) --tmp-dir $(VEC_TMP)

check-san: | $(BUILD_DIR)
	$(CC) -std=c99 -Wall -Wextra -pedantic -Werror $(SANFLAGS) $(INCS) $(LIB_SRCS) tests/test_abi.c -o $(BUILD_DIR)/test_abi_san
	$(BUILD_DIR)/test_abi_san

clean:
	rm -rf $(BUILD_DIR)
