# Conditional open Korean recognition

This test uses unprompted Korean Vosk to compare the waveform models on KSS, FLEURS and two fixed November 28 radio passages. The lexical protocol was frozen before the 11-programme waveform seal. The driver first recomputes the predeclared eSTOI and phonetic criteria from the separate scorers’ individual measurements. If either threshold passes, it constructs the level-only controls and obtains all 18 recognition records in separate processes, with two recognitions in flight at most. Only the scoring stage may open annotation text or AM hypotheses. [Recognition protocol](protocol.md)

From the repository root with the study forecasts, acoustic/phonetic reports and pinned local Vosk cache available, run the following. The output directory holds waveform hashes, private token seals and aggregate counts. A closed gate writes only `gate.json`. Failed recognition processes can be retried using the same command; the driver checks any completed arm’s code, source and model hashes before reuse.

```sh
study=examples/dec01/direct-acoustics/acoustic-posterior/recognition
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 /workspace/.venv/bin/python -B "$study/run.py" run
```

Both lexical triggers closed. The candidate’s median paired eSTOI change was −0.00001 on KSS and +0.00710 on forced-SWB FLEURS, below the +0.010 threshold. The two fixed radio passages declined by 0.01252 and 0.00851. The phonetic comparison passed on FLEURS and both radio passages, but failed on KSS. The executable stopped after writing its [decision receipt](gate.json). It made zero Vosk calls and opened no reference transcripts or AM hypotheses.
