<!-- SPDX-License-Identifier: AGPL-3.0-only -->
# Independent verification of the OpenWebRX+ mode

Accepted on 2026-12-14 UTC for local use with simulated workers. No
required or recommended fixes remain.

## Inputs and licence

I reviewed [the instructions](README.md), [the author's record](PROVENANCE.md),
`overlay.py`, `kcbs_probe.py`, `kcbs.py` and `check.py`. Each has the owner's
`AGPL-3.0-only` identifier on line 1. I checked local links and headings
and compared the revision links with the pinned inputs. I used the
[common project sources and checks](../../../docs/upstream-adapter-checks.md)
at project baseline `8b19399`, including the adapter brief, decisions,
studies, writing rules and process and status specifications. I removed
line 135 of the work plan before filtering.

For [luarvique/openwebrx 9bfc9212f51c2f6088052a2f114c8e34da4dc908](https://github.com/luarvique/openwebrx/tree/9bfc9212f51c2f6088052a2f114c8e34da4dc908)
I screened the following files by name and with `git grep -lEi` on explicit
paths. No content screen matched. For each file I compared the blob identifier
from GitHub `fetch_file` at this revision with `git hash-object` on the local
subset. All 12 matched.

- `LICENSE.txt` and `README.md` lines 85–88 name the GNU Affero General
  Public License version 3. The separate commercial option and the
  `setup.py` licence field give no later-version grant.
- `owrx/feature.py`, `owrx/modes.py` and `owrx/dsp.py` for the feature cache,
  registration, factory, metadata and stereo routing.
- `csdr/chain/drm.py` and `csdr/module/drm.py` for the ordinary Digital Radio
  Mondiale (DRM) process contract. Neither file changes.
- `csdr/chain/__init__.py` and `csdr/chain/demodulator.py` for worker
  connections, shutdown, fixed rates and stereo.
- `owrx/monitor.py` and `htdocs/lib/MetaPanel.js` for socket framing, retry
  and display. I used only the generic interfaces.

## Checks and results

A filtered `ps aux` showed no recorder. I repeated the common preflight and
builds under a fresh `D` in `/tmp` with `TMPDIR="$D"`,
`VEC_TMP="$D/vector-tmp"` and Python bytecode disabled. The format check,
16 core interface checks, C++ check, 52 synthetic cases and receiver
suite passed. The two built-in checks skipped seven recorded cases as
expected. Separate verification passed S01 and all seven recorded cases
from the project root. I filtered both output streams and preserved
command statuses throughout.

With `host` set to the pinned subset, Python 3.12.14 and Node.js 24.22.3,
these commands exited 0 from the project root.

```sh
export PYTHONDONTWRITEBYTECODE=1
adapter=upstream/adapters/openwebrx-plus
python3 -I -B "$adapter/check.py" "$host" "$D/receiver/kcbs-receiver"
python3 -I -B "$adapter/overlay.py" "$host" "$D/overlay"
node --check "$D/overlay/htdocs/lib/MetaPanel.js"
```

- W01 through W04 passed. Removing the additions restored the four files.
  Ordinary DRM still selects Dream. The real keys-disabled receiver reported
  `demod: no`. The host marked the mode unavailable and the factory refused
  to construct it. Malformed and failed probes also failed closed.
- W05 through W08 passed with substitute workers and a simulated positive
  version. The command and worker formats matched 48,000 signed 16-bit
  pairs per second in both directions. The host selected `HdStereo`.
  Its real monitor reconnected to the simulated Unix socket server after
  a partial line. Service identifiers were `A00002` and `123456`.
- W09 passed independently. A no-signal report with no service list or
  mode passed through. Removing any one of `status`, `signal`, `media` or
  `kcbs` caused rejection.
- In separate temporary Python checks I added a newline to a copy of
  `owrx/dsp.py` and tried an existing output path. The overlay rejected both.
  A local executable stub passed `--version`, then reported `demod: no`,
  exited 2 or returned a malformed version. Even after a positive cache
  entry, each later failure blocked construction. DRM still selected the stock
  factory branch.
- I checked nine malformed status inputs and a valid label with angle
  brackets and an ampersand. All nine were dropped. The label was escaped
  and the nested report was unchanged. I ran the patched `DrmMetaPanel`
  methods in Node.js with simulated display methods. They accepted DRM
  and KCBS, rejected an unrelated mode and displayed `123456`, the
  escaped label and the data service type.

The extra Python and JavaScript probes stayed under `/tmp`. I did not run
the full application, a browser, real sample processing or a demodulator.
I did not measure the 500 ms status cadence. Detection and export belong
to the external receiver. No text checksums ran and zero frames went
to an audio decoder.

## Accidental exposures

None identified. I inspected the declared reads and submitted files. No
private transcript, excluded source, oracle or third-party codec was used.
