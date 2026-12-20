<!-- SPDX-License-Identifier: GPL-2.0-or-later -->
# Provenance for `upstream/kcbs-dream/`

Status: confirmed by owner ([owner-decisions-dream-2026-12-20.md](../../docs/owner-decisions-dream-2026-12-20.md)); verified by independent verifier ([PARITY-PROVENANCE.md](PARITY-PROVENANCE.md)).

Starting branch and commit: `offline-dream-demod` at `cbb997e7f69e8d2d413acba77d4175be2f144d91` (with `main` at `cbb997e7f69e8d2d413acba77d4175be2f144d91`).
Licence: `GPL-2.0-or-later` (GNU General Public License, version 2 or later) on line 1 of every authored file in `upstream/kcbs-dream/` and every added or edited file in `upstream/kcbsd/`.

## Clean-room and separation boundaries

- [`upstream/libkcbs-core/`](../libkcbs-core/README.md) (`eaf1daf`) was compiled solely through its `Makefile`; only its public header [`upstream/libkcbs-core/include/kcbs.h`](../libkcbs-core/include/kcbs.h) was read. None of `upstream/libkcbs-core/src/` was opened.
- [`upstream/libkcbs-keys/`](../libkcbs-keys/README.md) (`9484ed6`), [`upstream/evs-plugin/`](../evs-plugin/README.md), `models/`, `scripts/`, `core/`, `contrib/kcbsdrm/`, `docs/proposals/`, and all excluded source trees were kept untouched and closed (`KCBS_ENABLE_KEYS=0`, no keys, no codecs).
- No Dream files were modified or vendored into this repository. Only generic host receiver and demodulation interfaces listed below were read after repository screening.

## External sources verified and screened

### Dream (`Drm-tools/dream`)

- Pinned revision: `7b38ce59637a588960f7f379ca36f1851f68ce6e` (`Drm-tools/dream`, `main`, commit message `Ollie testing (#43)`), cloned outside the tree in `/tmp/kcbs-dream.u3w50xoK/dream-src`.
- Licence: GNU General Public License Version 2 (`GPL-2.0-or-later`, verified in `COPYING`).
- Compiled Dream source files listed in `DREAM_SOURCES` inside [`Makefile`](Makefile) (43 files total under `src/`): `Version.cpp`, `Parameter.cpp`, `ServiceInformation.cpp`, `creceivedata.cpp`, `spectrumanalyser.cpp`, `InputResample.cpp`, `IQInputFilter.cpp`, `OFDM.cpp`, `MSCMultiplexer.cpp`, `FAC/FAC.cpp`, `SDC/SDCReceive.cpp`, `SDC/audioparam.cpp`, `sync/FreqSyncAcq.cpp`, `sync/TimeSync.cpp`, `sync/TimeSyncFilter.cpp`, `sync/TimeSyncTrack.cpp`, `sync/SyncUsingPil.cpp`, `chanest/ChannelEstimation.cpp`, `chanest/ChanEstTime.cpp`, `chanest/TimeLinear.cpp`, `chanest/TimeWiener.cpp`, `ofdmcellmapping/CellMappingTable.cpp`, `ofdmcellmapping/OFDMCellMapping.cpp`, `interleaver/BlockInterleaver.cpp`, `interleaver/SymbolInterleaver.cpp`, `mlc/BitInterleaver.cpp`, `mlc/ChannelCode.cpp`, `mlc/ConvEncoder.cpp`, `mlc/EnergyDispersal.cpp`, `mlc/Metric.cpp`, `mlc/MLC.cpp`, `mlc/QAMMapping.cpp`, `mlc/TrellisUpdateMMX.cpp`, `mlc/TrellisUpdateSSE2.cpp`, `mlc/ViterbiDecoder.cpp`, `matlib/MatlibSigProToolbox.cpp`, `matlib/MatlibStdToolbox.cpp`, `resample/Resample.cpp`, `resample/ResampleFilter.cpp`, `tables/TableCarMap.cpp`, `tables/TableFAC.cpp`, `util/CRC.cpp`, and `util/Utilities.cpp`.
- Screening: filenames across `dream-src` and permitted `src/` files (`Parameter.{h,cpp}`, `Version.{h,cpp}`, `GlobalDefinitions.h`, `creceivedata.{h,cpp}`, `InputResample.cpp`, `IQInputFilter.cpp`, `OFDM.h`, `MSCMultiplexer.{h,cpp}`, `FAC/FAC.cpp`, `SDC/{SDC.h,SDCReceive.cpp,audioparam.h}`, `ofdmcellmapping/OFDMCellMapping.cpp`, `interleaver/SymbolInterleaver.cpp`, `chanest/ChannelEstimation.cpp`, `sync/{TimeSyncTrack.cpp,SyncUsingPil.cpp}`, `mlc/MLC.{h,cpp}`, `tables/TableFAC.h`, `util/{Vector.h,Buffer.h,Modul.h,Utilities.{h,cpp}}`, `sound/soundinterface.h`, and `sound/selectioninterface.h`) were screened with `grep` for excluded terms before reading. Only the substring match `rPrevSamRateOffset` inside `src/sync/SyncUsingPil.{h,cpp}` appeared; no excluded decoder code, codec libraries, or research hooks exist in those paths. `src/sourcedecoders/`, `src/DrmReceiver.h`, `src/DrmReceiver.cpp`, and Qt/audio backends remain uncompiled and unlinked (`src/DrmReceiver.h` is also excluded from preprocessing by staging `Parameter.cpp` in `$(BUILD_DIR)/dream_wrap/`).
- Dependencies and binary linkage: `libfftw3-dev` (`3.3.10-1ubuntu3`, Fastest Fourier Transform in the West 3) and `libclang-rt-18-dev` (`1:18.1.3-1ubuntu1`, for Clang AddressSanitizer and UndefinedBehaviorSanitizer (ASan/UBSan)). `dpkg -l` shows no Fraunhofer FDK-AAC, FAAC, FAAD development headers, Opus development headers, or 3rd Generation Partnership Project (3GPP) Enhanced Voice Services (EVS) packages (pre-installed base runtime packages `libfaad2:amd64` and `libopus0:amd64` are unlinked). On the built `kcbs-receiver` binary, `ldd` reports only `libfftw3.so.3`, `libm.so.6`, `libstdc++.so.6`, `libgcc_s.so.1`, and `libc.so.6`, and `nm -u` shows zero undefined symbols matching AAC, FAAD, FAAC, Opus, EVS, Qt, audio devices, Hamlib, Global Positioning System (GPS), or `kcbs_keys`.

### OpenWebRX+ (`luarvique/openwebrx`)

- Pinned revision: `9bfc9212f51c2f6088052a2f114c8e34da4dc908` (GNU Affero General Public License `AGPL-3.0-only`, `LICENSE.txt` SHA-256 `57c8ff33c9c0cfc3ef00e650a1cc910d7ee479a8bc509f6c9209a7c2a11399d6`).
- Screening and Secure Hash Algorithm 256-bit (SHA-256) digests across all nine fetched files (zero grep screening hits):
  - `owrx/feature.py`: `7606815d263d035eb5f255a3a4dd8f1e191b1b73e96b641507e332decb9f7a18`
  - `owrx/modes.py`: `97d70c3a9bcecbcd6320712c024cbe68eebcd12f82a0c29407cccd42ba81f5fa`
  - `owrx/dsp.py`: `bd6f333ead18f9a52351ae47165328e2d3b57ff03f3dff7135792df4987804f3`
  - `owrx/monitor.py`: `2846a37a8241ccd092f148bfec6f9ec72d281eebb500e7bf32577c6d53a56882`
  - `htdocs/lib/MetaPanel.js`: `4dde25d32caace530492282457ed00d71315476c2307580e730904650315d990`
  - `csdr/chain/__init__.py`: `c488285d6e7f8914131b489ab40a9069fe217670777ed8d882f17dce0c610438`
  - `csdr/chain/demodulator.py`: `4dbcfef957ea04c45d72ee96c1d1f2d9947e5ca88cef9e9cc83020548edede7d`
  - `LICENSE.txt`: `57c8ff33c9c0cfc3ef00e650a1cc910d7ee479a8bc509f6c9209a7c2a11399d6`
  - `README.md`: `32062651ae6370d64f20ea5f072c6ac35b7fe2746cc864f0bd4d7a60b40c5160`

### Original OpenWebRX (`jketterl/openwebrx`)

- Pinned revision: `640c5b0b3e19b10d823a7ee703f2a683ec848eac` (`AGPL-3.0-only`, `LICENSE.txt` SHA-256 `57c8ff33c9c0cfc3ef00e650a1cc910d7ee479a8bc509f6c9209a7c2a11399d6`).
- Screening and SHA-256 digests across all seven fetched files (zero grep screening hits):
  - `owrx/feature.py`: `318c6b60d41194929875ebeb079b8431552a90a0452946c34701ffc7059ea9f0`
  - `owrx/modes.py`: `b0c9dffbd8b90d7138c367b93d86a0f2b1001b273f9303605b1bf2b49d68dd89`
  - `owrx/dsp.py`: `b8118e7646252b40f5a587577328b7cfa47db709aa9c02aa3ff70acfd61ca594`
  - `csdr/chain/__init__.py`: `e437e4edf149cddcb2dfc6830e298c85333a52b056bcc57c62e4601c9a65d6dc`
  - `csdr/chain/demodulator.py`: `5bc27908bcb6a8f3bff0add567bac16e868c19d639fbe0a34a55898480269328`
  - `LICENSE.txt`: `57c8ff33c9c0cfc3ef00e650a1cc910d7ee479a8bc509f6c9209a7c2a11399d6`
  - `README.md`: `16907b5b76548023a041e00159b5ef14976aa0708856b062c0419347fd58bbcd`

## Repository changes and design summary

### Minimal changes to `upstream/kcbsd/`

Only files needed to dispatch the optional Dream receiver backend when built with `KCBS_ENABLE_DEMOD=1` were touched. Default `KCBS_ENABLE_DEMOD=0` keeps `demod: no`, preserves all layer 1 (L1) and layer 2 (L2) `kcbsd` behavior and negative receiver probes, and `upstream/kcbsd/Makefile` rejects combining `KCBS_ENABLE_KEYS=1` with `KCBS_ENABLE_DEMOD=1`:

- Modified: [`upstream/kcbsd/Makefile`](../kcbsd/Makefile), [`upstream/kcbsd/host.h`](../kcbsd/host.h), [`upstream/kcbsd/main.c`](../kcbsd/main.c), [`upstream/kcbsd/status.c`](../kcbsd/status.c).
- Added: [`upstream/kcbsd/demod.h`](../kcbsd/demod.h), [`upstream/kcbsd/demod_host.c`](../kcbsd/demod_host.c).

### New `upstream/kcbs-dream/` implementation

- [`shim/DrmReceiver.h`](shim/DrmReceiver.h) declares a non-virtual `CDRMReceiver` class containing `void *kcbs_owner`, `ERecMode GetReceiverMode() const { return RM_DRM; }`, and the ten `InitsFor*()` callback methods. [`Makefile`](Makefile) stages an unmodified copy of Dream's `Parameter.cpp` in `$(BUILD_DIR)/dream_wrap/Parameter.cpp` (a directory without Dream's `src/DrmReceiver.h`), so both `Parameter.cpp` and `dream_demod.cpp` resolve `#include "DrmReceiver.h"` to `shim/DrmReceiver.h` and share one identical `CDRMReceiver` definition under the C++ One Definition Rule (ODR) without modifying Dream source. `g++ -MM` confirms `shim/DrmReceiver.h` is the only `DrmReceiver.h` dependency, and `objdump -d -C` on `Parameter.o` confirms `CParameter::SetReceiver(CDRMReceiver*)` stores `pDRMRec` and sets `eReceiverMode` to `RM_DRM` (`0`) cleanly with no out-of-bounds offset read and no Run-Time Type Information (RTTI) `typeinfo` reference.
- [`sdc_parser.hpp`](sdc_parser.hpp) and [`sdc_parser.cpp`](sdc_parser.cpp) parse raw decoded service description channel (SDC) block bits so full application prefix bytes (domain and application data bytes) reach `kcbs_is_kcbs2()` before Dream discards application bytes.
- [`dream_demod.cpp`](dream_demod.cpp) implements `MemorySoundIn`, Dream acquisition and tracking orchestration, main service channel (MSC) bit-to-byte extraction, monotonic `seq` per frame-sync lock epoch, unconditional fast access channel (FAC) and SDC signalling cache reset plus conditional `kcbs_end_source()` on frame sync (`FSync`) drop out of `RX_OK`, and `KcbsDemodStatus` extraction.

## Baseline, process, and vector checks

All checks below ran with `PYTHONDONTWRITEBYTECODE=1 python3 -I -B` and with any test `dream` symlink kept off `PATH`:

- Frozen trees unchanged (`upstream/spec`, `upstream/vectors`, `upstream/libkcbs-core`, `upstream/libkcbs-keys`, `upstream/evs-plugin`, `upstream/adapters`, `docs/proposals`, `models/`, `recordings/`, `dumps/`).
- Baseline checks passed: `gen_formats.py check` (74 vectors), `make -C upstream/libkcbs-core check-abi check-cpp check-vectors` (16 application binary interface (ABI) tests, C++11 check, 52 synthetic vectors, 7 recorded vectors skipped in pure core), default `upstream/kcbsd/` (`KCBS_ENABLE_KEYS=0 KCBS_ENABLE_DEMOD=0`) GNU Compiler Collection (GCC) and Clang `check` targets, negative `demod: no` probes (`--help` exits 2 without `--status-socket`), build-guard check confirming `KCBS_ENABLE_KEYS=1 KCBS_ENABLE_DEMOD=1` fails in `upstream/kcbsd/Makefile`, and Step 7 adapter checks (`upstream/adapters/openwebrx-plus/check.py` `W01`..`W08` and `upstream/adapters/openwebrx/check.py` `O01`..`O08` on `demod: no`).
- `make -j4 -C upstream/kcbs-dream ... check` passed cleanly under both GCC (`CC=gcc CXX=g++`) and Clang (`CC=clang CXX=clang++`):
  - `check-deps`: `ldd` reports `libfftw3.so.3`, `libm.so.6`, `libstdc++.so.6`, `libgcc_s.so.1`, and `libc.so.6`; `nm -u` shows zero forbidden codec, audio, Qt, or key symbols.
  - `unit_test` and `unit_test_san` (ASan and UBSan): all 14 detect vectors (`D01`..`D14` through `sdc_parser`, confirming `D12` service `123456` returns 1 and `D02` service `A00002` domain `0` returns 0), `sdc_parser` edge cases, and `S01` `flags=0` rule B vs `KCBS_META_SEQ_NOT_FRAME_ACCURATE` bit-2 disable vs `kcbs_end_source()` sync-loss window break.
  - `san-check` (full-binary ASan + UBSan + LeakSanitizer `detect_leaks=1` across all 43 compiled Dream objects, `dream_demod.o`, `sdc_parser.o`, `libkcbs-core.a`, and `kcbsd` objects): `tests/check_dream.py` passed cleanly under both GCC and Clang with zero sanitizer or leak hits. Separately, running the GCC ASan/UBSan `kcbs-receiver` on the 45 s `19_49_43` slice (`--status-file`, `--g192`) completed with exit 0, `106` records, `106` units, `35` complete groups, `0` drops, and zero leaks or undefined behavior.
  - `tests/check_dream.py` on main builds: `--version` (`kcbs-receiver 1.0.0; keys: no; evs: no; demod: yes`, `libkcbs-core 1.0.0`, `Dream 2.3.0`) and `--help` (empty standard output, `--status-socket <s>` on standard error) under both `kcbs-receiver` and `dream` `argv[0]`, 34 command-line interface (CLI) usage error cases (exit 2), 1:1 silent stereo output across 10 sizes plus trailing incomplete pairs and `< 1 s` streaming delay, 500 ms `--status-socket` no-signal cadence plus multi-client, reconnect, unlink cleanup, `SIGINT`/`SIGTERM`/`SIGPIPE`, malformed/random I/Q, and loopback `unix:`/`tcp:` KCBS wire format (`KCBX`) output.
- Vector replay verification via Dream-built `kcbsd --verify <vector> --dumps .`: passed `l1/S01` and `recorded/R01`..`R07` with 0 skips (`R07` pools all 6 unmodified dumps into 902 groups and 865 complete groups across 4,267 records read and 2,646 units; those pooled figures apply only to dump replay, and keys-off replay cannot classify idle groups).

## Resampling and offline 2026-03-16 recording-vs-dump parity

All three bundled 2026-03-16 Waveform Audio File Format (WAV) recordings have pulse-code modulation (PCM) format 1, 2 channels (signed 16-bit little-endian (CS16 LE) I then Q), and 12000 Hz sample rate. [`tests/iq_resample.c`](tests/iq_resample.c) upsampled each 4x to 48000 Hz raw CS16 LE outside the repository using a 4-phase Kaiser-windowed sinc filter (`beta = 8.0`, 16 taps per phase in 12 kHz input units, 5400 Hz cutoff, per-phase unity direct current (DC) normalization, zero-phase alignment at phase 0, nearest-even signed 16-bit rounding, zero-padded tails), yielding 0 clipped samples across all conversions:

| Recording (12 kHz WAV) | WAV data / pairs / dur | WAV SHA-256 | Upsampled 48 kHz `.raw` pairs | `.raw` SHA-256 |
|---|---|---|---|---|
| `hl5ntr.ddns.net_2026-03-16T19_49_43Z_3205.000_iq.wav` | 4,188,160 B / 1,047,040 / 87.253 s | `68477aaba22732c2f7c6cdfc6bf9ea11d2815efaab9401e7dc2a6798f5f43d35` | 4,188,160 (45 s slice: 2,160,000) | `5b03d2f9ab57c8fa26cd571627975d283664f1d6b6c4e94a363982c26f89be20` (45 s: `a96388c63356e73b18ffdb28a31a66115be8c579e11fc4fa0a38a9742d4be317`) |
| `hl5ntr.ddns.net_2026-03-16T19_51_14Z_3205.000_iq.wav` | 5,363,712 B / 1,340,928 / 111.744 s | `b6743c6b985029761231e9987d13b29c56fd0fc0549165f6bb311015ba231f1b` | 5,363,712 | `0e3e6c98aa46b745894dee973c06740ed242e5c644e3911ece2f8b7a500126b2` |
| `hl5ntr.ddns.net_2026-03-16T19_53_42Z_3205.000_iq.wav` | 43,685,888 B / 10,921,472 / 910.123 s | `11b057d569cfc2e803d6bf1799c99f12693f56aa36cf7bb47d09a47267633beb` | 43,685,888 | `b6d51b96f58856030e2fff91b3ba5782d3a7ebdc607fffa17ab42e29215e7b12` |

Unmodified reference dumps (`dumps/` SHA-256):
- `19_49_43__c000.msc.bin`: `e3b85c6538c9aaf9084edf3730ed2164e48bfc3f4634db944f693050ae1ce5a9`
- `19_51_14__c000.msc.bin`: `425c1366475179195a193a28b8b3bde0eb2cdf43544344000274ff42e96712f5`
- `19_53_42__c000.msc.bin`: `f25a3e9fbfb88bde3e80748638236982f8911ea6e1e27075dc263a8aacc0505b`
- `19_53_42__c001.msc.bin`: `241d63a6fa5b3b62b6eb6aaafc4b242d12f4db12f089861e74199161da9c778d`
- `19_53_42__c002.msc.bin`: `1abe947ad2a5d3db5b0b5cb6015edb0129ce176a9af0c0e78d3aeab8a85d799a`
- `19_53_42__c003.msc.bin`: `73add720cfd7d1644a3cfa5d53d0abd208f87a4c5954916049b3ec0e4b34d465`

Comparison results (`tests/compare_dumps.py`, offline `at-flush` replay kept separate from live `horizon`):

| Capture | Demod records / losses | Offline `at-flush` counters | Common counter range & edge offsets | Unit SHA-256 parity (orig vs demod) | Common row body matches / mismatches | Complete groups (`orig` / `demod` / both) | Live `kcbs-receiver` (`horizon`) |
|---|---|---|---|---|---|---|---|
| 45 s slice (`19_49_43`) | 106 rec (`1024`-pair reads and `4800`-pair `dump_msc` identical), 0 losses | 106 assigned, 106 units (`sid=A00002`) | — | — | — | — | — |
| `19_49_43` full (`87.253 s`) | 211 rec, 0 losses | `[25463783..25463853]`, 211 assg, 844 pkt_good, 0 pkt_bad, 211 units, 70 complete | `[25463783..25463853]`, `acq=0`, `tail=0` | `210 / 210` matches (`0` mismatches; 0 orig-only, 1 demod-only) | `843 / 843` (`0` mismatches) | `69 / 70 / 69` (+1 demod complete group) | 211 rec, 211 units, 70 complete, 71 KCBX GROUP, `last_seq=210`, `16,752,640` zero silence B |
| `19_51_14` full (`111.744 s`) | 273 rec, 0 losses | `[25463859..25463948]`, 268 assg, 1082 pkt_good, 10 pkt_bad, 267 units, 88 complete | `[25463859..25463948]`, `acq=0`, `tail=0` | `267 / 267` matches (`0` mismatches; 0 orig-only, 0 demod-only) | `1071 / 1071` (`0` mismatches) | `88 / 88 / 88` (`0` orig-only, `0` demod-only) | 273 rec, 267 units, 88 complete, 90 KCBX GROUP, `last_seq=272`, `21,454,848` zero silence B |
| `19_53_42` full vs pooled `c000`..`c003` (`910.123 s`) | 2252 rec, 2 sync losses | `[25463983..25464738]`, 2163 assg, 8844 pkt_good, 164 pkt_bad, 2139 units, 697 complete | `[25463983..25464738]`, `acq=0`, `tail=0` | `2123 / 2123` matches (`0` mismatches; 46 orig-only, 16 demod-only) | `8564 / 8564` (`0` mismatches) | `708 / 697 / 692` (16 orig-only, 5 demod-only) | 2252 rec, 2139 units, 697 complete, 729 KCBX GROUP, `last_seq=405`, `174,743,552` zero silence B |

Individual segment comparisons for `19_53_42` also showed 0 unit SHA-256 mismatches and 0 common row body mismatches: `c000` (`721/721` units, `2896` bodies), `c001` (`714/714` units, `2868` bodies), `c002` (`651/651` units, `2652` bodies), `c003` (`241/241` units, `964` bodies). Service `A00002` (`"조선중앙제2라지오방송"`, `"signalling"`) was detected across all three captures, text checksums were not run, 0 frames were sent to an audio decoder, and no audio quality claim is made.

## OpenWebRX+ and OpenWebRX offline checks

`tests/check_owrx.py` patched temporary copies of both pinned trees with `overlay.py` and verified:

- Feature and DSP selection (real `FeatureDetector`, `Modes`, `DspManager._getDemodulator`, and `kcbs_probe`): for both OpenWebRX+ and original OpenWebRX, `demod: no` is rejected (`has_kcbs == False`, `DspManager._getDemodulator("kcbs") is None`) while `drm` selects stock Dream; `demod: yes` selects `Kcbs` for `kcbs` even with no `dream` on `PATH`, while `drm` still selects `Drm` (never `kcbs-receiver`).
- OpenWebRX+ runtime (real `kcbs-receiver`, `19_49_43` 48 kHz I/Q, `SocketMonitor`, Node.js `MetaPanel.js`; stubbed `pycsdr` workers and `owrx.config`): `SocketMonitor` received 500 ms no-signal status reports (`cadence=[0.5, 0.5]`), reconnected after `kcbs-receiver` restart (`reconnect_events=9`), mapped 12 `kcbs-status-1` messages through `Kcbs._forward()` (`pickle` output), and rendered them through `htdocs/lib/MetaPanel.js` (`DrmMetaPanel` with patched `modes: ['DRM', 'KCBS']`, showing `"조선중앙제2라지오방송"`, `0xA00002`, `Data`, Mode `B`, `10 kHz`, 16-state quadrature amplitude modulation (`16-QAM`), `Short`, and Cascading Style Sheets (CSS) indicator class `['drm-off']` for `0` OK).
- Original OpenWebRX runtime (real `kcbs-receiver`, `19_49_43` 48 kHz I/Q; stubbed `pycsdr` workers): verified `--status-socket` is omitted from `kcbs-receiver` arguments, zero socket files are created in the working directory, and stereo-to-mono downmix of `kcbs-receiver` stdout produces `4,188,160` exact zero mono samples (`non_zero=0`).

## Development and verification mismatches resolved

| Case | Expected | Actual (initial) | Fix and retest |
|---|---|---|---|
| `Parameter.cpp` ODR and `SetReceiver` layout (`must-1`) | `Parameter.cpp` and `dream_demod.cpp` share one `CDRMReceiver` definition; zero sanitizer errors | `Parameter.cpp` resolved `$(DREAM_SRC)/DrmReceiver.h` from its own directory while `dream_demod.cpp` resolved `shim/DrmReceiver.h`, triggering `heap-buffer-overflow` at offset `0xe3ec` under ASan and missing `typeinfo` under UBSan | Added `GetReceiverMode()` to `shim/DrmReceiver.h`, staged `Parameter.cpp` into `$(BUILD_DIR)/dream_wrap/Parameter.cpp`, and added full-binary `san-check` target to [`Makefile`](Makefile); GCC & Clang `san-check`, `Parameter.o` disassembly, and 45 s ASan/UBSan I/Q run all pass. |
| README updates (`must-2`) | `docs/README.md` and `upstream/README.md` document `kcbs-dream/`, results, and limits | Both files lacked `kcbs-dream/` entries and measured limits | Updated [`upstream/README.md`](../README.md) and [`docs/README.md`](../../docs/README.md) with status, results, and limits. |
| `tests/check_owrx.py` SPDX (`must-3`) | `# SPDX-License-Identifier: GPL-2.0-or-later` on line 1 | Line 1 had `#!/usr/bin/env python3` above SPDX | Removed shebang line so SPDX sits on line 1. |
| `rx_time_us` documentation (`should-1`) | State actual clocks used by `demod_host.c` and `tests/dump_msc.cpp` | `README.md` stated monotonic/UTC and `0` on standalone feeds | Updated [`README.md`](README.md) to document `utc_us()` (`CLOCK_REALTIME` UTC) and `dump_msc.cpp` synthetic UTC timestamps (`1773690583000000+`). |
| `KCBS_ENABLE_KEYS=1` + `KCBS_ENABLE_DEMOD=1` (`should-2`) | Reject unsupported L2 + Dream build combination | Compiled `demod_host.c` without L2 flags, `kcbs_keys_version()`, or EVS | Added build-time `$(error ...)` guard in [`upstream/kcbsd/Makefile`](../kcbsd/Makefile); verified build fails as expected. |
| `FSync` drop cache reset (`should-3`) | Clear stale signalling whenever `FSync` drops out of `RX_OK` | Guarded on `source_open`, risking stale signalling before first MSC record | Changed [`dream_demod.cpp`](dream_demod.cpp) to end active source if open and always call `clear_signalling_cache(true)` on `fsync_was_ok && !fsync_now_ok`; retested all GCC/Clang checks and 3 recordings cleanly. |
| Readability, file list, whitespace, `nm -u` (`should-4`) | Sentence-case style without bold lead-ins, no trailing spaces, full 43-file list, accurate `ldd`/`nm -u` distinction | Trailing spaces on `PROVENANCE.md:6`, partial Dream file list, inaccurate `nm -u` phrase, bold lead-in list items | Cleaned all formatting, listed all 43 `DREAM_SOURCES` files, separated `ldd` and `nm -u`, expanded acronyms, and removed bold lead-ins. |
| `KCBX` `SERVICE` unpack in `tests/compare_dumps.py` (`should-5`) | Unpack 22-byte header per `KCBX.md` section 3.4 | Unpacked 6 bytes (`<IBB`) at offset 0 | Updated `parse_kcbx()` in [`tests/compare_dumps.py`](tests/compare_dumps.py) to unpack the full 22-byte `SERVICE` header (`<IBBBBBBHIIH`). |
| 45 s chunk determinism (`19_49_43`) | Identical record count across push chunk sizes | `1024`-pair reads yielded `105` records while `4800`-pair reads yielded `106` because `MemorySoundIn::Init()` cleared the sample FIFO on first init | Removed `fifo_.clear()` / `read_pos_ = 0` from `MemorySoundIn::Init()`; retested both chunk sizes cleanly (`106` records). |
| GCC `_FORTIFY_SOURCE=3` on `demod_host.c` & `main.c` | Zero warnings under `-Wall -Wextra -pedantic -Werror` | `rem_buf` read/copy triggered `-Wstringop-overflow`, `receiver_status_prefix()` over-read literal lengths (`31` vs `29`, `84` vs `75`), and `main.c` `write()` ignored return | Separated fixed `inbuf[4096]` + `rem_buf[4]` assembly, replaced hardcoded lengths with `APPEND_LIT` (`sizeof(lit) - 1`), and handled `write()` return; clean under GCC and Clang. |

## Accidental exposures

During Dream interface inspection under `/tmp/kcbs-dream.u3w50xoK/dream-src`, `src/MSC/audiosuperframe.cpp` lines `1` to `30` (a framing timing comment) were opened unintentionally before screening MSC audio code. The file was closed immediately without reading past line `30` or inspecting any other file in `src/MSC/` or `src/sourcedecoders/`, nothing from `src/MSC/` or `src/sourcedecoders/` is compiled or linked (`Makefile`), and no timing formula or constant from it was used.
