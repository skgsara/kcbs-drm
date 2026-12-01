# Protocol: E1, broadcast gate test of A3.1-T v2 on DEV role 0 (registration, 2026-12-01)

**How the freeze works.** E1 is frozen by `MANIFEST.sha256` in this folder. It pins:
- this file;
- `scripts/e1_adapter.py`;
- `scripts/e1_summarize.py`.

This file is immutable from the commit that adds the manifest. The DEV arm refuses to run unless that manifest, v2's manifest (`examples/dec01/a3t-v2/MANIFEST.sha256`, SHA-256 `591ef086…`, frozen at commit `3d19258`) and this committed file all check out. Notes written after the freeze go to `addenda.md`. No DEV capture or key file has been opened for E1 before the freeze.

## 1. Question

Does v2's strict exact TCX20 gate (v2 step 3) keep rejecting wrong j5–j7 prefixes on real broadcast TCX20 frames? The test fixes the number of gate frames m (4–7), at and just above v2's cut-off n_gate ≥ 4. A second question: how often does the truth fail the gate with j10 unresolved, which decides whether v2's j9 rule is safe on broadcast?

E1 says nothing on v2's selection and acceptance (steps 4–6). Its reference is the same role 80 ms earlier, not v2's cross-role reference.

## 2. Data

**Files.** The DEV captures of the blind-mask benchmark (`examples/nov28/blind-mask-benchmark/split.json`, split `dev`), opened by exact name only:

| Capture | Dumps (`contrib/kcbsdrm/reference/`) | Keys (`contrib/kcbsdrm/keys/`) |
|---|---|---|
| **primary** `nov25-0448+0457-3205-hik` | `sf_2026-11-25_0448KST_3205_hik.bin`, `sf_2026-11-25_0457KST_3205_hik.bin` | `keys_2026-11-25.npz` (split.json SHA-256 `4f09ba2d…`) |
| descriptive `nov25-1246-6140-merged` | `sf_2026-11-25_1246KST_6140_merged.bin` | `keys_2026-11-25_1246KST_merged.npz` (`719f10b1…`) |

**Reading discipline.** Each file is read once to parse and once to hash. This mirrors round 2's `dev_broadcast.py`, and the reads are logged in `results/dev_run.json`. Nothing walks a directory.

**Groups.**
- Complete groups are deduplicated by counter in dump order and sorted by counter.
- Excluded:
  - the 11 groups in `examples/nov30/a3h/tcx20/results/wrong_key_check.json`;
  - groups whose role-0 key bytes ks[0..10] are not all CRC-supported.
- Role 0 is decrypted with ks[0..10].

**Prior uses of these frames.** E1 is not fresh data:
- round 1 ran the exact gates on the truth of every DEV role-0 frame and chose the 11 excluded groups from that;
- round 1 measured single-byte gate pass rates on these frames;
- round 2 ran a previous-cycle j5 beam step on DEV role 0 and priced j10 there.

**What is new:** wrong-prefix survival for whole beams at a fixed m, and the truth's failure rate with j10 left at mask 0, on the same block.

## 3. Instances (`scripts/e1_adapter.py`; v2's code is imported unchanged)

**Instance.** One group's role 0 at one m ∈ {4, 5, 6, 7}. The 15 decrypted role-0 frames are placed in the role-1 slots of an otherwise empty group, which is all `v2rule.CaseRun` reads. v2 then draws a simulated uniform mask m5–m10 over their j5–j10, as on syn-dev, with seed `zlib.crc32('E1/dev/<capture>/<counter>/<m>/0')`. The broadcast plaintext therefore supplies real frames, and the simulated mask supplies the labels.

**Block.** Cycles are scanned a = 0…14, b = a…14, in that order. The first [a, b] that satisfies all three conditions is used:
- it holds exactly m TCX20 frames whose ctx-HM flag is clear;
- it has at least 2 scored cycles;
- it has at least 1 same-role pair.

The beam and the gate see only the TCX20 frames inside [a, b]. A group with no such block has no instance at that m and is counted as such.

**Scored cycle and reference.**
- **Scored cycle c:** inside [a, b] with c ≥ 1. Target frame c is non-transition TCX20, and the **true** frame c − 1 is non-transition TCX20 and decodes as a TCX spectrum frame.
- **Reference:** |x| of that true frame c − 1. This is stronger than a receiver would have for role 1. It makes the adapter's beam prefixes more truth-like, which is the harder case for the gate.
- **Same-role pair (c, c + 1):** both inside [a, b], both non-transition TCX20.

**Recorded per instance:**
- the final width-5 and width-25 beams over j5–j7 (`CaseRun.beam`);
- gate survivors of every prefix in either beam: all 65,536 (j8, j9), the strict gate on every TCX20 frame of the block, j10 at mask 0;
- truth arm (a): all six true mask bytes, a key audit;
- truth arm (b): the true j5–j9 with j10 at mask 0, the operational case;
- the full v2 decision (`v2rule.run`) and its labelled outcome. This is descriptive only: the adapter's reference is not v2's.

## 4. Run

- **Command:** `e1_adapter.py --arm dev --workers 3`. Its run order is fixed: m = 4, then 7, 5 and 6; within each m, the primary capture first.
- **Restarts:** records are appended per instance and are deterministic per instance. A restart resumes after the last complete record, and every start is logged in `results/dev_run.json`. The first complete pass over all instances is the result.
- **Summary:** `e1_summarize.py results/dev_records.jsonl --out results/dev_summary.json`.

## 5. Decision rules (`scripts/e1_summarize.py`; every outcome is covered)

**Key-audit exclusion.** On the primary capture, instances failing truth arm (a) are excluded from every arm at that m.

**Verdict,** applied in this order:
1. **Key audit.** If more than 2% of m = 4 primary instances fail truth arm (a): **INCONCLUSIVE_KEY_AUDIT**. The keys are audited, and E1 is re-registered.
2. **Wrong prefixes at m = 4.** Let S4 be the number of included m = 4 primary instances in which any wrong prefix of the final width-5 beam (4 or 5 of them) keeps a gate survivor, and N the number of included instances.
   - S4 = 0 and N ≥ 300: **PASS**.
   - S4 = 0 and N < 300: **INCONCLUSIVE_UNDERPOWERED**.
   - S4 ≥ 1: look at m = 7, with S7 and N7 defined likewise:
     - S7 ≥ 1: **KILL_BROADCAST_TRANSFER**. TCX20 commits on broadcast stay exploratory until a second, independent evidence type exists.
     - S7 = 0 and N7 ≥ 100: **FAIL_M4_PASS_M7**. A v3 takes its eligibility from the leak curve and is tested on E3, not on DEV again.
     - S7 = 0 and N7 < 100: **FAIL_M4_M7_UNDERPOWERED**. Broadcast TCX20 commits stay exploratory pending E3.
3. **Widening.** The widened beam is kept only if no included m = 4 primary instance has a surviving wrong prefix in the final width-25 beam. Otherwise v2.1, which drops widening, is frozen before E2.
4. **j9 on broadcast.** Allowed only if all three hold:
   - the verdict is PASS;
   - truth arm (b) fails in at most 4% of included m = 4 primary instances;
   - the v2 adapter decisions at m = 4 commit no wrong j9 bit.

   Otherwise broadcast commits stop at j5–j8.

**Why these thresholds** (choices, stated before the data):
- N ≥ 300 gives a one-sided 95% upper bound of about 1% per instance at S4 = 0, under independence. Groups are consecutive 1.2 s windows of one morning's programme, so that bound is optimistic.
- N7 ≥ 100 gives about 3%.
- The 2% key-audit limit is three times the 0.65% of DEV key sets round 1 found wrong.
- The 4% limit on truth arm (b): in round 2's truth-class-removed pools at n_gate ≥ 4, 16 of 142 roles ended with a wrong j9 commit. At a 4% truth-failure rate, that is about 0.45% of eligible roles.

**Descriptive.** The 6140 kHz capture and the m = 5–6 leak curve are reported with the same metrics. They are not part of the verdict.

## 6. Departures from v2's planned E1 design (v2 protocol section 5), stated before any DEV data is read

1. **The paired syn-dev role-0 arm becomes a code check.** v2's protocol allows round-2 sources only for code checks. One such check ran before this registration: `e1_adapter.py --arm syn --limit 2 --ms 4 --tag codecheck`, results in `results/syn-codecheck_*`. Over 16 syn-dev role-0 instances at m = 4:
   - 0 instances with a surviving wrong width-5 prefix;
   - 1 instance with a surviving wrong width-25 prefix;
   - 13 of 16 widened;
   - truth arm (a) and (b) failures: 0;
   - v2 adapter decisions: 6 accepts, all exact, 4 j9 commits, 0 wrong bits.

   So the widened beam may leak even on syn-dev. That was known before E1's data was opened.
2. **Exclusion is per instance (group and m), not per group,** so that adding m = 7 cannot change the m = 4 result.
3. **The full v2 decision is recorded** as a descriptive secondary.

## 7. Reproduction

- **Rebuild:** follow v2's protocol section 8.
- **Check:** `python3 examples/dec01/a3t-v2/scripts/preflight.py` must report no mismatch.
- **Run:** `e1_adapter.py --arm dev --workers 3`, then `e1_summarize.py`.
