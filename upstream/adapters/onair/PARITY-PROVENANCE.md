<!-- SPDX-License-Identifier: GPL-3.0-or-later -->
# Independent verification of the OnAir observer

Accepted on 2026-12-14 UTC for the simulated callback and local file export.
No required or recommended fixes remain. See the
[attribution terms](README.md#licence-and-attribution).

## Inputs and limits

I checked `onair.hpp`, `probe.cpp`, `check.py`, [the instructions](README.md)
and [the author's record](PROVENANCE.md). Each has the owner's licence on
line 1. I checked the links against local files, the cited headings and
the pinned GitHub paths. The instructions now set a private vector directory
and preserve the command exit status after output filtering.

I used the [project sources and common checks](../../../docs/upstream-adapter-checks.md)
at project baseline `8b19399`, including the adapter brief, decisions, protected
paths, writing rules, studies and interface documents listed there. I omitted
line 135 of the work plan before filtering. For this observer I also used the
public `kcbs_sdc_info` declaration in `../../libkcbs-core/include/kcbs.h`,
the 14 detection vectors and `../../vectors/l1/S01-rule-b-intact-group.json`.

I reviewed the author's restricted screening record. I repeated a filename-only
content screen with `git grep -lEi` on the five terms files at
[adswill/OnAir-SDR 751283019b2ab804daacdc9c9b4c2beae42cc704](https://github.com/adswill/OnAir-SDR/tree/751283019b2ab804daacdc9c9b4c2beae42cc704).
No term matched. I read selected licence and contribution clauses only.

- `LICENSE` lines 1–2 and `CONTRIBUTING.md` lines 32–46 establish the GNU
  General Public License version 3 or later for contributions.
- `ADDITIONAL-TERMS.md` and `NOTICE.md` specify the section 7(b) attribution,
  credits and source notices to retain when conveying covered work.
- `CONTRIBUTING.md` and `.github/workflows/dco.yml` require Developer
  Certificate of Origin 1.1 sign-off on future outside pull request commits.
  I made no sign-off.

GitHub `fetch_issue` metadata showed [issue 898](https://github.com/adswill/OnAir-SDR/issues/898)
open with zero comments. I followed no issue links. I did not open OnAir
source. The checks establish the observer's behaviour with simulated inputs.
They do not establish compatibility with a running application, other
OnAir revisions or the display.

## Replay and independent checks

Filtered `ps aux` showed no recorder. I ran the common preflight and builds
in a fresh directory `D` under `/tmp` with `TMPDIR="$D"`,
`VEC_TMP="$D/vector-tmp"` and `PYTHONDONTWRITEBYTECODE=1`.
The format comparison, 16 core interface tests, C++ check, 52 synthetic
core cases and receiver suite passed. Both built-in checks skipped seven
recorded inputs as expected. Separate receiver verification from the project
root passed S01 and R01 through R07 with `--dumps .` for the latter.
The receiver reported version 1.0.0 with keys, codec and demodulation off.
I used the same output filter and preserved exit codes throughout.

From the project root, with GNU C++ 14.2.0 and Python 3.12.14, I ran the
following checks. All exited 0.

```sh
adapter=upstream/adapters/onair
python3 -I -B "$adapter/check.py" "$D/core/libkcbs-core.a" "$D/receiver/kcbsd"
c++ -std=c++20 -Wall -Wextra -pedantic -Werror -I upstream/libkcbs-core/include \
    -I upstream/spec "$adapter/probe.cpp" "$D/core/libkcbs-core.a" -o "$D/oa"
```

D01 through D14 passed. The observer rejected domain 0 with service
`A00002` and accepted domain 1 with matching structure and service
`123456`. Extra packet lengths −65,357 and 65,715 both failed recognition
as expected. Recognition alone wrote nothing. A short record left a
one-frame gap. A failing sink stopped export. A damaged wire checksum gave
receiver exit 3.

I used temporary local probes outside the repository for additional checks.
A Python reader checked framing, source hash, checksum, signalling, sequence,
receive times, flags, unchanged 728-byte records and end reasons in all
four sender cases. An extra C++ sender used the same build flags with
`-I upstream/adapters/onair`. It sent S01 as service `123456`, with a
four-byte Unicode character encoded in UTF-8, stream parts 728 and 0,
frame numbers 4,294,967,294, 4,294,967,295 and 0, and an error end.
The receiver reported no gap and the correct end reason.

I used `kcbsd --kcbx - --status-file - --kcbx-out FILE` on each stream
and compared with `--dump -` for known frame positions. Both indexed
runs produced byte-identical group output to the dump, with complete
group 1000. Callback order, gap and restart each yielded one incomplete
group and zero complete groups. All three had unreliable sequence flag
bit 2, which disables rule B. The first two ended on `A00002` and the
restart ended on `123456`. Text checksum checks did not run. Zero frames
went to an audio decoder. No development dump entered the observer.

## Accidental exposures

None identified. I used no excluded source, oracle, linked decoder or
third-party codec. The review used the author's declared reads and local
files. It did not inspect a private session transcript.
