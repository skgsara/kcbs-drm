# SPDX-License-Identifier: GPL-2.0-or-later
BUILD_DIR ?= /tmp/kcbsd-build
UPSTREAM ?= $(abspath ..)
KCBS_ENABLE_KEYS ?= 0
KCBS_ENABLE_DEMOD ?= 0
CFLAGS ?= -O2 -g
WARN = -std=c99 -Wall -Wextra -pedantic -Werror
INCLUDES = -I$(UPSTREAM)/libkcbs-core/include -I$(UPSTREAM)/spec -I.
DEFINES = -D_POSIX_C_SOURCE=200809L -DKCBS_ENABLE_KEYS=$(KCBS_ENABLE_KEYS) -DKCBS_ENABLE_DEMOD=$(KCBS_ENABLE_DEMOD)
FLAGS = $(CPPFLAGS) $(DEFINES) $(INCLUDES) $(CFLAGS) $(WARN)
CORE = $(BUILD_DIR)/core/libkcbs-core.a
KEYS = $(BUILD_DIR)/keys/libkcbs-keys.a
LIBS = $(CORE)
LINK ?= $(CC)
DEMOD_LIBS ?=
SOURCES = main.c util.c json.c sha.c formats.c input.c receiver.c output.c status.c report.c
ifeq ($(KCBS_ENABLE_KEYS),1)
INCLUDES := -I$(UPSTREAM)/libkcbs-keys/include $(INCLUDES)
SOURCES += keys.c
FLAGS += -pthread
LIBS := $(KEYS) $(LIBS) -ldl -lm
else ifneq ($(KCBS_ENABLE_KEYS),0)
$(error KCBS_ENABLE_KEYS must be 0 or 1)
endif
ifeq ($(KCBS_ENABLE_DEMOD),1)
SOURCES += demod_host.c
LIBS := $(LIBS) $(DEMOD_LIBS) -lm
else ifneq ($(KCBS_ENABLE_DEMOD),0)
$(error KCBS_ENABLE_DEMOD must be 0 or 1)
endif
ifeq ($(KCBS_ENABLE_KEYS)-$(KCBS_ENABLE_DEMOD),1-1)
$(error KCBS_ENABLE_KEYS=1 with KCBS_ENABLE_DEMOD=1 is not supported yet)
endif
OBJS = $(addprefix $(BUILD_DIR)/obj/,$(SOURCES:.c=.o))

$(BUILD_DIR)/obj/%.o: %.c
	mkdir -p $(BUILD_DIR)/obj
	$(CC) $(FLAGS) -c $< -o $@

.PHONY: all libraries check
all: libraries $(OBJS)
	$(LINK) $(OBJS) $(LIBS) $(LDFLAGS) $(LDLIBS) -o $(BUILD_DIR)/kcbsd
	ln -sf kcbsd $(BUILD_DIR)/kcbs-receiver
	ln -sf kcbsd $(BUILD_DIR)/dream

libraries:
	mkdir -p $(BUILD_DIR)
	$(MAKE) -C $(UPSTREAM)/libkcbs-core BUILD_DIR=$(BUILD_DIR)/core $(CORE)
ifeq ($(KCBS_ENABLE_KEYS),1)
	$(MAKE) -C $(UPSTREAM)/libkcbs-keys BUILD_DIR=$(BUILD_DIR)/keys KCBS_ENABLE_KEYS=1 $(KEYS)
endif

.PHONY: test stubs
test: check
check: all stubs
	$(CC) $(FLAGS) tests/probe.c util.c json.c formats.c $(CORE) $(LDFLAGS) $(LDLIBS) -o $(BUILD_DIR)/probe
	PYTHONDONTWRITEBYTECODE=1 python3 -I -B tests/check.py $(BUILD_DIR) $(UPSTREAM)/vectors $(KCBS_ENABLE_KEYS)

stubs: libraries
ifeq ($(KCBS_ENABLE_KEYS),1)
	$(CC) $(WARN) -x c -fsyntax-only $(UPSTREAM)/spec/kcbs_evs.h
	$(CXX) -std=c++11 -Wall -Wextra -pedantic -Werror -x c++ -fsyntax-only $(UPSTREAM)/spec/kcbs_evs.h
	$(CC) $(FLAGS) -ffp-contract=off -fvisibility=hidden -fPIC -shared -Wl,--version-script=tests/stub.map -DWITH_AUDIT=0 tests/stub.c -o $(BUILD_DIR)/stub0.so
	$(CC) $(FLAGS) -ffp-contract=off -fvisibility=hidden -fPIC -shared -Wl,--version-script=tests/stub.map -DWITH_AUDIT=1 tests/stub.c -o $(BUILD_DIR)/stub1.so
	$(CC) $(FLAGS) -DWITH_AUDIT=0 tests/test_stub.c $(BUILD_DIR)/stub0.so $(LDFLAGS) -o $(BUILD_DIR)/test0
	$(CC) $(FLAGS) -DWITH_AUDIT=1 tests/test_stub.c $(BUILD_DIR)/stub1.so $(LDFLAGS) -o $(BUILD_DIR)/test1
	$(BUILD_DIR)/test0
	$(BUILD_DIR)/test1
endif
