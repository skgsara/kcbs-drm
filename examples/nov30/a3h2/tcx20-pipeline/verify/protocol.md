# Verifier protocol (written before the verifier's rerun was started)

Scope: adversarial check of the A3.1-T study in `work/a3h2/tcx20-pipeline`. Nothing in the study's own folders is
modified; all outputs go to `verify/`.

## Rerun (new data, new seed)

- Cases: every evaluation-source base-pool role-1 case (nov27-programme, librosa-vibeace, librosa-brahms,
  librosa-fishin) that is NOT in the study's 100-role evaluation sample. The study's sample is reconstructed from
  its own sampling code (seed 202) and checked against `results/eval_records.jsonl`; the complement (76 roles) was
  never run by the study's evaluation, so it is fresh evaluation data from the same sources (not new sources).
- Masks: drawn with a new salt (case seed = crc32("src/g/9")), so all masks differ from the study's runs.
- Pipeline and rule: the study's frozen primary rule exactly as coded (`scripts/pipelib.py`, `run_cases.run_one`),
  beam k = 5, neighbours on, z* = 2.0 (calibration.json `chosen_primary`), eligibility n_gate >= 2 on top of the base
  pool. The decision rule is re-implemented independently in `verify/scripts/summarize_rerun.py` (no evalib import).
- Reported, whatever comes out: accepts, exact j5..j8, false accepts (split into wrong j5..j8 byte and j9-only),
  abstention reasons, truth in beam, wrong-prefix gate survivors (beam prefixes and neighbours), gate-surviving wrong
  j8 under the true prefix, noTP and noT controls, the post-hoc j9-cautious output (as a fresh test of a rule the
  study devised after its evaluation), and j9 accuracy of X selection in accepted pools with more than one class.
- 95% Clopper-Pearson intervals; one-sided 95% upper bounds for zero counts.
- Compute: one run, TcxPool(2) (2 probe processes); another study is using the other CPUs. If the run does not
  finish within about 30 minutes it is stopped and the completed cases are reported as a prefix of a fixed order
  (cases in a fixed pseudo-random order, numpy default_rng(909) permutation of the complement sorted by
  (src, g); no selection on outcome).

## Other checks

- ctx-HM flag blindness: compare the decoded ctx-HM flag of every evaluation- and calibration-source role-1 TCX20
  frame decoded from plaintext vs from frames with j5..j10 XORed with random masks (3 draws).
- Recompute every key number from the study's receipts with independent code (`verify/scripts/recompute.py`).
