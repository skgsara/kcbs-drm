# Signed sound from partially received fields

Two 20 ms gaps in the Edogawa receiver output contain enough directly observed acoustic fields for this single-IQ filter to write 1,280 estimated samples. These 1.02-second excerpts cover the same native time. All surrounding samples match exactly. [Original listening audio](audition/before.flac) · [Partial-field experiment](audition/after.flac) · [Sample comparison](audition/receipt.json)

The experimental filter learns a relationship between physically observed acoustic components and signed PCM using complete words from **that same IQ**. Each training word uses the target word’s actual packet mask. The filter uses signed ACELP codebook samples, exact 5 ms adaptive pitch periods and complete three-band levels where available. It fits one regularized transfer function per frequency and input channel. The training excludes the target transport group and uses at most 1,024 complete words per prediction. It writes each partially received word separately and keeps words without a supported component silent. [Frozen method](protocol.md) · [Single-radio estimator](predict.py)

The Edogawa 6140 kHz run made seven nonzero signed word estimates among 49 incomplete words in the shared coverage interval. Eight words contained a measurable component. On the member's separate 3205 kHz recording, the earlier same-profile full-word receiver waveform supplied comparisons. For the eight field-bearing positions, normalized signed squared error was **0.745**, where silence scores 1. Signed correlation was **0.520** and mean absolute error across the eight frequency-band levels fell from 27.26 dB to 10.72 dB. At adjacent native times the signed error ratios were 1.234 and 1.127. All seven circular shifts of the eight field-bearing words gave error ratios above 1. Across all 49 partial words the error ratio was 0.972 and signed correlation was 0.172. Only 160 ms of the shared partial-word timeline carried an eligible component. The independent target here is another receiver's estimated speech. [Edogawa forecast seal](edogawa/seal.json) · [Matched-profile measurements](matched-earlier-profile.json)

The same single-radio procedure produced sparse monitors from both supplied IQ attachments and the additional November 27 recording. The monitor excerpts isolate predicted samples. The corresponding native field archives permit checks of every source measurement. [Original 3205 kHz](original-3205/partial-waveform.flac) · [Original 6140 kHz](original-6140/partial-waveform.flac) · [November 27](nov27-120909/partial-waveform.flac) · [Physical fields and protected listening gaps](../README.md)

## Current receiver and listening levels

On the ordinary current pitch-synchronous listener, seven field-bearing Edogawa words had a complete counterpart in the narrow-line member output. Their signed correlation was **0.422**. Spectral-level error fell from 18.43 dB for silence to **9.76 dB**. The signed squared-error ratio of 0.980 missed the predeclared 0.950 criterion. Displacing the words by 20 ms in either direction gave 1.518 and 1.631. Across all 47 eligible partial words the error ratio was 0.999. Applying the earlier Edogawa forecast to the member's new full-word output also missed the criterion, with a ratio of 1.097. [Current-profile protocol](current-profile.md) · [Current versus current](edogawa-current-member.json) · [Earlier versus current](edogawa-member.json)

The two listeners set headroom separately on a three-minute and a 22:48 file. A follow-up measured one playback-level ratio using 4,941 complete, nonzero shared words outside the comparison groups and both neighbouring groups. The member/Edogawa median RMS ratio was **0.6065**. With this calibration applied solely in evaluation, the current-profile signed error ratio became **0.8274** at the seven field-bearing words. The earlier matched profiles had a level ratio of 1.0014. In the opposite direction the member IQ supplied one field-bearing partial word also received in full by Edogawa. Its unscaled signed correlation was 0.495 and error ratio was 0.939. These short comparisons establish which signed features the two radio reconstructions share. The original signed criterion and the ordinary listener's gap handling remain as registered. [Level calibration](level-control.json) · [Independent calibration rule](level-control.md) · [Reverse comparison](member-edogawa.json)

## Reproduction

Run the parent study’s extraction first. The first command below takes one listening delivery. The scorer opens a separately demodulated peer delivery only after verifying the single-radio prediction digest.

```sh
study=examples/receiver-control/programme-listening/partial-word-fields
source=work/dec02-spectrum/fade-recovery/delivered/edogawa
python -B "$study/waveform/predict.py" "$source" "$study/edogawa" work/edogawa-signed-partial
python -B "$study/waveform/score.py" work/edogawa-signed-partial work/dec02-spectrum/programme-listening/member-centered work/edogawa-partial-score.json
python -B "$study/waveform/audition.py" "$source" work/edogawa-signed-partial work/edogawa-partial-preview
```

The signed sparse archive stores the native positions, 640 samples per word, physical eligibility and donor counts. The production receiver retains its existing gap handling. [Comparison code](score.py) · [Excerpt construction](audition.py)

An independent stock-audio check applied the real packet geometries to 2,560 words in two authored Korean IQ recordings. The sparse estimate reduced average band-level error on both recordings but missed the signed improvement criterion on both. [Stock Korean recordings, counts and signed comparisons](stock-control/README.md)
