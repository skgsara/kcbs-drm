# Which notes survived in *Mother’s Voice*?

The 110-second ordinary IQ listening waveform identified the performance in the earlier catalogue search. In this source comparison it matched the singer’s fundamental frequency on **2 of 58** jointly measurable 20 ms frames. Its measurable notes agreed more often with the bass. The separate single-IQ repeat-rate tone provided stronger evidence of bass pitch. None of the five tested outputs or internal paths established the singer’s melody or the words. [Hear the ordinary mixed waveform](../mothers-voice-native-0-110s.flac) · [Hear the existing repeat-rate tone over the identical 110 seconds](mothers-voice-repeat-rate-0-110s.flac) · [Catalogue timing evidence](../README.md)

Both files preserve the same 8.92 seconds of RF gaps. Only the broadcast IQ supplies their audio. The correct archive clock was fixed at 147.95 seconds before opening the 132-second reference crop for separation. Its vocals and bass served as offline targets. The two 55-second halves remained separate when applying circular ±2-second shifts. An absolute pitch match falls within one semitone. [Registration](protocol.md) · [Source and receiver hashes](results.json)

| Native path, 0–110 s | Singer pitch hits / eligible | Bass pitch hits / eligible | Bass best wrong time | Bass best wrong octave | Distinct words, bass / singer hits |
| --- | ---: | ---: | ---: | ---: | ---: |
| Ordinary signed mix | 2/58 (3.4%) | 66/127 (52.0%) | 31.7% | 33.9% | 18/2 of 46 |
| Numeric repeat rate | 107/990 (10.8%) | 1,107/3,657 (30.3%) | 12.6% | 21.5% | 116/67 of 684 |
| Numeric rate on TCX words | 0/515 | 698/1,504 (46.4%) | 20.3% | 31.9% | 93/0 of 375 |
| Signed repeat-rate tone | 19/824 (2.3%) | 1,034/3,053 (33.9%) | 14.5% | 22.0% | 109/9 of 584 |
| Signed tone on TCX words | 0/489 | 683/1,435 (47.6%) | 21.2% | 31.4% | 91/0 of 364 |

Distinct frames have measurable candidate, vocal and bass pitches and a separation exceeding two semitones between the reference components. The signed tone passed the absolute pitch, displaced-time, octave and 75-distinct-frame role tests for **bass**. Its 95% whole-second bootstrap interval for the advantage over the stronger time shift was **11.6 to 24.4 percentage points**. The ordinary mix passed the earlier 25-distinct-frame rule, with just 46 distinct frames. Its interval for the same advantage ran from **−1.0 to +38.0 points**. Across all 5,054 received words the ordinary mixture supplied only 146 pYIN-measurable pitches. These denominators limit the inference for the released mixed audio. [Full denominators, bootstrap and matched-coverage controls](results.json)

The halves differed. The ordinary mix matched bass on 60/80 eligible words in the first 55 seconds and 6/47 in the second. The signed tone matched bass on 772/1,587 and 262/1,466 respectively. In the second half its octave-displaced match reached 33.9%, above its exact 17.9%. The adjacent 110–125 second interval had failed the earlier fingerprint clock tolerance and was scored separately at its original clock. There the ordinary mix matched bass on 4/39 and the tone on 25/225. No adjacent arm passed. [All intervals and octave alternatives](results.json)

## Rising and falling notes

The eight known-source test recordings gave 441/464 absolute matches for the isolated singer and 915/959 for the isolated bass. Only one transition per known role changed by at least 25 cents on both tracks between adjacent 20 ms words. Those controls could not validate the adjacent-word direction test. A separately registered half-second note interval yielded **97.1%** balanced rise/fall accuracy on 84 known vocal transitions and **97.3%** on 204 known bass transitions. The strongest wrong-time values were 61.1% and 32.9%, respectively. The half-second horizon was chosen using only the held-out known-source controls before inspecting the solo performance stems. [Adjacent-frame control](direction-controls.json) · [Half-second protocol](note-interval-protocol.md) · [Known-source half-second controls](note-interval-controls.json)

On the 110-second broadcast the signed tone reached **56.5%** balanced accuracy on 456 bass transitions. The better wrong-time result was **67.4%**. The ordinary mix supplied only four eligible half-second bass transitions. In the first half the numeric rate alone reached 77.1% bass-direction accuracy on 316 transitions versus 65.4% displaced. Its advantage over the singer on distinct absolute-pitch frames was 9.3 percentage points, below the required 15. None of the five paths passed the combined 75-distinct-word, absolute-pitch and calibrated direction criteria on the complete primary interval. [Complete half-second tables](note-interval.json) · [Adjacent-word tables](direction.json)

## Level changes

Across 504 fully received 200 ms bins, the signed mixed waveform’s 300–3000 Hz envelope had partial correlation **0.511 with vocal level**, after controlling for accompaniment. Its stronger wrong-time correlation was 0.378. The corresponding accompaniment comparison was 0.662 against 0.585. The measured leads of 0.133 and 0.078 both fell below the preregistered 0.15. The reference stems can contain leakage and envelope correlations cannot establish words. [Per-half energy and time controls](results.json)

The numerical audit independently counted pitch and direction decisions, recovered the power envelopes using a one-sided periodogram, and compared all 3,520,000 signed excerpt samples with the already emitted oscillator. [Verification receipt](verification.json) · [Reproduction instructions](reproduce.md)
