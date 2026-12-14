<!-- SPDX-License-Identifier: AGPL-3.0-only -->
# Independent verification of original OpenWebRX

Accepted on 2026-12-14 UTC for the local mode with simulated workers.
No required or recommended fixes remain.

## Inputs and licence

I reviewed [the instructions](README.md), [the author's record](PROVENANCE.md),
`overlay.py`, `kcbs_probe.py`, `kcbs.py` and `check.py`. Each has the owner's
`AGPL-3.0-only` identifier on line 1. Local links, headings and pinned revision
links checked out. I used the [common project sources and checks](../../../docs/upstream-adapter-checks.md)
at project baseline `8b19399`, including the adapter brief, decisions, studies,
writing rules and process and status specifications. I removed line 135 of the
work plan before filtering. I compared the separate
[OpenWebRX+ review](../openwebrx-plus/PARITY-PROVENANCE.md) for differences
in the client interface.

For [jketterl/openwebrx 640c5b0b3e19b10d823a7ee703f2a683ec848eac](https://github.com/jketterl/openwebrx/tree/640c5b0b3e19b10d823a7ee703f2a683ec848eac)
I reviewed the author's screening record and used `git grep -lEi` on the
following explicit paths. No content screen matched. All 11 blob identifiers
from GitHub `fetch_file` at this revision matched `git hash-object` on the
local subset.

- `LICENSE.txt` and `README.md` lines 56–59 specify the GNU Affero General
  Public License version 3. The separate commercial option and `setup.py`
  licence field give no later-version grant.
- `owrx/feature.py`, `owrx/modes.py` and `owrx/dsp.py` establish the cache,
  mode selection, factory and audio routing.
- `csdr/module/drm.py`, `csdr/chain/drm.py` and `csdr/chain/clientaudio.py`
  establish the ordinary Digital Radio Mondiale (DRM) process, downmix
  and client conversion paths.
- `csdr/chain/__init__.py` and `csdr/chain/demodulator.py` provide the
  worker connections, shutdown, fixed rates and `HdAudio` marker.

## Checks and results

Filtered `ps aux` showed no recorder. I ran the common preflight and builds
in a fresh `D` under `/tmp` with `TMPDIR="$D"`, `VEC_TMP="$D/vector-tmp"`
and Python bytecode disabled. The format comparison, 16 core interface
tests, C++ check, 52 synthetic cases and receiver suite passed. Both built-in
checks skipped seven recorded cases as expected. Separate verification
passed S01 and all seven recorded cases from the project root. I filtered
both output streams and retained command statuses.

With `host` set to the pinned original subset, I ran these commands from the
project root on Python 3.12.14. They exited 0.

```sh
export PYTHONDONTWRITEBYTECODE=1
adapter=upstream/adapters/openwebrx
python3 -I -B "$adapter/check.py" "$host" "$D/receiver/kcbs-receiver"
python3 -I -B "$adapter/overlay.py" "$host" "$D/original"
```

O01 through O04 passed. Removing the additions restored all three files.
DRM still selected the stock Dream branch. The real keys-disabled receiver
reported `demod: no` and the feature check and factory blocked the mode.
Malformed output and failed probes kept it unavailable.

O05 through O08 passed. The simulated positive process selected 48,000
pairs per second in each direction. Interleaved signed 16-bit output feeds
the mono downmix worker. The original mode requests no optional status
socket. All workers stopped.

I also ran a temporary Python check under `/tmp`. The writer rejected an
extra newline in a copy of `owrx/dsp.py` and refused an existing output
directory. After a local executable stub passed the version check, I changed
its answer to `demod: no`, a nonzero exit or a malformed version. Each
failure blocked construction despite the earlier cached result. DRM still
selected its usual factory branch.

The host registry, feature code and factory method ran with substitutes
for the workers, configuration and ordinary Dream constructor. I did not
run the full host or test sample conversion. No service identifier was
available. No recognition, export or text checksum stage ran. Zero frames
went to an audio decoder.

## Accidental exposures

None identified. I reviewed the declared reads and local files. I used
no private transcript, excluded source, oracle or third-party codec.
