# SPDX-License-Identifier: GPL-3.0-only
# Clean-room KCBS-2 L1 core build. Derived from core/SPEC.md.
# make's built-in default is CC=cc, so "?=" would never select gcc; override only that default
ifeq ($(origin CC),default)
CC      := gcc
endif
CSTD   := -std=c99 -Wall -Wextra -Werror -pedantic
OPT     ?= -O2
PYTHON  ?= python3
SRC     := kcbs_core.c
HDR     := kcbs_core.h

all: kcbs_salvage libkcbs_core.so test_core_c

kcbs_salvage: kcbs_salvage.c $(SRC) $(HDR)
	$(CC) $(CSTD) $(OPT) -o $@ kcbs_salvage.c $(SRC)

libkcbs_core.so: $(SRC) $(HDR)
	$(CC) $(CSTD) $(OPT) -fPIC -shared -o $@ $(SRC)

test_core_c: test_core_c.c $(SRC) $(HDR)
	$(CC) $(CSTD) $(OPT) -o $@ test_core_c.c $(SRC)

# sanitizer builds (AddressSanitizer + UndefinedBehaviorSanitizer)
SAN := -fsanitize=address,undefined -fno-sanitize-recover=undefined -g -O1 -fno-omit-frame-pointer
kcbs_salvage_san: kcbs_salvage.c $(SRC) $(HDR)
	$(CC) $(CSTD) $(SAN) -o $@ kcbs_salvage.c $(SRC)

test_core_c_san: test_core_c.c $(SRC) $(HDR)
	$(CC) $(CSTD) $(SAN) -o $@ test_core_c.c $(SRC)

# make test: unit vectors in C, then the unittest suite (hand vectors + differential tests
# against scripts/salvage_msc_packets.py used as a black box + fuzz). KCBS_FUZZ_CASES
# (default 120) sets the number of fuzz cases; KCBS_NO_ORACLE=1 skips oracle comparisons.
# kcbs_salvage refuses an existing -o file without --force (SPEC 8.3); the tests and exhaustive.py
# always write to fresh temporary names, so nothing here needs --force.
test: kcbs_salvage libkcbs_core.so test_core_c
	./test_core_c
	$(PYTHON) test_core.py -v

# make sanitize: the same tests with the sanitizer builds
sanitize: kcbs_salvage_san test_core_c_san
	./test_core_c_san
	KCBS_SALVAGE=./kcbs_salvage_san $(PYTHON) test_core.py -v

clean:
	rm -f kcbs_salvage kcbs_salvage_san libkcbs_core.so test_core_c test_core_c_san *.o
	rm -rf __pycache__

.PHONY: all test sanitize clean
