# Review: per-frame scheduled receiver

Branch claude/per-frame-scheduling, commit 21af8a62. It was reviewed read-only as review/per-frame-scheduling in the sched-wt worktree. Nothing was edited in the worktree or in /home/user/kcbs-drm. The worktree was still clean at 21af8a6 when this summary was written.

## Scope

- The branch adds 11 files and modifies none:
  - examples/dec04/scheduler/: DESIGN.md, README.md, collect.py, devset_transport.py, frame_policy.py, regress.py, results.json, results.md, scheduler.py, test_scheduler.py
  - scripts/scheduled_listen.py
- The merge base with claude/keen-tesla-rkap43 is ea159a7. The base tip is 16 commits ahead. None of the 11 paths exists on the base tip, so the merge has no conflicts.
- The branch makes two claims, on eight development recordings:
  1. `--gate none` reproduces keyed_listen.py's keyed.192 and its PCM bit for bit.
  2. `--gate v3` and `--gate all` reproduce the v3 listener's solver_p_g.192 and solver_all_p_g.192, and their PCM, bit for bit.

## How it was checked

Three reviews were run, and each finding was then put to two independent skeptic votes.

- **Logic.** Read the scheduler against keyed_listen.py, hidden_listen_v2.py and syn_listen.stream. Ran the unit tests. Ran synthetic probes of the assembly. Checked results.json for internal consistency.
- **Reproduction.** Re-ran DEV 12:46 (dev1246) in full, from the devset, with the branch's code.
- **Rules.** Checked data rules and hygiene. Compared every number in README.md, results.md and DESIGN.md with results.json and with committed sources.

## What was reproduced

**DEV 12:46, end to end. Both claims hold.**
- The code was a git archive of 21af8a62. It is identical to the worktree under `diff -r`.
  - The worktree cannot run as it is, because it has no work/.
  - Six items in /home/user/kcbs-drm/work were linked in read-only. Their listings were the same before and after the runs.
- The chain was:
  1. devset_transport.py
  2. keyed_listen.py --transport
  3. hidden_listen_v2.py with the v3 re-ranker model (sha256 33327126…); 38 min, niced, single thread
  4. scheduled_listen.py --hidden, for gates none, v1, v3 and all
- cmp results:
  - gate none is identical to keyed.192 (2a632130…) and keyed.wav. PCM 7560f3e0….
  - gate v3 is identical to solver_p_g.192 (a05a0e89…) and solver_p_g.wav. Kept 23158.
  - gate all is identical to solver_all_p_g.192 (feec1a5b…) and solver_all_p_g.wav. Kept 23834.
  - Controls: gate v1 (b3960794…) differs from solver_p_g, and gate none differs from gate v3.
- Every stream hash, PCM hash and treatment count equals the dev1246 entry in the branch's results.json. That makes this a reproduction across two containers.
- The dev1246 rows of results.md reproduce exactly:
  - received 40740 of 40860
  - exact 9735
  - fill 4701, of which 4446 carry gain bits
  - solved v1/v3/all: 5621/8722/9398
  - v3 rejected 676
- The solved counts and the gain-fill count were also recomputed directly from joint.npz, gain.npy and the live.npz mode bytes, without the scheduler's code. They are the same.
- regress.py, run into a fresh directory, reports every check true. Its outputs are byte-identical to the command-line runs.

**Independent anchors in committed files**
- **November 28.** The none, v3 and all stream hashes, PCM hashes and kept counts equal examples/dec03/live-v3/report-nov28-descriptive.json:
  - base 1653820b…
  - solver_p_g ff3c90ad…, kept 11680
  - solver_all_p_g d1473910…, kept 12003

  That report's model_sha256, 33327126…, equals the hash of the local v3 model file.
- **Five capture segments, gate none.** The stream and PCM hashes equal the keyed reports in data-dec04-capture:eval/ (2c17dc37…, 80e57567…, e6e53f25…, 2e97a7d7…, 9aee6606…).

**Other checks that passed**
- **Unit tests.** All 13 pass in about 0.45 s, run by all three reviews.
- **Reused components are unchanged.** keyed_listen.py, hidden_listen.py, hidden_listen_v2.py, syn_listen.py, null_summary.py, lsf_joint.py and rerank.py have identical blobs at the merge base, the base tip and the review head.
- **Code paths match.** Slot and role indexing, the gid mapping, and the gate rules (v3 means conf >= 0.7) all match. decide() matches every row of the DESIGN.md policy table. `is_acelp_class(mode_class(m)) == keyed_listen.is_acelp(m)` holds for all 256 bytes.
- **Synthetic probes.**
  - schedule() with gate all equals the solver_all_p_g splice.
  - schedule() with gate none and role-1 gain on equals the base_g splice.
- **results.json identities.** They hold for all 8 recordings × 4 gates:
  - exact + fill + solved = kept
  - v1 <= v3 <= all
  - v3 rejected = all − v3
- **Tables agree.** The count tables in results.md and the README equal results.json.
- **Data rules.**
  - No reference or key paths, and no session E data.
  - No November 27 data. The only mention is a re-quoted published figure at DESIGN.md:64.
  - No absolute paths from another container, no secrets, and no AI model identifiers in any file.
  - results.json is 60.6 kB of scalars and hashes.
  - Capture sessions 2-4 had become development data before the first scheduler commit.

## Surviving findings

No finding blocks the bit-exact claims. Duplicate findings from different reviews are merged.

### Should fix

**S1. On the --hidden path the re-ranker model is neither checked nor recorded.**
(Logic L2 and L3, reproduction F1. Votes: 4 should-fix, 2 nit.)
- scheduler.py:250 passes `a.model if not a.hidden else None` to load_solvers.
  - The model check at scheduler.py:75 therefore never runs with --hidden.
  - An explicit --model on the command line is silently ignored.
- scheduler.py:75 also accepts a hidden report that has no model_sha256 (`not in (None, sha256(model))`). The v1 listener's report never has one.
- The scheduler's own report.json (scheduler.py:256-260) records the solver directory but no model hash.
- regress.py:42 records hidden_model_sha256, but collect.py:24-31 drops it. results.json contains no model field.
- **Effect.** For 7 of the 8 recordings, nothing committed shows that the v3 and all checks used the frozen v3 model.
  - The checks still prove that the scheduler's assembly equals hidden_listen_v2.py's splice on the same solver files. That part does not depend on the model.
  - hidden_listen_v2.py:35 defaults to the v2 re-ranker.
  - A v2-model output already exists for November 28 (examples/dec03/live-v2/report-nov28-rerun.json).
- **Probes.** Three reviewers gave the scheduler a hidden report that named a different model hash. In each case it ran normally, labelled the output gate v3, and gave no warning.

**S2. load_solvers accepts unchecked input.**
(Logic L2. Votes: 2 should-fix, at the low end.)
- Both checks sit inside `if rep_path.exists():` (scheduler.py:71-76). With no report.json, joint.npz, pitch.npy and gain.npy are loaded with no check at all.
- Records whose gid is at or past the live-group count are silently ignored.
- If every conf value is NaN, `--gate v3` rejects every hidden role and prints nothing (scheduler.py:84). That happens when lsf_joint.py ran without --rerank, as it does in the v1 listener.
- **Probe.** A fake directory with no report.json, a wrong keyed hash, NaN confidences and extra gids ran normally. Gate v3 gave 225 `hidden_v3_reject`, and gate all applied every key.

**S3. DESIGN.md:89 misstates the registered record.**
(Rules F1. Votes: 2 should-fix.)
- The line says v3 "is the only gate whose listener passed a held-out rule". The frozen v1 listener also passed its own rule:
  - examples/dec03/live/protocol.md:128-129: na02, base + 0.220, "Passes."
  - protocol.md:149: November 28, "Passes."
  - examples/dec03/README.md:24 says the same.
- Only v2 failed its rule (live-v3/protocol.md:3-4).
- A skeptic recomputed v1's rule from the committed score files, and every condition holds.
- What is true: v3 passed a later held-out rule that required it to beat v1 on vb05 (base + 0.246; v1 + 0.064).

**S4. README.md:159-161 computes transform-word shares on a mixed basis, and results.md and results.json disagree.**
(Rules F2. Votes: 2 should-fix.)
- The TCX20/HQ columns in results.md count only slots that were received and keyed.
  - They are built from reasons in collect.py:54-55.
  - frame_policy.py:106-109 returns 'missing' or 'unkeyed_group' before it reaches those reasons.
- by_role_class in results.json counts every received slot (scheduler.py:161).

  | recording | results.md (TCX20/HQ) | results.json (TCX20/HQ) |
  |---|---|---|
  | dev1246 | 7117/7872 | 7510/8212 |
  | dev0448 | 27527/19441 | 29008/20486 |
  | s2 Edo 22:20 | 2486/2900 | 3657/3835 |

- The gap is exactly the received slots in unkeyed groups. The dev1246 decisions.csv shows 393 TCX20 and 340 HQ such slots.
- The README's 59%, 13% and 18-21% divide keyed-only counts by all received slots.
- The sentence says these words are concealed, as a share of received slots. On that basis the figures are:
  - 62.5% on DEV 04:48
  - 17.5% on s2 Edo 22:20
  - 23.0% on each session-4 capture

**S5. The copy source of solved hidden-role words is misdescribed. The behaviour is frozen; only the documentation is wrong.**
(Logic L4. Votes: 1 should-fix, 1 nit.)
- syn_listen.py:156 reads `nb = s - 1 if r == 2 else min(s + 1, 59)`. At slot 59, the role-3 word copies itself.
- Its masked bytes that no key sets therefore stay its own ciphertext:
  - j3, j4, j6 and j8
  - the non-gain bits of j5, j7 and j9
  - j2 when there is no pitch key
- The LSF solver uses slot 58 there: `lsf_solve.neighbour(3, 59)` is 58.
- **Real data (dev1246).**
  - At the 312 ACELP slot-59 words, with no pitch or gain key, 2496 of 2496 bytes j2-j9 equal the word's own ciphertext.
  - Slot 55 copies the role-0 plaintext at slot 56, as intended.
  - Slot 59 holds 6.6% of the ACELP role-3 slots.
- This behaviour comes from the frozen assembly, and the scheduler must reproduce it to stay bit-exact.
- The wrong documentation:
  - scheduler.py:93 says "role 1 before, role 0 after".
  - frame_policy.py:9-10 and DESIGN.md:23 say the bytes are "copied from the nearest exact word".
  - In fact role 2 copies the role-1 fill word, which is not an exact word.
- Side point, not checked further: in synthetic scoring `plain` holds the truth. There, slot 59 copies its own true bytes, so synthetic scores at that slot overstate live ones.

### Nits

**N1. `--role1-gain off` still lets role 1's solved gain bits into role-2 solved words.**
(Logic L1. Votes: 2 nit.)
- This happens when role 2 has no gain key of its own, role 1 has one, and the role-1 neighbour slot is ACELP.
- scheduler.py:100-101 builds every word with the full gain dict (see also syn_listen.py:156-157 and 183-184).
- Two probes confirm that only the 13 gain-key bits differ.
- An upper bound from DEV mode bytes:
  - dev1246: 13 of 4438 role-2 ACELP slots.
  - dev0448: 23 of 3053.
- The help text at scheduler.py:223 limits the switch to "its fill words", which matches the code.
- No test runs schedule() with role1_gain=False.

**N2. regress.py silently reuses existing gate-*/report.json files.**
(Logic L8, reproduction F2, rules F7. Votes: 6 nit.)
- regress.py:48-50 loads an existing report and skips the scheduler. Nothing compares the report's keyed path, keyed_stream_sha256 or solvers with the current inputs, and nothing re-hashes the files.
- The checks at regress.py:60-68 compare hashes stated in the reports.
- **Probes.**
  - Stale reports with matching hashes gave all checks true and zero scheduler calls.
  - v1 counts and all treatment counts go stale with no sign.
  - The main risk is a code change that the checks never test.
- The reproduction found 20 of 20 report-stated hashes equal to the file hashes, so the published checks are not affected.
- Also (F7): the table at README.md:108-130 does not say that the v3 and all rows reuse the listener's solver outputs through --hidden. README.md:37 and regress.py:8 do say it.

**N3. The 'other' mode class is documented wrongly.**
(Logic L6, rules F5. Votes: 4 nit.)
- frame_policy.py:37 says 'other' is "never seen in exact KCBS role-0 words".
- results.json gives role0/other/exact = 37 on dev1246, and 468, 142 and 419 on three session-2 captures. In the dev1246 decisions.csv these are mode bytes 0x28-0x4f.
- On s2 Edo 22:00 and s2 JL1EDU, 'other' words are 7.9% and 9.7% of received slots.
  - Keyed 'other' words concealed in roles 1-3 are 1403 (5.0%) and 1253 (5.6%).
  - README.md:159-161 mentions only TCX20/HQ for those captures ("under 1%").
- DESIGN.md:35's "about 0.2%" is correct for DEV only.

**N4. Decision rows lose the solver verdicts.**
(Logic L7. Votes: 2 nit.)
- With `--gate none --role1-gain on`, the solvers run, but scheduler.py:252-253 empties lsf. Every row then has lsf_solved=0, v1_pass=0 and an empty v3_conf. That contradicts DESIGN.md:108.
- With the default gate none, 'live' is 0 in every row (scheduler.py:110-115).
- No treatment or hash changes.

**N5. Two different 'v1 rule' counts sit side by side.**
(Logic L9. Votes: 2 nit.)
- results.json hidden_report.lsf_roles_v1_rule applies the rule to the v3 final pick (hidden_listen_v2.py:80-81).
- Gate v1 applies it to the v1 pick (scheduler.py:79).
- dev1246: 208/196 against 207/193. Nothing notes the difference.

**N6. by_role_class counts received slots only, and nothing says so.**
(Rules F4. Votes: 2 nit.)
- scheduler.py:161 filters on the received flag.
- In all 32 rows, the conceal sums fall short of treatments.conceal by the number of unreceived slots. dev1246 v3: 17582 against 17702.
- README.md:134-135 does not mention this.
- Unreceived slots are labelled 'other' at scheduler.py:132 but are then left out.

**N7. The byte ranges in the mode-class table are incomplete.**
(Logic L5. Votes: 1 nit, 1 refuted.)
- The code labels 0xe8-0xf7 as HQ or TCX20 (frame_policy.py:39-45).
- The brackets at DESIGN.md:33-34 give only 0xf8-0xff. DESIGN.md's rule text itself matches the code, so the brackets just need "on KCBS".
- dev1246 has six such words (0xf0, 0xf2 ×2, 0xf7 ×3). No treatment changes.

**N8. The reference-check sentence overstates its coverage.**
(Rules F3. Votes: 2 nit.)
- README.md:182-184 describes all session 2 and 4 captures.
- Registered checks ran on only three of the five segments: 222046Z (0.093) and the two session-4 segments (0.058 and 0.098). 220040Z and 220232Z had none.
- The reviewed diagnosis on the base (docs/handoff-2026-12-04.md:59-61) found that 222046Z matched its AM outside the search (−260 s, 0.409). That commit is not an ancestor of this branch, so the sentence is stale at merge time.

**N9. DESIGN.md has a provenance slip and a labelling slip.**
(Rules F6. Votes: 2 nit; partly refuted, see below.)
- DESIGN.md:12-13 says every number is quoted from linked results. But "about 0.2% of DEV slots" (DESIGN.md:35) was computed on this branch (274 of 119880).
- DESIGN.md:92-93 lists held-out vb05 under "development measure". vb05 is held-out (live-v3/protocol.md:103).

**N10. "Reused unchanged … stream assembly" claims too much.**
(Rules F8. Votes: 2 nit.)
- README.md:8 says the listener's stream assembly is reused unchanged.
- In fact the group splice at hidden_listen_v2.py:94-107 is re-implemented per slot (scheduler.py:119-147), and is shown equal by tests and hashes.
- What is reused unchanged: the solvers (run as a subprocess), live_groups and syn_listen.stream.

**N11. The November 28 commands read downloads from the repository root, without -I.**
(Rules F9. Votes: 2 nit.)
- The commands are at README.md:96-97.
- The practical risk is nil: .cf32 files are data, and Python puts the script's directory on the path, not the working directory.
- Adding -I alone would break receive_drm_iq.py: its sibling imports fail with ModuleNotFoundError at line 14. The fix is a separate download directory.

## Refuted or narrowed

- **L5:** one skeptic refuted it. DESIGN.md's rule text matches the code; only the bracketed KCBS byte ranges are incomplete.
- **F6, music figure:** refuted. The 14.28 dB and 8.92 dB figures are quoted in the linked examples/dec03/h3/README.md:50-51 and examples/dec02/README.md.
- **F6, November 28 cited for the default:** weak. It is labelled descriptive, and live-v3/protocol.md:245-246 draws the same comparison.
- **F7, "without saying":** overstated. README.md:37 and regress.py:8 say that the solvers are reused through --hidden.
- **F8, "only syn_listen.stream is reused":** overstated. live_groups and the solver subprocess are also reused unchanged.
- **L1, scope:** rare on real data (below 1% of role-2 ACELP slots), and only with a gate on and --role1-gain off.
- **L4, scope:** applies only when slot 59 is ACELP or inactive, solved and accepted, not in every live group.
- **L9, scenario:** results.json stores gate-v1 acceptance as slots, not roles, so the gap is visible only in decisions.csv.
- **F9, "run with -I":** -I breaks receive_drm_iq.py as written.
- **L6, "likely WB" on the captures:** unverified, because no capture decisions.csv is available here. It is shown to be WB only on dev1246.

## Not checked

- **Other recordings were not re-run.** dev0448, the five capture segments and November 28 were not reproduced.
  - For dev0448 (all gates) and for the captures' v3 and all rows, the bit-exact claims rest only on the branch's results.json.
  - November 28 and the captures' gate-none rows are anchored to committed files.
- **The default path without --hidden** was not run. There the scheduler runs hidden_listen_v2.py itself with --policies base. Only the branch's own November 28 statement at README.md:123-125 covers it.
- **The IQ entry path** (receive_drm_iq.py through --sample-rate) was not run. The float-to-int sample-rate workaround was read, not run.
- **Solver determinism** across repeated runs in one container was not tested. There was one run, and it matched the other container's hashes.
- **The authoring session's files** were not seen: its regress.json and hidden report.json files are not committed, and work/sched is not on this machine. Which model the seven non-November-28 hidden runs used is unknown.
- **eSTOI figures** were compared with committed reports, not recomputed. No audio effect of N1 or S5 was measured.
- **Mode bytes.** The EVS mode-table meaning of 0xe8-0xf7, and the mode bytes behind the 'other' class on the captures, were not checked.
- **Leftover hidden directories.** Whether any v2-model or v1-listener output directories exist under work/ was not checked.
- **Container setup.** The setup claims (restore_handoff.sh, the decoder build) and the claim that heavy jobs ran niced were not checked.
- **A1 sources.** The source of the A1 shares TRA 3.1% and AUD 0.5% was not found.
- **The worktree itself** was not run, because it has no work/. A verified-identical archive was used instead.

## Recommendation

**Merge after the listed fixes.**

The core claims hold:
- They are reproduced bit for bit on DEV 12:46, across two containers.
- They are anchored to committed files for November 28 (all three gates) and for the five capture segments (gate none).

The required fixes are small. None changes a committed stream or hash.

Required before merge:
1. **scheduler.py, model check.** On the --hidden path, pass `a.model` (defaulting to the v3 model) to load_solvers instead of None. For gates v3 and all, refuse a hidden report that has no model_sha256. Write the model sha256 into the scheduler's report.json. (S1)
2. **collect.py and regress.py, model record.** Copy hidden_model_sha256 from regress.json into results.json, and regenerate results.json and results.md from the existing regress.json files; no solver re-run is needed. Make regress.py fail unless hidden_model_sha256 is 33327126…. If those regress.json files no longer exist, say in the README that only November 28's model is on record. (S1)
3. **scheduler.py, load_solvers checks.** Require report.json. Refuse gids at or past the live-group count. Refuse --gate v3 when the confidences are NaN. (S2)
4. **DESIGN.md:89.** Replace the sentence with a true one: v1 passed its own held-out rule on na02 and November 28, and v3 passed a later rule that required it to beat v1 on vb05. (S3)
5. **README.md:159-161 and results.md.** Use one basis for the transform-word counts and say what it is. Either label the results.md columns "keyed groups" and give keyed-over-keyed shares, or count all received slots (62.5%, 17.5%, 23.0%, 23.0%). (S4)
6. **Copy-source docs** at scheduler.py:93, frame_policy.py:9-10 and DESIGN.md:23. Role 2 copies the role-1 fill word. Role 3 copies the role-0 word after it, except at slot 59, where it keeps its own ciphertext; this is frozen behaviour, kept for bit-exactness. (S5)
7. **frame_policy.py:37 and README.md:159-161.** Drop "never seen". Say that keyed 'other' words (WB ACELP 0x28-0x4f on DEV) are concealed in roles 1-3, about 5% of received slots on s2 Edo 22:00 and s2 JL1EDU. (N3, which is closely tied to fix 5)

Optional (nits; can come in a later commit):
- **N1.** Either drop the role-1 gain keys from the dict passed to solved_words when role-1 gain is off, or state the scope in the README. Add a test with role1_gain=False.
- **N2.** In regress.py, compare each reused report's keyed hash and solvers with the current inputs, or add --force. Note the --hidden reuse in the table.
- **N4, N5, N6.** Keep the verdicts in decision rows, note the two v1-rule counts, and say that by_role_class counts received slots only.
- **N7.** Add "on KCBS" to the brackets in DESIGN.md.
- **N8.** Rebase onto the current base and update the reference-check sentence.
- **N9, N10.** Fix the provenance and wording slips.
- **N11.** Use a separate download directory in the November 28 commands.
