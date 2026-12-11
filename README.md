# KCBS-2 DRM decoder

Tools for decoding the **KCBS-2** Digital Radio Mondiale shortwave broadcast
from stereo WAV/FLAC, signed 8-bit IQ and interleaved float32 IQ recordings. The receiver extracts
DRM service information, checks received data packets, recovers Korean
scrolling text and decodes supported audio frames using the 3GPP EVS reference
decoder. Recovery varies with radio reception and the available text evidence.

**December 11: M1 is recorded as not met on the registered capture; a readability pass comes next, then the codec-free, key-free upstream work.** The [M1 Registered Report](docs/M1-registered-report-2026-12-11.md) and the [owner's decisions](docs/owner-decisions-2026-12-11.md) give the details. Five of the six conditions hold (condition 4 vacuously, since the committer ships off). Condition 2's conceal-only half was not tested: no listened programme had three excerpts with at least 12 role-1 fill slots, so it reads `NOT_MEASURED`. The owner signed off the honest label (one word in four, role 0, is exact when the group key is right, with coverage and the observed key failures beside it), and then confirmed its revised wording. The music path waits for a fresh registration under a prospective amendment. Earlier that day: All three registered capture blocks (`20261206T085500Z`, `20261206T204500Z`, and replacement block 3 `20261208T204500Z` across two UTC nights) have been replayed under freeze commit `dba4e55`: Condition 5 holds on both frequencies (`3205 kHz`: 8 programmes, HQ share `43.92 %`, `N1 = 25.36 %`, `N2 = 88.71 %`; `6140 kHz`: 9 programmes, HQ share `45.40 %`, `N1 = 36.00 %`, `N2 = 89.47 %`), Step 7 `X1a` recorded `0` unnamed and `0` inconsistent slots (`1,693,740` decided slots on 3205 kHz and `2,047,500` on 6140 kHz), and `ROLE1` (`--rf-gate gated`) triggered `RR1 (F_ge_1)` on both bands (leaving the role-1 fill policy row unchanged). In the registered listening session (`status: VALID`, `0` voids, `G1`/`G2`/`G3` all passed, one informed listener, 63 s inter-sitting gap preserved verbatim in `answers-m1.csv`), shipped audio was preferred `20/20` (single listener, aware of the hypotheses; `0` alt preferences) against estimator-alone across all 6 listened programmes (`music-TCX-heavy`, `music-HQ-heavy`, `music-mixed`), while `CONDITION2_LISTEN` reads `NOT_MEASURED (conceal-only half under-sampled: 0 informative of 20)` (`C_TESTED = 0`: no programme had the three excerpts with at least 12 role-1 fill slots that a conceal-only trial needs). [Roadmap and M1 status](docs/roadmap.md) · [Next-session brief](docs/next-session-readability-2026-12-11.md) · [Stage 3 results](examples/dec05/m1-capture/results/)

**December 6: the M1 registered capture is under way.** A four-round scout (JL1EDU and Edogawa, 6140 and 3205 kHz) placed two whole capture blocks; block 1 (08:55 to 14:55 UTC) is recorded and packed as lossless FLAC on the `data-dec06-m1-block1` branch, block 2 (20:45 to 23:55 UTC the same day) is recorded and packed on `data-dec06-m1-block2`, and a third block on 2026-12-07 (08:55 to 14:55 UTC) gives the second session the programme rule needs (blocks 1 and 2 count as one session under owner decision A2). Nothing registered has been decoded or listened to yet: the analysis pieces (stage 2) are being built and verified first, then frozen by one commit. [Roadmap and M1 status](docs/roadmap.md) · [Next-session brief](docs/next-session-2026-12-06.md)

**December 5: on the real broadcast, the IQ-only listener scores 0.70 eSTOI against a clean copy of the programme, and its hidden-role LSF keys are 98% right.** On December 4, 22:00–22:26 UTC, the DRM aired the KCBS-3 stream's programme near-live. A development study used that stream as a clean reference. It is descriptive and decides nothing. It labelled the hidden-role LSF keys on the real broadcast. On keys whose truth the text gives, 885 of 886 accepted labels were exact. With the reference shifted by a few seconds, none of 1,968 were accepted. Frozen listener v3 agrees with 98.3% of 765 labelled roles on two receivers. Scored against the stream on 29 labelled speech windows of one receiver, eSTOI is 0.455 for keyed audio and **0.699 for v3 from the IQ alone** (95% interval 0.664–0.737). With the labels' LSF keys it is 0.701, and an error-free EVS 13.2 kb/s chain on the same audio scores 0.922. On the other receiver's 45 windows the scores are 0.485, **0.750**, 0.752 and 0.942. The controls score about 0 (shifted reference) and 0.30–0.34 (shuffled keys). This reproduces the synthetic ladder, so what remains is the fixed-codebook bits, for which no IQ-only evidence is known, and coverage. Complete groups cover 22% of the time on the better receiver and 33% when both receivers' data units are merged (`scripts/merge_transports.py`). The labelled hidden key bytes show no GF(2) relation to the known key bytes. A daytime probe found the DRM on air but undecodable from Japan. [Results](examples/dec05/reflabel/README.md) · [Listen: keyed](examples/dec05/reflabel/listen/keyed-220825.flac) · [Listen: v3](examples/dec05/reflabel/listen/v3-220825.flac) · [Next-direction memo](docs/consult/mythos-next-direction.md) · [December 5 handoff](docs/handoff-2026-12-05.md)

**December 4 evening: the DRM carried the KCBS-3 stream's programme near-live at 07:00–07:26 KST, and not in the tested windows of 05:05–06:17 KST.** A development probe (20:00–22:30 UTC, two receivers, three Koryo Front radio streams) compared the keyed DRM audio and 6100 kHz AM with the streams. From 22:00 to 22:26:18 UTC the DRM aired the programme of the stream labelled KCBS-3 (the third programme) item by item, about 30 s before the stream arrived here: 36 of 37 informative windows and 35 of 36 weaker ones match, and none match Pyongyang FM. 6100 kHz aired the same programme two minutes later. An hour earlier (06:17–06:24 KST) the DRM aired a recorded item that KCBS-3 aired twice, at a lag about 102 s different. In the tested windows of 05:05–06:17 KST it aired neither stream's programme near-live. The DRM's match ended at the point in the programme where 6100 kHz's did, and the delays between the three paths changed by about 17 to 102 s between the two airings of a repeated item. So a programme shared by several channels fits at least as well as a relay of the third programme. The DRM's label still says second programme. The KCBS stream was idle. The analyses were chosen after the data were seen, so this decides nothing, and a registered test would need fresh recordings. Three other development lines finished. The v4 K=256 preparation is a STOP (guard G2 fails). An HQ envelope-beam study did not reproduce issue #6's 90% claim on synthetic music (25.1% exact; 84.85% on DEV, inconclusive), and found the envelope evidence for the speech key real but costly. A per-frame scheduled receiver was merged after review; it is an integration step, not an evaluation. [Probe results](examples/dec04/streams/probe-2000.md) · [K=256](examples/dec04/v4-k256-prep/README.md) · [HQ beam](examples/dec04/hq-beam/README.md) · [Scheduler](examples/dec04/scheduler/README.md)

**December 4: the live capture test of the hidden-role listener ends with no evaluation.** Four registered capture sessions on two Japanese receivers produced no scoreable passage, so listener v3 is neither supported nor refuted on a live broadcast. Reception stopped five of the eight runs. In the other three, KCBS's own 6100 kHz carrier was clean and a passage was valid, yet the AM programme did not align with the keyed DRM audio. The alignment peaks were 0.058–0.098 against 0.45, where a matching programme at those carrier levels would give about 0.47–0.52. A reviewed, descriptive diagnosis on development data finds those three peaks at chance. Both receivers heard one stable AM programme where this was checked, and for most of the tested time (about 58 minutes of DRM broadcast) the DRM service carried a different programme from 6100 kHz AM. The two shared one recorded item of about 9–10 minutes in session 2, with the AM 260 s ahead (0.409 against chance levels of at most about 0.18). A second stretch of about 77 s in session 4, with the DRM 714 s ahead, is probable, found post hoc. Both lie outside the ±30 s search, and clock error is excluded. Which programme 6100 kHz carries is not measured. Clock-grid recording (amendment 3) limited a single receiver drop to one lost 20-minute cell (JL1EDU paired 12 of 13 segments). A wider key list (K=64) for the hidden-role search was measured on development data and stopped. On synthetic development sets, with the true key class removed, frozen v3's 0.7 confidence gate still accepts 77–83% of roles (58% on DEV). [Capture result](examples/dec03/capture/results.md) · [Reference-check diagnosis](examples/dec04/refdiag/README.md) · [K=64 measurement](examples/dec03/v4-k64/README.md) · [December 4 handoff](docs/handoff-2026-12-04.md)

**December 3: exact audio words from one IQ.** A per-group text-tail key solver now recovers `ks[0..15]` for 93.8% of complete groups (2,272 of 2,423 on the sealed TEST captures, 0 adjudicated errors). It needs no carousel repeats or outside text, so the receiver can decode the exact role-0 EVS words. On the November 28 broadcast, keyed speech scores **0.411 / 0.411 eSTOI** against 0.306 / 0.269 for the shipped estimator. Music does not improve, and the 27 hidden key bytes per group remain unknown. [December 3 handoff](docs/handoff-2026-12-03.md) · [Results and scripts](examples/dec02/README.md)

```sh
work/venv311/bin/python scripts/keyed_listen.py recording.wav work/keyed-out
```

[December 2 session handoff, verified IQ audio and next experiments](docs/handoff-2026-12-02.md)

## Receive a recording from IQ

From the repository root in Linux or WSL, install the Python requirements and build the [finite-input Dream receiver](build/README.md). Run the receiver on a centered stereo I/Q recording, using a new output directory each time. It reads the full recording in one continuous pass per reception profile. The report records the number of source sample pairs consumed.

```sh
python scripts/receive_drm_iq.py recording.wav work/my-reception
```

To hear a real broadcast, use Python 3.11 or later and run this command on the bundled three-minute Edogawa recording. It takes one IQ file and uses the models included in this repository. Open `work/listen/speech-001.wav` or `work/listen/music-001.wav`. Both follow the same broadcast clock. Edogawa supplied 131.14 seconds of estimates, with 45.66 seconds of silence inside the listening files. [Setup and output format](examples/receiver-control/programme-listening/README.md) · [Full Edogawa command and sample verification](examples/receiver-control/fade-recovery/narrow-lines/listener/peer/bundled/station/README.md)

```sh
python scripts/listen_kcbs_iq.py examples/nov27/validation/swb-gsc/7l4iou-6140-20261128T0002Z-iq48.flac work/listen --recover-narrow-lines --bundled-pitch --station-speech --stable-music
```

For IQ with persistent narrow carriers, add `--recover-narrow-lines` to the listening command. It includes fade recovery and tests a filtered copy of the same complex samples. On the original 3205 kHz attachment it produced 167.52 seconds of supported playback. On a separate November 27 broadcast it restored 91 more words, including 0.8 seconds inside one previously incomplete group. [Command, signed excerpt and independent replay](examples/receiver-control/fade-recovery/narrow-lines/listener/README.md)

To search for additional programme audio from one recording, use `--recover-sample-clock`. This includes narrow-line recovery, measures carrier spacing and symbol timing in the IQ, and tries both signs of a qualified rate change. Each added receiver pass must preserve the previously accepted packet and data-unit bytes. On the original 6140 kHz input, the measured sign restored 245 additional 20 ms observations, bringing coverage to **195.14 seconds**. On the 22:48 member recording it restored **0.80 seconds**. The opposite sign contributed additional packets on a separate March recording. [Listen at a restored gap on the original 6140](examples/receiver-control/fade-recovery/sample-clock/delivery/original-6140/6140-restored-music-12s.flac) · [Original-input measurements](examples/receiver-control/fade-recovery/sample-clock/guard-harmonics/README.md) · [Member and March measurements](examples/receiver-control/fade-recovery/sample-clock/README.md)

```sh
python scripts/listen_kcbs_iq.py recording.wav work/listen-clock --recover-sample-clock --bundled-pitch --station-speech --stable-music
```

The bundled command scored **0.307 and 0.269 eSTOI** on two independently timed 19-second speech passages. The station model learned fifteen spectral corrections from 168 seconds of speech archived on a different day. The installed acoustic graph improves these scores to **0.312 and 0.271** when used with `--station-speech`. The target for intelligible speech is 0.60. The stable music option aligns synthesized bass to the sound reconstructed from the same IQ. Over 129.56 seconds received by two radios, their music waveform correlation rose from 0.534 to 0.971. [Hear the bundled speech](examples/dec01/direct-acoustics/voiced-pitch/broadcast-prosody/bundled-harmonics/station-transfer/nov28-57-76.flac) · [Speech training and evaluation](examples/dec01/direct-acoustics/voiced-pitch/broadcast-prosody/envelope-diagnostic/station-adaptation/README.md) · [Music comparison at matched broadcast times](examples/dec01/direct-acoustics/music-donor-spectrum/artist-diversity/half-hop/bass-phase-origin/full-peer/README.md)

Both original user-supplied IQ files ran through the bundled pitch and stable music profiles. All four full WAVs matched independent renders from the previously verified packet receptions. Both station speech profiles also ran on the original 6140 kHz attachment, dated November 26. Each reproduced all 10,035,200 samples from an independent render of its earlier native reception. Its fixed 8.86-second excerpt preserves the native sample times and gain. [Original 3205 kHz music, 12 seconds](examples/receiver-control/programme-listening/original-auditions/bundled-stable/3205-music.flac) · [Original 6140 kHz station-profile speech, 8.86 seconds](examples/receiver-control/programme-listening/original-auditions/station-6140/6140-station-speech.flac) · [Same excerpt with the bundled station profile](examples/receiver-control/programme-listening/original-auditions/station-6140/bundled/6140-station-speech.flac) · [Original-input comparisons and full WAV hashes](examples/receiver-control/programme-listening/original-auditions/bundled-stable/README.md)

For a timed programme check on the original 3205 kHz IQ, listen from 169.16 seconds in its bundled-pitch speech WAV. The next 18 seconds align to a separately archived KCBS playout. Two eight-second intervals scored **0.334 and 0.340 eSTOI** on that clock. The strongest wrong-time controls scored 0.013 and 0.011. The Korean readers verified zero words. [Hear the uninterrupted 18 seconds from IQ](examples/receiver-control/programme-listening/original-auditions/article/alternate-air/3205-iq-programme-18s.flac) · [Programme comparison](examples/receiver-control/programme-listening/original-auditions/article/alternate-air/README.md)

The full sample-clock receiver also completed the 22:48 member and 15:10 March recordings. It recovered **1,345.28 and 892.42 seconds** of supported listening time. Both speech and music WAVs matched independent reconstructions across every signed sample. [Member results](examples/receiver-control/fade-recovery/sample-clock/delivery/member/README.md) · [March results](examples/receiver-control/fade-recovery/sample-clock/delivery/march/README.md)

The graph-free command processed the full 22:48 member recording in 10:50. Both long WAVs matched independently calculated output on every one of their 43,712,000 samples. Full native words supported 1,344.48 seconds of estimates, or 98.26% of the recorded IQ. [Member command, counts and two listening excerpts](examples/receiver-control/fade-recovery/narrow-lines/listener/peer/bundled/member-complete/README.md)

For difficult reception, supply `--recover-fades` in place of `--reacquire`. It measures the DRM reference pilots in that same file and adds two frequency-corrected receive passes when the pilots agree. On the original 3205 and 6140 kHz IQs the option extended coverage to 167.36 and 190.24 seconds of estimates. On the complete 22:48 member recording and the separate 29:43 recording, it produced 1,344.34 and 1,452.62 seconds of supported estimates. [Hear a previously missing 1.20-second interval with context](examples/receiver-control/fade-recovery/nov27-restored-gap.flac) · [Full-length reception audit](examples/receiver-control/fade-recovery/long-results.md) [Fade recovery and CRC checks](examples/receiver-control/fade-recovery/README.md) · [Member group ledger and full-file coverage](examples/receiver-control/programme-listening/README.md)

A standard audio fingerprint identified two Moranbong Band performances from the receiver’s music WAVs. A 40-second excerpt identified *Longing Is My Happiness*. A 110-second excerpt from a different November 19 IQ identified *Mother’s Voice* at 147.952 seconds, against an independently established position of 147.95 seconds. Both halves of the latter excerpt also matched separately. The same fingerprint missed the November 27 programme. [Listen to the duet](examples/dec01/direct-acoustics/music-pitch/period-trajectory/artist-diversity/broadcast-transfer/duet-native-20-60s.flac) · [Listen to the solo performance](examples/dec01/direct-acoustics/music-pitch/period-trajectory/pcm-fingerprints/solo/mothers-voice-native-0-110s.flac) · [Fingerprint scores and controls](examples/dec01/direct-acoustics/music-pitch/period-trajectory/pcm-fingerprints/solo/README.md)

In a separate search of all 22.71 hours of the November 19 station archive, the 40-second IQ-only duet waveform located its performance in the correct 124 ms fingerprint bin. Both known songs occurred in the archive. Their spacing differed from the broadcast IQ by more than 17 hours, so the archive provides no independently verified speech clock for the weak November 19 recording. [Whole-day search and displaced controls](examples/dec01/direct-acoustics/nov19-duet/received-period/daily-clock/README.md)

The music receiver follows Wangjaesan Light Music Band’s *My Happy Country* on November 27. Its latest 10 ms spectral correction reduced whole-band error to **8.928 dB** on the historical EVS reference, down from 9.101 dB. Both independently matched CD passages and 13 of 16 held-out artists also improved. The roadmap target is 3.516 dB, equivalent to 25% frame erasure on the same performance. The new estimate is equivalent to 65.93%. On a different recording, the IQ-derived music reproduced 188 of 262 drum attacks during the November 19 solo within 40 ms. [Hear the updated 12 seconds of *My Happy Country*](examples/dec01/direct-acoustics/music-donor-spectrum/artist-diversity/half-hop/my-happy-country-iq-12s.flac) · [Calibration and held measurements](examples/dec01/direct-acoustics/music-donor-spectrum/artist-diversity/half-hop/README.md) · [Hear the solo and its recovered rhythm](examples/dec01/direct-acoustics/music-pitch/percussion/solo-revised-music-and-clicks.flac)

The default speech waveform uses the announcer’s pitch measured from the received EVS fields. It scored **0.303 and 0.258 eSTOI** on two independently timed 19-second passages, up from 0.270 and 0.215 with the earlier contextual profile. The independent AM sidebands confirmed the pitch of the new signed waveform on 41 of 133 and 67 of 154 comparable 20 ms words. Five minutes of raw 6140 kHz IQ yielded 296.8 seconds of estimates. The intelligibility target is 0.60, and spoken Korean words remain unverified. The bundled speech model, selectable with `--released-speech`, scored 0.261 and 0.207. [Setup and listening command](examples/receiver-control/programme-listening/README.md#setup) · [First speech passage](examples/dec01/direct-acoustics/voiced-pitch/broadcast-prosody/nov28-57-76-harmonic-speech.flac) · [Second passage](examples/dec01/direct-acoustics/voiced-pitch/broadcast-prosody/nov28-95-114-harmonic-speech.flac) · [Measurements and pitch-only audio](examples/dec01/direct-acoustics/voiced-pitch/broadcast-prosody/README.md)

The ordinary receiver also provides individual listening modes. `--waveform-speech` and `--refine-music` write its calibrated speech and earlier seven-source music estimates. `--music-repeat-rate` writes a tone at the estimated repeat rate. On the first twelve seconds, a search of 18 tracks located the correct performance within 0.014 seconds using this tone. Combining the tone with broadband rhythm also located a second, nonoverlapping passage. A separate six-second November 19 IQ excerpt located the Moranbong Band duet *Longing Is My Happiness* within 20 milliseconds of the position predicted from earlier airtime. [Both November 27 searches](examples/dec01/direct-acoustics/music-pitch/period-trajectory/album-acoustics/README.md) · [November 19 listening excerpt](examples/dec01/direct-acoustics/nov19-duet/received-period/fixed-clock/170940-broadband.wav) · [Duet validation](examples/dec01/direct-acoustics/nov19-duet/received-period/README.md)

For a headerless float32 recording, supply the complex sample rate, for example `python scripts/listen_kcbs_iq.py 6140-12k.cf32 work/listen-6140 --sample-rate 12000 --released-speech`. For directly received EVS excitation at eligible speech onsets, the ordinary receiver supports `--waveform-speech --glottal-onsets`. [CF32 format and replay](examples/receiver-control/cf32-entry/README.md) · [Directly received speech onsets](examples/receiver-control/estimated-speech/README.md#hear-the-directly-received-transition-onsets)

For raw signed 8-bit interleaved I/Q, pass the complex-pair sample rate. For example, use `python scripts/receive_drm_iq.py recording.cs8 work/my-reception --sample-rate 912000`. When the channel is offset from the recording center, supply its signed offset in Hz with `--offset-hz`. The receiver converts the input once across all requested reception profiles. A real November 19 replay matched the published MSC bytes from the other sample partition. [Raw IQ receiver and replay](examples/receiver-control/cs8-entry/README.md)

Open `work/my-reception/report.json` for the CRC-checked service identity, label, native packet count, complete counters and number of decoded audio samples. The `rf/` directory holds the native MSC and reception log. For KCBS service `A00002`, `transport/` contains the assembled data units, packet receipt flags and provenance. The receiver checks literal scrolling-text bytes from the primary pass for records with a valid text CRC, padding and character encoding. It splits the input at gaps in native rows or group counters. See `native-text.json` for the number of blocks checked and any accepted records. A `transport_only` result means the receiver recovered radio data, with zero verified text records or complete programme audio words. `estimated_speech` reports any requested acoustic estimate.

In a 22.5-minute authored test, the transmission began at 21 minutes 55.2 seconds. The receiver consumed all 64,800,000 sample pairs and recovered all 600 EVS words and ten text records. Conversion for long recordings runs in overlapping blocks while Dream keeps its synchronization state across the entire input. [Long-recording control](examples/receiver-control/long-iq-replay.json)

The `direct_slots.file` entry in the report points to a NumPy archive of the received EVS word positions. In a fully received 33-octet word, the archive preserves the mode octet and 21 directly carried payload octets. Its two masks distinguish a missing packet from an octet that arrived with an unknown clear value. CRC-valid packets from an incomplete data unit still contribute at their observed counter, phase and slot. [Container layout](#container-and-partial-mask)

For KCBS, `direct_acoustics.file` points to a CSV of EVS parameters read from those octets. These include the excitation energy and, where the transmitted bits determine it, a pitch period. The `direct_innovation.file` archive contains the signs and positions of directly received speech excitation pulses, with a separate mask for which tracks are known. Both files use the broadcast counter and preserve gaps. [Field definitions and IQ results](examples/dec01/direct-acoustics/README.md)

`direct_transition_innovation.file` gives exact fixed-codebook samples from EVS transition frames. The four broadcast replays yielded 9,017 signed nonzero samples across these frames, in addition to samples known to be zero. All 159,652 values asserted across eight known recordings matched the stock EVS decoder. [Format, stock checks and broadcast receipts](examples/dec01/direct-acoustics/transition-innovation/README.md)

In VOICED speech frames, `direct_voiced_pitch.file` gives inclusive pitch-period ranges every 5 ms and exact changes where the received bits determine them. The diversity runs yielded 5,915 bounded periods at 3205 kHz and 15,551 at 6140 kHz. The innovation archive also includes individual signed samples known on incomplete tracks, adding 1,083 and 2,725 nonzero excitation samples in the same captures. [Pitch bounds and on-air plot](examples/dec01/direct-acoustics/voiced-pitch/README.md) · [Pulse archive format](examples/dec01/direct-acoustics/partial-tracks/README.md)

`estimated_voiced_pitch.file` gives an acoustic pitch estimate in Hz inside those bounds when all four subframes are available. The fit uses preceding and following VOICED words in each continuous run. It retains the received changes within a word. On four open speech recordings it identified the measured period to within one semitone on 65.5% of periodic subframes, averaged across recordings. [Estimated broadcast pitch and its observed bounds](examples/dec01/direct-acoustics/voiced-pitch/trajectory/broadcast.png) · [Method and accuracy](examples/dec01/direct-acoustics/voiced-pitch/trajectory/README.md)

The `direct_gsc_envelope.file` archive contains band-by-band excitation targets for supported GSC frames, with independent flags for shape and absolute level. On the supplied 6140 kHz IQ, this includes 1.58 uninterrupted seconds of directly observed shape below 2.8 kHz. [Observed bands](examples/dec01/direct-acoustics/gsc-bands/README.md) · [6140 kHz plot](examples/dec01/direct-acoustics/gsc-bands/6140-low-band.png)

The report's `direct_generic_pitch.file` gives both permissible pitch-period pairs for the last two GENERIC subframes and their change when it is uniquely determined. At 6140 kHz the IQ fixes 2,832 changes. Its `direct_gain_bounds.file` gives gain limits in 13,546 additional partially received subframes. Its `direct_lsf_endpoint_bounds.file` gives bounds in Hz for all 16 speech-filter frequencies on 3,960 frames. Each archive retains the native broadcast coordinates. [Pitch pairs and plot](examples/dec01/direct-acoustics/generic-pitch/README.md) · [Gain ranges](examples/dec01/direct-acoustics/gain-bounds/README.md) · [Speech-filter limits](examples/dec01/direct-acoustics/lsf-trajectory/README.md)

A separate authored Korean transmission now exercises the full path from IQ to a 60-second waveform estimate. The bundled model scored 0.282 eSTOI against the original decoded speech, up from 0.233. The speech target is 0.60. The receiver on the supplied KCBS broadcasts still reports zero verified complete audio words. [Korean IQ experiment and reproduction](examples/dec01/direct-acoustics/partial-speech-rf/README.md)

The acoustic CSV also gives the transmitted speech-filter interpolation weights and the subframe excitation filter where available. In TCX20 music it reports the two possible gain and noise-fill indices determined by the variable-length EVS header. In 1,721 slots of the 3205 kHz IQ the directly read bits determine whether long-term prediction was enabled. The separate `direct_hq_switch.file` archive carries signed excitation tracks on ACELP-to-HQ transitions. [Speech weights](examples/dec01/direct-acoustics/lsf-visible/README.md) · [TCX20 fields](examples/dec01/direct-acoustics/tcx-observed/README.md) · [HQ transitions](examples/dec01/direct-acoustics/hq-observed/README.md)

The `direct_lsf_residual.file` archive gives the observed scale, norm and individual signs of a correction to the speech filter, with independent availability flags. The CSV also reports the two-bit GENERIC concealment class index and its decoded class where the index determines it regardless of decoder history. [Endpoint correction measurements](examples/dec01/direct-acoustics/endpoint-acoustics/README.md) · [Concealment class](examples/dec01/direct-acoustics/fec-speech/README.md)

For contiguous speech, `fec_class_from_history` reports additional classes determined by earlier observed frames. For TCX20 music, the CSV gives the two allowed predictor-period intervals when the directly received flags establish that prediction is active. In the supplied 3205 kHz capture this gave 1,072 bounded periods. A separate 12-second November 27 comparison measures how closely those periods follow the broadcast music. [TCX predictor fields](examples/dec01/direct-acoustics/tcx-ltp-pitch/README.md) · [Comparison with the historical recording](examples/dec01/direct-acoustics/tcx-ltp-pitch/on-air/README.md)

When the recording supplies TCX gain ranges, `estimated_tcx_music_level.file` points to a CSV of predicted 20 ms music levels in dB relative to the mean of each continuous reception run. Each row identifies its broadcast slot and the run used for normalization. On the November 27 passage, its estimates tracked the relative RMS of the historical reference with rank correlation 0.704 over 527 frames. [Level model, plot and validation](examples/dec01/direct-acoustics/on-air-level/README.md)

For weak reception, add `--diversity`. The receiver demodulates the same IQ with three channel-estimator settings and combines CRC-valid packets when all three identify KCBS. The additional counts are in the report’s `diversity` section. Each KCBS coverage report counts 20 transmitted audio slots per CRC-valid, counter-assigned data unit and 60 per complete group. It reports how many of those slots supplied a verified audio word. Gaps with no assigned data unit have unknown coverage.

For the highest tested coverage on the supplied recordings, use the command below. It adds fresh acquisitions in overlapping 64-second windows and merges packets with CRC and service-identity evidence from the same IQ. It recovered 125 complete groups at 3205 kHz, 133 at 6140 kHz and 238 on the November 19 raw capture. The three whole-file passes alone recovered 121, 131 and 236. The report lists the original sample range and service identity for every additional window. [Measurements and packet verification](examples/receiver-control/reacquisition/README.md)

```sh
python scripts/receive_drm_iq.py recording.wav work/reacquired --reacquire
```

On recordings lasting 20–72 seconds, this option also tries fixed start offsets with at least 12 seconds of IQ remaining. It recovered 1.82 more seconds on the November 19 duet signal and additional CRC-valid data units on three other short captures. [Measured gains and replay](examples/receiver-control/short-reacquisition/README.md)

In supported speech transitions, `direct_transition_glottal.file` contains the signed 64-sample excitation component at the start of the EVS frame. In noisy AUDIO frames, `direct_gsc_excitation.file` can report four subframe pitch intervals, three gain pairs and three signed pulse positions per frame. The 3GPP reference decoder confirmed all 21,696 tested transition samples and 2,874 noisy AUDIO pulses. [Speech transitions](examples/dec01/direct-acoustics/transition-glottal/README.md) · [Noisy AUDIO excitation](examples/dec01/direct-acoustics/gsc-excitation/README.md)

Each assembly has its own `assembled_text.file` for literal scrolling-text records. It can verify a record spanning complete, consecutive counter/phase coordinates even when different estimator passes supplied its packets. The primary native scan and the assembled scans overlap. [Packet and text CRC controls](examples/receiver-control/assembled-text/README.md)

The same command decodes the authored clear-service recording with the [EVS reference decoder](docs/iq-only-handoff-2026-11-30.md#what-is-in-git-and-what-is-not). It writes a separate 16 kHz WAV for each continuous run and records why rows were withheld in the audio catalog. The `audio/records.json` file contains the control’s received text records, including their transmitted checksums and native row positions. The fixture provides an [independent sender comparison](examples/receiver-control/counter-discovery/README.md).

```sh
python scripts/receive_drm_iq.py examples/receiver-control/counter-discovery/iq48.flac work/my-control
```

**November 28 handoff.** The receiver can verify frame positions on air. Recovering all 60 clear EVS words at a previously unseen broadcast counter remains open. [Verified results, recordings and the next field test](docs/receiver-handoff-2026-11-28.md)

**November 30 review of a group member's HQ blind-recovery handoff.** Its claimed key for one HQ music group survives an exact encoder-consistency gate and a continuity statistic it never selected on. Only the 3 fine-gain bits it flags itself remain open. It is still one group with no ground truth, and its six gates have no false-pass rates. The pure-HQ extension would reach about 26% of groups. Follow-up development studies found three things. On synthetic music, TCX20 role-1 bytes j5–j8 can be identified from continuity on prefix-determined spectral lines, far better than A2's scores managed. The blind pure-HQ pipeline fails at its Stage 2. Exact HQ commits are worth having in HQ-heavy music. A second round built a blind TCX20 role-1 pipeline. On synthetic music it commits exact j5–j8 in 132 of 170 roles with at least 4 gate frames (n_gate ≥ 4, a scope chosen after the results; the frozen n_gate ≥ 2 let wrong j5–j8 through in stress tests), with no wrong j5–j8. A value study found that even oracle-exact role-1 bytes do not reach A1's 25% line. A new HQ Stage 2 hands the truth on in 13 of 20 roles, but the HQ acceptance rule now abstains on almost all of them. [Review, results and next steps](docs/handoff-review-2026-11-30.md)

**November 30 mask-benchmark handoff.** The four frozen mask methods have been scored on live, prospective and sealed sets, including the one sealed TEST run. Params' high-confidence byte calls held on every set with enough calls. Its top-1 (0.29–0.55 on held-out sets) tracks the audio mode class. Whole-role mask recovery is next. [Results, sealed-data status and next steps](docs/mask-benchmark-handoff-2026-11-30.md)

**December 1: the key sweep (C) is closed.** No weak or trivially keyed construction reproduces the revealed keystream bytes. That covers about 5.0 × 10^12 tuples in four cipher and generator families, and every 32-bit seed of 18 library random-number generators (5.24 × 10^13 windows as enumerated). All are null and independently reviewed, so the 27 hidden bytes per group are treated as not derivable from the counter. [Key-sweep results](examples/nov30/key-sweep/results.md) · [IQ-only roadmap](docs/iq-only-roadmap.md)

**December 1 session.** The blind TCX20 role-1 rule, A3.1-T version 2, is frozen with a recorded hash. So is E1, its test on broadcast DEV captures with simulated masks. E1 has 1,297 of 2,441 planned instances and is to be resumed; no verdict yet. A mode-aware role-1 fill is also frozen, a carousel-edit test is ready to freeze, and a roles 2–3 design note is complete. The fill and carousel-edit runs wait for E1 and the user's go-ahead. [Start here: status, resume steps and open decisions](docs/handoff-2026-12-01.md)

**December 3 session.** The per-group key solver was frozen before its one sealed TEST run. That run accepted 89.9–95.9% of complete groups per capture. All ten disagreements with the contributed labels were label errors. On November 27 all 285 role-0 words the keyed listener emitted equal the published programme octet for octet. Filling hidden roles 2–3 from neighbouring words lowered speech eSTOI. Role-0 words alone left the November 27 music at 14.28 dB, worse than the estimator's 8.92 dB. The A3 hidden-byte pipelines were developed in "condition B" (text-known role 0 and role-1 j0–j4). That condition now holds live for about 94% of groups, so they can run on real broadcasts next. [Handoff and resume points](docs/handoff-2026-12-03.md)

Download the **23 original radio recordings** individually from the November 28 collection.
The JSON index gives each recording’s original name, size, SHA-256 and direct download URL.
[Sample release](https://github.com/skgsara/kcbs-drm/releases/tag/samples-2026-11-28) · [Recording index](https://github.com/skgsara/kcbs-drm/releases/download/samples-2026-11-28/samples.json)

For the simultaneous 06:17 UTC recordings on 3205 and 6140 kHz, the contributor also supplied the capture settings and CRC-checked MSC packets. [Download the capture companions](https://github.com/skgsara/kcbs-drm/releases/download/samples-2026-11-28/KCBS2_20261127T061722Z_companions.zip)

This work builds on KoryoFront’s KCBS-2 receiver and Martyn’s independent
KCBS DRM analysis. KoryoFront documented the transport layout and shared
the March recordings in collaboration with Martyn. Martyn (martynw) contributed the variable-length text
record parser, November data and a March satellite-audio check of the EVS
framing. Amateur operators contributed the November 19 and November 27
recordings used below. [KoryoFront’s original decoder](https://github.com/KoryoFront/kcbs2-drm-decode) ·
[Martyn’s KCBSDRM](https://github.com/martynw/KCBSDRM) · [Credits](docs/CREDITS.md)

The project's goal — decode KCBS-2 from raw I/Q alone, with good audio for music (TCX20 and HQ) and speech, and contribute the decoder upstream to Dream, DecDRM, OpenWebRX/OpenWebRX+, KiwiSDR and onair — is in the [top-level roadmap](docs/roadmap.md), with the quality bar for each content class and its current standing. The hidden-role research from raw IQ, with its registered decision gates, is in the [IQ-only roadmap](docs/iq-only-roadmap.md), and the per-host integration, licence and reach analysis is in the [upstream desk study](docs/upstream-hosts-2026-12-05.md).

We compared 3250/6100 kHz AM and 3205/6140 kHz DRM using simultaneous
four-channel IQ. The November 27 11:05 handoff also supports a shared AM/DRM
programme on 521 held-out first-position EVS words. The new November 28
four-channel recording had too little low-frequency signal to repeat that
comparison. A group member subsequently heard different AM and DRM programmes,
then reported a match in nine windows of a three-minute Airspy recording
starting at 09:19:50 Beijing time. Their joint AM scoring selected the correct
low two bits of payload bytes 24 and 27 uniquely in 3/15 and 1/15 held-out
groups, respectively. A separate 45-second comparison at 09:42:39 Beijing
time used 420 text-supported DRM first-position frames and left the AM/DRM
programme match unresolved. The group later shared the five-minute 10:02:39
Beijing capture and reported alignment in its first 126 seconds. Our replay
received 247 consecutive complete DRM groups. An independent comparison
of DRM mode bytes with AM audio supported shared programme timing in one
38-second window inside the reported interval. [Frequency pairs and programme comparisons](examples/nov28/four-frequency/README.md) · [Five-minute IQ replay](examples/nov28/four-frequency/member-100239/README.md)

In archived IQ, the next EVS word's transmitted mode ruled out a transient
in six position-three words and three position-four words, assuming continuous
stock EVS encoding. A fresh two-minute 6140 kHz recording yielded zero
CRC-valid packets in the frozen test. A separate 20-second Airspy test
received 12 complete groups. A directly transmitted GSC field matched its
predicted value in all 241 eligible words. The first complete counter,
43288806, yielded zero complete clear words.
[Neighboring-word evidence](examples/nov28/hq-neighbors/README.md) ·
[Airspy IQ and blind test](examples/nov28/hq-neighbors/airspy-gap/README.md)

On a 120-second interval of the previously reported 12:15 recording, a frozen
SWB ACELP transition rule gave 228
conditional hidden-bit predictions across 35 complete groups. A historical
P2 check agreed on 230 of 231 exact pairs. Replaying the disputed counter from
its original IQ confirmed both received bytes used by the predictor.
[Frozen receiver, scores and counterexamples](examples/nov28/swb-transition/README.md)

A frozen IQ-only test on a 22-second interval outside the documented November 19 test windows received all 60
slots at counter 43288733, with zero complete clear words. Across 16 complete
groups, the stock EVS HQ mode predicted one hidden bit in 25 words. A separate
narrowband ACELP rule constrained payload octet 24 in three stock sender words.
Its required mode appeared in zero of 24,280 archived broadcast slots.
[IQ holdout and checked bits](examples/nov28/iq-holdout/README.md) ·
[ACELP control and on-air coverage](examples/nov28/nb-transition/README.md)

The current blind receiver milestone uses raw IQ as its only input and aims
to recover all 60 EVS words of an unseen, CRC-good counter. The November 15
test fixes the target. Its protocol covers checks against evidence held
back from the same broadcast and an optional comparison with a clear export.
[Four-position milestone and target receipt](examples/nov15/validation/README.md)

At counter **43288750**, two disjoint sets of recorded IQ samples each recovered all 60
physical slots. Both receptions agreed on the 10,560 directly carried bits. The 5,280
opaque bits per group still lack clear labels. The same receiver can now read the group's
mono 6140 kHz recording directly using its 6 kHz intermediate frequency.
[Disjoint-sample test and per-slot results](examples/receiver-control/sign-iq/README.md) ·
[Mono real-IF controls](examples/receiver-control/real-if/README.md)

The TCX previous-core rule matched 252/252 bits on a clear radio test and 778/778
on clean official discontinuous-transmission vectors. Always predicting one scored
244 and 772 on those same slots. Broadcast counter 43288750 still lacks clear labels
for its 48 conditional bits. [Known-sender checks and a new 6140 kHz field test](examples/receiver-control/known-field-checks/README.md)

A member's **22m48s recording at 3205 kHz** yielded 1,102 complete groups in
the frozen receiver. A second pass recovered one additional group from the
same IQ. Across 3205 kHz and an independent Tokyo recording at 6140 kHz,
all 1,201 shared packets agreed and 1,106 complete groups were available.
The first complete group, 43907925, yielded zero complete clear EVS words.
[Received data, overlap checks and five intervals for comparing bulletin text](examples/nov28/member-3205-20min/README.md)

At counter 43908300 the 3205 kHz receiver used a valid mode byte to predict
four bits in a packet it had rejected. An independent 6140 kHz reception
confirmed the predicted high nibble `C`. A separate 90-second prospective
capture at 6140 kHz yielded three previously unseen counters, all partial.
[Two-receiver bit comparison and prospective reception](examples/nov28/group-boundary/README.md)

Four previously unread seconds of November 19 IQ reproduced all 60 transmitted
slots of the preselected counter 43288730. Replacing those four seconds with
zeros removed the target. The receiver produced zero complete clear EVS words
and reported nine conditional two-bit fields for independent checking.
[IQ replay, three sample controls and per-position results](examples/nov28/airspy-150-gap/README.md)

The November 28 field test fixes the first ten recorded minutes from the
13:00–13:20 UTC Yokohama window and selects the first complete group in
reception order. Its receiver also reports what survived in the first group
with a partially received phase. [Frozen test and scoring commands](examples/nov28/yokohama-1300/protocol.md)

For **43865914**, the handoff's TCX spectrum check accepts all 15 known
first-position words even after the low bit of payload byte 30 is changed
in every word. The second position remains unresolved.
[November 28 search update and same-counter controls](examples/nov27/validation/tcx-zero-pair/43865914-review.md)

On November 28, three minutes of **6140 kHz** IQ yielded 85 complete groups.
The first complete counter, **43908156**, had all 60 slots and zero complete
clear EVS words. Across two recordings, a prediction of four directly
transmitted bits agreed in all **1,871** eligible SWB GSC INACTIVE slots.
The data include one counter with 15 observations at each of the four positions.
[IQ recording, field checks, stock encoder examples and replay](examples/nov27/validation/swb-gsc/README.md)

The group projector can also check one required zero bit in a particular
SWB GSC pulse-codebook layout. The bit matched in 274 eligible development
words. A fresh 00:28 UTC recording yielded 32 complete groups with zero
eligible padding checks and eight matches on the four-bit INACTIVE field.
[Per-slot field report, new IQ and reproducible controls](examples/nov28/gsc-fields/README.md)

Stock ACELP examples reproduce the exact one-bit ambiguities at payload
bytes 24 and 27. In a narrower wideband GSC case, the first 128 bits
correctly predicted two bits of byte 27 in nine stock words. Neither
of the two eligible archived P1 prefixes selected that case.
[Late payload checks, original encoder outputs and fresh 6140 kHz IQ](examples/nov27/validation/late-payload/README.md)

On a held-back minute of 6140 kHz IQ, two directly received EVS fields each
singled out the published frame order from 96 alternatives across 42 complete
groups. The first group alone left two orders possible. Its 60 slots were
present and all 60 complete clear words remain unresolved.
[Frame-order test and replay data](examples/nov27/validation/frame-order/README.md)

In a fresh three-minute 3205 kHz recording from 7L4IOU Edogawa, a following
ACELP frame narrowed the speech class of its predecessor four times. All four
agreed with the withheld, directly received bits. At the preselected counter
43903388 the check abstained and all 60 complete-word values remain unresolved.
[IQ-only check, capture and replay](examples/nov27/validation/acelp-class-history/README.md)

For SWB HQ mode `F9`, the clear mode octet predicts one bit of masked
payload octet 0. It agreed with 175 first-position and 17 second-position
words whose supporting text record covered the relevant byte in its header
or body. The six unresolved late octets are outside this field.
[Mode bits, archive comparisons and IQ replay](examples/nov27/validation/hq-class/README.md)

A fresh three-minute **6140 kHz** IQ recording is available in full. The
frozen receiver recovered 35 complete groups. At the first unseen counter,
43904973, it received all 60 slots. Its conservative projection marked
10,560 bits as directly received and left the other 5,280 unresolved.
[Download the IQ and reproduce all 35 groups](examples/nov27/validation/rf-iterations/README.md)

## November 27 dual-frequency recording

**행복한 내 나라 (*My Happy Country*)**, performed by the Wangjaesan Light Music
Band, aired on KCBS-2 at **06:17:22 UTC** (14:17:22 Beijing, 15:17:22 Pyongyang).
Amateur receivers on **6140 and 3205 kHz** captured the same 30 seconds.
Each reproduced all 264 packets in the contributor’s demodulated file. The
two frequencies agreed byte for byte on all 292 packets received on both.
Together they yielded 300 distinct packets and 75 consecutive data units.
[1991 CD, track 1](https://archive.org/details/wangjaesangyongumaktan-che1chip) · [November results and identification](docs/november-2026.md)

**Listen to the radio capture.** Of 1,500 EVS frames, 355 used mask bytes
supported by received text checksums and another 795 used experimentally
inferred mask bytes. The stock decoder concealed the remaining 350.
It played 603 consecutive frames without concealment from **5.16 to 17.22 s**.
The short WAV covers 600 of those frames. Separately archived FM and CD
recordings supplied comparison audio during the analysis. The listening
files contain only the decoded radio stream and the decoder’s concealment.
[Full 30-second MP3](examples/nov27/radio.mp3) ·
[12 seconds with every frame supplied](examples/nov27/fully-supplied-12s.wav) ·
[Frame-by-frame evidence](examples/nov27/frames.csv) · [Mask validation](docs/nov27-mask-validation.md)

To reproduce the 16 kHz mono WAV from the included receiver data, install the
Python requirements and build the EVS reference decoder as described in the
[March quickstart](#play-or-render-the-bundled-1906-recording). Run this command from the
repository root.

```bash
python scripts/render_measured_evs.py examples/nov27/receiver \
    --masks dumps/nov27-measured-masks.json --received-span --out work/nov27-replay
```

The renderer checks the recorded data-unit hashes against the capture-specific
mask table. It writes `programme.192` (G.192 binary EVS frames), `programme.wav`
and `coverage.json`. The expected SHA-256 of the G.192 file is
`2ae4c7d6f186558db6f96cfc9c4c613e4d9702175f3980c855784fb3b4b32738`.

Seven later November 27 recordings on 6140 and 3205 kHz yielded 276 checksummed Korean text records and 10,977 complete EVS frames across 90,920 slots. In an eight-minute recording received last, previously saved bulletin templates recovered 105 records that passed the new recording's own checksums. [Per-recording results and verification](docs/november-2026.md#seven-additional-november-27-recordings)

## November 19 recordings on 6140 kHz

Both recordings identify service `A00002`, 조선중앙제2라지오방송. Separate
passages matched the released performances at the times predicted from the
first match. The excerpts preserve the original time gaps and use standard
EVS concealment for missing frames.

| Capture filename time (likely UTC+8) | Song and performance | Radio excerpt | Frames supplied |
| --- | --- | --- | ---: |
| 17:09:40 | **그리움은 나의 행복** (*Longing Is My Happiness*), Jo Kuk Hyang and Kim Yu Kyong with the Moranbong Band | [32.4 s MP3](examples/nov19/longing-is-my-happiness.mp3) | 750 / 1,620 |
| 17:31:39 | **어머니의 목소리** (*Mother’s Voice*), Ryu Jina with the Moranbong Band | [103.2 s MP3](examples/nov19/mothers-voice.mp3) | 2,583 / 5,160 |

For an uninterrupted comparison, the short solo WAV supplies all 420
consecutive frames. [8.4-second radio WAV](examples/nov19/mothers-voice-fully-supplied-8s4.wav) ·
[Duet reference](https://archive.org/details/moranbong-band-longing-is-my-happiness) ·
[Solo reference](https://archive.org/details/moranbong-band-mothers-voice) ·
[November 19 mask table](dumps/nov19-measured-masks.json)

For two synchronized 16 kHz mono PCM16
reconstructions beginning on a fully recovered frame, this command combines
the received-frame and listening renders and interpolates the spectrum between
neighboring received frames. All output samples are derived from the radio
inputs. Sections silent in both input files remain silent.

```bash
python scripts/interpolate_evs_audio.py role0-excerpt.wav listening-excerpt.wav rf-interpolated.wav
```

## Play or render the bundled 19:06 recording

[**Download the quieter listening WAV**](https://github.com/KoryoFront/kcbs2-drm-decode/releases/download/march-19m-quiet/KCBS2_MARCH_UNVERIFIED_REPLAY_QUIETER_32k.wav)
(19:06, mono 32 kHz PCM, −24.4 LUFS). It is a reconstruction from three adjacent
Daegu 3205 kHz captures from March 16, 2026, not a verified broadcast decode.

To reproduce it from the bundled MSC dumps without rebuilding the DRM demodulator:

1. On Linux or Windows with WSL2 Ubuntu, install Python 3.10+ and run
   `pip install -r requirements.txt`.
2. Obtain the 3GPP TS 26.443 EVS floating-point reference source (not bundled)
   and place it at `work/ref/evs/src/c-code`. Build with:

   ```bash
   python scripts/build_evs_gcc_independent.py --out work/evs_gcc_independent
   ```

3. From the repo root in Git Bash, run:

   ```bash
   python scripts/kcbs_decode_fast.py recordings/*_iq.wav --out work/march_1906 \
       --replay-nearby --attenuate-db 2.2
   ```

This writes `KCBS2_MARCH_UNVERIFIED_REPLAY_QUIETER_32k_25463783-25464737.wav`
and `report.json`. Use a new `--out` directory for each render.

- **865 of 955** timeline groups (90.6%) have a CRC-supported 16-byte mask prefix.
  That gives **12,975 fully unmasked frame slots out of 57,300**, not 90.6%
  verified audio.
- Within a keyed four-frame cycle, the first slot is fully unmasked and the
  second has six substitute bytes. With `--replay-nearby`, the third copies the
  second, and the fourth copies the next fully unmasked frame when available
  or falls back to the second. These copies do not restore missing frames.
- The quieter edition uses a fixed **2.2 dB attenuation** relative to the raw
  replay render, with no compression or peak limiting.
- Counter gaps retain their duration. Gaps of up to four groups use decoder
  concealment; longer gaps are digital silence with 20 ms fades at the edges.
  The longest silence is **3:18–4:00**. `--merge-gap 0` silences every gap.
- Omit `--replay-nearby` to use decoder concealment in the last two slots of each
  keyed cycle instead. `--rate` accepts 16000, 32000, or 48000. `--fresh` ignores
  the bundled dumps and requires patched Dream.

## Record and decode your own captures

Use **IQ**, not the KiwiSDR’s audio output. A good starting point is
`hl5ntr.ddns.net:8074` in Daegu on **3205 kHz**. **6140 kHz** can carry the same
payload and can be better under different reception conditions. Our pooled
windows yielded 76% CRC-good on 3205 and 30% on 6140; those are sample results,
not intrinsic properties of the frequencies. Daejeon (`hik.iptime.org`) and
Japanese receivers are also useful for simultaneous captures. Current reported DRM
hours are **05:00–23:00 KST** (20:00 UTC the previous day to 14:00 UTC), confirmed
on 2026-11-26. A failed lock does not prove the transmitter was off-air.

The DS3PIC Web-888 in South Korea also lists both frequencies within its 0–30 MHz range. On November 28 at 03:31 UTC its status page reported 11 of 13 channels occupied. Our connection ended before tuning and returned zero IQ samples, so reception at this site remains unmeasured. [DS3PIC receiver](http://sdr.ds3pic.kr/) · [Operator's live status](http://sdr.ds3pic.kr/status)

```bash
python kiwirecorder.py -s hl5ntr.ddns.net -p 8074 -f 3205 -m iq \
    --tlimit=1800 --station=drm -d ./captures
```

`kiwirecorder.py` is from [kiwiclient](https://github.com/jks-prv/kiwiclient).
For new IQ captures, install FFmpeg and build patched Dream with `bash build/build.sh`
in WSL Ubuntu (see [build/README.md](build/README.md)). The patch writes the MSC
stream via `KCBS_DUMP_MSC`. The general pipeline demodulates the IQ, salvages
packets, and writes `text/kcbs2_text.txt` and experimental audio:

```bash
python scripts/kcbs_decode_audio.py captures/mycapture_iq.wav --out work/mycapture
```

On 2026-11-27 at 20:28 UTC, JL1EDU in Yokohama supplied live IQ at
**3205 kHz**. The public UberSDR endpoint granted `iq48` through
`/connection`. We recorded its version 4 WebSocket stream and used the
upstream PCM decoder to write 48 kHz stereo PCM16 WAV, with I and Q as the
two channels. The WAV goes into the same decoder command above.
[JL1EDU receiver](https://ubersdr.jl1edu.freeddns.org/) ·
[UberSDR IQ protocol](https://github.com/madpsy/ka9q_ubersdr/blob/8134b1fa5d989de776999ae80145c9a0b8d46e2e/clients/iq-recorder/main.go) ·
[PCM decoder](https://github.com/madpsy/ka9q_ubersdr/blob/8134b1fa5d989de776999ae80145c9a0b8d46e2e/clients/python/pcm_v4.py)

To record a new WAV, install `websockets>=15` and point the recorder at a local
checkout of the linked UberSDR source. The command prints a JSON receipt with
the actual sample duration, wall time and receiver timestamp checks. An early
disconnect leaves the samples received in the WAV and returns a nonzero exit status.

```bash
python scripts/record_ubersdr_iq.py https://ubersdr.jl1edu.freeddns.org \
    --frequency-hz 3205000 --seconds 180 --ubersdr-source ./ka9q_ubersdr \
    --out jl1edu-3205.wav --packet-timing
```

The optional `--packet-timing` flag writes `jl1edu-3205.wav.timing.csv`.
Each row identifies the zero-based offset and count of complex sample pairs
written from one packet, and the station's Unix timestamp in nanoseconds for
its first pair. A blank timestamp means the station clock is unavailable for
that packet. To locate a clock jump, compare a timestamp with the previous
timestamp advanced by the intervening sample count at 48 kHz. Keep a separate
WAV and CSV on reconnection. The receipt's `started_utc` is the time the client
started requesting the stream.

The first three minutes identified service `A00002` (**조선중앙제2라지오방송**)
and yielded one complete data unit with a verified counter. The next 20 minutes
of IQ span two files with an 8.620-second reception gap. The baseline recovered
120 complete groups. Combining CRC-checked packets from additional receiver
passes raised that to 126 distinct groups. A simultaneous three-minute 6140 kHz
recording confirmed the same service ID and yielded no MSC payload.

Group `43897717` arrived near 20:34 UTC. All 60 received mode octets indicate
TCX20. An independently sourced EVS export at this counter would allow a
bit-for-bit check of the clear audio payloads.
[Reception counts and SHA-256 hashes](examples/nov27/jl1edu-2028-reception.json)

To reproduce that group, demodulate the included 24-second sample with the
[patched Dream receiver](build/README.md). In the reference run, records
32–34 of the resulting `msc.bin` (counting from zero) matched the three
published records byte for byte. All 12 packet CRCs and all three data-unit
CRCs passed. [IQ sample](examples/nov27/jl1edu-3205-43897717-iq12.wav) ·
[Three received MSC records](examples/nov27/jl1edu-3205-43897717.msc.bin)

```bash
python scripts/demod_iq_window.py examples/nov27/jl1edu-3205-43897717-iq12.wav \
    work/jl1edu-43897717 --seconds 24
```

To see which EVS bytes are directly available at a counter, use the
CRC-checked data units from the same receiver pass. The example below
starts from the 24-second recording demodulated above.

```bash
python scripts/salvage_msc_packets.py work/jl1edu-43897717/msc.bin --transport-only \
    --out work/jl1edu-43897717/units
python scripts/project_evs_group.py work/jl1edu-43897717/units/data_units.npz \
    --counter 43897717 --format tsv
```

The output keeps all 60 slots in phase, cycle and position order. Each
row contains the mode octet followed by 32 payload octets. Hex values
are directly transmitted bytes, `??` marks a received octet whose clear
value is unknown, and `--` marks a phase without a verified data unit.
The JSON output also counts those slots and the total number of directly
available bits. A fully received group exposes 10,560 of 15,840 bits
under this layout. Two RF receivers can independently compare those
10,560 bits.

Add `--evidence` to see each slot's direct bits, received bits whose clear
values remain unknown, and bits without an accepted packet receipt. The
report lists each codec check's inputs and allowed target values. A separate
comparison accepts a G.192 export with erasures, including a handoff that
supplies only first-position words. [Recorded examples and comparison commands](examples/nov28/bit-evidence/README.md)

On a later 3205 kHz transmission, two receivers in Yokohama and Tokyo
independently reproduced all 10,560 directly comparable bits at counter
`43900392`. The original IQ excerpts and replay commands are available
for both receivers. [Paired IQ test](examples/nov27/validation/paired-43900392/)

The published November 19 and 27 mask tables and the November 27 text
archive contain no entry for `43897717`. With all 60 slots physically
received, replay using this evidence supplied zero complete EVS words
at each of the four positions. The G.192 stream contains 60 erasures.
The stock EVS decoder returned zero PCM samples. The renderer marked the
elapsed 1.2 seconds with silence and recorded its source in the
[coverage report](examples/nov27/validation/jl1edu-43897717/coverage.json).
To reproduce the report from the 12 received packets, run from the
repository root after building the EVS decoder.

```bash
case_dir=examples/nov27/validation/jl1edu-43897717
run_dir=work/jl1edu-43897717-replay
mkdir -p "$run_dir"
cp "$case_dir/packets.npz" examples/nov27/receiver/keys.npz "$run_dir/"
python scripts/render_measured_evs.py "$run_dir" --masks dumps/nov27-measured-masks.json \
    --received-span --excerpt 43897717 43897717 --decoder work/evs_gcc_independent/EVS_dec \
    --out "$run_dir/render"
cmp "$case_dir/coverage.json" "$run_dir/render/coverage.json"
```

The pipeline can resume in the same output directory. It checks the selected
MSC dumps and decode options before reusing their combined result. When the
input set changes, earlier products are retained under `previous-runs/` and
the receiver processes the new set.

The text output distinguishes CRC-supported records from heuristic candidates.
`--allow-candidate-keys` explicitly permits heuristic keys only when no full
CRC-supported prefixes are available. The `--montage` timeline respects the
same rule and labels heuristic audio `HANGUL_CANDIDATE`, never `CRC_PREFIX`.

The same pipeline accepts headerless signed 8-bit IQ directly. For the two
0.912 Msps captures, run this from the repository root with their local paths.
Set `KCBS_DREAM` to select a specific KCBS-patched receiver. Otherwise the
Linux pipeline checks `work/dream-build/dream` for a prebuilt receiver,
then uses the receiver built at `build/dream-src/dream`. The EVS binary belongs
at `work/evs_gcc_independent/EVS_dec`. Windows uses the WSL receiver.

```bash
python scripts/kcbs_decode_audio.py capture1.cs8 capture2.cs8 --sample-rate 912000 --phrase-keys --montage --out work/cs8
```

`--phrase-keys` tries eight-character fragments from the contributed November
bulletins. Each group gets one mask proposal before the decoder checks the
received text CRC, header and padding or fill. A mask column occurring only in
padding or fill is supported by that structure. Existing CRC-supported prefixes
remain available. This helps on short weather recordings where the text does
not complete a carousel repetition.

`--offset-hz` selects a channel away from the recording center (station minus
center, in Hz). The receiver checks the fixed idle message and its CRC when it
is present. To export just the 48 kHz stereo I/Q for Dream, use
`python scripts/resample_iq.py capture.cs8 capture48.wav --sample-rate 912000`.

To combine simultaneous length-prefixed MSC dumps without re-demodulating:

```bash
python scripts/salvage_msc_packets.py receiver-a.msc.bin receiver-b.msc.bin \
    --out work/msc_salvage
```

Salvage merges CRC-checked packets at matching counter, phase and packet
position. For KCBS-2 the four physical packet headers are `80 01 02 43`.
A row with a CRC-valid packet in an inconsistent header position, or four
CRC-valid packets with a failing data-unit CRC, breaks the sequence used
to assign counters. A second receiver can still supply that data unit.
Conflicting valid copies remain quarantined. Every assembled unit must pass
its own CRC. [Transport regression tests](scripts/test_salvage_msc_packets.py)
The March fast path instead uses complete CRC-good groups in the cached dumps.
On the longest bundled March capture, both paths independently return the same
708 counters and data units; salvage adds zero, so it does not explain the
reported 702 count. Martyn’s 702 groups are a byte-identical subset of those
708; his dump lacks the other six. In the two full June 16 MSC dumps, the
union of groups complete on either frequency contains **412 counters**.
Combining CRC-valid packets yields **415**. Two additional groups combine
complete data units from different frequencies. At counter 32088106,
complementary packets from the two frequencies complete a single data unit.
[Original received packets and replay](examples/jun16/transport/README.md)

Use `--transport-only --save-packets` during salvage to retain individually
checked packets from incomplete phases. Pass the resulting archive to
`project_evs_group.py --packets` to see the directly carried octets for each
of the 60 words. In the June example, 202 of 1,320 distinct visible octets
were received on both frequencies, and every one agreed.
Independent 3205 kHz recordings from Tokyo and Yokohama also agreed on
5,446 shared octets, including 1,486 in five phases with packet loss.
[Paired IQ excerpts and packet-level comparison](examples/nov27/validation/paired-43900392/README.md#compare-individually-received-packets)

## Render the contributed November recording

[**Download the quieter 17:40.8 listening WAV**](https://github.com/KoryoFront/kcbs2-drm-decode/releases/download/november-quiet-review/KCBS2_NOV25_UNVERIFIED_QUIET_17m40_32k.wav).
It uses the same counter span as the previous November 24 UTC / November 25 KST
sample. This time **671 of 884 timeline groups** have full 16-byte prefixes checked
against repeated records. This is group coverage, not a percentage of verified
speech or music. Role 2 is concealed; role 3 can replay the next fully unmasked
frame. The copy measures **−26.7 LUFS**, with a **−2.6 dBTP** true peak and
11 silent gaps of their original durations. The March release is unchanged.

KoryoFront's November 28 update reports first-position audio in **817/884**
groups on this timeline. A cross-check of the original MSC found a complete
data unit inside the reported 7.2-second silent stretch. On a separate 6140 kHz
recording, a second receiver confirmed 15 additional data units assigned by
their revised transport code. [Upstream review and reproducible packet checks](examples/nov28/koryofront-review/README.md)

[Martyn’s contribution](contrib/kcbsdrm/README.md) supplies six matching groups of
dumps, prefix archives, record reports and Korean text. All **3,517** exported full prefixes matched complete received groups by
counter; the six captures contain **4,421** complete groups in total. Rechecking header/body CRC, padding, fill, and matching records
at the same position in the carousel kept **3,007 full prefixes**. Repeat agreement
is an extra consistency check, not authentication; the exports are not a source
of keys for future broadcasts.

With FFmpeg and the EVS build from the March quickstart, reproduce the release
from the contributed data (Git Bash):

```bash
python scripts/salvage_msc_packets.py \
    contrib/kcbsdrm/reference/sf_2026-11-25_04*3205_hik.bin --out work/november
python scripts/review_supplied_records.py \
    --data-units work/november/data_units.npz \
    --keys contrib/kcbsdrm/keys/keys_2026-11-25.npz \
    --repeat-blocks 969 --out work/november_review
python scripts/render_supported_nonidle.py \
    --groups work/november/groups.npz --keys work/november_review/keys.npz \
    --timeline --start-counter 43679908 --end-counter 43680791 \
    --loss-policy future --attenuate-db 2.2 --out work/november_audio
python scripts/finish_listening_wav.py \
    work/november_audio/NONIDLE_CRC_PREFIX_UNVERIFIED_FUTURE_TIMELINE_32k.wav \
    --report work/november_audio/report.json --gain-db 2.2 \
    --out work/november_audio/KCBS2_NOV25_UNVERIFIED_QUIET_17m40_32k.wav
```

Use a new output directory or filenames for reruns. Omit `--timeline` for an
excerpt reel with half-second separators. `--loss-policy replay` matches the
quieter March playback policy; `--loss-policy plc` uses concealment instead of
frame replay. None of the options recovers the missing payload or guarantees
natural music. Each render writes a counter and timing report.

To check for a pre-programme RF pulse from two overlapping recordings, use
`python scripts/rf_pulse_check.py --help`. In one June pair on 3205 and 6140 kHz
no shared pulse persisted across adjacent 40-second windows of the common
interval. A planted 0.8 Hz modulation passed the same check. A listener reported
pre-start pulsing. This must not be equated to the narrow component in the March
EVS output below.
This two-frequency power test does not check what is audible in programme
content. A confirmed audio pulse can help align recordings of the same programme;
it does not recover missing frame bytes. The capture layout audit reports exact
mode-edge counters without mistaking gaps for transitions:

```bash
python scripts/audit_capture_layout.py work/mycapture/salvage/groups.npz
```

## Container and partial mask

- An MSC record has a four-byte little-endian length, then normally four 182-byte
  packets. Each packet has a one-byte header, 179 payload bytes, and a two-byte
  CRC. The concatenated 716-byte data unit (`du`) has its own CRC at `du[714:716]`.
  CRC-16 uses polynomial `0x1021`, initial value `0xFFFF`, and final XOR `0xFFFF`.
- Three data units with `du[1] >> 4` equal to 0, 1, and 2 make a 1.2 s group.
  The big-endian counter in phase 0 at `du[664:668]` increments once per group.
- Each data unit has 20 nominal 20 ms frames. The four 32-byte payloads in cycle
  `c` start at `7`, `40`, `73`, and `106` plus `131*c`, for `c=0..4`. The
  first mode byte is at `du[2+c]`; the others immediately precede their payload.
- The nominal mask positions in each frame are payload bytes 0, 3, 6, …, 30.
  For a masked position the receiver applies
  `plain[3*j] = cipher[3*j] XOR ks[11*role+j]`, where
  `role = frame_index % 4`. Each 1.2 s group repeats the same mask across
  fifteen cycles. The 21 intervening bytes are received in the clear.
- In the fourth frame, payload byte 30 behaves as an additional clear byte.
  Its data-unit offsets are 136, 267, 398, 529 and 660. A model trained on
  verified first-position plaintext chose a zero mask for this byte across
  819 held-out groups, with a similar distribution of ranks for naturally
  clear first-position controls. Checks on other dates, frequencies and EVS
  coding modes independently support this interpretation. The 131-byte cycle
  contains 43 complete triplets and a two-byte remainder. The observed byte
  lies at the start of that remainder. In a cross-date check, the fourth-position
  byte matched a text-supported first-position comparison with the same local
  codec fields in 438 of 1,665 cases, versus 58 in a shifted control. Of the
  438 matches, 402 came from one GSC mode. Both November 27 IQ recordings
  also matched the published reconstruction at all 195 comparable fourth-position
  slots. That reconstruction retained the received byte at this offset. No KCBS
  source in these comparisons independently verifies its clear value, so the
  IQ-only receiver reports 22 directly observed octets in each complete word.
  [Fourth-position byte tests](examples/nov27/validation/position-four-tail/README.md) ·
  [Fixed-offset comparisons and source provenance](examples/nov27/validation/position-four-tail/README.md#literal-comparison-at-fixed-data-unit-offsets)

The text tail `du[698:714]` shares `ks[0..15]` with the audio layout. This covers
all 11 role-0 mask bytes and five of role 1’s 11. Counting the fourth-position
terminal byte as clear leaves **27 unknown mask bytes per group** in the current
transport model: six in role 1, eleven in role 2 and ten in role 3. The earlier
44-position model counted 28. The programme-reference experiments produce
additional inferred role-1 frames in selected November 19 groups. The packet
CRC checks their received masked payload. A one-step change of counter changes about 64 of the
128 known bits on average; that does not identify AES-CTR, establish cipher
strength, or locate a secret in receiver hardware. Byte-identical payloads across
two transmitters support a common upstream masked stream.

The November 25 recording contains the same complete, CRC-checked bulletin
record at two different counters. An identically aligned 48-byte passage
spans the three phases of counters 43679914 and 43680560. All 16 published
mask-prefix bytes differ between those counters. In each copy all 16 bytes
also change at the next counter, while the same 92-byte record body is still
being sent. The bulletin text and its alignment alone cannot determine the
prefix. Changes can occur within a record.
[Replay this comparison from the archived broadcast](examples/nov27/validation/hq-class/check_bulletin_repeat.py)

**Opaque trailer.** This layout immediately before the text tail matched all **2,310** complete
groups checked across the March, June, November 24, and November 25 samples:

| Phase | Layout, starting at `du[662]` |
|---|---|
| 0 | 2 zero bytes, 4-byte counter, `du[668:698]` (30 variable bytes) |
| 1 | 3 zero bytes, `du[665:698]` (33 variable bytes) |
| 2 | 2 zero bytes, `du[664:697]` (33 variable bytes), 1 zero byte |

The resulting 96-byte blocks are distinct within each sample, with bit-one
fractions from 0.4994 to 0.5022. Their function is unknown. Simple mappings tested so
far did not produce supported recovery of additional mask bytes.

The longer 3205 kHz member recording contained 1,081 pairs of consecutive counters with complete trailers. The whole value changed in every pair. Two independent receivers agreed on all 90 complete trailers they shared. Using the 33-byte fragments alone also located 183 of 187 peer records at the correct counter and phase. [Trailer timing, cross-frequency checks and alignment](examples/nov28/group-boundary/trailer/README.md)

## Text recovery and validation

**Idle text:** In bundled March groups the phase-0 plaintext tail is sixteen
`0xFF` bytes. The mask derived from it makes phases 1 and 2 match the framed
`TextMessage is sending...` placeholder and its CRC. This validates the 16-byte
prefix, not codec identity or the resulting audio.

**Scrolling text:** The implemented path uses `0xBB` fill and repeated text to
recover prefixes. It checks a common 112-byte layout: header `05` or `85`, then
`(seq << 4) | 0x0C`, 92 bytes of UTF-16LE text, a big-endian CRC over the header
and text, and 16 bytes of `0xBB` fill. CRC is an integrity check, not authentication.
Hangul density is only a heuristic: even the fill word `0xBBBB` counts as a Hangul
syllable, and forcing a fill biases this score.

**Variable-length records:** `scripts/parse_text_records.py` checks already-available
plaintext using the reported block-aligned header, length `((b0 & 7) << 4) | (b1 & 0x0f)`,
last-record flag, sequence number, CRC, zero padding and a fill block after a non-final
record. The optional same-length `--known-bytes` map (0 or 1 per input byte) prevents
unknown bytes from being treated as evidence. Title and item signalling are not parsed.

```bash
python scripts/parse_text_records.py plaintext.bin --known-bytes known_mask.bin
```

In the contributed archives, the parser rechecked **1,324** full records,
including **42** final records. Observed bodies span 8–92 bytes rather than a
fixed 92. The reported ~93% figures count records; the group counts above use
a different denominator. `review_supplied_records.py` only narrows existing
masks to observations that pass the review; it never infers new mask bytes.

Observed carousel repetition depends on the recording: **969**, **700**, and
**878** 16-byte blocks (6:27.6, 4:40, and 5:51.2 at 0.4 s per block). The item
toggle can require two loops for byte-identical headers, so the repeat check
compares body, sequence, final flag and position without requiring the toggle.

## Audio evidence and limitations

- The `[mode byte][32-byte payload]` reading gives 264 bits, consistent with
  EVS 13.2. A traced GCC decoder flagged **0 of 12,975** March role-0 frames.
  Across 24 trials per control, shuffling each keyed byte column within the same
  exact mode flagged **2,983–3,117**; moving whole keyed vectors within mode
  flagged **2,963–3,116**; draws from matched bit frequencies flagged
  **3,154–3,329**. November gave **0/255** versus **17–29** for the column
  shuffles. Modes, clear bytes, frame positions and erasures were unchanged.
  So uniform wrong-key statistics do not explain the separation in these tests.
  Flags are not a universal check: some shuffles of known EVS controls also had
  zero flags. Independent song matches for the two November 19 captures are documented above.
- The candidate did not beat wrong-key controls against the simultaneously
  recorded November comparison stream. Its programme identity was not established
  by the channel label alone. At the selected lag, held-out correlation was
  **−0.025**. Known EVS audio provided a positive control; a successful round-trip
  validates the build, not that the broadcast uses EVS.
- Martyn’s March spectral result reproduces independently on both raw dumps.
  From 20–80 s on the longest capture’s counter timeline, a role-0-only EVS
  render has a **1,000 Hz** peak containing **98.15%** of the 100–7,000 Hz
  power in the 980–1,020 Hz band. Wrong-prefix and exact-mode shuffled controls
  show 0.77% and 3.20–4.24%, respectively. The candidate then falls to roughly
  six PCM counts RMS at 100–220 s. This is evidence for EVS on those particular
  inputs. It does not identify a separate satellite programme or the usual
  pre-start cue. The satellite WAV is not bundled, so its reported correlation
  was not checked. The RF mode edge is counter **25464052**, phase 0, zero-based
  slot 1 (82.82 s from the longest capture’s first group, 322.82 s in the merge).
  `scripts/audit_march_contribution.py` reproduces the RF-only test.
- The original role-1 continuity pilot inserted a constant plaintext byte across
  different frames. The corrected `scripts/role1_key_search.py --pilot` plants
  one shared XOR mask and starts a fresh EVS decoder for every candidate. In
  a synthetic encode of a 1.2 s excerpt from *Longing Is My Happiness*, the
  true mask ranked first at four of six individually hidden positions. The
  other two ranked seventh and 104th. Every candidate passed the decoder's
  flag checks. The other five byte values were supplied in each trial.

## Playback controls

A stock EVS decoder can produce different PCM for identical trailing frames.
In two synthetic streams that differed by one encoded bit, 33 of the following
34 identical frames produced different samples at 32 kHz. Decoding both
identical suffixes from reset yielded identical samples.
[Decoder history experiment and reproduction](examples/nov28/evs-state-control/README.md)

On a 500-byte development sample, the acoustic method scored 16.8% byte
top-1 accuracy and its mode prior scored 2.4%. The 34 high-precision calls
reported for the acoustic method were individual bits. The six later bytes
in the second frame position have no exact broadcast labels in this comparison.
[Independent score audit](examples/nov28/dev-score-audit/README.md)

The replay method improved held-out eSTOI from **0.437 to 0.520** on four genuine
EVS speech excerpts with the March loss pattern. The metric compares against the
full EVS encode, not the broadcast. Three synthetic instrumental controls showed
no meaningful gain in spectral similarity. Music in the listening copy remains
rough on these controls. The November 19 music comparisons above use independent recordings of the recovered performances.

To benchmark your own local speech material after building the codec, install
FFmpeg and `pystoi`, then run:

```bash
python scripts/benchmark_loss_handling.py --speech local_speech.wav --out work/replay_controls
```

The benchmark needs at least 18 minutes of audio for the selected offsets. It
encodes independent controls locally, compares seven strategies, and keeps its
selection and held-out slices separate.

## Can this run live?

A separate 6140 kHz blind run at 13:47 UTC located three packets at new counter
`43949404`. The primary delivered 87.635 seconds of IQ before disconnecting.
It supplied 2,568 directly observable bits and no complete clear EVS words.
The independent receiver completed 120 seconds and supplied no CRC-valid
packets. [Lossless recordings, frozen score and per-position evidence](examples/nov28/edogawa-audio-branch/)

The November 28 13:00 UTC Yokohama recording captured 1,194.7 seconds on 3205 kHz. It identified service `A00002` and its Korean label. The first ten minutes yielded zero CRC-valid MSC packets. The remainder supplied one complete 60-slot transport group, counter `43947653`. The simultaneous two-minute Edogawa reference on 6140 kHz supplied 60 complete groups. [Recordings, counters and frozen test result](examples/nov28/yokohama-1300/)

Two prospective November 28 recordings show what the transport receiver can certify on live RF. At 12:28 UTC Yokohama supplied zero CRC-valid packets on 3205 kHz. At 12:32 UTC two independent receivers tuned to 6140 kHz received the same 60 slots for counter 43945659. All 10,560 directly observable bits agreed. The frozen receiver verified zero complete clear EVS words for that counter. Both examples include lossless IQ for replay. [12:28 UTC recording](examples/nov28/dual-iq-1228/) · [12:32 UTC recording](examples/nov28/same-6140-1232/)

The audio stage is fast enough to prototype. On one desktop, a 17:40.8 render
with the prefixes already on disk took about 30 seconds. An offline 16-group
check took a median **0.15 s** to decode each **1.2 s** group, but opening WSL for
one group stalled for **4.84 s**. A live listener would need a persistent decoder
and a playout buffer, with missing groups passed as losses on the original clock.
These are decoder measurements, not an end-to-end live test.

A live receiver also needs stable RF lock and usable prefixes for the incoming
counter before playout. The November archives apply only to the recordings they
match. For new scrolling-text broadcasts the demonstrated workflow is delayed
review and playback, not immediate audio. No live capture is started by these
scripts. The reported operating hours remain **05:00–23:00 KST**.

## Tests and licensing

```bash
python -m unittest discover -s scripts -p 'test_*.py'
```

The tests use synthetic inputs to check CRC and salvage, key evidence, alignment,
frame placement, donor-byte coordinates, gap length, and fades. The bundled March and November
commands are end-to-end checks.

The project's original code is licensed under the [GNU General Public License,
version 3](LICENSE) (`GPL-3.0-only`). For the Dream and FAAD2 sources, see the
[third-party notices](docs/NOTICE.md) and [upstream license](docs/COPYING.FAAD2).
The [KCBSDRM contribution](contrib/kcbsdrm/README.md) carries its own license notice.
The 3GPP EVS reference codec is not redistributed here.

One file is also offered under a second licence. The single-group text-key solver
[`scripts/group_text_keys.py`](scripts/group_text_keys.py) is licensed under `GPL-3.0-only OR
GPL-2.0-or-later`, at the recipient's option, as recorded in its sidecar notice
[`scripts/group_text_keys.py.license`](scripts/group_text_keys.py.license) and the
[GPL-2.0 text](LICENSES/GPL-2.0-or-later.txt). The source file itself is frozen and hash-pinned, so it is not
edited. The second licence lets GPL-2.0-or-later hosts such as Dream carry a port of it
([owner decision, 2026-12-11](docs/owner-decisions-2026-12-11.md)). It does not extend to the
key models or to any other file. New shared-decoder code (`libkcbs-core`, `libkcbs-keys`, `kcbsd`) is
to be GPL-2.0-or-later, and the EVS plug-in wrapper and the KCBX wire format are to be MIT.
The rest of the project's original code stays `GPL-3.0-only`; third-party and contributed parts keep their own
notices (see above).

### Listen to the music estimate from one IQ recording

```sh
python scripts/receive_drm_iq.py capture.wav work/music-playback --estimate-music
```

Open `work/music-playback/estimated-music/estimate-001.wav`. Add `--reacquire` to combine overlapping reception passes on the same file, or add `--waveform-speech` to write both estimates. The packaged music model uses 22 observed octets per 20 ms word. On the November 27 music excerpt it scored **10.041 dB** against the published historical reconstruction, down from 11.094 dB. The 25% frame-erasure target is **3.516 dB**. [Music receiver and coverage](examples/receiver-control/estimated-music/README.md) · [Music validation](examples/dec01/direct-acoustics/music-error-budget/README.md)
