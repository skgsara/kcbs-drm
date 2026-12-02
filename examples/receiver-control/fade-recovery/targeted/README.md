# Reacquiring remaining gaps in the same IQ

Restarting the native Wiener receiver in two previously selected 64-second windows recovered 60 more supported 20 ms words on the original 6140 kHz recording and 69 on the bundled Edogawa recording. Every newly received Edogawa octet was also present at the corresponding time on the independent 3205 kHz member recording. Each receiver ran on its own IQ. [Measured native packets, unit comparisons and repeat hashes](initial.json) · [Independent-frequency confirmation](edogawa-confirmation.json)

| IQ | Window starts in source seconds | Whole-file pilot recovery | Plus two original-channel restarts | Plus two frequency-corrected restarts | Both restart pairs |
|---|---|---:|---:|---:|---:|
| November 15, 3205 kHz | 68, 96 | 8,368 | 8,368 | 8,376 | 8,376 |
| Original 6140 kHz | 168, 248 | 9,512 | 9,572 | 9,572 | 9,572 |
| Edogawa 6140 kHz | 8, 48 | 6,557 | 6,626 | 6,557 | 6,626 |

The numbers count words with all 22 directly carried octets. The two uncorrected-channel restarts supplied 12 previously absent packets on the original 6140 kHz IQ, making three additional CRC-valid units and one complete group. Edogawa gained 14 packets, four units and two groups. The separate frequency-corrected restarts supplied two new packets on 3205 kHz and completed eight words in partially received units. The longest uninterrupted runs stayed at 38.40, 11.40 and 42.60 seconds respectively. Every useful restart reproduced both the native MSC and signalling traces byte for byte. Testing both types of restart together retained all previously received packet and unit values on all three IQs. The stronger frequency-correction hypothesis missed its registered threshold. [Prospective choice and acceptance criteria](protocol.md)

Edogawa's uncorrected restarts supplied **1,522 new octets**. The separately received member IQ corroborated all 1,522 of them and all 69 newly complete words. Moving the peer signal 20 ms later gave zero whole-word matches on the same 69 positions. The additional frequency entered only the offline comparison. [Comparison registered before reading peer values](separate-frequency.md) · [Exact coordinates and source identities](edogawa-confirmation.json)

## Transfer to the long recordings

The same selection rule chose starts of 0 and 1,028 seconds on the complete member recording and 44 and 0 seconds on the separate November 27 recording. All four windows identified the A00002 service. They added zero packets, units or words beyond the existing centered reception. Two of these starts coincide with the ordinary receiver’s first acquisition window. The additional restart policy remains an experiment; the released `--recover-fades` uses the verified whole-file pilot correction. [Prospective transfer criterion](held-protocol.md) · [Sealed windows, full wire comparison and retained counts](long.json) · [Full-length listening results](../long-results.md)

## Reproduce

Start with the three previously delivered receivers and the independently repeated corrected channel WAVs from the [pilot-centering study](../README.md). The selector uses the finite input times of the baseline packet witnesses to bound each native word's time in the IQ. The two chosen interiors cover as many different missing observations as possible while preserving six seconds at each edge. The registered repeat rule reruns every arm that gains a complete unit. In the 3205 kHz centered arm, repeat the two starts even though its two additional packets contribute only partial units.

```sh
study=examples/receiver-control/fade-recovery/targeted
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
python -B "$study/windows.py" select
for iq in 3205 6140 edogawa; do python -B "$study/windows.py" "$iq"; done
python -B "$study/repeat_partial.py"
python -B "$study/summarize.py" work/targeted-results.json
python -B "$study/verify_edogawa.py" work/targeted-edogawa.json
cmp "$study/initial.json" work/targeted-results.json
cmp "$study/edogawa-confirmation.json" work/targeted-edogawa.json
```

To reproduce the long transfer after creating both ordinary pilot-centered full-file deliveries, run the selector before either new demodulation.

```sh
python -B "$study/held.py" verify
python -B "$study/held.py" select
python -B "$study/held.py" member-centered
python -B "$study/held.py" nov27-centered
```
