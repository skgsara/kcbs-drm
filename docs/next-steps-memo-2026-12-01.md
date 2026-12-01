<!-- Provenance: written on 2026-12-01 by a planning workflow. Four independent proposers each took one lens: expected value and coverage, methodology and false-accept risk, the fastest real-broadcast deliverable, and key structure plus data acquisition. Each proposal was checked by a verifier told to refute it, then one synthesis wrote this memo. It is a planning document, not a result. Spot-checked against the receipts in the session: the oracle value rows (examples/nov30/a3h2/tcx20-value/README.md, table rows r1_tcx_role_k5, tcx_role_k5_j10gate and tcxhq_role_k5), A1's strategy table (examples/nov30/byte-sensitivity/results.md, lines 132–140), and the seed-scan branch head (d59ac24, 17 of 18). Other figures are as the agents cited them. Where this memo and a study's verify/report.md disagree, the report holds. -->

# Decision memo: next steps for KCBS-2 IQ-only decoding (2026-12-01)

## 1. Recommendation

**Keep the last session's top priority, with one test added before roles 2–3 and the role order changed.** Freeze A3.1-T v2 now. Next, run a pre-registered test that tries to falsify the frozen v2 gate on text-labelled DEV broadcast role 0. Then extend to roles 2–3: start with the front end, and do role 3 before role 2. B runs alongside as a staged side track, not as the lead. **Demote A3.0.** It is almost certain to show nothing. Replace it with a cheap run in A1's harness: A3.S Stage 1 plus a mode-aware role-1 fill.

1. **Freeze A3.1-T v2, then test its gate on DEV broadcast role 0.**
   - **Why first.** All four proposals and all four verifiers agree the freeze is cheap (about 1 h, needs nothing in work/) and overdue. The v1 freeze cannot be verified: no hash was recorded (examples/nov30/a3h2/tcx20-pipeline/verify/report.md:32).
   - **The gate carries the safety claim.** In the ablation, removing the accept checks changes little: 77 accepts with 5 false against 72 with 4 (results/eval_metrics.json primary.k5.ablation_main). Role 0 is the only real-broadcast label set for TCX20 hidden-byte positions.
   - **The broadcast signal is mixed, so measure it directly.** A random j6–j10 tail passes a single frame 0.102 of the time on DEV 3205, 0.022 on syn-dev and 0.013 on DEV 6140 (a3h/tcx20/verify/recount_receipts.json). Per-frame pass rates do not compose across frames (results/gate_diag.json). So measure the per-role leak; do not argue from bits per frame.
   - **Pass/fail, not tuning.** Run it as a pass/fail test of the frozen v2. Tuning v2 on it would be a fifth post-hoc adjustment.
   - **No extra dependency.** It needs the same probe rebuild as roles 2–3.

2. **Roles 2–3: front end first, role 3 before role 2.**
   - **Why second.** This is the unknown that decides whether TCX20 recovery can ever approach A1's 25% line in keyed music.
     - Role 1 alone never gets below 47.8–55.2%, even with oracle-exact bytes (a3h2/tcx20-value/README.md:27-28).
     - nov27 (broadcast-like mix) needs oracle TCX20 on all three roles plus HQ: 28.0% with TCX20 only, 33.1% with the j10 fill, 2.8% with HQ added (tcx20-value/README.md:169,170,176).
   - **Change (a): measure the front end first.** Roles 2–3 have no text-known bytes, so j0–j4 and the ctx-HM flag (and therefore n_gate) are all hypotheses.
     - Params' L2 top-1 for TCX20 j0..j4 is 0.42 / 0.65 / 0.69 / 1.00 / 0.50 (identifiability/results.md:175-179).
     - Its ≥0.98 calls cover only 5.7% of hidden bytes (identifiability/results.md:15).
     - So A3.0 will not supply the prefix, as roadmap:117 assumes. The first measurement is how often the true j0–j4 lands in a small candidate set.
   - **Change (b): role 3 first, against the following role 0.** That frame is 20 ms later and text-known; for 14 of 15 frames it is in the same group. This takes error propagation out of role 3 and leaves role 2 as the only role with no text-known neighbour on either side.
     - It is untested. It assumes the prefix-determined TCX20 spectral lines depend only on the frame's own bits (expert question 1).
   - **Label it exploratory.** The syn-dev role-1 evaluation roles are used up (176 of 176). The syn-dev sources are 77–82% TCX20, against about a third on broadcast.

3. **B, staged, alongside.**
   - **For.** Coverage caps every end-to-end live claim: reaching 25% end-to-end needs coverage of at least 0.75 even with perfect hidden-byte recovery. Session M's 30.3% has a named cause: the Edogawa 6140 period was never confirmed.
   - **Against making it the lead:**
     - (i) B on its own makes no music usable. Keyed music with nothing recovered sits at 64% equivalent erasure (byte-sensitivity/results.md:132). B's standalone value is speech at eSTOI about 0.49 (:133).
     - (ii) Its decisive test needs four things: a Dream build (none exists; scripts/demod_iq_window.py:42), a multi-GB IQ restore from data-nov29-prospective-iq, a re-implemented class-A builder (lost with work/acquire) and re-demodulation.
     - (iii) Session M is opened, so any number from it is development evidence only.
   - **Start the DEV half now.** It is pure Python on data already in git and takes minutes of CPU.
   - **Where I differ from both sides.** I reject P1's "B is about 6 times A3.1-T", which counts role-0-only audio as 40% usable. I also reject P1's verifier's "B alone adds about 0": an unkeyed group is a total loss, and a keyed speech group with the role-1 fill reaches eSTOI 0.49.

**Side item: replace A3.0 (it costs less than an hour of CPU and can run now).**
- **Why A3.0 goes.** Params' T995 calls cover 49 of 5,290 = 0.9% of role-1 j0–j4 bytes in 0x5x groups (score-M/results.md:375-376; score-E/results.md:329,347).
- **What the receiver does today.** The shipped receiver already fills role 1 regardless of mode (scripts/kcbs_decode_audio.py:5-13, 407-427, 550). For music that is worse than concealment: 68% against 64% (results.md:132-133).
- **What replaces it.** A mode-aware fill was never run (results.md:157): fill ACELP role-1 frames, conceal TCX/HQ role-1 frames. It is the nearest real deliverable for E. A3.S Stage 1 runs alongside it.

**Seed scan: checked, not run.**
- **Status.** The remote head of origin/claude/happy-meitner-e8htuk is d59ac24 ("mt19937_python complete (17 of 18)", 2026-11-30 23:47 UTC), confirmed by git ls-remote at 00:09 UTC. Only mt19937_seedseq remains. The verifiers report every finished generator null, with controls passing.
- **Not on this machine.** Load average was 0.00 at 00:14 UTC.
- **Stale docs.** This checkout still says "5 of 18": iq-only-handoff:26,50-56; roadmap:28,41,170; key-sweep/results.md:16,43.
- **Dependence.** Nothing here depends on the scan. A hit would void A2's decision and override this whole plan.

## 2. Coverage funnel

| Stage | Value | Source | Status |
|---|---|---|---|
| Live complete groups | M: 5,976 over 19:58–00:00 UTC (0.49 per 1.2 s slot). E: 1,874 over about 59 min (about 0.64) | prospective-acquisition/README.md:26,133,299 | measured; per-slot rate assumes the broadcast was continuous |
| Complete → keyed, live | M: 1,555 class A + 258 class-B-only = **30.3%**. E: 492 + 536 = **54.9%** | README.md:133,188-190,299-316 | measured. The M figure is my reconstruction of roadmap:25's "about 30%"; no receipt states it |
| Keyed, archive and DEV | Archive exports 79.6% (68.0% strict). DEV 1,689 / 1,995 = 84.7% | README.md:488-490; tcx20-pipeline/README.md:269 | measured, but by different keying pipelines; not a live reference |
| B projection for M | Edogawa 6140 at class-B:class-A ratios from 264/317 (Yokohama-M) to 540/458 (Edogawa-E): +1,020–1,450 keys, so about 47–55% | derived | **assumption**. Edogawa 6140's per-stream complete-group count is unverified; the 2,530 "groups in file" for pro-M-B (score-M/results.md:41) is unexplained |
| Keyed → role 1 eligible (n_gate ≥ 4) | 824 / 1,689 = 48.8%; 659 / 1,689 have no role-1 TCX20 frame | handoff-review:147; tcx20-pipeline/README.md:277 | measured (blind, DEV) |
| Eligible → exact j5–j8 commit | 132 / 170 = 77.6%, 0 wrong; about 75% re-weighted to DEV's n_gate mix | handoff-review:147 | **syn-dev only**; the n_gate ≥ 4 scope is post hoc; transfer to broadcast is an assumption |
| Role-1 commit per keyed group | about 0.37; per live complete group about 0.11 (M) or 0.20 (E) | derived | assumption |
| Keyed music, nothing recovered | 64.2% median; nov27 65.4% | tcx20-value/README.md:156 | syn-dev |
| Keyed music, oracle role 1 (whole role) | 47.8–55.2%; realistic commit share gains a few points | tcx20-value/README.md:27-28,173 | oracle |
| Keyed music, oracle TCX20 on roles 1–3 with j10 fill | median 12.5%, but **nov27 33.1%**. With oracle HQ too: nov27 2.8% | tcx20-value/README.md:170,176 | oracle; 8 of 9 sources are TCX20-heavy |
| Keyed speech | Role-1 fill: eSTOI 0.490 (51–54%). Oracle j ≤ 4 with random late bytes, buildable for roles 2–3: 0.717 (29–33%). Oracle roles 1–2 exact: 0.775 (23–25%). The 0.758 row cannot be built for roles 2–3 | byte-sensitivity/results.md:133,137-139 | oracle rows |
| End to end, music | Treating unkeyed groups as 100% loss and mixing linearly: M ≈ 0.70 + 0.30 × 64 ≈ 89%; E ≈ 80%. 25% needs coverage ≥ 0.75 even with perfect recovery in keyed groups; at DEV's 0.847, keyed erasure must be ≤ 11% | derived | **assumption**: linear mixing of 1.2 s bursts |

**Verdict: no realistic near-term path reaches A1's 25% line on broadcast-like content.**
- **Within keyed groups of broadcast-like music,** reaching it needs TCX20 and HQ recovered on nearly all hidden roles. TCX20 alone, even oracle-exact with the j10 fill, leaves 33.1%.
- **What exists today:**
  - role 1 only, about 75% of eligible roles, on syn-dev;
  - HQ acceptance at 1 of 20 (handoff-review:149);
  - roles 2–3 untested.
- **End to end on live air,** it also needs coverage of at least 0.75, against 30–55% measured.

Keep the 25% line as the criterion within keyed streams, and always report coverage-weighted figures beside it. For the receiver, track usable keyed seconds.

## 3. First session plan

**Already rebuilt in work/:** ref/evs, evs_gcc_independent (EVS_dec, EVS_cod), evs_candidate, phase1/streams and key-sweep (checked with a non-recursive ls).

**Missing:**
- work/a3h: TCX20 probe and cases.npz;
- work/handoff-check: HQ probes, libenvdec.so and role0-labelled;
- work/a3h2: the round-2 scripts;
- a Dream build;
- work/acquire.

Steps:

0. **Housekeeping, no compute.**
   - Add to the pending hygiene record: three advisory passes in this strategy round printed the seed-scan branch's examples/nov30/key-sweep/receipts/seedscan/summary.json. Its targets block holds a 16-byte key for counter 43733546, inside the TEST window 43,730,000–43,772,000. It is a derived receipt and nothing was built from it.
   - Before that branch is merged, add a warning that the targets block holds TEST-window keys, or move it into a separate file.
   - Watch the scan by commit message only. When it finishes: merge, update the key-sweep null statement, the handoff and roadmap C, and run its adversarial review.
   - Cap concurrent jobs at 3 workers.
1. **Freeze A3.1-T v2 (about 1 h).**
   - Create a tracked directory such as examples/dec01/a3t-v2/. work/ is gitignored (.gitignore:1).
   - protocol.md holds:
     - the rules at handoff-review:171-175 (n_gate ≥ 4; j9 committed only when no other gate-surviving class shares j5–j8, with varying bits flagged; beam width 25 on an empty pool; no z floor; same-role check kept);
     - deterministic tie-breaks;
     - the named future evaluation sets;
     - the kill rules in section 4.
   - MANIFEST.sha256 covers protocol.md, the scripts from examples/nov30/a3h2/tcx20-pipeline/scripts/ (pipelib.py, run_cases.py, evalib.py, widen.py, stress_lowgate.py, dev_broadcast.py) and a tree hash of work/ref/evs/src/c-code.
   - The driver's preflight refuses to run on any hash mismatch.
   - Commit and push it, with the user's go-ahead, before any run.
2. **Rebuild the probes.**
   - Restore the trees without walking the filesystem: `mkdir -p work/a3h && git archive HEAD:examples/nov30/a3h | tar -x -C work/a3h`. Do the same for handoff-review into work/handoff-check and a3h2 into work/a3h2.
   - TCX20 probe: run `tools/apply_hooks.py`, then `build.py`, then `validate_probe.py`. It must give PCM bit-identical to EVS_dec, with LIGHT equal to STREAM. Add the new SHA-256 to the manifest; the old 05f429eb… is not expected to reproduce.
   - HQ probes: apply `patch -p1` with `hq_probe.diff` and `term.diff` in a scratch copy, not in the reference tree. Build both probes, then `libenvdec.so`.
   - Regenerate `work/a3h/beam/results/cases.npz` with `select_cases.py`.
   - Smoke test: rerun at least 5 v1 evaluation roles. Their decisions must match `eval_records.jsonl`.
3. **Register, then launch, the DEV role-0 check.**
   - Location: examples/dec01/a3t-v2-bcast/protocol.md, hashed and committed before any run.
   - **Data:**
     - 3205 (0448+0457) is primary; report 6140 (1246) descriptively.
     - Open files by exact name only, as dev_broadcast.py does: the three `sf_2026-11-25_*` captures and the two named key files.
     - Exclude the 11 groups in examples/nov30/a3h/tcx20/results/wrong_key_check.json.
     - Run an all-true-bytes positive control on each instance; exclude and count any that fail.
   - **Wrong prefixes:** the k=5 beam over j5–j7, scored against role 0 one cycle earlier, which is the only fully known reference (tcx20-pipeline/README.md, "Transfer check" section). Add the 20 extra prefixes that k=25 widening exposes.
   - **Enumeration:** all 65,536 (j8, j9) on m ∈ {4, 5, 6, 7} truncated frames without ctx-HM.
   - **Metrics:**
     - per role: any wrong-prefix survivor (primary);
     - truth fails the gate with j10 at mask 0;
     - j9-cautious commits in pools with the truth's class removed.
   - **Size and pairing:** at least 300 instances at m=4 on 3205. Run a syn-dev role-0 arm with identical code.
   - **Running:** background, 2–3 workers, a few hours.
4. **In parallel, runnable now: A3.S Stage 1 plus the mode-aware fill.** Register a protocol and record its hash first. Work in a copy of examples/nov30/byte-sensitivity/steady.py.
   - **(i) Mode-aware role-1 fill.** ACELP/INA role-1 frames take j5–j10 from the previous frame; TCX/HQ role-1 frames are concealed; roles 2–3 are concealed.
   - **(ii) Receiver-buildable early-byte strategies on role-2/3 ACELP frames.** Fills come only from frames a receiver has: role 2 from role-1 j0–j4 and role 0, role 3 from the following role 0, never the oracle donor. Strategies:
     - j2 bits 5–7;
     - j0 bits 5–7 together with j2 bits 5–7;
     - INA bit 1;
     - full j2;
     - j0 plus j2;
     - j0–j4.
   - **Run:** 4 librivox and 5 music sources, 2 draws, 2 workers, under 1 CPU-hour.
5. **In parallel, minutes of CPU: B0 on DEV.** Register the protocol first.
   - Salvage the three DEV dumps, named explicitly, with scripts/salvage_msc_packets.py.
   - Run the frozen scripts/recover_carousel_keys.py (996bbe4, hash-checked) on each capture:
     - seedless, with `--holdout 0.5`;
     - with an explicit `--phrase-corpus` file list, not the default glob at :83;
     - without `--allow-sealed-input`.
   - It must reproduce 623/623 and 365/365.
   - Build the planted-edit control correctly:
     - decrypt the labelled DEV groups;
     - delete or insert k ∈ {1, 2, 3, 5} plaintext blocks;
     - re-encrypt each group with its own key;
     - treat unlabelled groups as missing.
   - Do not load keys_2026-11-25.npz as seeds without the user's OK. It may hold nov25-2242 TEST rows, and load_seeds reads every row.
6. **No runs: write the roles 2–3 design note.**
   - Role 3 is anchored to the following role 0.
   - Front end: a beam over j0–j4 from params' L2 marginals, constrained by the gate plus LSF and gain continuity, with ctx-HM and n_gate set for each candidate prefix.
   - Arms:
     - a stand-in-gap arm;
     - mixed roles;
     - all syn-dev arms labelled exploratory.
   - Ask the user before scheduling the session-M rebuild (apt and GitHub network access, a multi-GB fetch). Sending the questions to the group member (handoff-review item 1) is still the user's action.

## 4. Decision rules / kill criteria

**(1) A3.1-T v2 and the DEV role-0 check**
- **Pass:**
  - zero roles where any of v2's 4 wrong beam prefixes survives at m=4, over at least 300 instances at 3205 (one-sided 95% upper bound about 1%);
  - and the truth fails the gate in at most 3% of roles.
- **Widening:** keep k=25 only if none of the 24 wrong prefixes survives at m=4. Otherwise re-freeze as v2.1 before any run.
- **Fails at m=4 but passes by m=7:** write v3, with eligibility taken from the leak curve or from a blind covariate of the same group's role 0 (its escape-LSB load or random-tail pass rate). v3 must be tested on unseen data: role 0 from a new prospective recording, not DEV 3205 again.
- **Kill broadcast transfer:**
  - **Trigger:** a surviving wrong prefix at m=7, or the truth failing the gate in more than 10% of roles.
  - **Then:** keep TCX20 roles 2–3 exploratory only, and require a second, independent evidence type before any broadcast TCX20 commit.
- **Pause:** if more than 2% of instances fail the all-true positive control (DEV baseline 0.65%), audit the keys first.
- **Held-out test, later.**
  - **Data:** a sealed synthetic set, stratified into a 3205-like escape-LSB stratum and 6140- and syn-dev-like strata.
  - **To pass:** at least 300 commits with 0 wrong j5–j8, over at least 8 sources, with at most 1% of committed j9 bits wrong.
  - **To reject:** 2 or more wrong j5–j8 commits in the first 150.

**(2) Roles 2–3**
- **Front end** (syn-dev, true geometry): continue if the true j0–j4, with the correct ctx-HM, is in the handed-on set for at least 70% of eligible role-3 roles, at no more than 64 prefixes per role. Kill the design below 40%.
- **Role 3** (anchored): go to role 2 if at least 50% of eligible roles get exact j0–j8 commits with 0 wrong. Any wrong commit that passes every check means redesigning acceptance first.
- **Role 2** (error propagation): freeze role-2 work if the wrong-commit rate with recovered neighbours is more than twice the oracle-neighbour rate, or if commits fall below 25%.
- **Value gate:** price realistic commits in A1's harness on nov27, with abstentions, the j10 fill and continuity-chosen j9. If TCX20 on roles 1–3 cannot bring nov27 below about 45%, HQ acceptance becomes the gating item.

**(3) B, staged**
- **B0:** the frozen v1 reproduces the leave-one-capture-out result with 0 wrong keys, and recovers held-out seeds with 0 wrong. Any wrong key stops the track. If v1 handles the planted edits, the period-change explanation loses support: skip v2.
- **Session M:** run the frozen v1 once per recording segment.
  - **GO** (adopt it, frozen before the next prospective recording):
    - at least 600 new Edogawa 6140 keys;
    - 0 class A/B conflicts;
    - 0 links at the P±1..3 controls in every segment;
    - held-out seeds with 0 wrong;
    - 0 K5 flags;
    - gate-audit failures no worse than 0.65% on music groups, with speech-only groups reported as unaudited.
  - **PARTIAL:** 300–599 new keys: adopt it, but do not prioritise it further.
  - **KILL:** fewer than 300 with periods confirmed: pivot to template and CRC-constrained record search.
  - **If no segment confirms a period:** write one minimal v2 (per-window confirmation stricter than 4 records, consistency between adjacent windows, no XOR links across edits) and run it once.
- **Effort cap:** if the session-M rebuild takes more than 2 sessions, stop and apply the frozen tool to the next prospective recording. A live coverage claim needs that recording anyway.

**Side item**
- **Mode-aware fill:** ship it if it beats the mode-blind fill by at least 3 points on music while keeping speech eSTOI at 0.48 or above.
- **A3.S Stage 2:** run it only if both of these hold:
  - a small byte class with a buildable fill reaches eSTOI 0.60;
  - a syn-dev pilot in the true geometry shows the class can be told apart.
- **Params:** never use params on DEV, in either geometry. It was fitted on DEV labels (scripts/mask_method_params.py:13-27).
- **Kill:** if only full j0–j4 reaches 0.60, drop speech hidden-byte recovery.

## 5. Where the proposals disagreed

- **B before roles 2–3** (P1, P4) **or after** (current plan, verifiers). **Resolution:** A3 first, B alongside.
  - P1 counts role-0-only audio as 40% usable.
  - B's decisive test has the longer and less reproducible dependency chain. I checked: no Dream binary in build/ or work/.
  - Session M is opened.
  - Against P1's verifier, B has real standalone value for speech.
  - P4's claim that roles 2–3 are blocked is out of date: the EVS reference, both decoders and the syn-dev streams are rebuilt; only the probes are missing.
- **Freeze now or audit first** (P2). **Resolution:** freeze first, then audit as a falsification test.
  - The "3.3 against 5.5 bits per frame" argument is unusable: frames are not independent, the effect is specific to the 3205 capture, and 6140 is stronger than syn-dev.
- **A3.0 or A3.S-1** (P3). **Resolution:** all agree A3.0 is near-null, so it is demoted. A3.S Stage 1 runs alongside; Stage 2 is gated.
  - P3's "8-way decision" is refuted: j0's high bits cost 18–20 EERF, and GEN/VOI need 6–8 exact bytes jointly.
  - I checked: the receiver already fills role 1, but regardless of mode.
- **Roles 2–3 front end: "unpriced"** (P1) **or "already planned"** (its verifier). **Resolution:** partly P1. The roadmap does plan for A3.0 to supply TCX20 j0–j3, but A3.0's confident calls are too sparse, so the front end becomes the first measured stage.
  - Role 3 anchored to the following role 0 is my addition; P1 only listed it as an untested assumption.
- **Linking across carousel edits** (P4). **Resolution:** drop it. XOR-link supplied only 5 of 264 keys in session M and 39 of 540 in session E. Run the zero-code per-segment v1 test first, with the planted-edit control redesigned.
- **What a working carousel period yields:** 55% (session E) against possibly about 23% (Yokohama in session M, if pro-M-B's 2,530 groups are that stream's complete groups). **Unresolved.** Read the per-stream denominators from the seal manifests, by explicit path and with the user's OK, before projecting B's gain.
- **Verifier corrections, checked against the repository.** I found no verifier factually wrong.
  - **Confirmed:**
    - work/ is partly rebuilt and is gitignored;
    - the receiver fills role 1;
    - the seed scan is at 17 of 18;
    - the default phrase corpus is a glob over contrib/ (:83);
    - `--allow-sealed-input` exists, and session M's registration says it lifts the path guard.
  - **Disagreement:** one point of interpretation only, the "B adds about 0" claim above.
  - **Not checked:** the seal manifests and JSON recounts; taken as stated.

## 6. Questions worth putting to an outside expert

1. **EVS state across frames.** In EVS TS 26.443 TCX20 at 13.2 kbps SWB, is a frame's integer quantised MDCT spectrum, as arithmetic-decoded and including the ctx-HM context, a function of that frame's bits alone? Or does it read state from earlier frames (LTP lag, earlier LSFs, TCX-LTP, the harmonic model)? Which fields do payload bytes 0, 3, 6 and 9 carry, and do any codec constraints (LSF ordering or stability, index ranges, gain consistency) pin them without audio?
   - *Decides:* role-3-first, and the roles 2–3 front end.
2. **Perceptual threshold for burst losses.** When losses come as 1.2 s bursts (whole groups lost, or 15-frame role subsets concealed), what equivalent-erasure or eSTOI level separates usable from unusable audio? Is linear averaging over keyed and unkeyed groups defensible?
   - *Decides:* whether coverage or hidden-byte recovery should rank first.
3. **False-accept bounds with clustered data.** Decisions come from 10 or fewer sources, with many roles per source. What pre-registered design (minimum number of sources, cluster-robust method) defends "0 wrong in N commits" at about 1%?
   - *Decides:* the size of the sealed held-out set.
4. **Escape LSBs.** Both captures come from the same station and chain, yet one 3205 capture has a median of 16 escape LSBs per TCX20 frame, against 4 at 6140 and 4 in our −20 dBFS synthetic encodes. Is the cause programme content, or encoder configuration and processing? How would you synthesise a broadcast-matched test set?
   - *Decides:* the strata of the held-out set.
5. **Known conditional-access schemes.** The scheme: a 43-byte keystream per 1.2 s group, applied to every third payload byte of 60 EVS frames. ks[0..15] can be recovered from a text side channel. No relation to the counter or trailer turned up in about 5 × 10^12 tuples. Does this match any known broadcast conditional-access or DRM access-control scheme?
   - *Decides:* the only thing that would reopen C and overturn this plan.
