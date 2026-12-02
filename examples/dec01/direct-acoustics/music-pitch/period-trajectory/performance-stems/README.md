# The IQ pitch track follows the bass in the November 19 duet

In *Longing Is My Happiness*, the ordered repeat-rate track from one 6140 kHz IQ recording followed the bass fundamental within one semitone on **630 of 1,555** jointly measurable 20 ms frames (40.5%). Shifting the bass reference two seconds earlier or later gave 11.8% and 14.7%. On 280 frames where the separated bass and vocal fundamentals were both measurable and differed by more than two semitones, the track matched bass on **83** frames and vocals on **15**. The difference met the registered source-identification criterion. The vocal part itself fell below the performance-level pitch threshold. [Predeclared protocol](protocol.md) · [Complete results](results.json)

The two consecutive November 27 intervals from a single 3205 kHz IQ also showed bass correspondence against the independently released instrumental CD. At the original clock the ordered track matched **325/428** frames (75.9%). A common-denominator check retained 93 frames measurable at all three times and gave 71 matched, 2 early and 16 late. The small signal assigned to the vocal channel by the separator on this instrumental supplies a measure of leakage. [Frozen single-IQ query identities and clocks](queries.json)

| Performance and measurement | Bass within one semitone | Bass reference 2 s early | Bass reference 2 s late | Query shifted down / up one octave |
| --- | ---: | ---: | ---: | ---: |
| November 19, signed default music | 64/73 (87.7%) | 7/65 (10.8%) | 4/50 (8.0%) | 0/73 · 0/73 |
| November 19, ordered repeat-rate track | 630/1,555 (40.5%) | 185/1,565 (11.8%) | 228/1,551 (14.7%) | 85/1,555 · 26/1,555 |
| November 19, ordered track on TCX-supported frames | 413/698 (59.2%) | 76/655 (11.6%) | 139/620 (22.4%) | 80/698 · 6/698 |
| November 27, signed default music | 65/71 (91.5%) | 15/42 (35.7%) | 5/32 (15.6%) | 0/71 · 0/71 |
| November 27, ordered repeat-rate track | 325/428 (75.9%) | 98/428 (22.9%) | 68/428 (15.9%) | 12/428 · 0/428 |
| November 27, ordered track on TCX-supported frames | 191/223 (85.7%) | 23/159 (14.5%) | 19/166 (11.4%) | 2/223 · 0/223 |

The **default full music WAV missed the 75-frame coverage minimum on both performances**. Its bass matches came from 73 of 2,300 November 19 timeline frames and 71 of 1,200 November 27 frames. In the duet, 66 of the 73 jointly measurable frames came from the first 10-second window. Its signed music output and separated vocal had only two jointly measurable frames, neither within one semitone. These observations support isolated audible bass estimates. They leave continuous bass transcription, a recovered vocal tune and the roadmap’s programme-audio quality criterion unverified. Across the duet's one-second bootstrap blocks, the ordered-track exact bass hit fraction had a 95% interval of 31.5–50.0%, with a matched-minus-stronger-displacement interval of 14.2–36.4 percentage points. [Seven individual intervals and same-denominator controls](results.json)

## Independent reference and calibration

The two source performances entered only the offline evaluation. The listening WAVs used the 119-source spectrum-plus-bass playback. Each ordered track had the same observed-word projection hash as its listening WAV. The four November 19 windows and final six seconds kept the previously published clocks. The November 27 CD origin kept its previously registered fractional-sample offset at 32 kHz. The official training-only MUSDB-HQ Hybrid Demucs separated the performance references into vocals, bass, drums and other instruments. The score compares the reliable pitch of the vocal and bass stems. A duet vocal stem can contain two concurrent voices. [Reproduction and source provenance](reproduce.md)

Blind probes from eight separate MUSDB test-set studio multitracks checked the method using the independently supplied vocal and bass performances. The separator and pYIN matched the vocal probes on **441/464 (95.0%)**, against 11.6% and 8.9% displaced. They matched the bass probes on **915/959 (95.4%)**, against 18.4% and 18.1% displaced. When both stems were measurable at distinct pitches, 176/182 vocal probes matched vocal and 0 matched bass. On bass probes, 189/197 matched bass and 0 matched vocal. A second scalar implementation independently reproduced all 444 registered hit and denominator pairs. [Blind control results](results.json) · [Independent count verification](verification.json)

## The separately selectable signed tone

The monophonic repeat-rate WAV followed the independent bass within one semitone on 579 of 1,287 measurable duet words (45.0%) and 305 of 363 November 27 instrumental words (84.0%). On the 226 duet words where vocal and bass had distinctly different measurable pitches, it followed the bass 62 times and the voice four times. Both excerpts preserve their original IQ-only sample times. They isolate the frequency estimated by the receiver. [Listen to the 46-second duet tone](duet-repeat-rate.wav) · [Listen to the 24-second instrumental tone](instrumental-repeat-rate.wav) · [Signed-waveform checks](oscillator.json)
