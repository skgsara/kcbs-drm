# High-frequency energy directly received from KCBS IQ

Two independent radios received **5,010 identical frequency-envelope levels and 225 identical 5 ms gain indices** from one KCBS transmission. The 3205 kHz member recording and the 6140 kHz Edogawa recording agreed at the same native counter, phase and slot. Shifting the peer by one eligible record produced 4,487 disagreements in 4,878 comparable frequency levels and 75 in 93 comparable short gains. [Two-radio check and source fingerprints](paired.json)

The receiver now writes the class and available physical values to `transport/acoustic-fields.csv`, counted by field in `report.json` under `direct_acoustics`. The first supplied 3205 kHz IQ yielded **1,265 complete three-band envelopes**, and the supplied 6140 kHz IQ yielded **1,301**. These fields describe a high-band extension of the 13.2 kb/s EVS signal. The low-band waveform, high-band phase and other bands still depend on unavailable codec inputs. The separate harmonic-HQ result exposes two lag selectors and a noise gain. [Receiver parser](../../../../scripts/evs_direct_fd_bwe.py) · [Harmonic HQ fields](../hq-harmonic-suffix/README.md)

## Listen to the received modulation

At native slots 2,634,497,341–2,634,497,421 the two radios independently recovered the same 51 distinct spectral triplets across 1.62 seconds. The example applies the three received levels to fixed tones confined to their corresponding bands. The tones provide artificial phase. The changing levels come from the IQ. Each receiver produced the same signed WAV. The maximum discrepancy between requested and rendered band RMS was 0.031 dB. Individual band levels in this segment ranged from 3 to 1,530.5 in the codec’s native linear units before the common demonstration gain. [Listen to the three-band envelope](received-envelope.wav) · [Construction and masks](compare_radio.py)

![Directly received high-band amplitude over 1.62 seconds of the same transmission on two radios.](received-envelope.png)

## Which parts of the word carry it

At 13.2 kb/s the SWB GSC AUDIO and INACTIVE branches with frequency-domain extension use an 11.6 kb/s core and 1.6 kb/s extension. The extension selection bit is in the first octet. In these two branches GSC allocates its remaining integer bit budget to PVQ, whose ACELP form uses zero fine-gain bits. The encoder reserves no extra ACELP tail bits for these GSC classes. The remaining 31 extension bits occupy [233,264) of the 264-bit primary word. TS 26.443 `decision_matrix_dec.c`, `gs_bitallocation.c`, `fine_gain_bits.c`, `gs_enc.c`, `acelp_core_enc.c` and `swb_bwe_dec.c` give the branches and budget. Positions below count MSB first from zero. [Public EVS reference specification](https://www.3gpp.org/dynareport/26443.htm) · [Trace and waveform hashes](results.json)

| Native measurement | Required received word octets | Meaning |
|---|---|---|
| Class, bits [233,235) | 0 and 29 | Noise, transient, normal or harmonic in the frequency-domain extension. Eligible mode ranges are 6C–6F and 74–77 hex. |
| Nontransient spectral levels | 0, 29 and 30 | The first codebook [235,240) and residual codebook [240,247) completely determine bands 0, 2 and 4. The receiver reproduces the native Q1 dequantization and exports ordinary linear units in the CSV. |
| Transient gain at 0–5 ms | 0 and 29 | Two raised to the four-bit index at [235,239), before bandwidth-switch attenuation. |
| Transient gains at 5–10 and 10–15 ms | 0, 29 and 30 | The next two four-bit indices are at [239,243) and [243,247). The fourth gain requires unreceived octet 31. |

The 12.8 kHz core uses six 25 Hz transform bins of offset. The three nominal frequency intervals are 6,150–6,550, 7,150–7,550 and 8,150–8,550 Hz. The level precedes synthesis, history-dependent changes and mixing with the core. Zero is a valid level. Empty CSV cells mark unavailable fields. The full 32 × 128 quantizer lookup is generated solely from the public codebooks and integer power interpolation. [Lookup generator](table.py) · [Receipt-mask tests](../../../../scripts/test_evs_direct_fd_bwe.py)

## Does the envelope change the reconstructed sound?

Across ten continuous authored programmes, stock decoded the same class and every available physical value on **6,086 eligible frames** out of 47,220. These included 5,992 nontransient frames and 94 transients. All ten instrumented PCM files matched the original signed decoder output. A separate 5,103-frame public synthetic signal exercised the AUDIO branch on 680 original encoder words. A known-input harmonic-class control exercised the same spectral dequantizer on all 680. The ten speech programmes and all ten broadcast projections below supplied the INACTIVE branch only. [Registered stock and PCM comparisons](results.json) · [Independent synthetic AUDIO and harmonic controls](authored-audio.json)

At zero additional frame offset, median within-source rank correlations between the three received levels and same-band stock PCM energy were **0.582, 0.812 and 0.821**. A same-source, same-class shuffle gave **0.026, 0.051 and 0.040**. All three correctly timed bands beat their controls on all nine informative sources. The tenth source had three eligible frames with constant levels. Restricting the test to frames above −60 dBFS broadband RMS left eight informative sources, all with positive timing results in all three bands. Transient gain-to-subframe energy correlation was 0.571 median over eight sources, against 0.067 with frame order shuffled. The two-word source tied its null. [Per-speaker measurements and shuffle](results.json)

An intervention moved only the three corresponding values between words in the same BWE class and programme, preserving the stock codec, its low-band excitation and its continuous history. Reinjecting the original values reproduced every signed sample on all ten programmes. Moving 4,439 control vectors changed 5,017,985 output sample values in nine programmes. Correlation of the originally received envelopes with the modified PCM fell to **0.328, 0.118 and 0.102** median. The change was usually quiet, with whole-source RMS differences ranging from 0.31 to 3.72 PCM16 counts in the nine affected sources. Frequency-dependent level information is measurable. Audibility in an unamplified full mix depends on level and listener hearing. [Intervention protocol](waveform-protocol.md) · [All signed output and correlation results](intervention.json)

## Broadcast reception

Each row uses one IQ file and the masks and ticks emitted by its named receiver. The two short November 27 projections and the November 28 6140 recording used their previously registered primary passes. The other rows use their archived combined receivers. Nontransient values count complete triplets. Transient values count individual 5 ms gains. The denominator is the number of physically received first octets. [Inputs, classes, radio hashes and exact counts](results.json)

| Recording | Received modes | Eligible words | Nontransient triplets | 5 ms gains |
|---|---:|---:|---:|---:|
| Original 3205 kHz WAV | 8,105 | 1,283 | 1,265 | 54 |
| Original 6140 kHz WAV | 9,484 | 1,322 | 1,301 | 45 |
| November 19 17:00:52 | 260 | 51 | 49 | 6 |
| November 19 17:09:40 | 2,892 | 10 | 8 | 6 |
| November 19 17:31:39 | 14,812 | 1,325 | 1,311 | 30 |
| November 27 long 3205 kHz | 72,290 | 8,872 | 8,520 | 921 |
| November 28 member long 3205 kHz | 67,190 | 7,234 | 7,007 | 672 |
| November 28 five-minute 6140 kHz | 14,840 | 3,326 | 3,261 | 195 |
| November 27 06:17:22 3205 / 6140 kHz | 1,320 / 1,340 | 0 / 0 | 0 / 0 | 0 / 0 |
| November 28 Edogawa 6140 kHz | 6,480 | 1,793 | 1,709 | 228 |

The short November 27 passage with the independently aligned CD supplied no comparable extension records in either radio. The corresponding historical 1,500-frame stream also had no eligible words among its 1,150 supplied positions. The November 28 12 ksample/s AM extract ends below the lowest measured band. The separate fixed-clock 8.4-second November 19 solo had 419 received programme words and zero applicable extension words. Its twenty-word threshold kept both reference waveforms unopened. [Solo coverage check](on-air-solo/README.md)

The peer comparison establishes radio repeatability. The independent stock comparison establishes the relationship with decoder audio. [Reference coverage](paired.json) · [Published clock and service ledger](../../../nov27/validation/iq-projection-score.json)

## Reproduction

From the repository root, use the pinned TS 26.443 source at `work/ref/evs/src/c-code`, the stock encoder and decoder at `work/evs_gcc_independent`, and the original authored and broadcast sources identified in the manifests. The runtime uses the packaged lookup and the directly observed octets in the IQ. The research commands use the complete authored inputs and stock tools to validate the implementation.

```sh
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
d=examples/dec01/direct-acoustics/swb-fd-extension
w=work/dec02-spectrum/swb-fd-extension
python -B "$d/observe.py"
python -B "$d/measure.py" --out "$w/repeat.json"
cmp "$d/results.json" "$w/repeat.json"
python -B "$d/authored_audio.py"
python -B "$d/intervention.py"
python -B "$d/compare_radio.py"
python -B "$d/plot.py"
python -B scripts/receive_drm_iq.py work/dec01-iq/nov19-level/original.cs8 "$w/receiver-nov19" \
  --sample-rate 912000 --dream work/dream-clear-control/dream
python -B "$d/native.py"
```

The fresh ordinary one-pass November 19 command processed 298,538,240 original complex pairs. Its 1,321 direct classes, 3,933 direct spectral levels, 30 transient gains and 48 harmonic HQ suffixes matched the masks at their native coordinates. All 14,057 earlier rows retained every previously present column value across the 103 columns in the older comparison file. The native MSC, signalling, groups, data units, packets and direct-slot projection retained their SHA-256 digests. A separate clean staged receiver reproduced the standard estimated music and speech waveforms. [Single-IQ entry verification](native.json) · [Clean combined command](../hq-harmonic-suffix/programme-clean.json) · [Runtime manifests](../hq-harmonic-suffix/runtime-manifests.json)
