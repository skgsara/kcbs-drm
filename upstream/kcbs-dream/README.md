<!-- SPDX-License-Identifier: GPL-2.0-or-later -->
# Offline Dream demodulator for `kcbs-receiver`

Status: confirmed by owner ([owner-decisions-dream-2026-12-20.md](../../docs/owner-decisions-dream-2026-12-20.md)); verified by independent verifier ([PARITY-PROVENANCE.md](PARITY-PROVENANCE.md)).

`upstream/kcbs-dream/` builds a local, offline Digital Radio Mondiale (DRM) demodulator backend for `kcbs-receiver` using an external pinned checkout of `Drm-tools/dream`. It reads 48 kHz signed 16-bit little-endian (CS16 LE) in-phase and quadrature (I/Q) pairs on standard input, emits one-to-one silent stereo frames on standard output, feeds raw decoded main service channel (MSC) records directly to `libkcbs-core` (`upstream/libkcbs-core/include/kcbs.h`), and serves `kcbs-status-1` JavaScript Object Notation (JSON) telemetry over `--status-socket`.

The default build in [`upstream/kcbsd/`](../kcbsd/README.md) (`KCBS_ENABLE_DEMOD=0`) stays unchanged: its `kcbs-receiver` and `dream` entry points advertise `demod: no` and exit 2 on operational flags. Combined `KCBS_ENABLE_KEYS=1` and `KCBS_ENABLE_DEMOD=1` builds are rejected in `upstream/kcbsd/Makefile` until layer 2 receiver support is implemented.

## Scope and boundaries

- Layer 1 only (`KCBS_ENABLE_KEYS=0`, `kcbs-status-1`): no key layer (`libkcbs-keys`), no models, no key recovery, and text checksums were not run.
- Codec-free: no 3rd Generation Partnership Project (3GPP) Enhanced Voice Services (EVS) source, Fraunhofer FDK-AAC, Opus, FAAD2, FAAC, Qt, or audio decoding. Zero frames are sent to an audio decoder, and no audio quality claim is made.
- Links only against Fastest Fourier Transform in the West 3 (`libfftw3`) plus standard C/C++ runtime and math libraries.
- Does not vendor or patch Dream source inside this repository. Dream stays in an external directory under `/tmp` passed via `DREAM_ROOT`. To keep `Parameter.cpp` and `dream_demod.cpp` on one shared `CDRMReceiver` definition without modifying Dream source, [`Makefile`](Makefile) stages an unmodified copy of Dream's `Parameter.cpp` into `$(BUILD_DIR)/dream_wrap/Parameter.cpp` so `#include "DrmReceiver.h"` resolves [`shim/DrmReceiver.h`](shim/DrmReceiver.h) instead of Dream's `src/DrmReceiver.h`.
- Keeps any local `dream` symlink out of `PATH` so ordinary DRM in host configurations continues using stock Dream.

## External prerequisites

- System packages: `libfftw3-dev` (plus `libclang-rt-18-dev` when running Clang sanitizers), Python 3 (`python3`), and Node.js (`node`) for the OpenWebRX+ `MetaPanel.js` panel check.
- External Dream checkout at revision `7b38ce59637a588960f7f379ca36f1851f68ce6e` (`Drm-tools/dream`, GNU General Public License Software Package Data Exchange (SPDX) identifier `GPL-2.0-or-later`), placed outside the repository tree under `/tmp`.

## Build and local verification commands

Prepare an external Dream checkout and run the GNU Compiler Collection (GCC) and Clang build checks outside the repository. Setting `make check` runs dependency checks (`check-deps`), C++11 unit and AddressSanitizer plus UndefinedBehaviorSanitizer (ASan/UBSan) parser checks (`unit-test`), a full-binary ASan/UBSan build and `check_dream.py` run covering `kcbs-receiver` (`san-check`), and `check_dream.py` on the main binary:

```bash
D=$(mktemp -d /tmp/kcbs-dream-build.XXXXXX)
git clone --depth 1 https://github.com/Drm-tools/dream.git "$D/dream-src"
git -C "$D/dream-src" fetch --depth 1 origin 7b38ce59637a588960f7f379ca36f1851f68ce6e
git -C "$D/dream-src" checkout --detach 7b38ce59637a588960f7f379ca36f1851f68ce6e

# Keep the default demod:no build alongside for comparison
make -C upstream/kcbsd BUILD_DIR="$D/nodemod" KCBS_ENABLE_KEYS=0 KCBS_ENABLE_DEMOD=0 all

# GCC Dream build + unit tests + full-binary ASan/UBSan + process checks
make -j4 -C upstream/kcbs-dream DREAM_ROOT="$D/dream-src" BUILD_DIR="$D/dream-gcc" check

# Clang Dream build + unit tests + full-binary ASan/UBSan + process checks
make -j4 -C upstream/kcbs-dream DREAM_ROOT="$D/dream-src" BUILD_DIR="$D/dream-clang" CC=clang CXX=clang++ check
```

To verify offline I/Q decoding against the bundled 2026-03-16 recordings (`recordings/*.wav`) and unmodified reference dumps (`dumps/*.msc.bin`):

```bash
cc -std=c99 -O2 -Wall -Wextra -Werror upstream/kcbs-dream/tests/iq_resample.c -lm -o "$D/iq_resample"
c++ -std=c++11 -O2 -Wall -Wextra -Werror -DHAVE_FFTW3 -Iupstream/libkcbs-core/include -Iupstream/kcbsd \
    upstream/kcbs-dream/tests/dump_msc.cpp "$D/dream-gcc/dream_demod.o" "$D/dream-gcc/sdc_parser.o" \
    "$D/dream-gcc/libdream-demod.a" "$D/dream-gcc/core/libkcbs-core.a" -lfftw3 -lm -lpthread -o "$D/dump_msc"

"$D/iq_resample" --seconds 45 recordings/hl5ntr.ddns.net_2026-03-16T19_49_43Z_3205.000_iq.wav "$D/iq_194943_45s.raw"
"$D/iq_resample" recordings/hl5ntr.ddns.net_2026-03-16T19_49_43Z_3205.000_iq.wav "$D/iq_194943.raw"
"$D/iq_resample" recordings/hl5ntr.ddns.net_2026-03-16T19_51_14Z_3205.000_iq.wav "$D/iq_195114.raw"
"$D/iq_resample" recordings/hl5ntr.ddns.net_2026-03-16T19_53_42Z_3205.000_iq.wav "$D/iq_195342.raw"

PYTHONDONTWRITEBYTECODE=1 python3 -I -B upstream/kcbs-dream/tests/compare_dumps.py "$D/dream-gcc" . "$D"
```

To verify both OpenWebRX+ (`9bfc9212f51c2f6088052a2f114c8e34da4dc908`) and original OpenWebRX (`640c5b0b3e19b10d823a7ee703f2a683ec848eac`) offline against the `demod: no` and `demod: yes` binaries (after fetching the pinned host files listed in [the OpenWebRX+ provenance](../adapters/openwebrx-plus/PROVENANCE.md) and [the OpenWebRX provenance](../adapters/openwebrx/PROVENANCE.md) under `$D/owrx-plus` and `$D/owrx-orig`):

```bash
PYTHONDONTWRITEBYTECODE=1 python3 -I -B upstream/kcbs-dream/tests/check_owrx.py \
    --plus-dir "$D/owrx-plus" \
    --orig-dir "$D/owrx-orig" \
    --nodemod-bin "$D/nodemod/kcbs-receiver" \
    --demod-bin "$D/dream-gcc/kcbs-receiver" \
    --iq "$D/iq_194943.raw"
```

## Measured behavior and known limits

- Observed service and codec scope: offline replay of all three 2026-03-16 recordings confirms KCBS-2 service identifier `A00002` (`"조선중앙제2라지오방송"`, detection state `"signalling"`) in domain `1`, Mode `B`, `10.0 kHz` bandwidth, `16-QAM` (16-state quadrature amplitude modulation) service description channel (SDC) and MSC, short interleaver, protection A `0` / B `1`. Text checksums were not run, zero frames were sent to an audio decoder, and no audio quality claim is made.
- Frame numbering and timing fields: [`dream_demod.cpp`](dream_demod.cpp) increments `seq` once per decoded multiplex frame within each continuous frame-sync lock epoch, clears fast access channel (FAC) and SDC caches unconditionally and calls `kcbs_end_source()` (when a source is open) whenever `FSync` leaves `RX_OK`, and sets `flags = 0` so rule B applies. Because `seq` counts Dream MSC output iterations rather than independently tracking orthogonal frequency-division multiplexing (OFDM) frame clock steps inside a single lock epoch without `FSync` loss, any internal frame skip without an `FSync` transition is not independently detected. In [`upstream/kcbsd/demod_host.c`](../kcbsd/demod_host.c), `rx_time_us` is populated with host `CLOCK_REALTIME` Coordinated Universal Time (UTC) microseconds via `utc_us()`, while [`tests/dump_msc.cpp`](tests/dump_msc.cpp) supplies deterministic synthetic UTC timestamps starting at `1773690583000000` (incremented by `400000` microseconds per pushed 400 ms block); `freq_hz` is `0` because Dream CLI flags carry no center frequency.
- OpenWebRX+ panel status indicator convention: in the pinned OpenWebRX+ user interface (`htdocs/lib/MetaPanel.js`), `DrmMetaPanel.prototype.setIndicator` assigns Cascading Style Sheets (CSS) class `drm-on` for values `> 0`, `drm-off` for `== 0`, and `drm-error` for `< 0`, whereas [`STATUS-JSON.md`](../spec/STATUS-JSON.md) section 3 (following Dream 2.2) specifies `0` for OK and `-1` for not present, and [`openwebrx-plus/kcbs.py`](../adapters/openwebrx-plus/kcbs.py) forwards `status` unchanged. Under offline Node.js Document Object Model (DOM) testing on synced signals (`status.fac == 0`, `status.sdc == 0`, `status.msc == 0`), the frozen panel assigns `drm-off` to those indicators while rendering mode, bandwidth, interleaver, QAM, and service rows accurately. All frozen adapter and host files remain unmodified.
- Offline test boundaries: in [`tests/check_owrx.py`](tests/check_owrx.py), the `kcbs-receiver` subprocess, 48 kHz CS16 LE I/Q feed, `SocketMonitor`, `FeatureDetector`/`Modes`/`DspManager._getDemodulator`, and Node.js `MetaPanel.js` DOM execution are real; `pycsdr` streaming workers (`ExecModule`, `Convert`, `Downmix`, `Buffer`) and software-defined radio (SDR) configuration wrappers are simulated stubs.

## File layout

| File | Role |
|---|---|
| [`Makefile`](Makefile) | Stages `Parameter.cpp`, builds `libdream-demod.a`, links `kcbs-receiver` (`KCBS_ENABLE_KEYS=0`, `KCBS_ENABLE_DEMOD=1`) in `/tmp`, and runs `check-deps`, `unit-test`, `san-check`, and `check` |
| [`shim/DrmReceiver.h`](shim/DrmReceiver.h) | Shared non-virtual `CDRMReceiver` class compiled by both `Parameter.cpp` and `dream_demod.cpp` |
| [`sdc_parser.hpp`](sdc_parser.hpp), [`sdc_parser.cpp`](sdc_parser.cpp) | Standalone raw SDC data entity type 0 and type 5 parser preserving domain and prefix bytes for `kcbs_is_kcbs2()` |
| [`dream_demod.cpp`](dream_demod.cpp) | Memory sound input shim, Dream acquisition/tracking loop, MSC extractor, unconditional sync-loss signalling clear, and status collector |
| [`tests/unit_test.cpp`](tests/unit_test.cpp) | Vector tests for detect `D01`..`D14` through `sdc_parser`, edge cases, `flags = 0` vs bit-2 disable, and `kcbs_end_source()` |
| [`tests/check_dream.py`](tests/check_dream.py) | Receiver command-line contract, usage errors, 1:1 silence/delay/trailing bytes, `--status-socket`, signals, malformed I/Q, and loopback KCBS wire format (`KCBX`) checks |
| [`tests/iq_resample.c`](tests/iq_resample.c) | 4x polyphase Kaiser-windowed sinc upsampler from 12 kHz Waveform Audio File Format (WAV) to raw 48 kHz CS16 LE |
| [`tests/dump_msc.cpp`](tests/dump_msc.cpp) | Offline harness dumping raw `kcbs_demod_push_iq()` MSC records in length-prefixed `.msc.bin` format |
| [`tests/compare_dumps.py`](tests/compare_dumps.py) | Offline `at-flush` parity check and live `horizon` receiver validation against unmodified 2026-03-16 dumps |
| [`tests/check_owrx.py`](tests/check_owrx.py) | Offline OpenWebRX+ and original OpenWebRX integration check across `demod: no` and `demod: yes` |
| [`PROVENANCE.md`](PROVENANCE.md) | Clean-room boundaries, pinned upstream hashes, screening records, test measurements, mismatch log, and accidental exposure log |
