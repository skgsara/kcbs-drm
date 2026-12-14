<!-- SPDX-License-Identifier: AGPL-3.0-only -->
# OpenWebRX+ external receiver mode

[Independently verified](PARITY-PROVENANCE.md) for local tests.
The [owner accepted step 7](../../../docs/owner-decisions-step7-2026-12-14.md) at `b9e2aaa`.

Local draft for [OpenWebRX+ at 9bfc9212](https://github.com/luarvique/openwebrx/tree/9bfc9212f51c2f6088052a2f114c8e34da4dc908).
The owner chose the GNU Affero General Public License version 3 only for this draft.
See [the read and test record](PROVENANCE.md).

The new primary mode is `kcbs` (KCBS-2, Korean Central Broadcasting Station).
Digital Radio Mondiale (DRM) still selects Dream. The host lists the new mode only
when a trusted user-installed `kcbs-receiver --version` exits successfully and
reports `demod: yes` on its first line. OpenWebRX+ caches feature results for
two hours. The factory checks again before creating the chain. The
[current receiver](../../kcbsd/README.md) reports `demod: no`, so the mode
stays unavailable. Keep the local test link called `dream` off the host's search path.

The mode uses the [receiver contract](../../spec/KCBS-RECEIVER.md), sections 3, 4, 6 and 7.
The process takes signed 16-bit little-endian in-phase and quadrature pairs at
48,000 pairs per second and returns left and right pairs at the same rate.
`HdStereo` selects the stereo path. The host connects to a per-instance Unix
socket and expects one [status object](../../spec/STATUS-JSON.md) every 500 ms.
The monitor reconnects after a disconnect. The panel accepts the new mode
and shows the receiver's signal and service information. The adapter escapes
labels for display. It passes the receiver's `kcbs` report through unchanged.

Service recognition belongs to the receiver. It must apply
[the structural rule](../../spec/L1-FORMAT.md#42-the-match-rule).
The mode never identifies a service by label or identifier. It requests no
model, key recovery, codec, text or recording. It exports no broadcast records.

## Check offline

Use a private scratch directory under `/tmp`. Set `host` to a local copy of the
seven pinned generic files below, with their relative paths intact. The
overlay writer needs the first four. The check uses the last three as well.

- `owrx/feature.py`, `owrx/modes.py`, `owrx/dsp.py`, `htdocs/lib/MetaPanel.js`
- `owrx/monitor.py`, `csdr/chain/__init__.py`, `csdr/chain/demodulator.py`

Set `receiver` to the `kcbs-receiver` entry point of a keys-disabled build.
After checking for recorders, run from the project root with the session's
output filter and preserve the command exit status.

```sh
export PYTHONDONTWRITEBYTECODE=1
adapter=upstream/adapters/openwebrx-plus
python3 -I -B "$adapter/check.py" "$host" "$receiver"
```

To inspect the local changes, run the following in the same shell.

```sh
D=$(mktemp -d)
python3 -I -B "$adapter/overlay.py" "$host" "$D/overlay"
```

The overlay holds the four modified files and adds `owrx/kcbs_probe.py`
and `csdr/chain/kcbs.py`. The paths are relative to the host root. The writer
checks each input digest and requires a new output directory. Keep the generated
host files outside this repository. Neither command installs or starts OpenWebRX+.

The positive check simulates the process and the status sender. It checks
the format at the process boundary, without sending samples or decoding audio.
The simulated service identifiers are `A00002` and `123456`. Text checksums
did not run. Zero frames reached an audio decoder.
