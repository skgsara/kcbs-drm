# Lead-vocal pitch from the received EVS octets

On 50 held-out polyphonic studio recordings, the estimator recovered the singer’s absolute pitch within 50 cents on **80 of 3,035 measured vocal frames (2.64%)**. The receiver’s existing repeat-rate tracker recovered 129 (4.25%). The registered transfer criterion required 20% accuracy and superiority to both the existing tracker and time-displaced estimates. This study establishes a studio diagnostic and leaves the KCBS lead melody unverified. [Protocol](protocol.md) · [Results per track](results.json)

| Held-out studio measurement | Estimate | 95% paired track bootstrap |
| --- | ---: | ---: |
| Singer pitch within 50 cents, counting abstentions as misses | 2.64% | 0.87–4.88% |
| Strongest of four ±1 s and ±2 s time shifts | 0.96% | 0.40–1.95% |
| Existing repeat-rate tracker | 4.25% | 1.84–6.87% |
| Aligned gain over strongest shift | +1.68 percentage points | 0.00–3.28 |
| Aligned gain over existing tracker | −1.61 percentage points | −3.29 to −0.16 |
| Voicing precision | 47.7% | 33.2–58.5% |
| Voicing recall | 19.1% | 9.8–27.9% |

The model emitted estimates on 1,214 of 16,500 scored frames. Voice and estimate coincided on 579, with 80 pitch matches (13.8%). On 1,223 frames where the vocal and bass pitches differed by at least two semitones, it matched the singer 19 times and the bassist zero times. Eight test excerpts had previously calibrated an independent pitch measurement. Across the other 42 recordings the estimator reached 3.02%, against 4.88% for the existing tracker. The independent implementation reproduced 700 per-track counts, 600 ratios and all twelve bootstrap intervals. [Independent audit](audit.json)

The training used 90 unrelated studio tracks after removing training artists who also appeared in the official test split. Original and ±2-semitone time-scaled mixtures produced 89,460 scored training frames. A stock EVS encoder encoded each mixture, and the estimator saw only the 22 carried octets and their public pitch fields. Separate studio vocal and bass stems supplied supervised F0 and voicing. Those pitch labels depend on pYIN confidence and relative stem level. The sixty-four-channel temporal model produced all fifty test forecasts before the independent studio targets were measured. [Training record](training.json) · [Code hashes](method.json) · [Forecast seal](forecasts.json) · [Reproduction](reproduce.md)

The 6.8-second listening example renders the first test track with at least 25 predicted voiced frames, selected before scoring. On *Arise – Run Run Run* the oscillator sounded on 61 of 340 frames. An independent fit to the signed samples recovered the requested tone within 0.005 cents on every sounding frame and reproduced all 108,800 samples exactly. The estimate matched the studio singer on zero of 99 measured vocal frames after edge trimming. [Studio forecast WAV](studio-holdout-forecast.wav)
