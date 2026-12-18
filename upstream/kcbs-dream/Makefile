# SPDX-License-Identifier: GPL-2.0-or-later
BUILD_DIR ?= /tmp/kcbs-dream-build
UPSTREAM ?= $(abspath ..)
DREAM_ROOT ?=
CXX ?= g++
CC ?= gcc
CFLAGS ?= -O2 -g
CXXFLAGS ?= -O2 -g

ifeq ($(strip $(DREAM_ROOT)),)
$(error DREAM_ROOT must point to an external pinned checkout of Drm-tools/dream under /tmp)
endif

DREAM_SRC := $(abspath $(DREAM_ROOT)/src)
ifeq ($(wildcard $(DREAM_SRC)/Parameter.cpp),)
$(error $(DREAM_SRC)/Parameter.cpp not found; check DREAM_ROOT)
endif

REPO_ROOT := $(abspath $(UPSTREAM)/..)
ifneq ($(filter $(REPO_ROOT)/%,$(DREAM_SRC)/),)
$(error DREAM_ROOT must stay outside the repository tree)
endif

DREAM_SOURCES := \
	Version.cpp \
	Parameter.cpp \
	ServiceInformation.cpp \
	creceivedata.cpp \
	spectrumanalyser.cpp \
	InputResample.cpp \
	IQInputFilter.cpp \
	OFDM.cpp \
	MSCMultiplexer.cpp \
	FAC/FAC.cpp \
	SDC/SDCReceive.cpp \
	SDC/audioparam.cpp \
	sync/FreqSyncAcq.cpp \
	sync/TimeSync.cpp \
	sync/TimeSyncFilter.cpp \
	sync/TimeSyncTrack.cpp \
	sync/SyncUsingPil.cpp \
	chanest/ChannelEstimation.cpp \
	chanest/ChanEstTime.cpp \
	chanest/TimeLinear.cpp \
	chanest/TimeWiener.cpp \
	ofdmcellmapping/CellMappingTable.cpp \
	ofdmcellmapping/OFDMCellMapping.cpp \
	interleaver/BlockInterleaver.cpp \
	interleaver/SymbolInterleaver.cpp \
	mlc/BitInterleaver.cpp \
	mlc/ChannelCode.cpp \
	mlc/ConvEncoder.cpp \
	mlc/EnergyDispersal.cpp \
	mlc/Metric.cpp \
	mlc/MLC.cpp \
	mlc/QAMMapping.cpp \
	mlc/TrellisUpdateMMX.cpp \
	mlc/TrellisUpdateSSE2.cpp \
	mlc/ViterbiDecoder.cpp \
	matlib/MatlibSigProToolbox.cpp \
	matlib/MatlibStdToolbox.cpp \
	resample/Resample.cpp \
	resample/ResampleFilter.cpp \
	tables/TableCarMap.cpp \
	tables/TableFAC.cpp \
	util/CRC.cpp \
	util/Utilities.cpp

DREAM_OBJS := $(addprefix $(BUILD_DIR)/dream_obj/,$(DREAM_SOURCES:.cpp=.o))
DREAM_LIB := $(BUILD_DIR)/libdream-demod.a
CORE_LIB := $(BUILD_DIR)/core/libkcbs-core.a

DREAM_CXXFLAGS := $(CXXFLAGS) -fPIC -std=c++11 -DHAVE_FFTW3 -D_POSIX_C_SOURCE=200809L \
	-I./shim -I$(DREAM_SRC)

ADAPTER_CXXFLAGS := $(CXXFLAGS) -fPIC -std=c++11 -Wall -Wextra -pedantic -Werror -DHAVE_FFTW3 \
	-D_POSIX_C_SOURCE=200809L -I./shim -I$(UPSTREAM)/kcbsd -I$(UPSTREAM)/libkcbs-core/include \
	-I$(DREAM_SRC) -I.

TEST_CFLAGS ?= -std=c++11 -Wall -Wextra -pedantic -Werror -O2 -g \
	-I$(UPSTREAM)/libkcbs-core/include -I$(UPSTREAM)/kcbsd -I.
SAN_FLAGS := -O1 -g -fno-omit-frame-pointer -fsanitize=address,undefined -fno-sanitize-recover=all

EXTRA_LDFLAGS ?=

.PHONY: all check-deps unit-test san-check check clean

all: $(BUILD_DIR)/kcbs-receiver

$(BUILD_DIR)/dream_obj/Parameter.o: $(DREAM_SRC)/Parameter.cpp shim/DrmReceiver.h
	@mkdir -p $(dir $@) $(BUILD_DIR)/dream_wrap
	cp $< $(BUILD_DIR)/dream_wrap/Parameter.cpp
	$(CXX) $(DREAM_CXXFLAGS) -c $(BUILD_DIR)/dream_wrap/Parameter.cpp -o $@

$(BUILD_DIR)/dream_obj/%.o: $(DREAM_SRC)/%.cpp shim/DrmReceiver.h
	@mkdir -p $(dir $@)
	$(CXX) $(DREAM_CXXFLAGS) -c $< -o $@

$(DREAM_LIB): $(DREAM_OBJS)
	$(AR) rcs $@ $^

$(BUILD_DIR)/sdc_parser.o: sdc_parser.cpp sdc_parser.hpp
	@mkdir -p $(BUILD_DIR)
	$(CXX) $(ADAPTER_CXXFLAGS) -c $< -o $@

$(BUILD_DIR)/dream_demod.o: dream_demod.cpp sdc_parser.hpp shim/DrmReceiver.h $(UPSTREAM)/kcbsd/demod.h $(UPSTREAM)/libkcbs-core/include/kcbs.h
	@mkdir -p $(BUILD_DIR)
	$(CXX) $(ADAPTER_CXXFLAGS) -c $< -o $@

$(BUILD_DIR)/kcbs-receiver: $(DREAM_LIB) $(BUILD_DIR)/sdc_parser.o $(BUILD_DIR)/dream_demod.o $(wildcard $(UPSTREAM)/kcbsd/*.c $(UPSTREAM)/kcbsd/*.h)
	$(MAKE) -C $(UPSTREAM)/kcbsd BUILD_DIR=$(BUILD_DIR) CC=$(CC) CXX=$(CXX) \
		CFLAGS="$(CFLAGS)" KCBS_ENABLE_KEYS=0 KCBS_ENABLE_DEMOD=1 \
		LINK=$(CXX) LDFLAGS="$(EXTRA_LDFLAGS)" \
		DEMOD_LIBS="$(BUILD_DIR)/dream_demod.o $(BUILD_DIR)/sdc_parser.o $(DREAM_LIB) -lfftw3 -lm -lpthread" \
		all

check-deps: $(BUILD_DIR)/kcbs-receiver
	@deps=$$(ldd $(BUILD_DIR)/kcbsd); \
	echo "$$deps"; \
	if echo "$$deps" | grep -iE 'libQt|fdk-aac|faad|faac|opus|evs|kcbs-keys|asound|pulse|sndfile|pcap|jack|portaudio|hamlib|gps'; then \
		echo "ERROR: forbidden library linked" >&2; exit 1; \
	fi
	@echo "PASS check-deps: codec-free, key-free, FFTW3 only"

unit-test: $(BUILD_DIR)/kcbs-receiver tests/unit_test.cpp sdc_parser.cpp sdc_parser.hpp
	$(CXX) $(TEST_CFLAGS) tests/unit_test.cpp sdc_parser.cpp $(CORE_LIB) -o $(BUILD_DIR)/unit_test
	$(BUILD_DIR)/unit_test $(UPSTREAM)/vectors
	$(MAKE) -C $(UPSTREAM)/libkcbs-core BUILD_DIR=$(BUILD_DIR)/core-san CC=$(CC) CFLAGS="$(SAN_FLAGS)" $(BUILD_DIR)/core-san/libkcbs-core.a
	$(CXX) -std=c++11 -Wall -Wextra -pedantic -Werror $(SAN_FLAGS) \
		-I$(UPSTREAM)/libkcbs-core/include -I$(UPSTREAM)/kcbsd -I. \
		tests/unit_test.cpp sdc_parser.cpp $(BUILD_DIR)/core-san/libkcbs-core.a \
		-o $(BUILD_DIR)/unit_test_san
	$(BUILD_DIR)/unit_test_san $(UPSTREAM)/vectors

san-check:
	$(MAKE) DREAM_ROOT=$(DREAM_ROOT) BUILD_DIR=$(BUILD_DIR)/san CC=$(CC) CXX=$(CXX) \
		CFLAGS="$(SAN_FLAGS)" CXXFLAGS="$(SAN_FLAGS)" EXTRA_LDFLAGS="$(SAN_FLAGS)" all
	ASAN_OPTIONS=detect_leaks=1:halt_on_error=1 UBSAN_OPTIONS=print_stacktrace=1:halt_on_error=1 \
		PYTHONDONTWRITEBYTECODE=1 python3 -I -B tests/check_dream.py $(BUILD_DIR)/san $(UPSTREAM)/vectors

check: check-deps unit-test san-check
	PYTHONDONTWRITEBYTECODE=1 python3 -I -B tests/check_dream.py $(BUILD_DIR) $(UPSTREAM)/vectors

clean:
	rm -rf $(BUILD_DIR)
