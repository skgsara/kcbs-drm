# Timing-only competition between clock patterns

The floating-point stock encoder placed the strongest pattern within 160 ms in 22 of 24 positive cases. **Six of 24** also passed the registered confidence test. One of 24 negative cases produced a call. The required minimum was 18 correct positive calls, so this test already rules out using the method for an autonomous receiver cue. [Registered criteria](protocol.md) · [Reproduction code](check.py)

On the previously inspected November IQ, the single-second cadence led at 121.90 s, scoring 0.08151. The strongest incorrect template, with equal frequencies on all four pips, scored 0.05689 at 121.88 s. The ratio of 1.43 fell below the registered 1.5. This follow-up uses the same frozen field estimator as the earlier frequency study. [Earlier paired stock calibration and independent airchecks](../README.md)

The completed fixed-point control passed 9 of 24 positive cases and made zero calls on 24 negatives. All seven unrelated recordings were rejected. Neither of the two historical captures passed the cue test. [Final results](results.json) To reproduce the complete comparison from the repository root with the prior study’s inputs and the four A1 speech and three A1 music stock streams, run the following command.

```sh
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 python -B examples/receiver-control/programme-listening/original-auditions/article/time-pips/cadence/check.py
```
