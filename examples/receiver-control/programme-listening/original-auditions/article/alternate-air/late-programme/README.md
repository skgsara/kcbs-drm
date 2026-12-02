# End-to-end November 15 programme comparison

The signed 3205 kHz IQ-only speech output follows the late archive recording substantially more closely at the independently fixed clock than at any of five control clocks. All 800 native 20 ms slots in the two tested intervals were received. The readers verified **zero complete Korean words** on the IQ. [Signed receiver readback](../../readback/iq.json) · [Registration](protocol.md) · [Results](results.json)

| Publisher time | Local IQ audio time | Archive time | Received slots | Conditional eSTOI | Best control |
| --- | --- | --- | ---: | ---: | ---: |
| 60–68 s | 169.16–177.16 s | 31545.70–31553.70 s | 400/400 | 0.334 | 0.013 |
| 68–76 s | 177.16–185.16 s | 31553.70–31561.70 s | 400/400 | 0.340 | 0.011 |

The clean source was the complete November 15 station archive. A separate study located the final part of the publisher's lossy receiver MP3 against that archive. A second clock placed the MP3 against native IQ slots at 20 ms precision. The comparison used those clocks once and read the released waveform on its signed sample timeline. Controls used archive shifts of −10, −5, +5 and +10 s, plus the same minute seven hours later. There was no sample-level alignment search. [External archive clock](../../reference-clock/edit-clocks/alternate.json) · [Native clock](../../readback/clock.json)

The 18-second archived programme produced 21 eligible Korean CTC and 25 eligible Vosk word occurrences. The readers shared zero exact multisyllabic words within half a second. The presealed IQ output produced 19 and six eligible occurrences respectively, with zero exact same-reader matches to the archive. The +7-hour archive control produced one word shared by both readers. A common speech rhythm or similar word fragment cannot verify a word under the registered exact-spelling rule. The archive therefore supplied no positive word yardstick for this excerpt. Both eSTOI results are conditional acoustic comparisons; neither establishes the fraction of intelligible speech. [Clean archive hypotheses](clean-hypotheses.json) · [Word and time controls](results.json)

Run `python -B clean_words.py` and then `python -B validate.py` with the existing open-speech packages on `PYTHONPATH`. These scripts authenticate the external clock, full archive and pre-existing signed IQ outputs. Programme evidence is restricted to publisher seconds 60–78; the held controls are scored separately.
