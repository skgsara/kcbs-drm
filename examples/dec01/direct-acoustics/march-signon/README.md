# After the March 16 test signal on 3205 kHz

The Daegu IQ contains a clear change in what the broadcaster encoded. Native seconds 20–80 yielded one EVS mode and zero mode changes in 2,989 adjacent received pairs. From 100–220 s every emitted field row used the inactive superwideband branch. After 220 s, the first superwideband generic ACELP, voiced ACELP and TCX20 field rows occur at **294.52, 294.56 and 294.58 seconds**. HQ appears at 306.10 s. Over the remaining 686.4-second search interval, 26 distinct mode octets occur, with 9,654 changes in 33,576 adjacent pairs. These measured transitions establish varied encoder activity. The recording's exact opening tune, bells and programme words remain unverified. [Mode counts and first arrivals](field-census.json)

The blind listener used the original stereo IQ, fixed models and the standard reacquisition path. It consumed all 10,921,472 complex pairs at 12 kHz. FAC/SDC identified data service A00002. The receiver recovered 22 directly carried octets on 44,455 of the 45,320 native 20 ms slots (889.10 s out of 906.40 s), with zero complete EVS audio words verified. The post-220 s search has 33,581 of 34,320 slots with all directly carried octets and 33,534 eligible centered analysis frames. Each analyzed waveform window requires three consecutive received slots. Mode-byte counts can include a packet whose other required octets did not arrive. The original IQ spans 910.123 s from filename time 19:53:42 UTC, through approximately 20:08:52. The native epoch is group 25463983. The exact offset from that epoch to the first IQ sample is unknown. The earlier two March 16 files end before nominal 20:00 UTC. [Waveform, projection and source hashes](reception.json) · [Source and schedule history](reference/README.md)

## A fixed-clock listening example

[Listen to the 60-second IQ-only estimate at native 340–400 s](march-3205-native-340-400s-music-estimate.flac). This is the complete, chronologically chosen interval containing the nominal 20:00 UTC clock point. It has 3,000/3,000 received 22-octet slots. Its signed 32 kHz PCM samples are identical to the standard music-profile WAV. The earlier public 19:06 reconstruction of the same March RF recording provided a comparison **after inference**, at a fixed 240.00 s file offset derived from the published counter origins. No reference track or release sample appears in the excerpt. [PCM and source checksums](excerpt.json)

Across all twelve post-220 s intervals, the two constructions shared eight-band temporal dynamics. Equal-interval mean correlation was **+.461** at the original clock, −.022 at a 15 s circular displacement and −.048 under time reversal. The 99th percentile across 999 independent per-interval circular shifts was +.079 (p = .001). Nine intervals exceeded their own 99% shift null and eleven beat both fixed controls. The excerpt scored +.715. The 220–280 s, 640–700 s and 700–760 s intervals missed the individual 99% threshold. Both reconstructions share original RF and the older release contains substituted, copied and concealed frames. Hence the measurement supports common timing of broad spectral changes; it supplies no independent authentic soundtrack, melody name, exact tone frequency or intelligibility score. [Fixed-clock validation protocol](replay-validation.md) · [All twelve results](replay-validation.json) · [Historical WAV provenance and reconstruction limits](../../../../README.md#play-or-render-the-bundled-1906-recording)

## Comparison with known openings

The published 2010 and 2016 domestic airchecks contain five repetitions of the same 10.5-second interval melody. An international Voice of Korea aircheck contains it too. The 2010 template found the 2016 repetitions at 57.42, 72.02, 89.02, 103.10 and 120.46 s. The strongest was within 0.03 s of its independently documented time. When the 2016 source passed through the stock encoder and the same 119-source IQ listening profile used on March, its strongest match landed **6.13 s away** from the nearest known repetition. The registered transfer requirement failed. [Independent references](reference/README.md) · [Stock and archived controls](controls.json) · [Procedure](protocol.md) · [Transfer requirement](controls.md)

On the actual IQ-only music waveform, the unconstrained eight-band search nominated 501.44 s (463 of 525 jointly usable positions, r = .404). A second passage at 516.62 s scored .347. Both exceeded the strongest of 199 shuffled full-range controls. The different domestic interval tune peaked at .301 and the earlier tone and quiet controls at .150 and .108. The final naming rule requires the successful stock transfer above. As a separate conditional check, the expected third, fourth and fifth intervals measured **−.093, −.169 and +.044** against the March exemplar, below its +.529 arbitrary-start 99th percentile. This follow-up used spacings declared before inspecting those comparisons; the initial search had covered the whole recording. Neither the prospective recurrence check nor the stock transfer supports assigning the melody to those March passages. [Search results](match.json) · [Additional repetition controls](recurrence.md) · [Additional repetition results](recurrence.json)

The 550/1100 Hz clock-pip detector recognized both historical sources and all 12 original synthetic controls. The packaged listening estimator preserved the required pitch and timing in zero of the 12. Under the registered transfer requirement the March waveform was not scored for this cue. [Hour-pip calibration](hour-pips/README.md)

Separate stock codec-domain searches used mode, physically visible field changes and pitch categories. On both original and simulated-loss 2016 controls, the three required repetitions missed the independently documented clocks and the different domestic tune scored higher. In a signed-innovation pip detector, the 2016 stock source had no supported innovation samples at any of its four known pips. Under their prospective transfer requirements both tests stopped before the March projection. [Codec-domain motif controls](codec-motif/README.md) · [Signed-sample pip controls](hour-pips/direct/README.md)

## Two independent KCBS Second Service daily recordings

Ten-second excerpts from the November 19, 2026 KCBS-2 AAC broadcast have independently documented repetitions on November 20 at a fixed −9.317375 s file-clock delay. The three native AAC pairs all exceeded their 99% temporal comparison values, although the recurring 100-second passage also matched more strongly 42.98 s away. The independently encoded November 20 receiver control localized the 100-second passage within 0.023 s, then missed both references at the fixed −10 and −40 s offsets. The March 609.76 s maximum (r = +.259) likewise yielded **−.039 and −.026** at those two offsets, with all 199 shuffled whole-range tests above the joint score. The resemblance does not establish that the March programme carried those November excerpts. [Prior independent November audio comparison](../../../receiver-control/repeated-programme/archive-audio.md) · [November-to-March protocol](second-service.md) · [Calibration](second-controls.json) · [March and null results](second-result.json)

Using the same stock encoder and packaged estimate on both November sources raised all three known-clock correlations to +.637, +.456 and +.414, above their respective wrong-time thresholds. A repeated instance 42.64 s earlier still won the independent search. The equal-renderer registration required the correct clock before testing the March recording; that additional March comparison remained unopened. [Equal-renderer registration](second-model-domain.md) · [Positive-control result](second-model-domain.json)

## Reproduction

Run from the repository root with the receiver's standard finite-input Dream and the TS 26.443 floating-point encoder built. The paths below use the model dependencies from this checkout. The first two commands take only the named radio recording and receiver files. The later commands also use the separately documented historical recordings under the working references directory. Use a fresh working directory at the indicated location to reproduce all stages. Copy or download only the named public source files and confirm their digests in the source registry. The Pyongyang FM original is a prefix; use its exact HTTP Range. No reference excerpt or soundtrack is part of the March runtime. [Original URLs, file sizes and digital hashes](reference/working-controls.json) · [Two 2022 DRM downloads](reference/templates.json)

```sh
s=examples/dec01/direct-acoustics/march-signon
w=work/dec02-spectrum/march-signon
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
export PYTHONPATH="$PWD/work/dec02-spectrum/vocoder-tools:$PWD/work/dec02-spectrum/contextual-speech/tools"
mkdir -p "$w/references"
python -B scripts/listen_kcbs_iq.py \
  recordings/hl5ntr.ddns.net_2026-03-16T19_53_42Z_3205.000_iq.wav \
  "$w/listen" --reacquire --dream work/dream-clear-control/dream
python -B "$s/analysis.py"
python -B "$s/field_census.py"
python -B "$s/transfer.py"
python -B "$s/match.py"
python -B "$s/recurrence.py"
python -B "$s/second_service.py" --fetch
python -B "$s/second_model_domain.py"
curl -fLsS -o "$w/references/march-quiet.wav" \
  https://github.com/KoryoFront/kcbs2-drm-decode/releases/download/march-19m-quiet/KCBS2_MARCH_UNVERIFIED_REPLAY_QUIETER_32k.wav
python -B "$s/replay_validation.py"
python -B "$s/excerpt.py"
```
