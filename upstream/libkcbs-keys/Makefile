# SPDX-License-Identifier: GPL-2.0-or-later

KCBS_ENABLE_KEYS ?= 0
BUILD_DIR ?= /tmp/kcbs-keys-build

NON_CLEAN_GOALS := $(filter-out clean,$(if $(MAKECMDGOALS),$(MAKECMDGOALS),all))
ifneq ($(NON_CLEAN_GOALS),)
ifneq ($(KCBS_ENABLE_KEYS),1)
$(error libkcbs-keys is disabled by default; set KCBS_ENABLE_KEYS=1 to build or test)
endif
endif

ifeq ($(origin CC),default)
CC := gcc
endif
ifeq ($(origin CXX),default)
ifneq ($(findstring clang,$(CC)),)
CXX := clang++
else
CXX := g++
endif
endif
ifeq ($(origin AR),default)
AR := ar
endif
PYTHON ?= python3

C99_FLAGS := -std=c99 -O2 -Wall -Wextra -Werror -pedantic -ffp-contract=off -Iinclude -I../libkcbs-core/include
CXX11_FLAGS := -std=c++11 -O2 -Wall -Wextra -Werror -pedantic -Iinclude -I../libkcbs-core/include
SAN_FLAGS := -g -O1 -fsanitize=address,undefined -fno-omit-frame-pointer -fno-sanitize-recover=all

LIB_SRCS := \
	src/kcbs_keys_crypto.c \
	src/kcbs_keys_model.c \
	src/kcbs_keys_solve.c \
	src/kcbs_keys_text.c \
	src/kcbs_keys_ctx.c

LIB_OBJS := $(patsubst src/%.c,$(BUILD_DIR)/obj/%.o,$(LIB_SRCS))
LIB_A := $(BUILD_DIR)/libkcbs-keys.a
CORE_A := $(BUILD_DIR)/core/libkcbs-core.a

SAN_OBJS := $(patsubst src/%.c,$(BUILD_DIR)/san-obj/%.o,$(LIB_SRCS))
SAN_LIB_A := $(BUILD_DIR)/libkcbs-keys-san.a
SAN_CORE_A := $(BUILD_DIR)/core-san/libkcbs-core.a

.PHONY: all lib tests check-abi check-cpp check-vectors check-san check-tool check clean

all: lib tests

lib: $(LIB_A)

tests: $(BUILD_DIR)/test_abi $(BUILD_DIR)/test_vectors $(BUILD_DIR)/test_cpp11

$(CORE_A):
	$(MAKE) -C ../libkcbs-core BUILD_DIR=$(BUILD_DIR)/core CC="$(CC)" lib

$(SAN_CORE_A):
	$(MAKE) -C ../libkcbs-core BUILD_DIR=$(BUILD_DIR)/core-san CC="$(CC) $(SAN_FLAGS)" lib

$(BUILD_DIR)/obj/%.o: src/%.c include/kcbs_keys.h src/kcbs_keys_internal.h
	@mkdir -p $(dir $@)
	$(CC) $(C99_FLAGS) -Isrc -c $< -o $@

$(LIB_A): $(LIB_OBJS)
	@mkdir -p $(dir $@)
	$(AR) rcs $@ $^

$(BUILD_DIR)/san-obj/%.o: src/%.c include/kcbs_keys.h src/kcbs_keys_internal.h
	@mkdir -p $(dir $@)
	$(CC) $(C99_FLAGS) $(SAN_FLAGS) -Isrc -c $< -o $@

$(SAN_LIB_A): $(SAN_OBJS)
	@mkdir -p $(dir $@)
	$(AR) rcs $@ $^

$(BUILD_DIR)/test_abi: tests/test_abi.c $(LIB_A) $(CORE_A) include/kcbs_keys.h src/kcbs_keys_internal.h
	@mkdir -p $(dir $@)
	$(CC) $(C99_FLAGS) -Isrc $< $(LIB_A) $(CORE_A) -o $@

$(BUILD_DIR)/test_vectors: tests/test_vectors.c $(LIB_A) $(CORE_A) include/kcbs_keys.h src/kcbs_keys_internal.h
	@mkdir -p $(dir $@)
	$(CC) $(C99_FLAGS) -Isrc $< $(LIB_A) $(CORE_A) -o $@

$(BUILD_DIR)/test_cpp11: tests/test_cpp11.cpp $(LIB_A) $(CORE_A) include/kcbs_keys.h
	@mkdir -p $(dir $@)
	$(CXX) $(CXX11_FLAGS) $< $(LIB_A) $(CORE_A) -o $@

check-abi: $(LIB_A) $(BUILD_DIR)/test_abi
	cmp -s include/kcbs_keys.h ../spec/kcbs_keys.h
	@bad=$$(nm $(LIB_OBJS) | awk '$$2 ~ /^[BbDdC]$$/ { print }'); \
	if [ -n "$$bad" ]; then echo "Disallowed mutable/common symbols:"; echo "$$bad"; exit 1; fi
	$(BUILD_DIR)/test_abi

check-cpp: $(BUILD_DIR)/test_cpp11
	$(CC) $(C99_FLAGS) -x c -fsyntax-only include/kcbs_keys.h
	$(CXX) $(CXX11_FLAGS) -x c++ -fsyntax-only include/kcbs_keys.h
	$(BUILD_DIR)/test_cpp11

check-vectors: $(BUILD_DIR)/test_vectors
	rm -rf $(BUILD_DIR)/inputs
	PYTHONDONTWRITEBYTECODE=1 $(PYTHON) -I -B ../vectors/gen_l2_vectors.py inputs $(BUILD_DIR)/inputs
	$(BUILD_DIR)/test_vectors ../vectors $(BUILD_DIR)/inputs/tiny-model.kmtk

check-san: $(SAN_LIB_A) $(SAN_CORE_A)
	$(CC) $(C99_FLAGS) $(SAN_FLAGS) -Isrc tests/test_abi.c $(SAN_LIB_A) $(SAN_CORE_A) -o $(BUILD_DIR)/test_abi_san
	$(CC) $(C99_FLAGS) $(SAN_FLAGS) -Isrc tests/test_vectors.c $(SAN_LIB_A) $(SAN_CORE_A) -o $(BUILD_DIR)/test_vectors_san
	$(CXX) $(CXX11_FLAGS) $(SAN_FLAGS) tests/test_cpp11.cpp $(SAN_LIB_A) $(SAN_CORE_A) -o $(BUILD_DIR)/test_cpp11_san
	rm -rf $(BUILD_DIR)/inputs-san
	PYTHONDONTWRITEBYTECODE=1 $(PYTHON) -I -B ../vectors/gen_l2_vectors.py inputs $(BUILD_DIR)/inputs-san
	$(BUILD_DIR)/test_abi_san
	$(BUILD_DIR)/test_cpp11_san
	$(BUILD_DIR)/test_vectors_san ../vectors $(BUILD_DIR)/inputs-san/tiny-model.kmtk

check-tool:
	rm -rf $(BUILD_DIR)/tool-test
	mkdir -p $(BUILD_DIR)/tool-test
	PYTHONDONTWRITEBYTECODE=1 $(PYTHON) -I -B ../vectors/gen_l2_vectors.py inputs $(BUILD_DIR)/tool-test/inputs
	PYTHONDONTWRITEBYTECODE=1 $(PYTHON) -I -B -c 'import os, struct, sys, zipfile; sys.path.insert(0, os.path.abspath("../vectors")); import gen_l2_vectors as G; lp, lp0, vi, pmi = G.make_synthetic_model(); V = len(pmi); make_npy = lambda d, s, p: (lambda h: b"\x93NUMPY\x01\x00" + struct.pack("<H", len(h)) + h + p)((("{\x27descr\x27: %r, \x27fortran_order\x27: False, \x27shape\x27: %r, }" % (d, s)).encode("latin1") + b" " * ((16 - ((10 + len(("{\x27descr\x27: %r, \x27fortran_order\x27: False, \x27shape\x27: %r, }" % (d, s)).encode("latin1")) + 1) % 16)) % 16) + b"\n")); pmi_flat = [x for row in pmi for x in row]; zf = zipfile.ZipFile(sys.argv[1], "w", zipfile.ZIP_DEFLATED); zf.writestr("lp_unit.npy", make_npy("<f4", (65536,), struct.pack("<65536f", *lp))); zf.writestr("lp_unit0.npy", make_npy("<f4", (65536,), struct.pack("<65536f", *lp0))); zf.writestr("vocab_index.npy", make_npy("<i4", (65536,), struct.pack("<65536i", *vi))); zf.writestr("pmi.npy", make_npy("<f4", (V, V), struct.pack("<%df" % (V * V), *pmi_flat))); zf.close()' $(BUILD_DIR)/tool-test/synthetic.npz
	PYTHONDONTWRITEBYTECODE=1 $(PYTHON) -I -B tools/npz_to_kmtk.py $(BUILD_DIR)/tool-test/synthetic.npz $(BUILD_DIR)/tool-test/out.kmtk
	cmp -s $(BUILD_DIR)/tool-test/out.kmtk $(BUILD_DIR)/tool-test/inputs/tiny-model.kmtk
	PYTHONDONTWRITEBYTECODE=1 $(PYTHON) -I -B -c 'import math, struct, sys, zipfile; make_npy = lambda d, s, p: (lambda h: b"\x93NUMPY\x01\x00" + struct.pack("<H", len(h)) + h + p)((("{\x27descr\x27: %r, \x27fortran_order\x27: False, \x27shape\x27: %r, }" % (d, s)).encode("latin1") + b" " * ((16 - ((10 + len(("{\x27descr\x27: %r, \x27fortran_order\x27: False, \x27shape\x27: %r, }" % (d, s)).encode("latin1")) + 1) % 16)) % 16) + b"\n")); zf = zipfile.ZipFile(sys.argv[1], "w", zipfile.ZIP_DEFLATED); zf.writestr("lp_unit.npy", make_npy("<f4", (65536,), struct.pack("<65536f", *([float("nan")] + [0.0]*65535)))); zf.writestr("lp_unit0.npy", make_npy("<f4", (65536,), struct.pack("<65536f", *([0.0]*65536)))); zf.writestr("vocab_index.npy", make_npy("<i4", (65536,), struct.pack("<65536i", *([2] + [0]*65535)))); zf.writestr("pmi.npy", make_npy("<f4", (3, 3), struct.pack("<9f", *([0.0]*9)))); zf.close()' $(BUILD_DIR)/tool-test/bad_nan.npz
	! PYTHONDONTWRITEBYTECODE=1 $(PYTHON) -I -B tools/npz_to_kmtk.py $(BUILD_DIR)/tool-test/bad_nan.npz $(BUILD_DIR)/tool-test/bad_out.kmtk 2>/dev/null
	@echo "check-tool: PASS"

check: check-abi check-cpp check-vectors check-tool check-san

clean:
	rm -rf $(BUILD_DIR)
