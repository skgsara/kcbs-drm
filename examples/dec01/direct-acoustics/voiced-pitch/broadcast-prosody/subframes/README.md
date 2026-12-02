# Four measured pitch periods inside a speech word

Using each VOICED word’s four pitch estimates at their native 5 ms times brought the signed synthetic voice closer to the actual pitch of the independent AM broadcast. On the two 19-second passages, it agreed to within a semitone on **212/570 and 317/660** comparable subframe centers. The new listener’s final-period-only source gave **187/570 and 301/660**. Reversing the four periods within each word gave 168 and 246 hits. These are overlapping 40 ms pitch windows centered on eligible varying native trajectories. [Sealed source and two signed forecasts](seal.json) · [Evaluation and denominators](results.json)

The change improved median eSTOI by 0.00493 on 32 held KSS readings and by 0.00029 on 24 FLEURS readings. On the two broadcast passages, eSTOI changed from 0.30332 to 0.30390 and from 0.25777 to 0.25620. Duration-weighted performance across the four other registered intervals also declined. The listener retains the final-period source. [Prospective criteria](protocol.md)

With the parent study inputs prepared, run `forecast_subframes.py` and then `score_subframes.py`. The forecast operates on the public pitch constraints and the receiver’s signed contextual estimate, independently of the AM or authored stock references.
