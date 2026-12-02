# High-band evidence at the proposed archive clock

In the first 98.4 seconds of the original 3205 kHz IQ, **384 received three-band levels** tracked the independent archive's high-frequency balance. The mean of three bandwise rank correlations was **0.166**, compared with 0.030 at the strongest fixed alternate clock. Only one of 499 within-class, within-ten-second shuffles reached the measured correlation (p = 0.004). The second half contributed **918** levels and failed the same test. The proposed full-recording identity remains unconfirmed. [Scores, alternate sources, and band levels](results.json) · [Registration](protocol.md)

| Native interval | Received words | Raw correlations at 6.35 / 7.35 / 8.35 kHz | Correlations after removing each word’s overall level | Permutation p |
| --- | ---: | --- | --- | ---: |
| First half | 384 | 0.442 / 0.302 / 0.012 | 0.228 / 0.010 / 0.258 | 0.004 |
| Second half | 918 | 0.057 / 0.113 / 0.074 | 0.024 / -0.044 / 0.017 | 0.666 |

The stock EVS positive control had 272 eligible words and a mean relative-band correlation of 0.611 (p = 0.002). The test used the three actual FD-BWE levels carried in the original IQ at native 20 ms positions. Reference energies came from the independent 48 kHz HE-AAC source at the fixed archive time. The prior timing search used frequencies below 4 kHz. The first-half result establishes a frequency-specific association and gives no programme text. [IQ-only query seal](query.json) · [Studio positive control](control.json) · [Public EVS field definitions](../../../../../dec01/direct-acoustics/swb-fd-extension/README.md)

Run `measure.py freeze`, `measure.py control`, and `measure.py evaluate` in that order in the project Python environment after preparing the parent study inputs.
