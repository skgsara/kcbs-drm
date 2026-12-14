<!-- SPDX-License-Identifier: AGPL-3.0-only -->
# OpenWebRX external receiver mode

[Independently verified](PARITY-PROVENANCE.md) for local tests.
The [owner accepted step 7](../../../docs/owner-decisions-step7-2026-12-14.md) at `b9e2aaa`.

This local draft targets [the original OpenWebRX](https://github.com/jketterl/openwebrx/tree/640c5b0b3e19b10d823a7ee703f2a683ec848eac)
at `640c5b0b3e19b10d823a7ee703f2a683ec848eac`. The owner chose the GNU
Affero General Public License version 3 only. See [the test record](PROVENANCE.md).

The primary mode `kcbs` (KCBS-2, Korean Central Broadcasting Station)
requires a trusted local `kcbs-receiver` executable on the host search path.
Its first `--version` line must report `demod: yes` and the command must
succeed. The host caches features for two hours. The factory checks again
before starting the process. The [current build](../../kcbsd/README.md) reports
`demod: no`, so the mode is unavailable. Ordinary Digital Radio Mondiale
(DRM) still selects Dream. Keep the test link called `dream` off that search path.

[The process contract](../../spec/KCBS-RECEIVER.md) fixes the sample format.
Standard input carries 48,000 signed 16-bit little-endian in-phase and
quadrature pairs per second. Standard output carries 48,000 left and right
pairs per second. OpenWebRX treats the output as interleaved `SHORT`
values. Its `Downmix` worker converts pairs to mono for the original
`HdAudio` client. The [OpenWebRX+ draft](../openwebrx-plus/README.md) has a
different client path. This version omits the optional status socket under
section 6. It adds no service panel or export.

The receiver owns [service recognition](../../spec/L1-FORMAT.md#42-the-match-rule).
The adapter requests no model, key recovery, codec, text or recording.

## Check offline

Set `host` to a scratch copy under `/tmp` of the five pinned files below.
Keep their relative paths. Set `receiver` to the `kcbs-receiver` entry point
of a keys-disabled build.

- `owrx/feature.py`, `owrx/modes.py`, `owrx/dsp.py`
- `csdr/chain/__init__.py`, `csdr/chain/demodulator.py`

After checking for recorders, run from the project root with the session's
output filter and preserve command exit codes.

```sh
export PYTHONDONTWRITEBYTECODE=1
adapter=upstream/adapters/openwebrx
python3 -I -B "$adapter/check.py" "$host" "$receiver"
```

To inspect a local overlay, use the same shell.

```sh
D=$(mktemp -d)
python3 -I -B "$adapter/overlay.py" "$host" "$D/overlay"
```

The writer checks all three `owrx/` input digests before creating the
output directory. It inserts the mode, feature and factory branches and
adds `owrx/kcbs_probe.py` and `csdr/chain/kcbs.py` relative to the host root.
Keep the generated files outside this repository. Neither command installs
or starts OpenWebRX.

The positive check uses simulated workers, including the mono conversion.
It does not send samples. The service identifier is unavailable, text
checksums did not run and zero frames reached an audio decoder.
