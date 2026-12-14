<!-- SPDX-License-Identifier: GPL-2.0-or-later -->
# Dream adapter record

The owner approved the default `main` branch and GPL-2.0-or-later for this
local draft. The generic export includes raw application bytes. The host
files stayed outside this repository. No existing hook or patch was used.

## Reads

I used [Drm-tools/dream at 7b38ce59637a588960f7f379ca36f1851f68ce6e](https://github.com/Drm-tools/dream/tree/7b38ce59637a588960f7f379ca36f1851f68ce6e).
The ref check was
`git ls-remote --symref https://github.com/Drm-tools/dream.git HEAD refs/heads/main refs/heads/qt6`.
HEAD pointed to main. The alternative qt6 ref was
`03b5cb84b1f0ef6069e42ddfd97244b20fdb9cad`. I read no qt6 files.

I used GitHub fetch_file at the pinned main commit. I read the first three
lines of `COPYING` to identify the GNU General Public License version 2.
These six generic source files have a version 2 or later grant.

| File | Grant line | Purpose |
|---|---:|---|
| `src/util/Settings.cpp` | 24 | Receiver option loop, help and settings persistence |
| `src/datadecoding/DataDecoder.cpp` | 15 | Initialization guard, bit input before CRC and unsupported application dispatch |
| `src/datadecoding/DataDecoder.h` | 15 | Application enumeration and accessor |
| `src/Parameter.h` | 25 | Selected data service, packet parameters, stream sizes and label |
| `src/SDC/SDCReceive.cpp` | 22 | SDC entity offsets and type 5 application fields discarded at lines 696 to 716 |
| `src/util/Vector.h` | 15 | Bit indexing, size and cursor interfaces |

For these six files I decoded base64 into a temporary Git repository and
checked each `git hash-object` against the returned blob identifier.
`git ls-files --eol` showed LF throughout. I screened each path before
display with `git grep -ilE` for kcbs, pwxdev, dprk, koryofront, kcbx,
A00002, 26.443 and the word EVS. No filename matched. I used scoped
`git grep -nE` and `sed -n` for the interfaces above. Searches named the
permitted files and excluded tests, codec, KCBS, core, example, script
and contribution paths.

Local inputs were at `8b19399ed76e4c09a815aac91b0676a48bf04556`.

- In `docs/`, the session brief `next-session-adapters-2026-12-14.md`
  and decisions `owner-decisions-step6-2026-12-14.md`,
  `owner-decisions-2026-12-11.md`, `owner-decisions-2026-12-13.md` and
  `owner-decisions-l2-2026-12-13.md` gave scope and defaults.
  `upstream-prep-plan-draft-2026-12-11.md` with line 135 removed,
  `next-session-upstream-prep-2026-12-11.md` and
  `next-session-readability-2026-12-11.md` gave boundaries and style.
  `roadmap.md`, `upstream-hosts-2026-12-05.md` and
  `upstream-onair-2026-12-11.md` gave context and prior host findings.
- In `upstream/`, `README.md`, `kcbsd/README.md` and
  `kcbsd/PARITY-PROVENANCE.md` described build and test limits.
  In `spec/`, I consulted `README.md`, `L1-FORMAT.md` sections 3 and 4,
  `KCBS-ABI.md`, `KCBX.md`, `kcbx.h`, `KCBSD-CLI.md`, `STATUS-JSON.md`
  and `KCBS-RECEIVER.md` for detection, frame identity, replay and output.
  I used `vectors/README.md`, `vectors/detect/INDEX.json`, D01 to D14
  in `vectors/detect/` and `vectors/l1/S01-rule-b-intact-group.json` for tests.

## Commands and results

Filtered `ps aux` showed no recorder. I used the coordinator's keys-disabled
`kcbsd 1.0.0`, `libkcbs-core 1.0.0` and GNU C++ 14.2.0.
I ran the [check command](README.md#synthetic-check) with a fresh directory
under `/tmp`. It compiled both C++ files with
`-std=c++11 -Wall -Wextra -pedantic -Werror -I upstream/spec` and exited 0.
The runner replays files with `--dump` or `--kcbx` and
`--replay --kcbx-out FILE --status-file -`.

- D01 to D14 passed. D05 used the stream-mode exclusion. The other 13
  used the receiver's signalling result. D12 matched identifier 123456.
  An A00002 service with application data 80 00 aa remained unconfirmed.
  The label and trailing application bytes survived export.
- S01 produced three unmodified 728-byte records for A00002. Direct dump
  and KCBX replay gave identical output bytes and counters, with one
  complete group. Text checksums did not run. Zero frames went to an
  audio decoder. No key or audio stage ran.
- Disabled, known, audio and invalid-label cases wrote no file. Existing
  files were preserved. The tests verified a two-frame gap, unreliable
  sequence metadata, a source restart, a label change, a truncated
  input frame and a bad wire checksum. Reconnection used an explicit
  end and restart in one file. No network transport was tested.
- In independent case DR-BAD-END the expected empty entity for
  `type5(bits, 1, INT_MIN)` initially caused signed overflow and exit 1.
  After adding the bounds checks, the probe returned the expected empty
  entity. I rebuilt with the flags above plus
  `-fsanitize=undefined -fno-sanitize-recover=all` and ran
  `"$D/probe" off 10485762 0 728 0850c1b30000 </dev/null` with exit 0.
  The full ordinary run also passed again.

These are synthetic Dream calls and actual receiver replays. Dream itself,
its command line, threading and hardware were not built or exercised.
No tracked material from previous decoder experiments can accompany this
draft. The repository inventory in the December 5 study, order item 0,
still needs review before any external use.

## Accidental exposures

None. No excluded source, oracle, recording or existing patch was opened.
No host code was copied. No receiver or maintainer was contacted.
