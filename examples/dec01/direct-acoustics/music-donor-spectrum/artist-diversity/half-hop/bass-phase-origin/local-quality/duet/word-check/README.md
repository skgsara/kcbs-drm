# Sung-word check on the November 19 IQ excerpt

The open Korean CTC and Vosk readers recovered **zero corroborated multisyllabic words** on the 40-second IQ waveform. Neither reader independently matched any of its IQ words to its own output on the studio or the station recording within the fixed one-second tolerance. [IQ-only hypotheses](iq-hypotheses.json) · [Timed comparisons and controls](results.json)

| 40-second input | CTC word occurrences | Vosk word occurrences | Exact words both readers agreed on |
| --- | ---: | ---: | ---: |
| Signed IQ audio | 5 | 4 | 0 |
| Phase-scrambled IQ audio | 1 | 1 | 0 |
| Studio performance | 7 | 9 | 0 |
| Station playout | 6 | 6 | 0 |

Both reference copies use performance seconds 3.960–43.960. Across the two copies the CTC reader repeated three distinct timed words and Vosk repeated two. The models did not agree with each other on any of those words. The previously established playout clock aligns three held regions with absolute waveform correlations of 0.925–0.958. All 199 randomized clocks, the +5 and +10 second offsets, and the scrambled IQ control yielded zero strict matches. [Reference hypotheses](reference-hypotheses.json) · [Reference clock](../station-playout/registration.json)

The performance identification stands on independent musical and playout evidence. This 40-second excerpt supplies no positive two-reader example for assessing sung-word recovery. The test therefore neither establishes intelligible lyrics nor measures the fraction a Korean listener would understand. [Performance evidence](../README.md) · [Word protocol](protocol.md)

The IQ hypotheses, including all raw timestamps, were frozen first. The reference reader validates the IQ seal, reproduces the signed archive master and checks its digest before recognizing either reference. For a full replay in the project environment, run `python -B replay.py` from this directory with the local open-speech Python packages on `PYTHONPATH`. The station-reference step fetches the torrent metadata and an authenticated range of approximately 1.5 MiB. Run `python -B score.py` to verify just the word comparisons from local hypotheses.
