# Protocol: E1, broadcast gate test of A3.1-T v2 on DEV role 0 (registration, 2026-12-01)

**How the freeze works.** E1 is frozen by `MANIFEST.sha256` in this folder, and this file is immutable from the commit that adds it. Notes written after the freeze go to `addenda.md`. The manifest pins:
- the E1 files: this protocol, `scripts/e1_adapter.py`, `scripts/e1_summarize.py` and `scripts/test_e1_summarize.py`;
- v2's manifest;
- `examples/nov28/blind-mask-benchmark/split.json` and `examples/nov30/a3h/tcx20/results/wrong_key_check.json`;
- the DEV parse chain: `contrib/kcbsdrm/scripts/pair_analyze.py`, `scripts/evs_candidates.py`, `scripts/render_continuous.py` and `scripts/build_evs_gcc_independent.py`.

**What the DEV arm checks before it starts.** It refuses to run unless:
- v2's strict preflight passes, with v2's manifest SHA-256 equal to `591ef08661a0b452b034082fd43de16711d553741cb3b918321bb929ebe486ab` (v2 frozen at commit `3d19258`);
- every E1-pinned file matches the E1 manifest;
- the E1 manifest and every pinned file are committed and unmodified.

**Data status.** No DEV capture or key file has been opened for E1 before the freeze.

## 1. Question

Does v2's strict exact TCX20 gate (v2 step 3) keep rejecting wrong j5–j7 prefixes on real broadcast TCX20 frames? The number of gate frames is fixed at m = 4–7, at and just above v2's cut-off n_gate ≥ 4. A second question: how often does the truth fail the gate when j10 is unresolved, on whole roles? That rate decides whether v2's j9 rule is safe on broadcast.

E1 does not test v2's selection and acceptance (steps 4–6).

## 2. Data

**Files.** The DEV captures of the blind-mask benchmark (`split.json`, split `dev`), opened by exact name only:

| Capture | Dumps (`contrib/kcbsdrm/reference/`) | Keys (`contrib/kcbsdrm/keys/`) |
|---|---|---|
| **primary** `nov25-0448+0457-3205-hik` | `sf_2026-11-25_0448KST_3205_hik.bin` (`5d1630fd…`), `sf_2026-11-25_0457KST_3205_hik.bin` (`c0ff7cfb…`) | `keys_2026-11-25.npz` (`4f09ba2d…`) |
| descriptive `nov25-1246-6140-merged` | `sf_2026-11-25_1246KST_6140_merged.bin` (`d2568929…`) | `keys_2026-11-25_1246KST_merged.npz` (`719f10b1…`) |

**Reading discipline.**
- Each start hashes all five files first and compares them with the SHA-256 values registered in `split.json`. It aborts before parsing on any mismatch.
- It then parses each file once, as round 2's `dev_broadcast.py` did. A restart repeats this.
- Every start logs its reads in `results/dev_run.json`. Nothing walks a directory.

**Groups.**
- Complete groups are deduplicated by counter in dump order and sorted by counter.
- Excluded, and counted:
  - counters with no key entry;
  - the 11 groups in `wrong_key_check.json`;
  - the groups that `split.json`'s label check dropped: 10 at 3205 and 4 at 6140;
  - groups whose role-0 key bytes ks[0..10] are not all CRC-supported.
- Role 0 is decrypted with ks[0..10].
- Rough expectation, not a guarantee: round 2 found 649 role-1 base-pool roles among 1,104 keyed 3205 groups, so about that many m = 4 role-0 instances.

**Prior uses of these frames.** E1 is not fresh data:
- round 1 ran the exact gates on the truth of every DEV role-0 frame, found all 81 failing broadcast TCX20 truth frames inside 7 of the 11 excluded groups, and measured single-byte gate pass rates;
- round 2 ran a previous-cycle j5 beam step on DEV role 0 and priced j10 there.

**What is new:** wrong-prefix survival for whole beams at a fixed m, the most truth-like wrong prefixes (the oracle beam), and the whole-role truth failure rate with j10 unresolved.

## 3. Measurements (`scripts/e1_adapter.py`; v2's `pipelib.py` and `v2rule.py` imported unchanged)

**Group pass (once per group).** v2's gate runs on every TCX20 frame of the group's role 0, twice:
- **(a) key audit:** with all true bytes. A key failure is half or more of those frames failing, round 1's criterion. Key-failure groups are excluded from every arm, and their results are reported separately. Round 1's result means this count is expected to be 0, so (a) mainly checks consistency.
- **(b) operational arm:** with a simulated mask whose j10 stays at mask 0 (seed `zlib.crc32('E1/dev/<capture>/<counter>/role/0')`).

**Instance.** One group's role 0 at one m.
- **Setup:** the 15 decrypted role-0 frames go into the role-1 slots of an otherwise empty group, which is all `v2rule.CaseRun` reads. v2 then draws a uniform simulated mask m5–m10 over their j5–j10 (seed `zlib.crc32('E1/dev/<capture>/<counter>/<m>/0')`). The broadcast plaintext supplies real frames, and the simulated mask supplies labels.
- **Block:** cycles are scanned a = 0…14, b = a…14, in that order. The first [a, b] that satisfies all three conditions is used:
  - it holds exactly m TCX20 frames whose ctx-HM flag is clear;
  - it has at least 2 scored cycles;
  - it has at least 1 same-role pair.

  The beams and the gate see only the TCX20 frames inside [a, b]. A group with no such block has no instance at that m.
- **Scored cycle c:** in [a, b] with c ≥ 1. Target frame c is non-transition TCX20, and the true frame c − 1 is non-transition TCX20 and decodes as a TCX spectrum frame. Frame c − 1 may be frame a − 1, outside the block; this is recorded per instance.
- **Same-role pair (c, c + 1):** both inside [a, b], both non-transition TCX20.
- **Checks:** n_gate (v2's own count on the masked frames) must equal m, or the instance is recorded as an error.

**Wrong-prefix arms.** All beams share the instance's mask. Every prefix of every beam goes through v2's strict gate: all 65,536 (j8, j9), j10 at mask 0, every TCX20 frame of the block.

| Arm | Width | Scored against | Purpose |
|---|---|---|---|
| **adapter** | 5 | \|x\| of the true frame c − 1 (same role, 80 ms earlier) | the nearest fully known reference to v2's operational one |
| **oracle** | 5 | \|x\| of the true frame c itself | the most truth-like wrong prefixes, the hard cases for a termination gate |
| **widening** | 25 (adapter reference) | as the adapter arm | m = 4 only |

The adapter reference differs from v2's (role 0, 20 ms earlier). The direction of the resulting bias is unknown. The code check put the truth in the adapter beam in only 3 of 16 m = 4 instances, so its wrong prefixes tend to lie far from the truth, which may favour PASS. The oracle arm brackets this.

**Recorded per wrong prefix with survivors:** whether any survivor falls in an evidence class other than the truth's (S_distinct, as in v2 step 4).

**Recorded per instance:**
- block truth arms (a) and (b), descriptive;
- the full v2 decision, descriptive only, reported for non-widened instances;
- block length, mixed block, ctx-HM and transition frames in the block, the role's n_gate, reference outside the block, and truth-in-beam for every arm.

## 4. Run

**Order.** `e1_adapter.py --arm dev --workers 3` runs, in a fixed order:
1. the group pass on both captures;
2. the primary capture at m = 4, then 7, 5 and 6;
3. the 6140 capture at m = 4.

**Runtime.** The code check took about 20–25 s per instance at m = 4 and 19–25 s at m = 7 with 3 workers. For roughly 500–650 instances per m on the primary capture, expect about 3–4 h per m and 12–16 h in all.

**Restarts.**
- Every start is logged in `results/dev_run.json` before any data is read: argv, UTC time, git HEAD, both preflight receipts and the planned instance lists.
- A partial last line is dropped and logged.
- The last two complete records are recomputed and must match exactly; otherwise the run stops.
- The run then resumes. This replaces v2's "restart from scratch" run rule (departure 6).

**Errors.** An instance that raises is recorded as an error, and the run continues.

**Verdict timing.** The verdict is written once every planned primary instance and group has a record. The 6140 arm is descriptive and does not hold it up.

**Operator and visibility.** The operator is the Claude Code session that registered E1, under the repository owner's account. Interim results print during the run. Nothing they could influence remains free after the freeze.

**Summary.** `e1_summarize.py --name dev --out examples/dec01/a3t-v2-e1/results/dev_summary.json`.

## 5. Decision rules (`scripts/e1_summarize.py`, `verdict()`; unit-tested over every branch in `scripts/test_e1_summarize.py`)

**Definitions.**
- **Leak:** an instance in which a wrong prefix of the adapter or the oracle width-5 beam keeps a gate survivor.
- **N_m, S_m:** included primary instances and leaking instances at m. Included means not in a key-failure group and not an error.
- **W4:** included m = 4 primary instances with a surviving wrong width-25 prefix.

**Verdict,** applied in this order:
1. **Key audit.** More than 2% of primary groups are key failures: **INCONCLUSIVE_KEY_AUDIT**.
2. **Errors.** More than 1% of primary instances (m = 4–7) are errors: **INCONCLUSIVE_ERRORS**.
3. **S4 = 0:**
   - some S5, S6 or S7 ≥ 1: **FAIL_ABOVE_M4**;
   - otherwise **PASS** if N4 ≥ 300, else **INCONCLUSIVE_UNDERPOWERED**.
4. **S4 ≥ 1:**
   - S7 ≥ 1: **KILL_BROADCAST_TRANSFER**;
   - S7 = 0 and N7 ≥ 100: **FAIL_M4_PASS_M7**;
   - otherwise **FAIL_M4_M7_UNDERPOWERED**.

**Widening.** Kept (E2 runs v2) only if N4 ≥ 300 and W4 = 0, and the verdict is not INCONCLUSIVE_KEY_AUDIT or INCONCLUSIVE_ERRORS. In every other case E2 runs **v2.1**, which is v2 with step 3's widening deleted and nothing else changed. Dropping widening is the expected outcome: the code check had a surviving wrong width-25 prefix in 1 of 16 syn-dev instances.

**j9 on broadcast.** Allowed only if the verdict is PASS and the one-sided 95% upper bound of the whole-role truth-(b) failure rate is at most 4%. That rate is computed over included primary groups whose role 0 has n_gate ≥ 4, with the bound taken from integer counts. Otherwise broadcast commits stop at j5–j8.

**Consequences:**

| Verdict | Broadcast TCX20 commits | Next step | E2 runs |
|---|---|---|---|
| PASS | j5–j8 under v2 or v2.1; j9 by the j9 rule | E2, then E3 | widening outcome |
| INCONCLUSIVE_UNDERPOWERED | none | E3 supplies more broadcast instances | v2.1 |
| INCONCLUSIVE_KEY_AUDIT or _ERRORS | none | fix, then re-register E1 | v2.1 |
| FAIL_ABOVE_M4 | exploratory | a v3 cut-off above the largest leaking m, tested on E3 | widening outcome |
| FAIL_M4_PASS_M7 | exploratory | a v3 taking eligibility from the leak curve, tested on E3 | widening outcome |
| FAIL_M4_M7_UNDERPOWERED | exploratory pending E3 | E3 | widening outcome |
| KILL_BROADCAST_TRANSFER | exploratory until a second, independent evidence type exists | that evidence type | widening outcome |

**Reported with the verdict.**
- The 6140 capture's m = 4 leak count. A PASS with 6140 leaks is reported as qualified.
- Clustered bounds under v2's DEFF convention (ρ = 0.1), with source, dump and minute (counter // 50) as cluster units. E1 is one programme, so a PASS at N4 = 300 supports only about a 27% (source) or 15% (dump) one-sided bound, against 1% under independence. By minute it is 2–6%, depending on how many instances fall in each minute (about 14–50). Any statement of a PASS quotes these.
- The m = 4 leak counts split by:
  - truth in or out of the adapter beam;
  - natural (role n_gate 4–7) or truncated roles;
  - mixed blocks;
  - ctx-HM or transition frames in the block;
  - a reference outside the block.
- S_distinct, and the excluded groups' results.

**Why these thresholds** (choices, stated before the data):
- **N4 ≥ 300:** about 1% at S4 = 0 under independence, and see the clustered bounds above.
- **N7 ≥ 100:** about 3%.
- **2% key audit:** three times the 0.65% of DEV key sets round 1 found wrong, which are already excluded.
- **1% errors:** a code-integrity limit.
- **4% for the j9 rule:** in round 2's truth-class-removed pools at n_gate ≥ 4, 16 of 142 roles (11%) ended with a wrong j9 commit. A whole-role truth-failure rate of 4% would make that about 0.45% of eligible roles.

## 6. Departures from v2's planned E1 design (v2 protocol section 5), stated before any DEV data is read

1. **The paired syn-dev role-0 arm becomes a code check,** because v2 allows round-2 sources only for code checks (section 7).
2. **An oracle width-5 beam is added as co-primary** (section 3).
3. **The width-25 arm runs only at m = 4,** where the widening decision is made, and the 6140 capture runs only at m = 4.
4. **The block rule is refined.** "The first contiguous run holding exactly m" becomes the scan order and conditions of section 3 (at least 2 scored cycles and 1 pair). A reference may come from frame a − 1.
5. **The key audit works per group,** by round 1's half-the-frames criterion, rather than per instance or block.
6. **Restarts resume** with a determinism check, instead of restarting from scratch.
7. **The j9 rule uses the whole-role truth-(b) rate,** not block rates or the descriptive v2 decisions.
8. **PASS requires no leak at any m = 4–7.**
9. **Groups dropped by `split.json`'s label check are excluded.**

## 7. Code check before the freeze (spent round-2 syn-dev sources, role 0)

`e1_adapter.py --arm syn --limit 2 --ms 4,7 --tag codecheck` → `results/syn-codecheck_*`, summarised with `--code-check`. It found:
- **Instances:** 29 (16 at m = 4, 13 at m = 7), 0 errors.
- **Leaks:** none in either width-5 arm.
- **Widening:** 1 of 16 m = 4 instances had a surviving wrong width-25 prefix.
- **Truth in beam:** adapter 3 of 16 and 3 of 13; oracle 16 of 16 and 13 of 13.
- **Truth arms:** no failures, in blocks or in whole roles.
- **Restart:** a restart reran the determinism check (identical) and resumed. A planted partial last line was dropped and logged.
- **Unit tests:** `test_e1_summarize.py` passes all 13 verdict cases.

An earlier draft's code check (commit `d47a351`) gave the same width-5 and width-25 counts at m = 4.

## 8. Reproduction

- **Rebuild:** follow v2's protocol section 8.
- **Check:** `python3 examples/dec01/a3t-v2/scripts/preflight.py` must report no mismatch.
- **Test:** `python3 examples/dec01/a3t-v2-e1/scripts/test_e1_summarize.py`.
- **Run:** `e1_adapter.py --arm dev --workers 3`, then `e1_summarize.py --name dev --out …`.
