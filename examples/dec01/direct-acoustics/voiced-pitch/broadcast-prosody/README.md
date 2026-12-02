# Hearing the announcer’s pitch from a single KCBS IQ recording

The listener now uses native EVS pitch to drive the low-frequency part of the Korean speech estimate. On two independently timed November 28 passages, eSTOI against the AM simulcast increased from **0.270 to 0.303** and **0.215 to 0.258**. The two 19-second recordings below are unmodified excerpts of the signed 32 kHz waveform. The 0.60 speech-intelligibility target remains open. [First passage](nov28-57-76-harmonic-speech.flac) · [Second passage](nov28-95-114-harmonic-speech.flac) · [Frozen forecasts](mix-seal.json) · [Held scores and headroom](mix-results.json)

```sh
python scripts/listen_kcbs_iq.py recording.wav new-output
```

Open `new-output/speech-001.wav`. Add `--contextual-speech` to reproduce the earlier contextual profile or `--released-speech` for the bundled speech model. For raw CF32, also pass the complex sample rate. All three profiles share the native word and gap timing. [Installation and IQ formats](../../../../receiver-control/programme-listening/README.md)

## What reached the signed speech waveform

Each eligible 20 ms word supplies either a bounded, trajectory-estimated VOICED period or a GENERIC final period that agrees under both public quantizer alternatives. The receiver retains the existing spectral envelope of the speech estimate. Below 4 kHz it assigns the local spectral power to harmonics of the observed period, carries oscillator phase through adjacent supported words and tapers the change at each end. A constant gain on the completed file preserves relative levels and leaves room below the PCM rails. The November 28 five-minute recording supplied 3,150 eligible words among 14,840 received words. Its gain adjustment was −4.31 dB. The remaining words retain their original waveform shape and each radio gap stays silent. This is a synthesis estimate from incomplete EVS frames. [Source and estimator](../../../../../scripts/kcbs_harmonic_speech.py) · [Studio selection](mix-selection.json)

| Native seconds | Earlier eSTOI | New eSTOI | Wrong pitch order | New speech pitch hits / measurable AM words |
| --- | ---: | ---: | ---: | ---: |
| 57–76 | .2703 | .3033 | .2327 | 41 / 133 |
| 95–114 | .2146 | .2578 | .1744 | 67 / 154 |
| 6–12 | .2347 | .2703 | .2167 | 30 / 51 |
| 38–51 | .2503 | .2798 | .2164 | 38 / 112 |
| 54–57 | .2795 | .3109 | .2460 | 14 / 25 |
| 76–95 | .2504 | .2887 | .2104 | 61 / 151 |

The pitch comparison requires both independently demodulated AM sidebands to yield frequencies within 50 cents. A hit requires the signed speech waveform to fall within 100 cents. An abstention on the DRM WAV counts as a miss. The earlier contextual waveform scored 0/133 and 1/154 on the primary panels, and the rotated new waveform scored 6/133 and 5/154. The six rows use fixed reference timing. Three of the shorter rows sit inside gaps between the previously selected main intervals. [Measurement procedure](score_mix.py) · [Signed-waveform replication criteria](harmonic-protocol.md)

Only eight independent studio speakers entered parameter selection. The held-out reading tests improved 32/32 KSS utterances and 23/24 FLEURS utterances, with paired median changes +0.0701 and +0.0158. None reached 0.60. The constant full-file headroom reductions on the two cohorts were −5.66 and −8.78 dB. The separate weaker experimental mixture improved the two main broadcast scores to .279 and .228, but it needed limiting on 2,016 native samples and reproduced few measurable periods. [Weaker mixture](voiced-results.json) · [Training-only choice](mix-selection.json) · [Separate continuous radio evaluation](../../korean-ctc/multilingual-radio/continuous/README.md)

A separate carrier-synchronous AM demodulation confirmed improvement over a continuous minute, from 0.256 to 0.291 eSTOI. Korean CTC and Vosk yielded zero time-matched multisyllabic words on the revised DRM estimate, including 35 additional seconds. A speaker-local pitch estimator and a four-subframe source improved measured pitch accuracy but missed the waveform-quality gates. A broader GENERIC research source scored 0.311 and 0.266 on the primary panels; neither received a measurable signed pitch on the 20 qualifying added AM observations. [Continuous ASR and controls](../../korean-ctc/multilingual-radio/continuous/voiced-recheck/README.md) · [Alternative pitch fits](speaker-pitch/README.md) · [Four-subframe timing](subframes/README.md) · [GENERIC research listening examples](generic-harmonics/README.md) · [Low-band error diagnosis](envelope-diagnostic/README.md)

The production renderer also matched the separate research implementation sample for sample on the full Edogawa diversity recording, including 1,537,280 samples of silent gaps. A two-part recording made from the same IQ exercised the automatic split into multiple listening files. [File hashes and gap checks](split-and-diversity.json)

## Listen to the pitch alone

```sh
python examples/dec01/direct-acoustics/voiced-pitch/broadcast-prosody/receive.py \
  6140-12k.cf32 new-pitch-output --sample-rate 12000
```

The wrapper runs the ordinary listener once and also writes a time-aligned sinusoidal pitch track and an archive of supported native word coordinates and frequencies. The two pitch examples below have the same timing as the respective speech excerpts. All unsupported words are digital silence. The pure tone includes 2,207 additional GENERIC words for which the received bits fully determine the only admissible late branch. These observations make 5,357 supported words, or 107.14 seconds spread over the 296.8-second recording. On the added class alone, both AM sidebands provided a comparable foreground pitch on only 4 and 7 words in the two main intervals. They all matched; that count fell short of the 50-observation criterion. The normal speech waveform uses the original 3,150 words. [First pitch track](nov28-57-76-pitch.flac) · [Second pitch track](nov28-95-114-pitch.flac) · [Added-class checks](extended-results.json)

The initial ±1-second control required the reference pitch to be measurable at three simultaneous clocks. Only 7 and 11 primary words qualified. A second test, registered separately before computing its permutations, retained every jointly measurable word and circularly reassigned reference frequencies with at least one second of displacement at every position. Native estimates matched on 63/133 and 92/154 words, compared with displaced 95th percentiles of 24.1% and 26.0%. The signed original tone matched 55/118 and 89/143. The two held 13- and 19-second intervals also passed. An independent scalar implementation reproduced every control and measured all 5,303 measurable pitches in the longer signed tone within 100 cents of the native values. The rising/falling intonation test had too few independent rising observations to pass. [Initial result](result.json) · [Conditional protocol](conditional-control.md) · [All rotations](conditional.json) · [Independent signed-waveform audit](independent.json)

The isolated replay consumed 3.6 million complex pairs from one November 28 CF32 file. It installed the runtime and fixed graph in a temporary location, blocked Python file opens against the checkout, and compared both complete speech and pitch WAVs, the pitch archive, and the music WAV byte for byte. The native receiver reported zero verified complete EVS words. [Clean replay receipt](clean.json) · [Verifier](clean.py)

To reproduce the development studies with the registered local RF and stock fixtures, run the following in the project environment. The sideband evaluation code uses the project’s Korean recognizer dependencies. The normal listener uses only its installed runtime and the specified IQ.

```sh
study=examples/dec01/direct-acoustics/voiced-pitch/broadcast-prosody
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
for step in forecast evaluate conditional generic_forecast generic_score voiced voiced_score select_mix held_mix score_mix; do
  python -B "$study/$step.py"
done
python -B "$study/clean.py" work/dec02-spectrum/simulcast-validation/6140-12k.cf32 \
  work/dream-clear-control/dream new-replay.json
```
