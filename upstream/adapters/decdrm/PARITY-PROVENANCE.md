<!-- SPDX-License-Identifier: GPL-2.0-or-later -->
# Independent check of DecDRM export

Accepted for the local interface simulation on 2026-12-14 UTC.
No outstanding findings.

## Sources and scope

I reviewed [the instructions](README.md), [the author record](PROVENANCE.md),
`export.rs`, `probe.rs` and `check.py`. I checked the local links and
headings, host revision links and first-line licence identifiers.
All five files carry GPL-2.0-or-later.

I checked only manifest lines from DecDRM at the pinned main revision.
The [workspace](https://github.com/CasualArclamp/DecDRM/blob/7ab4895f4c757bb70038442fce96e737a7963111/Cargo.toml#L5-L8)
sets GPL-2.0-or-later on line 8.
The [data crate](https://github.com/CasualArclamp/DecDRM/blob/7ab4895f4c757bb70038442fce96e737a7963111/crates/decdrm-data/Cargo.toml#L6)
inherits that licence. No host source or binary is bundled.

I consulted the [step 7 reading list](../../../docs/next-session-adapters-2026-12-14.md#prompt-to-paste)
at `8b19399`, [dump framing](../../spec/L1-FORMAT.md#3-dump-container),
[recognition](../../spec/L1-FORMAT.md#42-the-match-rule) and
[KCBX](../../spec/KCBX.md). I repeated the
[common preflight](../../../docs/upstream-adapter-checks.md#local-checks)
with a private directory under `/tmp` and `VEC_TMP="$D/vector-tmp"`.
There was no recorder. All adapter checks used synthetic input.

## Results

I used the temporary Rust 1.85.1 installation in the author record,
Python 3.12.14 and my own keys-disabled build of `kcbsd 1.0.0`.
These commands ran through the common filter and exited 0.

```sh
python3 -I -B upstream/adapters/decdrm/check.py "$D/receiver/kcbsd"
rustc --edition=2024 -D warnings upstream/adapters/decdrm/probe.rs -o "$D/decprobe"
```

The runner passed D01 to D14, including matching `123456` and rejecting
`A00002` in the wrong domain. Service switches, retunes, loss, restarts,
unreliable sequence numbers, short input and bad checksums behaved as
reported. The ordinary event and its channel hint survived even when
export was off or rejected the frame.

For an independent check I used a temporary `python3 -I -B` harness.
It read [synthetic vectors](../../vectors/l1/) S01, S05, S07, S11 to S16,
S18 and S19. For each source it removed the four-byte lengths and passed
the records to the probe in order. The name was `file:` plus the temporary
dump basename. I used a different service identifier (`123456`), short
identifier 3, split lengths 100 and 628, and application bytes `00 00 ff`.

```sh
"$D/decprobe" on "$name" 1 1 0 1 182 1193046 3 100 628 0000ff < "$raw" > "$wire"
```

The harness checked the name hash, record framing and checksums, HELLO,
SERVICE and END. Every 728-byte record was unchanged. Frame numbers began
at zero. The recording flag was set and receive times were unknown.
I ran `kcbsd --replay --status-file - --kcbx-out FILE` twice per case,
once with `--dump` per source and once with `--kcbx` per export.

The output files were byte-identical in all 11 pairs. Every status line
agreed on counters, words, last group, horizon and stages. S12 recovered
one unit by pooling. S13 and S14 each had three conflicts. S16 had one
reassembly failure. Text checksums did not run. Zero frames reached an
audio decoder.

The host interface was simulated. The receiver and file replay were real.
I did not build DecDRM or test live input or timing.

## Accidental exposures

None in my review. The author reported seeing three lines of generic Rust
documentation examples. I did not open them. I found no excluded decoder
material in the draft and used no oracle.
