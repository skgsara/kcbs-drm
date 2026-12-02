# Six new seconds locate the duet within one EVS word

The final six seconds of the November 19 duet were withheld from the initial performance searches. Their IQ-only broadband sound and repeat-rate tone located *Longing Is My Happiness* at **43.98 s**, one 20 ms word from the **43.96 s** prediction. These two WAVs use all 300 observed words in the held-out interval. The models started fresh from those words, with no preceding IQ estimate, historical reference or external performance in the renderer. [Listen to the estimated broadband music](170940-broadband.wav) · [Listen to the audible repeat-rate tone](170940-repeat-rate.wav) · [Frozen fixed-clock procedure](protocol.md)

The predicted instant ranked second among 25,861 possible starts across the two complete public performances. The only higher-scoring instant was its immediate neighbor on the same performance. The fixed score was 0.279, the neighbor scored 0.288 and the highest placement anywhere on the other performance scored 0.207. Moving the comparison five seconds earlier or later gave −0.006 or 0.073. Both gap-matched November 27 positive controls recovered their expected starts within 0.04 s. Across both November 19 tests, none of the 99 shuffled fixed-origin maxima exceeded the duet result (permutation p = 0.01). [Full search, control values and empirical null](result.json)

| Audible measurement | 5 s early | Predicted time | 5 s late |
| --- | ---: | ---: | ---: |
| Duet signed-tone rate within one semitone on the 26 jointly measurable, TCX-supported words | 0/26 | **13/26** | 4/26 |
| Duet broadband dynamics, mean correlation on 293 context-complete words | −0.012 | **0.305** | 0.100 |
| Solo signed-tone rate within one semitone on the 24 jointly measurable, TCX-supported words | 3/24 | **13/24** | 1/24 |
| Solo broadband dynamics, mean correlation on 412 context-complete words | 0.074 | **0.140** | 0.040 |

The strongest duet envelope correspondence was in the 1.5–5 kHz band (r = 0.721). The lower two bands reached 0.104 and 0.146. The figure shows all four registered traces on the same time axis.

![Received and archived duet band power and attack over the six-second held-out interval](duet-dynamics.png)

The 420-word solo test used the earlier published RF clock candidate and the historical fully supplied radio WAV. The isolated source included 419 received words and one 20 ms gap; the compared historical WAV supplied all 420 frames. At the fixed RF time its score against that WAV was 0.290, versus 0.138 and 0.036 after rotating the reference by two seconds. The independent external performance test reached the 98.73rd percentile of all solo starts, below the required 99th percentile. Its global maximum selected the solo but a different time. These solo samples overlap the initial radio searches, and only the duet supplied a new RF interval meeting the full listening criterion. [Historical clock audit](../time-sources.md) · [Isolated input and audio-file hashes](queries.json)

A second implementation recalculated the two signed-tone accuracy tables, all 51,482 fixed-test reference placements and 198 shuffled fixed-origin comparisons from the numerical data. It reproduced both ranks, waveform hashes and the joint permutation decision. The 26 and 24 pitch comparisons are adjacent codec words and can be correlated. Neither the broadband WAV nor the oscillator establishes original vocal timbre, lyrics or lead melody. [Independent check](verification.json)

Run the following from the repository root after the parent reception, references and initial timing study have finished. The first stage opens the native projection and receiver assets; comparison audio enters the second stage.

```sh
study=examples/dec01/direct-acoustics/nov19-duet/received-period/fixed-clock
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
python -B "$study/fixed.py" render
python -B "$study/fixed.py" score
python -B "$study/verify.py"
```
