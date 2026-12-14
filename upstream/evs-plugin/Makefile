# SPDX-License-Identifier: MIT
# Linux, GNU make and GCC or Clang.
BUILD := /tmp/kcbs-evs-plugin-build
CFLAGS ?= -O2
AUDIT ?= 0
EVS_INCLUDES ?= -isystem $(EVS_ROOT)/lib_com -isystem $(EVS_ROOT)/lib_dec -isystem $(EVS_ROOT)/lib_enc
EVS_HEADER ?= prot.h
EVS_SOURCES ?= $(if $(EVS_ROOT),$(filter-out %/decoder.c,$(wildcard $(EVS_ROOT)/lib_com/*.c $(EVS_ROOT)/lib_dec/*.c)))
STRICT := -Wall -Wextra -pedantic -Werror
COMMON := -std=c99 -fPIC -ffp-contract=off -fvisibility=hidden
WRAPPER = $(CFLAGS) $(COMMON) $(STRICT) -Iinclude -Isrc -DKCBS_WITH_AUDIT=$(AUDIT)
OUT = $(BUILD)/$(if $(MOCK),mock,local)-$(AUDIT)
LIB = $(OUT)/kcbs-evs.so
NAMES := kcbs_evs_abi kcbs_evs_open kcbs_evs_frame kcbs_evs_close
ifeq ($(AUDIT),1)
NAMES += kcbs_evs_audit
endif

ifeq ($(MOCK),1)
EVS_INCLUDES := -Itests
EVS_HEADER := mock.h
EVS_SOURCES := tests/mock.c
endif

.PHONY: all test check check-bin smoke
all:
	@case "$(AUDIT)" in 0|1) ;; *) echo "Set AUDIT to 0 or 1"; exit 1;; esac
ifneq ($(MOCK),1)
	@test -n "$(EVS_ROOT)" && test -d "$(EVS_ROOT)" && test -n "$(EVS_SOURCES)" || \
	    { echo "Set EVS_ROOT to your local floating-point decoder source tree"; exit 1; }
endif
	mkdir -p $(OUT)
	$(CC) $(WRAPPER) -c src/plugin.c -o $(OUT)/plugin.o
	$(CC) $(EVS_INCLUDES) $(WRAPPER) -include $(EVS_HEADER) -c src/decoder.c -o $(OUT)/decoder.o
	$(CC) -E -P -x c -DKCBS_WITH_AUDIT=$(AUDIT) exports.map -o $(OUT)/exports.map
	$(CC) $(CFLAGS) $(EVS_INCLUDES) $(COMMON) -ffunction-sections -fdata-sections \
	    -shared -Wl,-z,defs,--gc-sections \
	    -Wl,--version-script=$(OUT)/exports.map -o $(LIB) \
	    $(OUT)/plugin.o $(OUT)/decoder.o $(EVS_SOURCES) -lm
	printf '%s\n' $(NAMES) | LC_ALL=C sort > $(OUT)/expected
	nm -D --defined-only -j $(LIB) | LC_ALL=C sort > $(OUT)/actual
	diff -u $(OUT)/expected $(OUT)/actual

# Mock-only targets. Interpose calls only in the test executable.
WRAPS := -Wl,--wrap=calloc,--wrap=decoder_create,--wrap=decoder_step,--wrap=decoder_release
SAN := -fsanitize=address,undefined -fno-sanitize-recover=all -fno-omit-frame-pointer
check-bin:
	mkdir -p $(OUT)
	$(CC) $(WRAPPER) $(EXTRA) -Itests -include mock.h -c src/decoder.c -o $(OUT)/checked.o
	$(CC) $(WRAPPER) $(EXTRA) -UNDEBUG src/plugin.c tests/check.c tests/mock.c \
	    $(OUT)/checked.o $(WRAPS) -o $(OUT)/check
	$(OUT)/check

smoke: all
	$(CC) $(WRAPPER) -UNDEBUG tests/load.c -ldl -o $(OUT)/load
	$(OUT)/load $(LIB) $(AUDIT)

test:
	$(CC) -std=c99 $(STRICT) -x c -fsyntax-only include/kcbs_evs.h
	$(CXX) -std=c++11 $(STRICT) -x c++ -fsyntax-only include/kcbs_evs.h
	$(MAKE) MOCK=1 AUDIT=0 smoke
	$(MAKE) MOCK=1 AUDIT=1 smoke
	$(MAKE) MOCK=1 AUDIT=1 check-bin
	$(MAKE) MOCK=1 AUDIT=1 EXTRA="-O1 -g $(SAN)" check-bin

check:
	$(MAKE) CC=gcc CXX=g++ test
	$(MAKE) CC=clang CXX=clang++ test
