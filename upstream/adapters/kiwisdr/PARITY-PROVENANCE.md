<!-- SPDX-License-Identifier: GPL-2.0-or-later -->
# Independent check of the KiwiSDR notice

Accepted for the local simulation on 2026-12-14 UTC. No outstanding findings.

## Sources and scope

I reviewed [the instructions](README.md), [the author record](PROVENANCE.md),
`notice.hpp`, `panel.cpp` and `check.py`. All five carry GPL-2.0-or-later.
At the [pinned develop revision](https://github.com/jks-prv/KiwiSDR/blob/dcc2ae912b93b38d17938b6afd853049edb94537/extensions/DRM/dream/Parameter.h#L23-L26)
I filtered the raw file to the licence notice in lines 20 to 30.
Lines 23 to 26 allow version 2 or later of the GNU General Public License.
This applies to the embedded Dream file. The licence of the surrounding
glue remains unclear. The draft leaves the glue and station list alone.

I used the [step 7 reading list](../../../docs/next-session-adapters-2026-12-14.md#prompt-to-paste)
at `8b19399`, including the [match rule](../../spec/L1-FORMAT.md#42-the-match-rule).
The [shared record](../../../docs/upstream-adapter-checks.md#local-checks)
gives the preflight I repeated with a fresh directory under `/tmp`.
I used `VEC_TMP="$D/vector-tmp"`. There was no recorder.
I checked the local links and headings, including the glossary target.

## Results

I used Python 3.12.14, GNU C++ 14.2.0 and the frozen layer 1 library.
I ran these commands through the shared output filter.

```sh
python3 -I -B upstream/adapters/kiwisdr/check.py "$D/core/libkcbs-core.a"
c++ -std=c++11 -Wall -Wextra -Werror -pedantic -O2 \
    -I upstream/libkcbs-core/include upstream/adapters/kiwisdr/panel.cpp \
    "$D/core/libkcbs-core.a" -o "$D/kiwi-panel"
```

Both commands exited 0. All 14 [detection cases](../../vectors/detect/)
and K01 to K12 passed. The notice appeared for structurally matching
`A00002` and `123456`. D02 and K06 kept `A00002` and cleared the notice.

A separate `python3 -I -B` probe supplied 70,029 synthetic rows on standard
input to `"$D/kiwi-panel"`. It checked each returned identifier and notice.
All matched the expected results, with 756 positive rows.

| Field varied | Rows |
|---|---:|
| All values of the packet mode and domain octet | 256 |
| Every pair of leading application bytes | 65,536 |
| Part A from 0 to 728, with totals of 727, 728 and 729 | 2,187 |
| Every short identifier and stream index against each encoded pair | 256 |
| Seven entity sizes against all 256 length and version octets | 1,792 |
| An identifier above 24 bits and an audio service | 2 |

The check exercised the library and a simulated panel. I did not run a
KiwiSDR server or browser. There was no export or text checksum stage.
Zero frames reached an audio decoder.

## Accidental exposures

None. I used only the stated licence lines from KiwiSDR. No excluded
sources, oracle or live receiver entered this review.
