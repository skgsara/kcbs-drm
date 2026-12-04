# Recheck: scheduler fix commit 3a05286

## Verdict

**MERGE** 3a05286 into claude/keen-tesla-rkap43 (now a3ffa1e) with `--no-ff`.

- All seven fixes that REVIEW.md required (S1 model check, S1 model record, S2, S3, S4, S5, N3) are done.
- No blocker was found, and no bit-exactness check is broken.
- The remaining items are nits. They can come in a later commit and are listed below.

## Evidence

**The merge adds files only.**
- ea159a7..3a05286 adds 11 files and changes no existing file.
- A trial merge into a3ffa1e in a throwaway worktree was clean ('ort' strategy): 11 added files, 4714 insertions, 0 deletions, 0 modified.
- No file under examples/dec03/ changes, and no MANIFEST-pinned path changes.
- 7 pinned hashes already fail on the parent, for reasons unrelated to this branch. The merge does not change them.
- The throwaway worktree was removed. No real branch contains the trial merge commit.

**Unit tests pass.**
- 17 tests pass in the worktree and in the merged tree.
- 71 lines were added to test_scheduler.py and none removed.

**Stream assembly is unchanged.**
- results.json at 3a05286 equals the 21af8a62 version once its two new keys are removed (hidden_model_sha256, roles123_received_by_class).
- All 64 stream and PCM hashes are unchanged.
- In all 8 rows every bit-exact check is true and the count identities hold.

**DEV 12:46 was rerun end to end from the fixed code** (gates none, v1, v3 and all), using the review's keyed and v3 listener outputs.
- scheduled.192 and scheduled.wav are byte-identical to the review's 21af8a62 run for every gate.
- Gate none equals keyed.192, v3 equals solver_p_g and all equals solver_all_p_g.
- compare.py gives the same results as compare-dev1246.json.
- A fresh regress.py run exits 0, with every check true and results equal to the earlier regress.json.

**The model check and model record (S1) work.**
- report.json records model_sha256 = 33327126991e8ffa0da81bc3a7094f2444cdd1007d14461b236b11de6e467c6f for gates v1, v3 and all.
- results.json carries the same sha in all 8 rows.
- The model file in work/ still hashes to that value.
- Refusals were probed on real data:
  - a report naming another model sha is refused under v3, all and v1;
  - a missing report.json is refused under v3, all and v1;
  - a different --model file is refused under v3, all and v1;
  - a report with no model sha is refused under v3 and all, and accepted under v1, as documented;
  - regress.py refuses a hidden report with a wrong model sha or no model sha.
- A positive control passed: an unmodified copy of the v3 output runs under gate v3.

**The documentation fixes check out.**
- The S4 shares were recomputed from results.json: 62.5% (DEV 04:48), 38.6% (DEV 12:46), 17.5% (s2 Edo 22:20), 23.0% (each session-4 capture), 12.5% (Nov 28) and under 0.3% (the other two captures). 'other' is 5.9% and 7.3% on those two captures.
- S3 was checked against live/protocol.md and live-v3/protocol.md.
- S5 was checked against syn_listen.py:113-121 and :156.

## Follow-ups (non-blocking)

Documentation only:
1. frame_policy.py:39-41. The "about 5% of received slots" figure is attached to exact role-0 words. Role-0 exact 'other' words are only 1.7% and 1.9%. Move the figure to the roles 1-3 clause, or use the README basis (5.9% and 7.3%).
2. README.md:179. It says flatly that 'other' words are WB ACELP 0x28-0x4f. Those mode bytes were shown only on DEV 12:46. Add "on DEV" or "mostly".
3. DESIGN.md:34-35 and frame_policy.py:37-38 (N7 remainder). KCBS data has MDCT bytes 0xf0-0xf7 outside the brackets, so write "mostly" before them.
4. DESIGN.md:3-9 (N10 remainder). It still says the frozen listener is "reused unchanged". The group splice is re-implemented per slot, as README.md:9-14 now says.
5. README.md:63-65 (N4 remainder). Under the default gate none, no solvers are loaded, so live, lsf_solved, v1_pass, v3_conf and gain_solved are empty or 0 in every row. The column list should say so.
6. frame_policy.py:69, gain_solved. Under --role1-gain off, the role-1 keys are filtered out before the decision loop, so role-1 rows record gain_solved=0 even when a key was found. Treatments are unaffected. Document this, or record the column before filtering.
7. README, on what the S1 check proves. The frozen hidden_listen_v2.py reuses an existing joint.npz but writes model_sha256 from the current --model. A reused directory can therefore pass the check with a stale joint.npz. This is a limit of the frozen listener, not a regression.

Code (no stream changes):
8. regress.py exits 0 even when a bit-exact check is false; it only prints the check and writes it to regress.json. It should exit non-zero. All committed checks are true, so no result is affected.
9. scheduler.py:263 creates OUT before load_solvers. A refused run therefore leaves an empty directory, and the next run into it fails with FileExistsError, even through regress.py --force. Create the directory after the checks, or let --force remove an empty one.
10. scheduler.py:86. A missing --model file gives a FileNotFoundError traceback instead of a refusal message. A standalone scheduler run also never compares the default model with V3_MODEL_SHA256; only regress.py does.
11. scheduler.py:274. With --gate none, --hidden is ignored without a warning, even when that directory has no report.json.
12. test_scheduler.py:223-227. The LoadSolvers tests leave three tempfile.mkdtemp() directories behind on each run. Add cleanup.
13. N8 remainder. The branch is not rebased and still sits on ea159a7. The merge is clean, so a rebase is not needed for the merge.

## Not checked

- The child's `regress.py --force` rerun on all 8 recordings. Its regress.json files are not committed.
  - Only DEV 12:46 was rerun here.
  - For the other 7, the model record rests on results.json, which collect.py copies from those uncommitted regress.json files.
  - The stream and PCM hashes of those 7 are unchanged from 21af8a62.
- The path without --hidden, where the scheduler runs the solvers itself. It is over the 60 s CPU budget.
- The IQ entry path.
- Gate v1 with a real v1-listener output.
- Partial-NaN confidences.
- The S2 all-NaN and gid-range refusals on real data. The child's unit tests cover them and pass.
- --role1-gain off on real data.
- The capture mode bytes behind the 'other' class.
- The November 28 commands (N11), which were read but not run.
- Untracked MANIFEST-pinned paths under work/ and models/.
