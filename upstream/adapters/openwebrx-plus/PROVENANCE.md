<!-- SPDX-License-Identifier: AGPL-3.0-only -->
# OpenWebRX+ draft record

The owner chose `AGPL-3.0-only` for the new OpenWebRX+
adapter. This is the Software Package Data Exchange identifier for the
GNU Affero General Public License version 3 only.

## Host evidence

[OpenWebRX+](https://github.com/luarvique/openwebrx/tree/9bfc9212f51c2f6088052a2f114c8e34da4dc908)
at `9bfc9212f51c2f6088052a2f114c8e34da4dc908` matches the revision in
[the process contract](../../spec/KCBS-RECEIVER.md). I checked master
with `git ls-remote --heads https://github.com/luarvique/openwebrx.git develop master main`.
The following reads used GitHub's `fetch_file` at that commit. I decoded the
selected files with `base64 -d` under a fresh `/tmp` directory. I used
`git init -q` and explicit `git add --` paths there for a filename-only
`git grep -ilE` scan for KCBS, DPRK, KCBX, PWxDev, KoryoFront and EVS
before reading the interfaces. No path matched. Searches used explicit
file lists and exclusions for scripts, their tests, research and third-party
directories. I used `git grep -n`, `sed -n`, `nl -ba`, `head` and `cat`
to read the files and `sha256sum` to pin the integration inputs.

| Files | Purpose |
|---|---|
| `LICENSE.txt` lines 1–2, `README.md` lines 85–88 and `setup.py` line 29 | Version 3 in the licence text and project notice. The packaging field gives no version. The README mentions a separate commercial option. I found no later-version grant in these notices. A request for `debian/copyright` yielded no file. |
| `owrx/feature.py` | Feature names, cache, requirement checks and Dream probes. The offline check loads the patched module with substitute dependencies. |
| `owrx/modes.py` | Primary mode registration and visibility. The check loads the patched registry. |
| `owrx/dsp.py` | Factory selection, fixed rates, metadata and stereo routing. The check compiles the file and runs only `DspManager._getDemodulator`. |
| `csdr/chain/drm.py`, `csdr/module/drm.py` | Existing process format, command arguments and host callbacks. Neither file is patched. |
| `csdr/chain/__init__.py`, `csdr/chain/demodulator.py` | Worker connection and shutdown, sample rate and stereo interfaces. The check uses both files. |
| `owrx/monitor.py` | Socket path, client, framing and retry rules. The check uses this monitor. |
| `htdocs/lib/MetaPanel.js` | DRM panel registration, accepted mode names and safe service display fields. |

I also compared [original OpenWebRX](../openwebrx/PROVENANCE.md) at
`640c5b0b3e19b10d823a7ee703f2a683ec848eac`. Its ordinary chain uses mono
downmix and has no status option. The overlay here targets OpenWebRX+ only.

## Local inputs

Project checkout `8b19399ed76e4c09a815aac91b0676a48bf04556` on `work`.
These were the written inputs, including the coordinator's shared reading.

- In `docs/`, `next-session-adapters-2026-12-14.md`,
  `owner-decisions-step6-2026-12-14.md`, `owner-decisions-2026-12-11.md`,
  `owner-decisions-2026-12-13.md` and `owner-decisions-l2-2026-12-13.md`
  for the scope and decisions.
- In `docs/`, `upstream-prep-plan-draft-2026-12-11.md` with line 135 removed
  before filtering, the protected-files and environment sections of
  `next-session-upstream-prep-2026-12-11.md` and the writing rules in
  `next-session-readability-2026-12-11.md` for the work rules.
- In `docs/`, the upstream section of `roadmap.md`,
  `upstream-hosts-2026-12-05.md` and `upstream-onair-2026-12-11.md`
  for host recommendations and limits.
- In `upstream/`, `README.md`, `kcbsd/README.md`, `kcbsd/PARITY-PROVENANCE.md`
  and `vectors/README.md` for the frozen checks and receiver limits.
- In `upstream/spec/`, `README.md`, `L1-FORMAT.md` section 4,
  `KCBS-ABI.md`, `KCBX.md`, `kcbx.h`, `KCBSD-CLI.md`, `STATUS-JSON.md` and
  `KCBS-RECEIVER.md` for the interfaces. I looked up OpenWebRX references in
  `PROVENANCE.md` for the full revision.

## Checks and limits

I filtered standard output and standard error through
`grep -vE 'kcbsdrm/(reference|keys)/'` and preserved command exit codes.
The redacted `ps aux` check found no recorder. With the inputs in
[the instructions](README.md#check-offline), I ran the following command
using Python 3.12.14.

```sh
PYTHONDONTWRITEBYTECODE=1 python3 -I -B upstream/adapters/openwebrx-plus/check.py "$host" "$receiver"
```

The first setup run exited 1 before W01. Enumerating unrelated digital
modes invoked a host dependency check that the stub did not implement.
I changed the test to select the two primary entries by their registered
names. The rerun exited 0.

| Case | Result |
|---|---|
| W01 | Removing the inserted lines restored all four original files byte for byte. DRM still selected the Dream requirement and the stock factory branch. |
| W02 | The real keys-disabled receiver reported `demod: no`. Both the host feature check and the factory refused the mode. |
| W03–W04 | The probe rejected malformed first lines, an absent executable, a timeout and a nonzero exit. |
| W05–W06 | A simulated positive probe selected the new chain. Its command requested 48 kHz in both directions and a unique status socket. The worker used signed 16-bit pairs and the stereo marker. |
| W07–W08 | The host monitor read split lines from a synthetic Unix socket server, ignored malformed messages, reconnected after a partial line and stopped. Simulated service identifiers were `A00002` and `123456`. Text checksums did not run and zero frames reached an audio decoder. |

The test substitutes the worker classes, configuration and the stock Dream
constructor. It uses no live receiver, demodulator, browser, codec or key
layer. The JavaScript insertion is checked as text only. The test measures
neither audio nor real-time cadence. It exercises no host-side structural
detector or export path. Those are outside this mode.

A separate W09 probe (`python3 -I -B - "$adapter" "$host"`, exit 0)
loaded the same scratch overlay through `check.interfaces`. With status
indicators at -1, media flags false and signal levels zero, `panel_status`
returned the report with the KCBS tag. It accepted absent optional mode
and service fields. Removing any one of `signal`, `status`, `media` or
`kcbs` caused it to discard the report.

## Accidental exposures

None. The setup failure involved the local test and permitted host interfaces.
No excluded project source, oracle or third-party codec was opened.
