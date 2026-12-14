<!-- SPDX-License-Identifier: GPL-2.0-or-later -->
# Independent check of Dream export

Accepted for the local interface simulation on 2026-12-14 UTC.
The author fixed one finding. No findings remain open.

## Sources and scope

I reviewed [the instructions](README.md), [the author record](PROVENANCE.md),
`export_data.hpp`, `export_data.cpp`, `probe.cpp` and `check.py`.
I checked the local links and headings, host revision links and first-line
licence identifiers. All six files carry GPL-2.0-or-later.

My only Dream read was the licence notice in lines 20 to 27 of
[Settings.cpp on the pinned main revision](https://github.com/Drm-tools/dream/blob/7b38ce59637a588960f7f379ca36f1851f68ce6e/src/util/Settings.cpp#L22-L25).
Lines 22 to 25 grant version 2 or later of the GNU General Public License.
The draft includes no host files. It preserves the default of no export
and uses a new file only on an explicit request for unsupported data.

I consulted the [step 7 reading list](../../../docs/next-session-adapters-2026-12-14.md#prompt-to-paste)
at `8b19399`, [dump framing](../../spec/L1-FORMAT.md#3-dump-container),
[recognition](../../spec/L1-FORMAT.md#42-the-match-rule) and
[KCBX](../../spec/KCBX.md). I repeated the
[common preflight](../../../docs/upstream-adapter-checks.md#local-checks)
with a private directory under `/tmp` and `VEC_TMP="$D/vector-tmp"`.
There was no recorder. All adapter checks used synthetic input.

## Finding and retest

DR-BAD-END passed a 48-bit fixture to `type5(bits, 1, INT_MIN)`. I expected
empty output. UndefinedBehaviorSanitizer reported signed overflow in
`end - offset` and exited 1. The author added an ordering check before
subtraction, widened the range arithmetic and added a regression test.
The independent fixture returned empty output with exit 0 on retest.

## Results

I used GNU C++ 14.2.0, Python 3.12.14 and my own keys-disabled build of
`kcbsd 1.0.0`. These commands ran through the shared filter and exited 0.

```sh
python3 -I -B upstream/adapters/dream/check.py "$D/receiver/kcbsd"
c++ -std=c++11 -Wall -Wextra -Werror -pedantic -g -fsanitize=undefined \
    -fno-sanitize-recover=all -I upstream/spec \
    upstream/adapters/dream/export_data.cpp upstream/adapters/dream/probe.cpp \
    -o "$D/dreamprobe"
```

The runner passed D01 to D14. D05 in stream mode wrote no file. The
receiver checked the other 13 cases. It recognised the matching services
`A00002` and `123456`. The wrong domain with `A00002` did not match.
The tests covered the five leading application bits, trailing application
bytes, enhancement flag, malformed label and frame, gaps, uncertain
sequence, service change, restart, corrupted checksum and existing files.
Disabled export, audio and known applications produced no file.

I used a separate temporary `python3 -I -B` harness with the sanitized
probe. For each source of [synthetic cases](../../vectors/l1/) S01, S05,
S07, S11 to S16, S18 and S19, it removed the four-byte lengths and passed
all 728-byte records to the probe. I used `file:` plus the temporary dump
basename as the source name.

```sh
"$D/dreamprobe" normal 1193046 100 628 0a5ec9b30000ff \
    --export-unsupported "$name" "$wire" < "$raw"
```

The harness checked framing, checksums, source hash, HELLO, SERVICE, END,
sequence, unknown receive time and the recording flag. It recovered
identifier `123456`, short identifier 3, split lengths 100 and 628,
application bytes `00 00 ff` and the original stream bytes.
I ran `kcbsd --replay --status-file - --kcbx-out FILE` twice per case,
once with `--dump` per source and once with `--kcbx` per export.

The output files were byte-identical in all 11 pairs. Every status line
agreed on counters, words, last group, horizon and stages. S12 recovered
one unit by pooling. S13 and S14 each had three conflicts. S16 had one
reassembly failure. Text checksums did not run. Zero frames reached an
audio decoder.

The probe simulates Dream's interfaces. I tested actual file replay in
the receiver. I did not build Dream, run a demodulator or test live timing.

## Accidental exposures

None. I used no previous Dream patch, excluded source or oracle.
