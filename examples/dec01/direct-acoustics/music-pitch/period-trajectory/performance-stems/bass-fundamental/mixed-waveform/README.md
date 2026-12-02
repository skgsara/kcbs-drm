# Does the estimated bass improve the complete signed music?

Adding the studio-estimated bass partials improved spectral agreement for **all 16 previously unseen studio artists**. On real KCBS recordings it increased broadband error in every primary comparison, including both November 19 songs and both independently timed November 27 CD windows. The historical *My Happy Country* error rose from **8.928 to 8.971 dB**. A second method that partly replaced the existing low frequencies scored 8.909 dB there, but its studio calibration selected zero and moving its notes by two seconds scored better. The production listener retains the 10 ms music model. [Production music calibration](../../../../../music-donor-spectrum/artist-diversity/half-hop/README.md) · [Registered replacement study](protocol.md) · [Registered additive study](additive/protocol.md)

## Actual broadcast waveforms

Each cell gives broadband / low-band log-spectral error in dB. Lower values indicate closer agreement. The broadband measurement spans 50–7950 Hz in 20 ms windows. The low-band measurement spans 50–337.5 Hz in 80 ms windows. The two estimates use the same signed baseline, native clock, per-reference gain and reception gaps. The shifted control moves the estimated bass notes by two seconds within each uninterrupted run and adds their harmonics using the same local signed phase and gain rule.

| Waveform and fixed independent target | Default | Replace at 1/8 | Add at 1/2 | Add shifted notes at 1/2 |
| --- | ---: | ---: | ---: | ---: |
| November 27, 12 s historical comparison | 8.928 / 14.476 | 8.909 / 14.047 | 8.971 / 14.951 | 8.958 / 15.044 |
| November 27, same 12 s against CD | 10.518 / 17.710 | 10.487 / 17.091 | 10.572 / 18.278 | 10.556 / 18.364 |
| November 27, following 12 s against CD | 15.657 / 27.404 | 15.607 / 26.657 | 15.725 / 28.198 | 15.710 / 28.203 |
| November 19, 6 s of *Longing Is My Happiness* against the public master | 9.357 / 14.018 | 9.361 / 13.731 | 9.364 / 14.292 | 9.360 / 14.342 |
| November 19, 110 s of *Mother’s Voice*, including gaps | 16.614 / 19.534 | 16.608 / 19.184 | 16.634 / 19.832 | 16.627 / 19.910 |
| Same solo, 101.08 s of received words | 11.861 / 13.573 | 11.853 / 13.191 | 11.882 / 13.897 | 11.875 / 13.982 |

The duet score uses the complete native receiver output before cropping the six-second comparison. Its 9.357 dB baseline differs slightly from the historical 9.373 dB score computed with a shorter synthesis context. The same full-context baseline applies to all arms here. [Every fixed target and replacement control](spectra.json) · [Every additive, displaced, rounded and matched-shelf control](additive/spectra.json)

## Bass notes audible in the complete signed music

A pitch tracker measured the complete signed output against the bass fundamental in independently aligned performance stems. Adding the estimated harmonics increased one-semitone hits from **61 to 94 of 1,555** eligible 20 ms words in the duet, and from **52 to 122 of 3,657** in the solo. The paired gains were 2.12 and 1.91 percentage points, with one-second block-bootstrap 95% intervals of 0.81–3.63 and 0.61–3.55 points. Both fell below the registered three-point criterion. Rounding the earlier receiver's notes yielded 93 duet hits and 134 solo hits. Adding partials also made more words measurable, from 70 to 128 for the duet and 96 to 299 for the solo. Accuracy among measurable words fell from 87% to 73% and from 54% to 41%. [Complete fixed-denominator and conditional results](additive/pitch.json) · [Partial replacement scores](pitch.json)

Each stereo excerpt places the original estimated music on the left and the added bass on the right, at identical signed gain. The clips contain only receiver audio. [November 19 duet, 20–35 s](additive/duet-default-left-added-right.flac) · [November 19 solo, 55–70 s](additive/solo-default-left-added-right.flac) · [November 27 primary comparison, 2.4–14.4 s](additive/3205-default-left-added-right.flac)

## Studio calibration and independent artists

The model learned amplitudes for up to four harmonics from recorded studio bass stems and normal stock-encoded mixtures, using 22,440 native words across 66 artists. At each received word it combines the predicted bass note with the existing signed receiver phase. A fixed filter confines the correction to the low frequencies. The first formulation replaces part of the existing 35–350 Hz signal with those harmonics. The second preserves that signal and adds the partials. The additive formulation was registered after the development artists selected zero replacement and before either fresh studio or broadcast result was scored. [Training and source identities](inputs.json) · [Amplitude model](weights.npz) · [Replacement fit](fit.json) · [Additive fit](additive/fit.json)

The 16 development artists selected 1/2 for the additive method. It reduced their median low-band error by 0.549 dB and broadband error by 0.040 dB. They selected zero replacement. The smallest predeclared substitution, 1/8, increased their errors by 0.624 and 0.052 dB respectively. The following gains are default error minus candidate error. Counts give the number of artists with positive improvement.

| Held source group | Replace, broadband | Replace, low | Add, broadband | Add, low |
| --- | ---: | ---: | ---: | ---: |
| Next 16 unseen MUSDB18 studio artists | −0.038 dB, 0/16 | −0.392 dB, 2/16 | +0.030 dB, 16/16 | +0.355 dB, 16/16 |
| Existing 16 FMA holdout artists | −0.028 dB, 2/16 | −0.268 dB, 3/16 | +0.024 dB, 13/16 | +0.220 dB, 12/16 |

On fresh studio artists, the additive broadband gain had a 95% artist-bootstrap interval of +0.025 to +0.034 dB. The low-band interval was +0.293 to +0.450 dB. A simple boost of the existing low frequencies, matched to the energy of the added harmonics, beat the note-based addition in 11 of 16 studio recordings with a median 0.354 dB advantage. On the primary broadcast comparison, shifting the proposed notes in time also yielded lower broadband error than placing them at the intended times. [Sealed replacement waveforms](forecasts.json) · [Sealed additive waveforms](additive/forecasts.json) · [Held target identities](targets.json)

## Independently measured performance notes

A separate diagnostic supplied confident bass frequencies measured from the CD at 328 of 600 words in the November 27 primary passage and 100 of 600 in the following one. The underlying receiver, harmonic amplitudes and synthesis phase were fixed. The historical full-band error moved from 8.9709 to 8.9685 dB after adding the measured notes, compared with 8.9279 dB for the production waveform. The corresponding low-band error moved from 14.951 to 14.882 dB, compared with 14.476 dB for production. The next CD window gave full-band errors of 15.7249 dB with estimated notes and 15.7250 dB with master notes. Frequency guidance alone at these positions leaves most of the spectral error in this renderer. [Independent bass labels and waveform hashes](additive/reference-cd.json) · [Diagnostic design](additive/reference-note-protocol.md)

The same substitution used 1,555 independently measured notes in *Longing Is My Happiness* and 3,657 in *Mother’s Voice*. In the signed broadband mixture, correct fundamental hits rose from 94 to 96 for the duet and from 122 to 131 for the solo. Among words where the tracker returned a fundamental, accuracy rose from 73% to 90% and from 41% to 74%. It returned fundamentals on fewer words in both cases. On the 6 s duet comparison, measured notes reduced low-band error from 14.292 to 14.037 dB, compared with 14.018 dB for production. On the 101.08 received seconds of the solo, the corresponding numbers were 13.897, 13.707 and 13.573 dB. More accurate fundamentals can make audible notes more reliable, while the fixed partial levels and signed carrier still miss the music-error target. [Per-performance measurements, clocks and signed hashes](additive/reference-notes.json)

## Raw IQ replay

The research entry point ran the normal receiver from the November 27 3205 kHz IQ, consuming all 360,000 complex samples. It produced 1,320 consecutive native words and a 26.4-second, 32 kHz study WAV. An independent comparison matched all **844,800 signed samples** to the frozen additive forecast. The transport reported zero verified complete EVS words. [Command and dependencies](reproduce.md) · [Raw receiver and signed WAV hashes](additive/fresh-iq.json)

The 6140 kHz reception supplied 20 additional words. Rendering both complete inputs gave identical primary 12-second candidates, but 25,628 samples differed in the second window. The incumbent also differed in 25,551 samples there, beginning at native word offset 1,274. With both independently received inputs cut to the common 1,320-word synthesis context, all four experimental variants agreed sample for sample across both frequencies. An E2 fixture at 82.407 Hz preserved the phase of the existing signed fundamental with correlation above 0.99999. [Native comparison and signed signal checks](verification.json)
