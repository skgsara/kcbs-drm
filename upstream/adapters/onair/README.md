<!-- SPDX-License-Identifier: GPL-3.0-or-later -->
# OnAir recognition and optional export

[Independently verified](PARITY-PROVENANCE.md) for local tests.
The [owner accepted step 7](../../../docs/owner-decisions-step7-2026-12-14.md) at `b9e2aaa`.

This local C++20 draft targets
[OnAir 5.1](https://github.com/adswill/OnAir-SDR/tree/751283019b2ab804daacdc9c9b4c2beae42cc704).
The [checks](PROVENANCE.md) simulate host callbacks. They run the real keys-disabled
[receiver](../../kcbsd/README.md) on synthetic files. No OnAir application was built or run.

## Where the observer fits

[onair.hpp](onair.hpp) observes one selected Digital Radio Mondiale (DRM) stream at
`DrmReceiver::Impl::onLogical`, before data application dispatch. The public stream
callback lacks the raw service description channel (SDC) fields. A host binding
would need the current fast access channel (FAC) service, the current SDC and the
logical frame together. The draft leaves that wiring and the display to the host.

1. Set up one `onair_export::Tap` per selected stream. The default constructor
   enables recognition alone. To opt in to [KCBX](../../spec/KCBX.md) file export,
   pass a unique source name, a sink and optionally the frequency in hertz.
   Names take 1 to 255 ASCII letters, digits or `_.:/-`. Check for source identifier
   collisions if combining sources. Invalid setup throws `std::invalid_argument`.
2. Call `tap.on_logical(fac, sdc, label, frame)` only for that stream, with a valid
   FAC data flag, current `sdc.app[fac.shortId]` and `sdc.mux`, and the actual
   packet mode and data unit booleans. Pass the label as UTF-8 or empty if unknown.
   Set `Frame` to the stream index, part A byte count and a bounded span containing
   part A followed by part B. Check the backing buffer and lengths before making
   the span. The observer never retains host pointers.
3. `notice` and `written` identify the KCBS-2 data service. The latter also
   means the sink took the record. `ordinary` leaves the usual display intact.
   `malformed` skips a bad frame or label and advances the callback count.
   `failed` stops export. Keep normal host processing on every return path.
   No global application mapping changes. [Layer 1 section 4.2](../../spec/L1-FORMAT.md#42-the-match-rule)
   requires raw domain 1. OnAir's `dabUserApp()` uses 0. The observer gives
   `kcbs_is_kcbs2()` the raw fields, including all application bytes. Neither
   the label nor the service identifier decides recognition.
4. The synchronous sink must take a complete record or return false. Copy the
   bytes before returning if queuing. A false return or exception stops further
   writes. Discard a failed transport and construct a new tap for a new connection.
   Do not block the receiver thread on file output. The test sink runs offline.
5. Call `finish()` at end of input or before retuning. Use `finish(KCBX_END_DISCONNECT)`
   on loss of synchronisation if the sink still works. Check the return value.
   A change in the advertised service ends the previous sequence, then sends
   `HELLO` and `SERVICE` again before the next 728-byte main service channel record.

Leave `frame_number` empty. `DrmTelemetry::seq` counts reports. The observer
counts selected callbacks and sets metadata bit 2 for unreliable sequence numbers.
[The library](../../spec/KCBS-ABI.md#33-source-flags) then skips rule B. Only
a source with known frame positions including losses may supply `frame_number`.
Leave `rx_time_us` at zero unless the source supplies a receive time in microseconds
since the Unix epoch. The observer claims no clock discipline.

## Check from the project root

With no recorder running, use fresh outputs under `/tmp`. Keep the output filter
on every command. The runner builds [probe.cpp](probe.cpp) in its own temporary
directory. It takes the core archive and the receiver executable as arguments.

```bash
(
set -o pipefail
(
    set -e
    export PYTHONDONTWRITEBYTECODE=1
    D=$(mktemp -d /tmp/onair.XXXXXXXX)
    export TMPDIR="$D" VEC_TMP="$D/vector-tmp"
    make -C upstream/libkcbs-core BUILD_DIR="$D/core" check-abi check-cpp check-vectors
    make -C upstream/kcbsd BUILD_DIR="$D/receiver" KCBS_ENABLE_KEYS=0 check
    python3 -I -B upstream/adapters/onair/check.py "$D/core/libkcbs-core.a" "$D/receiver/kcbsd"
) 2>&1 | grep -vE 'kcbsdrm/(reference|keys)/'
exit "${PIPESTATUS[0]}"
)
```

## Licence and attribution

The owner selected `GPL-3.0-or-later` for these original files, subject to OnAir's
[section 7(b) attribution terms](https://github.com/adswill/OnAir-SDR/blob/751283019b2ab804daacdc9c9b4c2beae42cc704/ADDITIONAL-TERMS.md).
Conveying a covered work requires retaining those terms and source notices,
the exact attribution in the program's legal notices and contributor credits
as specified there. Follow [NOTICE.md](https://github.com/adswill/OnAir-SDR/blob/751283019b2ab804daacdc9c9b4c2beae42cc704/NOTICE.md)
for licence copies, third-party credits and source obligations. No OnAir code is bundled.

[CONTRIBUTING.md](https://github.com/adswill/OnAir-SDR/blob/751283019b2ab804daacdc9c9b4c2beae42cc704/CONTRIBUTING.md)
requires the submitter's Developer Certificate of Origin 1.1 sign-off on every
future external pull request commit. No sign-off was made here. No submission
or contact is authorised.
