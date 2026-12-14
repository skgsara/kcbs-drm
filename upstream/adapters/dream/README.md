<!-- SPDX-License-Identifier: GPL-2.0-or-later -->
# Dream data export

[Independently verified](PARITY-PROVENANCE.md) for local tests.
The [owner accepted step 7](../../../docs/owner-decisions-step7-2026-12-14.md) at `b9e2aaa`.

Local draft for
[Drm-tools/dream main at 7b38ce5](https://github.com/Drm-tools/dream/tree/7b38ce59637a588960f7f379ca36f1851f68ce6e).
The C++11 adapter observes an unsupported packet data service selected by Dream.
It writes the entire main service channel (MSC) stream, including damaged
packets and any other packet identifiers sharing that stream. The file uses
[KCBX](../../spec/KCBX.md). Dream keeps its normal application dispatch.

Export is off by default. One run can specify
`--export-unsupported SOURCE NEW_FILE`. Give each independent source a
different name such as `dream:fixture/3205`. Use 1 to 255 printable ASCII
characters with no double quotes or backslashes in names and version strings.
Check for source identifier collisions across inputs before pooling.
The first eligible record opens a new file exclusively with mode 0600.
Existing paths fail. Writes are synchronous and can stall the calling thread.
Use local files in a private directory for the offline test.

## Integration points

These are instructions for the pinned host. The test substitutes the host
interfaces in [probe.cpp](probe.cpp). No Dream build or patch is included.

1. Build [export_data.cpp](export_data.cpp) with the include path for the
   [MIT wire header](../../spec/kcbx.h) on Linux. Include
   [export_data.hpp](export_data.hpp) below existing licence notices. Preserve
   each file's line endings. Create one `dream_export::Options` per invocation.
   In the receiver argument loop of `CSettings::ParseArguments`, call
   `options.parse(argc, argv, i)`. On 1 continue the loop, on -1 report
   usage, on 0 run the original parser. Add the usage line to
   `CSettings::UsageArguments`. Keep both values out of saved settings.
   Pass the options and Dream's version string to one `dream_export::Writer`
   per selected input. Skip all hooks when `options.path.empty()`.
2. In the service description channel (SDC) entity loop, at type 5, call
   `dream_export::type5(*pbiData, iBitsConsumed, iTotNumBitsWithoutCRC)`.
   The offsets are in bits. Stage these bytes alongside each short identifier
   for the same signalling version. Publish them with the corresponding
   parameters only after Dream accepts the block. Discard stale or invalid
   entries. Dream's application identifier alone omits five leading bits
   and all trailing bytes for Digital Audio Broadcasting (DAB). The adapter
   retains the original bytes. It takes the three domain bits separately
   from the enhancement flag. Dream's existing dispatch remains unchanged.
3. In `CDataDecoder::ProcessDataInternal`, after the initialization guard
   and before checking the packet cyclic redundancy check (CRC), call
   `writer.observe(*this, Parameters, entity, *pvecInputData, frame)` with
   the matching entity. Keep these inputs consistent for the call and
   serialize calls on this writer. It reads indexed bits without advancing
   Dream's bit cursor. Only the selected active data service in packet mode
   with `AT_NOT_SUP` qualifies. On false report the export failure. Always
   continue the original decoder. A malformed frame ends the source with
   reason 2. An output failure disables further writes.
4. Supply `dream_export::Frame` for each call. Use the actual 32-bit frame
   sequence including losses if available and set `counts_losses` only
   then. Otherwise count observations, leave the flag false and expect
   [rule B to be disabled](../../spec/KCBS-ABI.md#33-source-flags).
   Set `from_file` for a recording. Give receive time in microseconds
   since the Unix epoch when known. The writer claims no clock discipline.
   Defaults for unknown receive time, frequency, signal-to-noise ratio and
   robustness are 0, 0, -32768 and 255.
5. Call `writer.end(1)` on loss of synchronization. Call `writer.end()`
   before changing a selection, retuning, switching signalling versions or
   resetting the sequence. Clear cached entities at these boundaries.
   A changed SERVICE payload also ends the previous run. The next eligible
   record starts with HELLO and SERVICE. Check `writer.close()` at shutdown.

## Synthetic check

Run from the repository root with the recorder idle and a fresh build
directory under `/tmp`. Filter both output streams as in the
[step 7 brief](../../../docs/next-session-adapters-2026-12-14.md).

```bash
set -o pipefail
export PYTHONDONTWRITEBYTECODE=1
D=$(mktemp -d)
make -C upstream/kcbsd BUILD_DIR="$D/receiver" KCBS_ENABLE_KEYS=0 2>&1 | grep -vE 'kcbsdrm/(reference|keys)/'
python3 -I -B upstream/adapters/dream/check.py "$D/receiver/kcbsd" 2>&1 | grep -vE 'kcbsdrm/(reference|keys)/'
```

[check.py](check.py) uses D01 to D14 and S01. The receiver applies
[structural recognition](../../spec/L1-FORMAT.md#42-the-match-rule).
Recognition never gates this generic export. Other unsupported services can
also be exported. Select only relevant files for KCBS-2 replay.
See [results and limits](PROVENANCE.md).
