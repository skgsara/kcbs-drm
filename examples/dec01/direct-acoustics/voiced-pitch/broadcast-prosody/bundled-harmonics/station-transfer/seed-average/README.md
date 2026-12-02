# Averaging independent phase renders of the same station speech

Averaging four completed renditions did not improve the graph-free station receiver across held Korean speech. All three cohorts missed the predeclared 0.005 median eSTOI gain. The November 28 analogue scoring step stopped at that gate. No reading or held archive clip reached 0.60. [Held scores](held.json) · [Protocol](protocol.md)

| Held cohort | Paired median gain over the ordinary seed | Improved | Paired gain over the mean of four single-seed scores | Paired gain over shuffled timing |
| --- | ---: | ---: | ---: | ---: |
| KSS | +0.00045 | 17 / 32 | −0.00158 | +0.01206 |
| FLEURS | −0.00111 | 11 / 24 | −0.00191 | +0.01347 |
| Held station archive | −0.00153 | 2 / 5 | −0.00075 | +0.00870 |

The stock-field harmonic phase stayed aligned across all four seeds. On pitched words the signed average retained **99.6–99.9%** of the mean per-seed power across seven sources. On other active words it retained **64.9–87.8%**. The reduction was greatest in KSS. Scoring the average against stock audio gave a slightly lower median paired score than averaging four separately scored renditions in every cohort. [Per-source energy and signed hashes](forecasts.json)

Every branch used the same observed octets, seed-independent model weights and native word clock. The seed changed the random phases in unsupported bins of the original speech estimator. Each resulting signed waveform passed separately through harmonic synthesis and station correction, since those processing stages calculate amplitudes and gains from the individual carrier. All four had identical harmonic eligibility masks and run origins. The ordinary seed reproduced the published released PCM and final graph-free station PCM exactly on every source. The earlier coordinate-stable study used one render per receiver to address phase consistently across reception gaps. [Earlier phase study](../../../../../coordinate-stable-speech/README.md) · [Single-IQ station baseline](../README.md)

The averaging and shuffled controls shared the ordinary final waveform's silence mask and whole-file RMS before scoring. This removed occasional alternate-seed values in already-silent KSS and FLEURS guard words; all raw pre-mask branch hashes and counts are in the forecast. The maximum delivered RMS spread within a source was 0.00044 dB. The largest measured peak was 21,020, and every original silent word remained silent in every comparison. [Synthesis and controls](ensemble.py)

Run the experiment from the repository root in the scientific Python environment, with the parent station experiment's verified fixtures. The driver writes new forecast and score receipts exclusively, so use a study copy with those two destination files absent. The driver writes the complete signed forecast hashes before calling the held scorer, and temporary working audio is removed on exit. [Held forecast and scorer](study.py) · [Conditional broadcast check](radio.py)
