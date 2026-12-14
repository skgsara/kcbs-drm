<!-- SPDX-License-Identifier: GPL-2.0-or-later -->
# DecDRM raw frame export

[Independently verified](PARITY-PROVENANCE.md) for local tests.
The [owner accepted step 7](../../../docs/owner-decisions-step7-2026-12-14.md) at `b9e2aaa`.

Local draft for [DecDRM 0.7.1 on main](https://github.com/CasualArclamp/DecDRM/tree/7ab4895f4c757bb70038442fce96e737a7963111).
The [checks](PROVENANCE.md) simulate the DecDRM interface and run a real keys-disabled
[`kcbsd`](../../kcbsd/README.md). They use synthetic input only.

## Hook

Place [export.rs](export.rs) beside `crates/decdrm-data/src/lib.rs` and declare
`pub mod export;` after the crate documentation. The caller that normally invokes
`DataDecoder::push_frame_with_hint` can call `export::dispatch` for a selected data stream.
Keep the ordinary call when export is off, the default. The returned pair carries the usual
events and the observer's result separately. The observer receives each raw frame before
packet demultiplexing. Even a negative channel hint leaves all packet bytes intact.
`DataEvent::Raw` lacks the individual packet checks and frame sequence.

1. Only on explicit request, pass a new local file opened with `create_new` to
   `Export::new`. Use a separate writer per source. Give it a distinct name such as
   `file:input.bin` and a frequency in hertz, or zero if unknown. Use 1 to 255 ASCII letters,
   digits or characters in `:/-_.`. Check for source identifier collisions before pooling.
2. Build a `RawFrame` for the same stream and service as the decoder configuration.
   Supply the fast access channel service identifier and short identifier, label, both
   stream lengths from service description channel (SDC) type 0 and the complete application
   bytes from SDC type 5. The parsed application identifier alone is insufficient. Withhold
   export when the raw bits or stream association are unavailable. DecDRM's 182-byte total
   includes three bytes of overhead. The [detection rule](../../spec/L1-FORMAT.md#42-the-match-rule)
   uses the remaining 179. The service identifier and label are metadata.
3. Pass `Sequence::Frame` only for a reliable count of 400 ms frames including losses.
   Otherwise pass `Sequence::Observation` with the source observation index. This sets
   [KCBX](../../spec/KCBX.md) flag bit 2. Pass unknown measurements as `None`.
   Receive time is Unix microseconds. This writer claims no clock discipline.
4. Pass `Some(&mut output)` to `dispatch`. Always process the returned decoder events.
   The observer reports `Ok(true)` for a written record, `Ok(false)` when inactive and
   an error on malformed input or write failure. Retire a failed writer. Writes are
   synchronous, so this draft is for offline use.
5. Call `end` with `End::Normal` on file completion, service switch or disabling export,
   `End::Disconnect` on loss of synchronisation and `End::Error` on source error.
   End the source before retuning or switching sources, even if signalling is identical.
   On retune, source change or reconnect, start a fresh writer with the new metadata. Each start emits a new HELLO and SERVICE
   with the first matching record. A changed service or short identifier ends the old
   source automatically. A label change updates SERVICE. A nonmatching
   service closes an active export. No data is written for an ordinary station.

## Run the checks

From the repository root, with Rust 1.85 or later, Python 3 and a C compiler, check
for a recorder first. Pause while a recorder runs. Keep outputs under a private
temporary directory. The Python runner creates its own temporary files.

```sh
set -o pipefail
export PYTHONDONTWRITEBYTECODE=1
D=$(mktemp -d)
make -C upstream/kcbsd BUILD_DIR="$D/receiver" KCBS_ENABLE_KEYS=0 2>&1 |
    grep -vE 'kcbsdrm/(reference|keys)/'
python3 -I -B upstream/adapters/decdrm/check.py "$D/receiver/kcbsd" 2>&1 |
    grep -vE 'kcbsdrm/(reference|keys)/'
```

The runner compiles [probe.rs](probe.rs) with the observer and compares the receiver's
group bytes and counters with direct dump replay. The draft leaves host configuration,
signalling extraction and sequence sourcing to the integrating caller. It supplies
no demodulator, key recovery, text decoding or audio.
