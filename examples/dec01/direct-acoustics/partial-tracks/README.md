# Signed innovation samples on incomplete speech tracks

The two supplied IQ recordings yield **1,083 additional signed excitation samples at 3205 kHz and 2,725 at 6140 kHz** in the diversity receiver. Every additional nonzero amplitude was +1 or −1 on a two-pulse track. The reader also identifies many exact zeros. These values describe the ACELP fixed-codebook vector before shaping, pitch gain, LPC filtering and PCM synthesis.

| Supplied IQ projection | Eligible speech slots | Slots with new nonzero samples | Additional −1 | Additional +1 | Additional known zeros |
|---|---:|---:|---:|---:|---:|
| 3205 kHz primary | 2,973 | 905 | 498 | 558 | 171,650 |
| 3205 kHz diversity | 3,077 | 932 | 513 | 570 | 177,413 |
| 6140 kHz primary | 6,112 | 2,115 | 1,215 | 1,300 | 357,310 |
| 6140 kHz diversity | 6,802 | 2,297 | 1,340 | 1,385 | 396,843 |

The 3205 kHz input is dated November 15 at 10:58 UTC in its WebSDR filename. The supplied `6140you.wav` contains Adobe Audition creation and save records dated November 26. The original RF acquisition date is unconfirmed. An earlier version of this page and the frozen direct-field and archive protocols attributed November 15 to both files. The logs and projection hashes identify the measured inputs. The original protocol hashes are retained. [Capture handoff](../../../../docs/handoff-2026-12-01.md) · [Archive input hashes](archive.json)

The receiver applies its existing common raw-pulse layout to sharpened GENERIC, unsharpened GENERIC and VOICED speech at 13.2 kb/s SWB/TBE. Unsharpened GENERIC contributes 8, 11, 10 and 23 newly observed nonzeros in table order. Each diversity assembly includes observations from its primary pass. The table counts physical positions with known final amplitude in each assembly, including any coincident pulses as one position. [Receiver archive comparison](archive.json) · [Original sharpened GENERIC and VOICED census, including track widths](result.json)

## How a partial track can specify a pulse

Each track occupies positions `t, t+4, …, t+60` in a 64-sample subframe at 12.8 kHz. Stock EVS uses a 5-bit rank for one pulse and a 9-bit rank for two. For example, in the two-pulse codebook the observation `1111000?0` guarantees a +1 at track position 15. Positions 7 and 8 are unresolved. The other 13 positions are exactly zero. A missing sign, position or multiplicity can prevent an otherwise plausible pulse from being reported.

The reader builds a table directly from the public fixed-codebook vectors. For each bit position it merges the zero and one rows sample by sample, keeping a signed amplitude wherever they agree. Repeating this operation produces the exact common values under any combination of missing bits. The 5- and 9-bit tables have 243 and 19,683 rows of 16 signed bytes, respectively (318,816 bytes total). Each received track uses at most nine ternary digits and one lookup. Each digit records a received zero, a received one, or an absent bit. Inputs are the raw received octets and their evidence mask. The method outputs signed samples and a Boolean sample mask. [Reader](../../../../scripts/evs_direct_partial_pulses.py) · [Original codebook and bit positions](../../../../scripts/evs_direct_pulses.py)

## Stock controls

An independent implementation of TS 26.443 `D_ACELP_decode_arithtrack` checked all 19,926 public partial-rank observations at all 16 positions. Tests include missing mode octets, arbitrary reception masks, fully observed controls and changed placeholder values. The four open A1 speech streams provided stock pre-shaping traces on 8,858 eligible frames. Every one of the 1,439,507 reported samples matched stock. The method added 512,775 exact zeros and 3,228 nonzeros. Corrupting one reported value produced exactly one mismatch. [Exhaustive tests](test_partial.py) · [Stock protocol](stock-protocol.md) · [Per-source stock receipt](stock.json)

| Development speech source | New signed nonzeros | Raw pulse energy on complete tracks | Raw pulse energy with partial samples |
|---|---:|---:|---:|
| Hyun 01, Korean | 1,864 | 34.483% | 35.995% |
| During Music | 434 | 35.710% | 36.823% |
| With a Flower | 424 | 35.354% | 36.561% |
| Anticipation | 506 | 35.827% | 36.877% |
| Pooled | 3,228 | 35.066% | 36.381% |

Percentages divide summed squared observed pulse amplitudes by total native raw fixed-codebook energy over eligible subframes. The development controls provide this denominator. The RF recordings supply no equivalent reference energy denominator. A listening or intelligibility effect remains unmeasured here.

Two 81-frame controls checked the unsharpened GENERIC receiver dispatch against stock. An authored control exercised all four unsharpened mode octets by cycling two LSF bits across the original fixture. Both controls matched all 13,390 marked samples and reproduced their original PCM hashes. The partial tracks added 4,311 exact zeros and seven signed nonzeros. Both controls share the same pulse data. [Alias stock validation](alias-stock.json)

## Receiver archive

The `direct-innovation.npz` archive retains the original `ticks`, `slots`, `mode_octets`, `pulses` and `known_tracks`. For every prior array, the original and extended outputs matched in type, dimensions and contents in all four primary and diversity projections. Additional rows can exist even when a slot contains no completely observed track. This occurred on two 3205 diversity slots, six 6140 primary slots and five 6140 diversity slots. [Archive check](check_archives.py)

The arrays `partial_ticks`, `partial_slots` and `partial_mode_octets` identify independent rows containing extra observations on incomplete tracks. Each row represents one 20 ms slot. Decode the per-sample evidence and sparse amplitudes as follows.

```python
with np.load("direct-innovation.npz", allow_pickle=False) as z:
    known = np.unpackbits(z["partial_known_samples_packed"], axis=-1, bitorder="big").astype(bool)
    samples = np.zeros(known.shape, np.int8)  # (row, subframe, core sample)
    samples.ravel()[z["partial_nonzero_flat_indices"]] = z["partial_nonzero_values"]
```

Only positions with `known` true have a physical value. A marked zero is exact. The extra evidence mask excludes all samples already present in the original complete-track arrays. Join the old and new rows by `(ticks, slots)` to combine evidence. The output retains the original mode octet even when the receiver uses an equivalent layout to read a field.

## Reproduce

Use the four direct slot exports from the two supplied recordings, the pre-extension innovation archives and the stock pulse traces from the [four-source development control](../pulse-ablation/README.md). The RF scorer accepts the primary capture output directories as `--input-3205` and `--input-6140` and locates their diversity exports. The stock scorer accepts `--inputs` and `--traces` from the previous control. Run from the repository root in an environment with NumPy. Choose fresh output paths.

```sh
study=examples/dec01/direct-acoustics/partial-tracks
out=work/partial-tracks-replay
python "$study/test_partial.py"
python "$study/test_archive.py"
python "$study/score.py" --out "$out/result.json"
python "$study/stock.py" --out "$out/stock.json"
python "$study/alias-stock.py" --work "$out/alias" --out "$out/alias-stock.json"
python "$study/check_archives.py" --out "$out/archives"
cmp "$study/result.json" "$out/result.json"
cmp "$study/stock.json" "$out/stock.json"
cmp "$study/alias-stock.json" "$out/alias-stock.json"
cmp "$study/archive.json" "$out/archives/archive.json"
```

[Registered direct-field protocol](protocol.md) · [Archive extension protocol](archive-protocol.md)
