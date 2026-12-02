# Decoding KCBS-2 DRM from raw IQ only · roadmap and week-1 decision gates (2026-11-30)

## December 2 receiver and quality results

An optional research equalizer improved both 19-second broadcast measurements to **0.2703 and 0.2146 eSTOI** and replayed 296.8 seconds from the original 6140 kHz IQ. On eight new Korean speakers it gained 0.0100 median paired eSTOI and improved seven. On the 56 authored Korean readings the result was equivalent to **64.1% median frame erasure** on KSS and **68.5%** on FLEURS. None reached 25% equivalent erasure or 0.60 eSTOI. Independent runs reproduced the complete stock PCM under each tested loss pattern. [Single-command research receiver, WAVs and clean replay](../examples/dec01/direct-acoustics/contextual-speech/waveform-objective/headroom/README.md) · [Korean erasure comparison](../examples/dec01/direct-acoustics/headroom-erasure/README.md)

A speech model trained on 120 minutes of Korean interviews improved 21 of 24 separate FLEURS readings. Its real-broadcast eSTOI fell to 0.2488 and 0.1988 even though it better tracked the AM reference's phonetic class probabilities. A separate model of 80 recurring spectral shapes gained 0.0157 median eSTOI on the KSS narrator and 0.0011 on eight independent Common Voice speakers. Neither model improved on the protected broadcast playback. [Larger corpus and matched training](../examples/dec01/direct-acoustics/acoustic-posterior/README.md) · [Independent acoustic-state comparison](../examples/dec01/direct-acoustics/acoustic-unit-sequence/common-voice/README.md)

The upper and lower sidebands of the independent AM reference agreed at 0.915–0.954 eSTOI on three time-confirmed passages. A multilingual recognizer identified Korean on all six confirmed AM passages with probabilities above 0.97. The same system identified Korean on zero of six unmodified DRM estimates. Across 79 seconds it found zero exact time-matched words between the two radio channels. The two Korean-specific recognizers also failed to corroborate any word in the additional 35 seconds at 38–51, 54–57 and 76–95. [AM sidebands and stereo listening exports](../examples/dec01/direct-acoustics/simulcast-validation/sideband-reference/listening/README.md) · [Multilingual radio readback](../examples/dec01/direct-acoustics/korean-ctc/multilingual-radio/README.md) · [Additional broadcast speech intervals](../examples/dec01/direct-acoustics/simulcast-validation/sideband-reference/ancillary-speech/README.md)

The receiver located the superwideband extension in all seven EVS transition classes. In 1,037 transition words from the five-minute 6140 kHz IQ it certified 8,657 quantizer bits. An instrumented 3GPP decoder checked every index against 3,071 complete transition words. The public receiver now exports the exact and partially determined indices at their original packet times. [Field map, receiver format and on-air counts](../examples/dec01/direct-acoustics/transition-tbe/README.md)

The five-minute 6140 kHz IQ provided 8,018 directly observable high-band spectral control octets. In 1,648 frames the receiver also determined the exact highest line spectral frequency of the stock EVS high-band filter. Exhaustive evaluation matched the reference routines on all 2,097,152 legal spectral shapes. All 1,322 uniquely determined coefficients matched the stock decoder bit for bit in two separate Korean test streams. [Transmitted fields, counts and stock tests](../examples/dec01/direct-acoustics/tbe-spectral-tail/README.md)

The receiver now accepts interleaved little-endian CF32 directly. The five-minute 6140 kHz original produced 247 complete groups and **296.8 seconds** of estimated speech, bit-identical to the archived stereo WAV route. The separate 3205 kHz CF32 had no DRM pilot triplet or service lock in either I/Q orientation. Its accompanying 3250 AM had 68 seconds of qualified signal and yielded zero held-out waveform matches to the 6100 AM recording. [Raw CF32 receiver and tests](../examples/receiver-control/cf32-entry/README.md) · [Weak-signal diagnosis](../examples/receiver-control/paired-cf32/README.md)

Two whole 3205 kHz broadcasts yielded **1,343.46 seconds** of estimated audio from the 22:48 member capture and **1,437.72 seconds** from a separate 29:43 capture. Of their 1,110 and 1,055 complete groups, 656 and 493 used only transform modes. Issue 4 reports a selection of 284 on an unidentified 22.5-minute recording. On 77.74 seconds received independently at 3205 and 6140 kHz, both music estimates reproduced all 2,487,680 signed samples. Corresponding speech estimates had waveform correlation 0.856. [Single-command recording tests, playback and issue comparison](../examples/receiver-control/long-broadcast/README.md)

Supplying the true first 24 time-varying log-mel cepstral coefficients in controlled RF tests recovered **40 of 181 KSS words and 68 of 345 FLEURS words** with the IQ-derived phase. Median eSTOI was 0.748 and 0.723. Two source-disjoint estimators trained to predict those coefficients reduced spectral error but lowered speech eSTOI on both real broadcast passages. A separate prototype made the speech carrier reproduce all 2,487,680 interior samples across two real frequencies; its broadcast quality improved on one of two passages. [Stock-assisted diagnostic](../examples/dec01/direct-acoustics/vocoder-spectrum/information/README.md) · [Received-field trajectories](../examples/dec01/direct-acoustics/spectrum-trajectory/README.md) · [Contextual speech model](../examples/dec01/direct-acoustics/contextual-speech/README.md) · [Counter-aligned carrier](../examples/dec01/direct-acoustics/coordinate-stable-speech/README.md)

Optimizing a nine-band correction directly against speech waveform eSTOI raised both November 28 broadcast scores, from **0.2613 to 0.2665** and **0.2073 to 0.2119**, with positive paired medians on all three controlled speech cohorts. The FLEURS files exceeded the study’s 1% clipping criterion and none of the 64 controlled cases reached 0.60. A separate recurrent model learned repeatable spectral-shape changes from natural 32 kHz Korean speech, but lowered speech eSTOI on all three cohorts and both broadcasts. [Waveform-trained FIR results](../examples/dec01/direct-acoustics/contextual-speech/waveform-objective/README.md) · [Natural broadband Korean training](../examples/dec01/direct-acoustics/broadband-korean/README.md)

Independent DRM and AM recognition showed above-control agreement in the timing of Korean consonant and vowel categories on the 57–76-second passage when combined into one measure. The later 95–114-second passage missed that test. Initial-consonant timing alone showed the same positive pattern on both, an exploratory observation under the registered two-passage criterion. Neither passage produced verified Korean syllables or words. [Phonetic timing and independent checks](../examples/dec01/direct-acoustics/korean-ctc/phonetic/README.md)

A separate natural-music study estimated time-varying pitch class above its timing and transposition controls on four of eight previously held-out recordings. Its synthesized audio passed the same criteria on one, a Chopin piano passage. Broadcast note identification remains open. [Pitch-class measurements and piano listening sample](../examples/dec01/direct-acoustics/music-pitch/natural/README.md)

A second Korean recognizer recovered four of 345 reference words on the calibrated IQ-only FLEURS transmission and 181 with full EVS. Four exceeded all 9,999 duration-matched wrong assignments. In one authored interval, the recognized phrase 팔십 퍼센트가 followed a four-second acoustic displacement in the earlier estimate. Its four-syllable word 퍼센트가 followed the same displacement in the calibrated profile. On the natural SWB KSS transmission it recovered one of 181 from IQ and 60 with full EVS. The recognizer found no exact word agreements on either independently timed real DRM/AM passage. [Open-vocabulary recognition and controls](../examples/dec01/direct-acoustics/korean-ctc/README.md)

The single IQ receiver now exposes the seven-recording music model as `--refine-music`. It brought the main November 27 score from 10.041 to 9.624 dB against the 3.516 dB target. The two independent RF recordings reproduced the full validated waveforms in a clean receiver installation. [Command and signed playback checks](../examples/receiver-control/estimated-music/refinement/README.md)

On two additional November 19 IQ recordings, the original single command produced **57.76 and 5.20 seconds** of estimated waveform from 45 and two complete groups respectively. Fixed restart offsets for 20–72-second inputs now raise the first result to **59.58 seconds and 47 groups**. All three separate 54-second confirmation recordings gained complete data units. [Short acquisition measurements and signed playback](../examples/receiver-control/short-reacquisition/README.md) Fresh replays reproduced all four speech and music WAVs. The 6100 kHz analogue signal inside these same wideband IQs supplied no independently confirmed match to the historical duet or solo. [Receiver commands and coverage](../examples/receiver-control/nov19-other-captures/README.md) · [Same-file analogue controls](../examples/dec01/direct-acoustics/nov19-same-iq-reference/README.md)

A seven-recording music estimator reduced November 27 spectral distance from **10.041 to 9.624 dB** on the main 12 seconds, and improved all seven source-disjoint music comparisons. The target for the main passage is 3.516 dB. On **1.92 additional seconds**, the estimated error fell from 10.989 to 10.388 dB against a separately calibrated 3.632 dB target. The historical comparison includes externally inferred words. The two independent IQ frequencies produced identical samples. [Study and listening sample](../examples/dec01/direct-acoustics/music-donor-spectrum/README.md) · [Disjoint timing and calibration](../examples/dec01/direct-acoustics/music-donor-spectrum/extended/README.md)

The speech vocoder retained 54 of the stock decoder’s 55 recognized words on natural SWB Korean recordings. When driven by the IQ-only acoustic estimate it yielded one of 181 reference words, matched or exceeded by six wrong transcript rotations. Training a new mel-spectrum estimator improved eSTOI on the training narrator’s unused readings, but reduced it on eight different speakers and both real broadcast passages. A separate fixed smoother improved both on-air speech scores yet missed its independent clipping and transfer criteria. [Vocoder control](../examples/dec01/direct-acoustics/neural-vocoder/README.md) · [Received-field spectrum](../examples/dec01/direct-acoustics/vocoder-spectrum/README.md) · [Independent smoothing test](../examples/dec01/direct-acoustics/formant-speech/follow-up/static-qualification/README.md)

Across the four main recordings, all **45,565 directly readable EVS headers** signalled 13.2 kb/s superwideband (SWB). Both November 27 recordings also signalled SWB. On 32 new Korean readings recorded at 44.1 kHz with the same signalled bandwidth, the calibrated single-IQ estimate reached **0.397 median eSTOI**, versus 0.380 previously, and recovered **zero of 181 exact words** under blind recognition. The stock decoder supplied 55 words. On a separate 24-reading test, changing just the encoder bandwidth to match KCBS raised median estimated eSTOI from −0.010 to 0.322. Neither test produced a passage at 0.60. [On-air mode survey](../examples/dec01/direct-acoustics/korean-readback/mode-survey/README.md) · [Native-rate Korean radio test](../examples/dec01/direct-acoustics/kss-readback/README.md) · [Paired bandwidth intervention](../examples/dec01/direct-acoustics/korean-readback/bandwidth-control/README.md)

An independent sideband reconstruction of the 6100 kHz AM reference confirmed the programme timing for **6–12 seconds** in the November 28 DRM recording. The already delivered waveform scored 0.226 eSTOI versus 0.001 after a five-second shift. An independent interior check used only the first six seconds of AM IQ. On a separate 93.6-second authored mixed programme a trained selector detected all seven speech/music changes within 0.66 seconds, but switched 44 extra times and reduced speech quality. The receiver retains separate speech and music options. [Radio timing controls](../examples/dec01/direct-acoustics/simulcast-validation/sideband-reference/README.md) · [Mixed-programme test](../examples/dec01/direct-acoustics/programme-selection/source-trained/README.md)

The packaged `--waveform-speech` receiver gave **0.2613 and 0.2073 eSTOI** on two independently timed November 28 broadcast intervals. The previous strongest duration-trained model scored 0.2517 and 0.1994. Both commands used the 6140 kHz DRM recording as their sole signal input. The 6100 kHz AM recording supplied the quality reference at the previously fixed delay. On a separate test using the original playback gain, the broadcast recognizer favored the correct AM interval on only one of the two passages. No broadcast words have been verified. [Packaged waveform scorer](../examples/receiver-control/estimated-speech/waveform-scores.json) · [Broadcast recognition](../examples/dec01/direct-acoustics/open-korean-recognition/waveform-objective/broadcast.json)

With its gain fixed on twelve training speakers, the waveform-trained estimator scored **0.323 on the full Korean reading and 0.370 median on the four A1 readings**, against the 0.60 target. It improved all eight additional Seoul test speakers, with median eSTOI 0.312 and paired median gain +0.025 (95% speaker-bootstrap interval +0.019 to +0.040). All sixteen original and additional recordings met the registered playback level and clipping limits. A separate test of continuing the prior spectral model on a wider range of interviewees improved only four of eight. [Calibration and blinded RF controls](../examples/dec01/direct-acoustics/waveform-speech-objective/level-calibration/README.md) · [Training-voice comparison](../examples/dec01/direct-acoustics/speaker-diversity/README.md)

The single-IQ receiver now renders directly received EVS glottal impulses with `--glottal-onsets`. Full runs on 3205 kHz, 6140 kHz, November 19 CS8 and November 28 IQ placed 91, 377, 57 and 274 onsets respectively. In a fixed 18-second broadcast passage this reduced median normalized error across 40 onsets from 0.685 to 0.220 dB. Whole-passage eSTOI moved from 0.2541 to 0.2530. A clean-directory replay independently reproduced every sample. [Receiver and receipts](../examples/receiver-control/estimated-speech/README.md#hear-the-directly-received-transition-onsets) · [Registered waveform and radio controls](../examples/dec01/direct-acoustics/transition-glottal/waveform/README.md)

The signs of these onsets independently confirmed DRM-to-AM timing in four of eight eligible 12-second windows. The four windows cover 48 seconds, including 45 inside the previous timing interval. Their whole-waveform eSTOI scores ranged from 0.190 to 0.253. Across a separate eight-stock-recording test, the receiver also matched 159,652 directly determined fixed-codebook samples in EVS transition words. Reconstructing their contribution to playback missed the registered waveform threshold. [Sign and timing test across 288 seconds](../examples/dec01/direct-acoustics/simulcast-validation/glottal-timing/README.md) · [Transition sample verification](../examples/dec01/direct-acoustics/transition-innovation/README.md)

Three source-disjoint experiments tested whether the received octets yield better low-frequency speech spectra. A joint table of speech-filter fields gave near-zero change in eSTOI. Matching frames to known donor speech reduced low-band energy error by 11.0% on four independent Seoul interviews, with a median within-recording eSTOI change of −0.00014. In a paired encoder test, the 22 octets identified which version of a one-second utterance had stronger energy in the selected band about 92% of the time. Training on the equalized recordings missed its transfer threshold on unchanged speech. [Categorical field test](../examples/dec01/direct-acoustics/low-band-categorical/README.md) · [Matched donor frames](../examples/dec01/direct-acoustics/low-band-neighbors/README.md) · [Paired encoder test](../examples/dec01/direct-acoustics/paired-spectral-encoding/README.md)

Training against eSTOI on the actual reconstructed waveform raised the full Korean reading from 0.303 to 0.323, the four-source median from 0.353 to 0.369, and the four independent Seoul recordings from 0.237 to 0.256 median. Each of the eight recordings improved. At its original gain, one output exceeded the ±6 dB level limit. A separate predictor trained on aligned phoneme annotations recognized acoustic categories above chance but lowered whole-waveform eSTOI relative to the stronger starting spectrum. [Waveform training and measured levels](../examples/dec01/direct-acoustics/waveform-speech-objective/README.md) · [Phonetic predictor and whole-source scores](../examples/dec01/direct-acoustics/phonetic-envelope/README.md)

`python scripts/receive_drm_iq.py recording.wav work/listen --reacquire --estimate-speech` now writes playback PCM from one real broadcast IQ and bundled weights. The supplied 3205 and 6140 kHz recordings produced 161.74 and 188.74 seconds of estimated waveform. The November 19 CS8 produced 295.88 seconds. Every reception gap inside playback was verified as digital silence. All three yielded zero verified complete EVS words. [Receiver command and measured coverage](../examples/receiver-control/estimated-speech/README.md)

On November 28 at 6140 kHz, the received signed excitation pulses gave independent timing estimates within 0.156 ms over two consecutive 19-second halves. At the first half's fixed offset, the next half of the delivered waveform scored **0.195 eSTOI against the independently received AM**, versus −0.014 with the AM shifted five seconds. On known speech the bundled estimator scored **0.343 median over four held-out recordings and 0.296 on the full Korean reading**, up from 0.307 and 0.238 with the original spectral model. The 0.60 speech criterion remains open. [Broadcast timing and listening test](../examples/dec01/direct-acoustics/simulcast-validation/pulse-envelope/README.md) · [Independent speech and IQ validation](../examples/dec01/direct-acoustics/intelligibility-training/README.md)

Outside the previously selected passage, the same preselected offset passed on a further 19 seconds. Delivered PCM scored **0.251 eSTOI** there, or **0.254** in a repeat that excluded all AM samples near the boundary. Four of the five eligible additional intervals failed the timing test. In 16 minutes of separately transmitted Korean speech from four unseen voices, playback eSTOI increased from 0.221 to 0.268 median. Five-word recognition from the waveform moved from 34.9% to 35.3% with known boundaries. [Whole-broadcast traversal](../examples/dec01/direct-acoustics/simulcast-validation/extended/README.md) · [Korean word comparison](../examples/dec01/direct-acoustics/intelligibility-training/held-out-words/README.md)

Continuing the speech model on 48 fresh minutes of the same twelve donor speakers produced 0.353 held-out median and 0.303 Korean eSTOI. All eight known-source outputs improved versus the original model and a control given the same number of updates on the old recordings. On the same previously timed broadcast passages the candidate scored 0.252 and 0.199, improvements of 0.0007 and 0.0045 over playback from the bundled model. Open-vocabulary recognition still yielded no reliable programme text. [Training-duration study](../examples/dec01/direct-acoustics/speech-donor-duration/README.md) · [Actual broadcast transfer](../examples/dec01/direct-acoustics/simulcast-validation/donor-duration/README.md)

The largest remaining speech error is in the bands below 4 kHz. On known-source controls, supplying the true energies in those 19 bands while keeping the existing IQ-derived carrier moved Korean eSTOI from 0.303 to **0.641** and the four-source median from 0.353 to **0.688**. Seven of eight recordings then cleared 0.60. The 500–4,000 Hz bands alone reached 0.557 on Korean. Recovering more accurate low-band spectra from the received fields is the next waveform target. [Frequency controls and attainable quality](../examples/dec01/direct-acoustics/speech-donor-duration/frequency-control/README.md)

A continuous, open-vocabulary Korean recognizer made 94.2% character errors on the packaged receiver's estimates and 47.8% on the clean interviews. On the actual broadcast, recognition of the two timed 19-second intervals differed from recognition of the AM by 73 edits for 74 characters and 70 for 72. Intelligible programme words remain unverified. [Open-vocabulary scoring and controls](../examples/dec01/direct-acoustics/open-korean-recognition/README.md)

Adding the newly bounded GENERIC pitch, subframe gain and filter fields to a matched temporal baseline reduced held-out band error by 0.621% on A1 and 0.209% on Seoul. The Korean reading worsened by 0.133%. These results did not meet the registered waveform retraining criterion. [Incremental spectrum test on eight recordings](../examples/dec01/direct-acoustics/speech-bound-features/README.md)

On the November 27 music passage, training the estimated frequency bands against the actual waveform improved distance from 11.535 dB to **11.094 dB**. Two separately demodulated frequencies reproduced every estimated sample. The 25% erasure benchmark is **3.516 dB**. The model worsened one of the three held-out music recordings. [Music measurements and historical reference provenance](../examples/dec01/direct-acoustics/music-waveform-training/README.md)

The directly received TCX filter fields narrowed 5,498 of 8,432 residual coordinates on each November 27 IQ. All ranges included their stock values. The median residual range was still 740 Hz, and applying the ranges to music synthesis yielded 11.536 dB against 11.535 dB before correction. [Stock checks, direct export and music comparison](../examples/dec01/direct-acoustics/tcx-filter-bounds/README.md)

On a separate November 28 transmission, 6140 kHz DRM IQ predicted changes in the programme's relative spectrum over a fixed 38 seconds. Its mean temporal correlation across nine bands with the independently received AM programme was **0.327** on 190 consecutive 200 ms bins. The strongest of 199 exact-mode-preserving payload shuffles reached 0.266, and the strongest displaced comparison reached 0.088. The predictions were frozen before acquiring the AM reference. [Simulcast comparison, figure and control scores](../examples/dec01/direct-acoustics/simulcast-validation/README.md)

Use `python scripts/receive_drm_iq.py recording.wav work/reacquired --reacquire` for the best measured transport coverage on the supplied recordings. It independently acquires the original IQ in 64-second windows with eight seconds of overlap, in addition to the three whole-file passes. The same command accepts raw CS8 with its sample rate. Complete groups rose from **121 to 125** on 3205 kHz, **131 to 133** on 6140 kHz and **236 to 238** on the complete November 19 CS8. The extra packets preserved all previously accepted wires. All three broadcasts still gave zero verified complete programme words. [Independent receiver and raw-wire replay](../examples/receiver-control/reacquisition/README.md)

The full 3205 and 6140 kHz IQ replays now give 1,560 and 2,832 exact changes in late GENERIC pitch period, gain limits on 6,139 and 13,546 additional speech subframes, and absolute bounds for all sixteen speech-filter frequencies on 1,905 and 3,960 frames. The separate full November 19 CS8 replay gives 3,686 exact changes, 10,606 bounded gains and 3,613 bounded filter endpoints. All three still report zero verified complete programme words. [Supplied recordings](../examples/dec01/direct-acoustics/reception.json) · [Raw recording](../examples/receiver-control/cs8-entry/README.md) · [Speech-filter evidence](../examples/dec01/direct-acoustics/lsf-trajectory/README.md)

Two authored IQ transmissions carried the same 60 seconds of Korean speech through the measured packet layout, with independent filler in the eleven unavailable octets. All 3,000 consecutive words supplied their 22 visible octets in both receptions. A model fitted to English donors produced byte-identical 32 kHz waveforms from both IQs. With received pitch and excitation, eSTOI was **0.233** and pitch matched within one semitone on **57.1%** of periodic windows. With the baseline noise carrier these were 0.218 and 33.0%. A 20-second shift gave eSTOI near zero. Independent synthesis reproduced every output sample. [Authored RF result, commands and audio provenance](../examples/dec01/direct-acoustics/partial-speech-rf/README.md)

Adding late GENERIC pitch feedback to the four-recording held-out waveform test yielded **0.310 median eSTOI and 0.241 on Korean**, against the required 0.60 on both. Always choosing the restrained quantizer nearly tied the fitted selector. On November 27 music the observed TCX spectral-envelope fields bounded the residual norm on 266 of 527 frames, but adding their modeled spectral correction increased error to 11.584 dB. The best earlier estimate remains 11.532 dB against 3.516 dB at 25% erasure. [Speech waveform controls](../examples/dec01/direct-acoustics/generic-pitch/estimate/README.md) · [Music spectrum controls](../examples/dec01/direct-acoustics/tcx-filter-envelope/README.md)

The single-IQ receiver now bounds the pitch period of individual VOICED speech subframes and reads additional signed excitation samples on incomplete tracks. In full diversity runs at 3205 and 6140 kHz, it recovered 5,915 and 15,551 bounded periods and 1,083 and 2,725 additional nonzero samples. On a separate 327.345-second November 19 raw IQ capture it recovered 6,232 bounded periods. Each run produced zero verified programme words. [WAV receipts](../examples/dec01/direct-acoustics/reception.json) · [Raw IQ replay](../examples/receiver-control/cs8-entry/README.md#signed-excitation-samples-and-pitch)

On four open speech recordings, the acoustic period measured from PCM agreed with the received bounds on 97.7–99.1% of periodic subframes. Estimating a period inside each interval using adjacent words improved mean within-one-semitone accuracy from 43.8% to 65.5%. When these periods drove the speech synthesizer, its Korean pitch agreement rose from 40.5% to 61.8% and its whole-recording Korean eSTOI rose from 0.0833 to 0.0918. The speech gate remains 0.60 on Korean and on the four-recording median. [Stock decoder and PCM comparison](../examples/dec01/direct-acoustics/voiced-pitch/README.md) · [Period estimates](../examples/dec01/direct-acoustics/voiced-pitch/trajectory/README.md) · [Waveform comparison](../examples/dec01/direct-acoustics/voiced-pitch/trajectory/waveform/README.md)

Combining the received pulses and fitted pitch with the earlier 32-band speech-spectrum predictor raised **whole-recording median eSTOI from 0.275 to 0.307 and Korean from 0.221 to 0.238**. All four recordings improved. Pitch agreement in the synthesized waveforms reached 57.2% across 2,813 periodic windows, against 28.1% with the original noise carrier. The three English scores corresponded to 67.6–70.2% frame erasure on their calibration curves. Korean remained beyond the 75% endpoint. [Combined speech synthesis and erasure scores](../examples/dec01/direct-acoustics/voiced-pitch/trajectory/band-fusion/README.md)

A separate temporal convolutional model learned speech spectra from all 192,000 frames of 64 minutes of Seoul interviews. It scored 0.187 on the Korean reading and 0.286 across the four held-out recordings. The same synthesizer reached 0.640 and 0.663 respectively with the measured target spectra. Estimating how energy moves among the speech bands remains a measurable source of error. [Korean training experiment](../examples/dec01/direct-acoustics/seoul-temporal/README.md)

The public 3GPP codebooks and directly observed safety-net selector determined intervals for all 16 speech-filter endpoint frequencies on 352 and 1,107 slots of the two supplied WAVs. The lower eight intervals had median widths of 1.33 and 1.44 kHz. On controlled speech with the new pulse excitation, using known target filters gave 0.425 Korean eSTOI even with the improved pitch trajectory. Both the filter and excitation still limit this synthesis method. The earlier harmonic-carrier test on November 27 music measured 11.53 dB spectral distance against 3.52 dB at the roadmap's 25% erasure target. [Speech-filter bounds](../examples/dec01/direct-acoustics/lsf-codebook-intervals/README.md) · [Known-filter waveform control](../examples/dec01/direct-acoustics/voiced-pitch/trajectory/waveform/README.md) · [Broadcast music score](../examples/dec01/direct-acoustics/tcx-harmonic-carrier/README.md)

The March 16 tone passage provides another on-air comparison. A detector trained only on generated tones assigned the 1 kHz bin to all 30 two-second windows of the reported tone and to none of 60 following quiet windows. Seven of 624 out-of-bin synthetic probes at 1,082–1,088 Hz also received that assignment, exceeding the 1% specificity limit. The waveform frequency remains unverified from the direct IQ fields. [March single-IQ comparison](../examples/dec01/direct-acoustics/march-tone/README.md)

In a separate test of two known English statements, 24 held-out speakers contributed 384 natural utterances transmitted through authored IQ. The time pattern of the exact received EVS mode identified the spoken statement in 311 trials (81.0%). Original clip duration alone achieved 54.9%. Using the 22 visible octets as additional features achieved 78.1%. The two-class result measures how much speech timing survives this packet path. Open-vocabulary broadcast words remain unverified. [Word-identification control](../examples/dec01/direct-acoustics/sentence-rf/README.md)

For spontaneous Korean, 16 four-minute interviews passed through the complete IQ-to-waveform path with a model trained on English recordings. Median eSTOI was **0.229**, ranging from 0.175 to 0.266. With five known words and supplied boundaries, a classifier trained on clean speech recognized 29.5% from the estimated waveforms, 16.4% after a 20-second shift and 83.3% from the clean original. Direct classification of the received fields reached 50.8%. The rendered waveform loses lexical information that remains measurable in the fields. [Five-word receiver test](../examples/dec01/direct-acoustics/korean-word-rf/README.md) · [Rendered speech and independent verification](../examples/dec01/direct-acoustics/korean-word-rf/waveform/README.md)

The noisy AUDIO layout yields narrowly bounded excitation periods as well as gain and signed pulse positions. On 43 known Seoul speech intervals transmitted through two independent authored IQ files, applying those fields reduced 250–2,800 Hz waveform spectral error from 16.831 to 10.745 dB (12.739 dB after shuffling). Across 720 open recordings the longest uninterrupted run of this codec mode lasted 0.84 seconds. None reached the prespecified one-second speech test, and the longest Seoul examples contained interviewer audio or vocal noise. [Noisy AUDIO data and physical fields](../examples/dec01/direct-acoustics/gsc-excitation/README.md) · [Waveform measurements](../examples/dec01/direct-acoustics/gsc-excitation/waveform/README.md)

## December 1 results and earlier roadmap

**Single-IQ receiver status.** The ordinary command and its three-estimator diversity mode both completed on the two supplied recordings. Diversity assembled 121 complete groups at 3205 kHz and 131 at 6140 kHz. Both produced zero verified programme words. On an independently recorded 24-second November 19 raw CS8 excerpt, the same command reproduced 38,796 native MSC bytes from a separate sample partition. [Per-recording receipts](../examples/dec01/direct-acoustics/reception.json) · [Raw IQ replay](../examples/receiver-control/cs8-entry/README.md)

**Music.** In a 12-second November 27 passage, each original IQ independently supplied all 600 frames of input to a spectral estimator. Error against the historical programme reconstruction was 11.535 dB. The same interval gave 3.516 dB at the roadmap's 25% frame-erasure target and 10.488 dB at 75%. The newly decoded TCX long-term predictor intervals contained the strongest local repeat period of the comparison waveform on 220 of 235 scored frames, against 51.5% under a within-mode shuffle. The interval bounds are useful acoustic evidence even though rendered music still misses the target. External recordings contributed to 450 of the 600 historically supplied comparison frames. [Broadcast music score](../examples/dec01/direct-acoustics/on-air-music-quality/README.md) · [Period intervals on both frequencies](../examples/dec01/direct-acoustics/tcx-ltp-pitch/on-air/README.md)

**Speech.** On 2,612 labeled vowels from 16 held-out Korean speakers, pooling directly received fields gave 34.1% balanced accuracy at supplied vowel boundaries. Using the first octet alone gave 32.4%. A separate estimator trained on 64 minutes of Korean interviews obtained 0.151 eSTOI on the held-out Korean reading and 0.263 across four readings, against a 0.60 gate. A model of the changes in spectral bands gave 0.196 and 0.277 respectively. None qualified for broadcast speech playback. [Korean vowels](../examples/dec01/direct-acoustics/vowel-korean/README.md) · [Korean-trained spectrum model](../examples/dec01/direct-acoustics/seoul-spectrum/README.md) · [Spectral trajectory results](../examples/dec01/direct-acoustics/speech-modulation/README.md)

The receiver also estimates relative TCX music level from one IQ. On the same 12 seconds, relative gain estimates tracked the historical reference RMS in 527 TCX frames at rank correlation 0.704. Adjusting the rendered levels brought the whole-passage waveform correlation of frame RMS to 0.49 on both frequencies. The adjusted spectral errors remained about 11.68 dB. Using the received period ranges as a harmonic carrier produced 11.532 dB, still above the 75% erasure control. [Music level from one IQ](../examples/dec01/direct-acoustics/on-air-level/README.md) · [Harmonic synthesis](../examples/dec01/direct-acoustics/tcx-harmonic-carrier/README.md)

The complete 327.345-second November 19 CS8 recording yielded 235 complete groups with the default command and 236 with diversity. The fixed model exported 5,838 and 5,898 relative levels respectively. The short historical audio excerpt starts at 58.800 seconds within the longer historical MP3. Its offset in the IQ did not clear the registered timing controls, so this independent programme has coverage measurements and no verified quality score. [Holdout results](../examples/dec01/direct-acoustics/on-air-level/nov19/README.md) · [Full-input replay](../examples/receiver-control/cs8-entry/README.md#complete-november-19-recording)

The plan follows the [next-steps memo](next-steps-memo-2026-12-01.md). The memo came from four independent proposals, each checked by a verifier told to refute it. Changes since November 30:

The receiver can now read part of the speech excitation directly from IQ. A four-source development test synthesized speech from the directly carried octets and scored a median 0.245 eSTOI against the 0.60 listening gate. Providing the same synthesizer with the true spectral envelope from the reference PCM raised the median to 0.663. Estimating the envelope from IQ remains an open part of the speech roadmap. [Receiver results and controls](../examples/dec01/direct-acoustics/README.md)

PWxDev’s December 1 handoff reports recovery of 252 selected music groups in a separate recording. We checked its later speech pitch fields against the stock decoder and incorporated the directly observable ones into the receiver. On four development clips, a conditional replay with correct early spectral and pitch octets reached median eSTOI 0.582. On the November 27 music excerpt both EVS implementations agreed above 0.999 on every fully supplied group. [Issue #4 and independent checks](issue-4-handoff.md)

The receiver now reads eight lower excitation bands from eligible noisy AUDIO groups and can keep one Dream state through a 22.5-minute recording. The supplied 6140 kHz IQ yielded 511 observed low-band shapes, including one continuous run of 1.58 seconds. Adding independent speech to the spectrum estimator improved median eSTOI to 0.275. The Korean recording remained beyond the measured 75% equivalent-erasure limit. The roadmap’s IQ-only audio milestone remains open. [Direct band evidence](../examples/dec01/direct-acoustics/gsc-bands/README.md) · [Speech quality](../examples/dec01/direct-acoustics/speech-generalization/README.md) · [Long-input replay](../examples/receiver-control/long-iq-replay.json)

The latest 3205 kHz replay yielded two possible TCX gain values per frame over a continuous 10.54 s segment. All 810 comparable TCX frames in a separate November 27 excerpt agreed with the stock reference on the gain and noise sets. The directly observed speech interpolation weights and music gain fields improve parameter coverage. They supply limited information about the audible spectrum. Across five A1 music recordings, direct spectral estimates remained above 75% equivalent erasure. Even supplying the true full-resolution magnitudes to the tested 32-iteration phase reconstruction yielded 37.8% median equivalent erasure. The target is 25%. [Broadcast verification](../examples/dec01/direct-acoustics/tcx-observed/on-air/README.md) · [Music phase comparison](../examples/dec01/direct-acoustics/music-phase/README.md) · [Speech midpoint comparison](../examples/dec01/direct-acoustics/lsf-speech-check/README.md)

| Track | Status | Next | Decision point |
|---|---|---|---|
| **A3.1-T · TCX20 role 1** | **v2 frozen** ([protocol](../examples/dec01/a3t-v2/protocol.md), commit `3d19258`). On syn-dev at n_gate ≥ 4: 132 of 170 roles exact j5–j8, 0 wrong. Its j9 rule is safe only while the truth's class survives the gate: in truth-removed pools, all 16 of its j9 commits were wrong | **E1 about half done** ([protocol](../examples/dec01/a3t-v2-e1/protocol.md), commit `39eba87`): v2's gate on text-labelled DEV role 0 at 4–7 gate frames, 2,441 instances. 1,297 were recorded when it was stopped at the end of the December 1 session; about 7 h of run time remain. [Resume steps](handoff-2026-12-01.md#start-here-next-session) | E1's verdict chooses among v2, v2.1 (no widened beam, the expected outcome) and a v3. j9 on broadcast only if the whole-role truth failure rate is low |
| **TCX20 roles 2–3** | [Design note](../examples/dec01/roles23-design/design.md) complete (`150c90f`); not a registration | Build the checkpointed probe first (the note's option C): a role-3 registration costs about 63.5 CPU-h at K = 64, against a 36 CPU-h budget. Then role 3 anchored to the following role 0, then role 2 | Front end: continue at ≥ 70% truth-in-set, kill below 40% |
| **TCX20 j10** | Open. The gate never pins it, and a wrong j10 gives back about 20% of the gain | The sign bits need a new evidence type | — |
| **A3.H · HQ roles** | Behind TCX20. Stage 2 and acceptance need redesign | After roles 2–3 | Broadcast-like music needs it: TCX20 alone leaves 33% (nov27, oracle) |
| **A3.0** | **Dropped.** Params' confident calls cover 0.9% of role-1 j0–j4 bytes in `0x5x` groups | Replaced by a mode-aware role-1 fill (ACELP frames filled, TCX/HQ concealed) and A3.S Stage 1, the speech bit budget. [Frozen](../examples/dec01/a3s-fill/protocol.md) at `832cdc4`; runs after E1, with the owner's go-ahead | Ship the fill if it beats today's mode-blind fill by ≥ 3 points on music with speech eSTOI ≥ 0.48 |
| **B · key coverage** | 30% (session M) to 55% (session E) of live complete groups, against about 80% in archives | B0: reproduce the frozen carousel tool on DEV and test it against planted carousel edits. [Ready to freeze](../examples/dec01/b0-carousel/protocol.md); the freeze waits for the owner's go-ahead and the run for E1. The session-M rebuild waits for the owner's OK | Any wrong key stops the track |
| **E2 / E3 · held-out data** | Planned | E2: a sealed synthetic set with a broadcast-like mix. E3: a new prospective recording | E2 passes with 0 wrong in at least 300 commits; exactly 1 wrong means v2 is not adopted |
| **C · key sweep** | **Closed, null.** The seed scan finished all 18 generators with no match and was reviewed (merged in `c5af96f`) | — | A2's decision stands |

**What the 25% line means for this plan.**
- **Music:** no realistic near-term path reaches A1's 25% line on broadcast-like content. It needs TCX20 and HQ recovered on nearly all hidden roles. End to end, it also needs text-key coverage of at least about 0.75, against 0.30–0.55 measured live.
- **Speech is closer.** Exact early bytes recover most intelligibility.
- **Reporting rule:** keep the 25% line as the criterion within keyed streams, and report coverage-weighted figures beside it.

**Raw IQ already gives the service, the text and exact audio for role 0. The blocker is the 27 keystream bytes per 1.2 s group that the text never reveals.**

The first week's three registered studies answer the questions the roadmap hinged on:
- **No keystream shortcut found.** The key sweep (C) found no weak or trivially keyed construction behind the revealed keystream bytes, within its enumerated families, and its 2^32 seed scan over 18 library random-number generators found none either. C is closed. The project therefore treats the hidden bytes as not derivable from the counter.
- **In music, wrong hidden bytes cost more than missing ones.** The byte-sensitivity map (A1) shows that in music frames almost every masked byte must be exact, and that nothing short of exact bytes gets the stream below 25% equivalent frame erasure. Speech is more forgiving: filled late bytes beat concealment, and exact early bytes alone recover most intelligibility.
- **Whole groups cannot be singled out byte by byte (A2).** No evidence type put all 27 hidden bytes of a group at rank 1, in any of 22 groups, even with every other byte of the stream known. Single bytes often can be:
  - TCX20's first four bytes, when the role's other bytes are known, and mostly from the prefix alone;
  - bytes 4–8 only when the role's later bytes are known;
  - bytes 9–10 not at all.

  The registered outcome retires the per-group bit-exact milestone.

*Added later on November 30:* a group member's HQ blind-recovery handoff, our [review of it](handoff-review-2026-11-30.md), and the A3.H track it adds. That evening's development studies ([results](handoff-review-2026-11-30.md#results-of-plan-steps-24)) found that continuity on prefix-determined lines identifies TCX20 j5–j8 far better than A2's scores. TCX20 moves to the front of A3.1. A second round ([results](handoff-review-2026-11-30.md#round-2-results)) built a blind TCX20 role-1 pipeline. On synthetic music it commits exact j5–j8 in 132 of 170 roles with at least 4 gate frames (n_gate ≥ 4, a scope set after the results), with no wrong j5–j8 (95% upper bound 1.75% per role, 2.2% per commit). With fewer gate frames, wrong j5–j8 commits occurred in stress tests.

This page replaces the plan in the session notes. Where the work stopped, and how to pick it up, is in the [session handoff](iq-only-handoff-2026-11-30.md). Receiver integrations stay in [roadmap.md](roadmap.md). The mask-benchmark state is in the [mask-benchmark handoff](mask-benchmark-handoff-2026-11-30.md).

## Where each layer stands

| Layer | From raw IQ today | Evidence |
|---|---|---|
| RF → MSC packets | Works. How many groups come through depends heavily on the receiver | Session M, admitted groups per stream: Edogawa 6140 1,234, Yokohama 3205 317, Edogawa 3205 68. An early short Yokohama window barely decoded |
| Transport (counter, phase, groups) | Solved | 600/600 words on the clear test service, across a counter rollover; two receivers agree on all 10,560 directly carried bits |
| Text tail → `ks[0..15]` | Works when the text cooperates | Live, under the strict gates: about 30% of complete groups. Long archives with full carousel repeats: about 80%. Predicting the five role-1 bytes the text reveals (key bytes 11–15, benchmark T1), params scores 0.29–0.65 top-1 on real sets and 0.20–0.23 on `0x5x` mode groups |
| Role-0 audio (15 of 60 frames) | Exact wherever `ks[0..15]` is known | |
| The 27 hidden bytes (`ks[16..42]`) | **The blocker** | Params, the best frozen method: 0.22 top-1 per byte on the syn-dev hidden bytes (non-oracle, development set). In A2's oracle mode: 0.31 at L1 and 0.26 at L2. No group fully resolved |
| The keystream itself | No weak construction found (C closed) | [Key sweep](../examples/nov30/key-sweep/results.md): about 5.0 × 10^12 tuples in four families and 5.24 × 10^13 seed-scan windows (as enumerated) over 18 library generators, all null and all reviewed |

## Week-1 decision gates

### C · Is the keystream a weak construction?

**No hit. C is closed.**
- 3GPP ciphers, 42 block-cipher configurations, hashes, HMAC and RC4 were tried under dictionary and counter-derived keys.
- So were AES-128 and SM4 under every 32-bit key in nine encodings, MT19937 and 48-bit LCG streams, and time seeds wider than 32 bits.
- None reproduces `ks[0..15]` on the 865 exact-label March keys.
- The seed scan tried every 32-bit seed of 18 library generators under up to 8 byte-extraction rules, at offsets 0..64 at stride 1 (less at stride 3 and in the Python `randrange` stream). The generators include MSVC, glibc, MINSTD, java.util.Random, .NET, MT19937 with three seedings, xorshift, splitmix64 and xoshiro256**. None reproduces any of its nine real targets.
- Each of these five families passed known-answer tests, found planted keys and was reviewed independently.
- The stateful family's counter-derangement negative control flagged once. The review read this as a chance extreme, and the report discloses it.

The SM4 half of the 32-bit-key search finished after the first write-up, with no match, and its independent review says the null stands.

The seed scan was interrupted twice by container restarts and resumed each time. It finished at 04:38 UTC on 2026-12-01, with no match, and its independent review says the null stands. Its stride-3 and Python `randrange` coverage is shorter than registered, which the report discloses with the other gaps.

As registered, the screening corpus includes keys from the benchmark TEST captures and from the transfer split (the March dumps). The sweep reads keys, counters and text, never audio. A hit would have ended those sets' use as held-out data for mask methods. With no hit, their status is unchanged, and no mask method has read them.

**Decision.** Treat the keystream as sound. The routes to the hidden bytes are:
- codec redundancy (A2, A3);
- external reference audio (D), for which the November 27 FM/CD masks are the precedent;
- outside this project's scope, a key from an authorised receiver.

The details are in [the key-sweep results](../examples/nov30/key-sweep/results.md).

### A1 · How much does a wrong hidden byte hurt?

**Impulse map (one corrupted role in a clean history):**
- **TCX20** (35% of broadcast frames) is exact-or-conceal up to byte 9: a near miss is worse than concealing the role.
- **HQ** (27%) needs bytes 1–5 exact.
- **ACELP speech families** (35%) hinge on payload byte 6 (j = 2). Single late bytes cost little, but jointly about six exact bytes are needed before guessing beats concealment.

**Steady state (every group in the receiver's real state):**
- Concealing the hidden roles gives 62–69% equivalent i.i.d. frame erasure, which is about today's receiver.
- No strategy without exact bytes reaches 25%.
- The best strategy without any exact hidden byte fills role 1 from a neighbouring frame and conceals roles 2–3. In speech it gives eSTOI 0.49 and 51–54% equivalent erasure.
- In speech, exact bytes j ≤ 4 of the hidden roles, with the late bytes filled from a neighbouring frame, give eSTOI 0.76 against 0.32 for concealment. In music the same gives nothing.

**Decision (registered rule).** Exact bytes are required for any perceptual milestone at these levels, so the next method must recover bytes exactly, not approximately. A receiver can still choose per frame from the clear mode byte: conceal TCX and HQ role frames it cannot resolve, and decode ACELP frames once their early bytes are right.

The details are in [the A1 results](../examples/nov30/byte-sensitivity/results.md).

### A2 · Can the hidden bytes be singled out?

**Oracle ladder.** All 256 values of one hidden byte were decoded and ranked by six scores that use no reference audio. Three levels of what else is known:
- **L0:** every other byte of the stream;
- **L1:** the other hidden roles erased, as in a receiver, but the target role's own other bytes known, including its later hidden bytes;
- **L2:** only the bytes before this one in the role.

| | L0 | L1 | L2 |
|---|---|---|---|
| Hidden byte at rank 1, best single score (census-weighted) | 0.44 (combined) | 0.33 (combined) | 0.26 (params) |
| All 27 hidden bytes of a group at rank 1, any score | 0 of 22 | 0 of 22 | 0 of 22 |
| All 11 bytes of a role at rank 1, any score | 0 of 136 | 0 of 136 | 0 of 104 |

**What else it shows:**
- **Not a codec limit.** Wrong values almost never decode identically to the truth: 24 of 4,136 items have any bit-identical wrong candidate. The bytes are there to find. What is missing is a way to tell the right decode from 255 wrong ones without reference audio.
- **Late bytes need the later bytes.** In TCX20, bytes 4–8 are must-exact in A1. These scores identify them 0.62–0.81 of the time at L1, but only 0.02–0.50 at L2. Byte-by-byte recovery with these scores cannot get them. Inferring a role's late bytes jointly might.
- **Confident calls are reliable.** Params' calls at a maximum probability of at least 0.98 cover 11% of the hidden bytes at L1, and all 111 were right. At L2, where the role's later bytes are unknown, they cover 5.7%, and all 44 were right. On the benchmark sets, params' byte calls at the registered T(bytes, 0.995) threshold, on role-1 bytes j0–j4, were wrong at most 3 times per set ([mask-benchmark handoff](mask-benchmark-handoff-2026-11-30.md)).

**Decision (registered rule): retire.** The per-group bit-exact (60/60) milestone is not attainable from codec redundancy with these evidence types. The rule is conditional on C staying null.

How the outcome was reached:
- **The registered analysis was undetermined.** Float16 storage left the ties of one discrete score unresolved.
- **The registered rules on exact float32 values give retire.** The float32 values come from an unregistered but exact resolution step, checked by re-decoding 594 items.

Two caveats:
- **It is a lower bound.** A joint method or a new evidence type could do better.
- **Small joint sample.** The joint figure rests on 22 groups from 9 sources, so rates of about 13–16% or more are not excluded.

The details are in [the A2 results](../examples/nov30/identifiability/results.md).

## Revised roadmap

**The milestone changes from bit-exact to perceptual.** The target becomes listenable audio, measured as A1 measured it:
- equivalent i.i.d. frame erasure;
- for speech, eSTOI.

**The baseline to beat** is the best strategy that recovers no hidden byte. Measured in A1's harness, it fills role 1 from a neighbouring frame and conceals roles 2–3:
- **speech:** eSTOI 0.49, 51–54% equivalent erasure;
- **music:** concealment's 64%.

Today's receiver, which conceals all hidden roles, is worse: eSTOI 0.32 and 62–69%. Every A3 step must show a gain that comes from committed hidden bytes, so it is compared with the same policy with its commits removed. Exact bytes stay the means, because A1 shows that near misses in TCX and HQ are worse than concealing.

**A3 · Confidence-gated partial decode, then whole-role inference (weeks 2–6).**
1. **A3.0, the cheap step (week 2).** Decode with what is already reliable, conceal the rest, and measure the steady state with A1's tools. The policy, chosen per role frame from the clear mode byte:
   - commit params' calls at ≥ 0.98 on hidden bytes;
   - decode ACELP role frames once their early bytes (j ≤ 4) are committed, with the late bytes filled from a neighbouring frame;
   - conceal TCX20 and HQ role frames whose must-exact bytes are not all committed.

   A3.0 can gain only in ACELP role frames. Params never makes a confident call on TCX20 j5–j9, so TCX20 and HQ hidden-role frames stay concealed until A3.1. The committed TCX20 j0–j3 become the prefix that A3.1 conditions on.
2. **A3.1, whole-role inference for the late bytes.** Search a role's late bytes jointly across its 15 frames, or marginalise over them, scored with params-style field priors plus the acoustic evidence.
   - **In scope:** TCX20 j4–j8, and the other families' must-exact bytes.
   - **Why there:** A2 says the information is there. The same scores reach 0.6–0.8 per byte when the later bytes are known.
   - **Output per role:** commit, fill or conceal, from calibrated confidence.
   - **Development result (evening of November 30).** A new score was tested on syn-dev role 1 at L2: continuity, against the text-known role 0, on the spectral lines that the bytes before the target already fix. It ranks the true byte first for j5–j8 in 0.78 / 0.87 / 0.82 / 0.68 of items. A2's best L2 scores reached 0.04 / 0.02 / 0.10 / 0.31, on different items.
     - The verifier's exploratory blind sequential beam (width 5, no gate) got all four bytes right in 70 of 100 syn-dev role-1 cases.
     - The TCX20 arithmetic coder's exact termination gives a joint j4–j8 constraint on frames without ctx-HM. It is weak for j9 and gives nothing for j10.
   - **Round 2 (late November 30): a blind role-1 pipeline, A3.1-T.** It runs a beam over j5–j7, then every (j8, j9) under the exact gate, then selects on cross-role continuity and accepts only if same-role continuity agrees. As frozen it ran at n_gate ≥ 2. The verifier found it safe only for roles with at least 4 TCX20 frames free of ctx-HM (n_gate ≥ 4), a scope set after the results. On those syn-dev roles, pooling the study and the verifier's rerun, it committed exact j5–j8 in 132 of 170 and abstained on the rest, with no wrong j5–j8 (95% upper bound 1.75% per role, 2.2% per commit). [Results](handoff-review-2026-11-30.md#round-2-results)
     - j9 was wrong in 6 of those 132 commits, so commit it only when no other gate-surviving class shares the selected j5–j8. j10 stays unresolved.
     - At n_gate 2–3, wrong prefixes get through the gate (1 of 6 natural roles), and in a stress test 2 of 58 truncated runs committed a wrong j5–j8 past every check.
     - A separate value study used oracle-exact commits in A1's harness. Role 1 alone never reaches the 25% line. With oracle-exact TCX20 commits on roles 1–3, a wrong j10 on roles 1–2 (role 3's j10 is clear) gives back a median 20% of the gain at frame level and 16% under whole-role output (14% for role 1 alone). HQ's j10 fill costs far less (1–4% at frame level). Even a fully random HQ j10 cost only 3–5% of the frame-level HQ gain in the first studies, because j10 matters far less in HQ frames than in TCX20 frames, where it changes decoded magnitudes.
     - Next: freeze version 2, then roles 2–3 with the recovered role 1 as reference, then evidence for j10. [Plan](handoff-review-2026-11-30.md#next-steps)
3. **Gate and A4.** Register and freeze each step before it sees held-out data. Neither step touches sealed data until it beats the no-recovery baseline on synthetic dev data. The perceptual claim is then scored once on the still-sealed syn-test set, which has exact truth for the hidden bytes (A4). A prospective recording has no labels for the hidden bytes, so it can only test a method against reference audio where some exists.

**A3.H · HQ whole-role recovery (added later on November 30).** A group member's pipeline scores pre-normalisation TCQ pulses by cross-role continuity and recovers whole HQ roles jointly. On its one demonstrated group, an exact encoder-consistency gate and a same-role continuity statistic, which it never selected on, both support the claimed key. All but 3 fine-gain bits are locally unique. It reaches 1.2% of groups with GSC frames and 26% in the pure-HQ extension. It needs its own registration, a measured false-accept rate, and held-out data. The same two evidence types, prefix-determined coefficients and encoder canonicality, are A3.1's hypothesis for TCX20. [Review and plan](handoff-review-2026-11-30.md).

*Status after the first development studies (evening of November 30).*
- **The blind pure-HQ pipeline does not work as specified.** Its byte-wise Stage 2 lost the truth in all 9 roles that reached it with an oracle previous role. Without that oracle (role 1), it put the truth in its top 2 in only 2 of 9. The bands that carry continuity are decoded last. Stage 2 must be replaced before a freeze.
- **The final selection rule made no wrong accept while the truth's prefix was in the pool** (0 of 26 synthetic cases with competition, oracle front end). It selects on cross-role continuity and accepts only if same-role continuity agrees. It still needs an absolute floor.
- **In A1's harness, exact HQ commits cut music equivalent erasure.** The commits are an oracle, with no false accepts priced, compared against the same all-conceal policy without them. The cut is 5–10 points in HQ-sparse sources and 39 points in one HQ-heavy source. Filling the 3 fine-gain bits costs a few percent of that gain.

*Status after round 2 (late November 30).* All of it is development evidence on syn-dev role 1 in condition B (true j0–j4, text-known role 0).
- **Stage 4 is now cheap.** A probe that checkpoints the reference TCQ decoder enumerates a role-1 prefix in 6–9 s on one process, against about 220 s on two, and is bit-exact.
- **Stage 2 is better but not fixed.** A Stage 2 that defers each byte's decision by one byte ("d2") hands the truth to Stage 4 in 13 of 20 evaluation roles, against 7 of 20 for the old beam on the same 20 roles, each handing its top 16 prefixes to Stage 4. All 5 librosa-brahms roles were lost.
- **Acceptance is the new blocker.** End to end, over 20 roles, the rule gave 1 exact, 0 wrong and 19 abstentions with the absolute floor, and 4, 1 and 15 without it. Same-role agreement usually fails by chance in large pools, so the rule needs a redesign. The floor has to stay until a replacement beats it.
- A3.H now sits behind A3.1-T.

**B · Text-key coverage (start week 2).** Without `ks[0..15]` a group loses role 0 too, so coverage multiplies every gain above. The aim is to close the gap between about 30% live and about 80% in archives. The means:
- a CRC-constrained record search with a language model;
- templates from the bulletin archive;
- handling of carousel period changes.

CRC support does not guarantee a correct key. The exact TCX20 and HQ gates fail on half or more of the role-0 frames in 11 of 1,700 DEV groups, so B should run them as a key audit.

**D · Reference audio (whenever matching windows exist).** Wrong values almost never decode identically, so a good enough reference could separate them. Reference audio is the evidence type the six A2 scores lack.

What exists already:
- **A positive precedent.** On November 27, FM and CD copies of the same performance recovered seven full TCX masks, 105 frames ([mask validation](nov27-mask-validation.md)).
- **AM as a weaker reference.** Simultaneous AM sits on the same clock in one IQ stream, but it is degraded, and it carries the same programme only in some windows.
- **The one direct AM test was unresolved.** A group member scored two hidden low bits against AM, with four candidates per test. The correct value came uniquely first in 3/15 and 1/15 held-out groups.

The next measurement:
- AM-referenced identifiability on matched windows;
- an automatic detector that turns the mode on only when role-0 audio matches AM.

**E · Receiver (once A3.0 beats the no-recovery baseline).** The pieces:
- one command from IQ to text, audio and a coverage report;
- streaming with a persistent decoder;
- soft-decision combining across receivers.

The KiwiSDR, Dream and DecDRM integrations in [roadmap.md](roadmap.md) follow.

**C · Closed.** The 2^32 seed scan finished with no match and was reviewed, so A2's decision stands and the key side stops here. Optional follow-ups from the seed-scan review are listed in the [session handoff](iq-only-handoff-2026-11-30.md).

### Single-IQ music estimate on the November 27 passage

`--estimate-music` renders the native word timeline through a donor-trained 32-band estimator and a 20 ms phase-consistency reconstruction. Each November 27 frequency independently yielded the same 600 estimated music frames. Low-band spectral distance fell from **11.094 to 10.041 dB**, or 72.40% interpolated equivalent erasure on the historical curve. The 75% endpoint is 10.488 dB and the 25% target is 3.516 dB. All three held-out public music recordings improved with the coarse renderer. The tested 159-bin spectral-detail prediction increased the error to 10.224 dB on air. Even true bin magnitudes with the original receiver noise phase yielded 7.392 dB in the offline control. [Registered music study](../examples/dec01/direct-acoustics/music-error-budget/README.md) · [Receiver playback, coverage and clean replay](../examples/receiver-control/estimated-music/README.md)
