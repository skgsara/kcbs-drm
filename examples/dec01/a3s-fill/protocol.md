# Protocol: mode-aware role-1 fill and A3.S Stage 1, the speech bit budget (registration DRAFT, 2026-12-01, revised after three review rounds)

**Status: DRAFT, not registered.** This protocol stays a registration draft until its `MANIFEST.sha256` is committed. Until that commit, nothing here is registered and no registered measurement may run. The operator writes and commits the manifest (section 14). The authors of this draft do not.

**How the freeze works.**
- The study is frozen by `MANIFEST.sha256` in this folder, written by `scripts/preflight.py --write`. That command refuses if a manifest already exists, unless `--force` is given, and a deliberate re-freeze is a new registration.
- The commit that adds the manifest, together with this file and the scripts, is the freeze.
- The manifest pins this file, so the file cannot change from that commit on. Notes written after the freeze go to `addenda.md`, which is not pinned.
- Changing anything the manifest pins means a new registration.

**What enforces it.** Both registered commands share one registration gate, `run_fill.registered_gate`. It requires two things:
- the manifest and every pinned tracked file are committed in git and unmodified since HEAD. The pinned tracked files are this file, `scripts/fill_lib.py`, `run_fill.py`, `summarize_fill.py`, `preflight.py` and `codecheck.py`, A1's `steady.py` and `steady.json`, and `scripts/evs_candidates.py`;
- the strict hash preflight passes for every pinned entry: those files, the `EVS_dec` binary, the nine stream files, the Python, numpy, scipy and pystoi versions, and an RNG known-answer test.

The two commands then check:
- `scripts/run_fill.py --registered` refuses unless the gate passes and so does the E1 gate: no E1 driver process is running and E1's completion receipt exists (section 5).
- `scripts/summarize_fill.py --registered` refuses unless:
  - the same gate passes at summary time, so the thresholds, the decision functions and `fill_lib.equivalent_erasure` cannot be edited after the run without the summary refusing;
  - the same E1 gate passes;
  - every registered result file and FAILED file recorded exactly the current protocol and manifest, by SHA-256.

  The summary stores the summarizer's own gate receipts (`registration_gate`, `summary_e1_gate`). Beside them it copies the driver's gate receipts from the result files, the FAILED files and the run log (`driver_gate_receipts`, section 9).

**Not frozen yet.** Commits `0394a2a` ("Design drafts in progress (NOT registered)"), `0394c66` ("Design drafts after review (NOT registered)"), `e1fb858` ("Side tracks: post-review drafts …") and `141b14e` ("Side tracks: round-2 fixes after the independent checks …") hold earlier snapshots of this draft. None is a freeze: none has a manifest, and the protocol and scripts changed after all four.

**When it runs.** The registered run happens only when all three hold:
- the freeze commit exists;
- the registered E1 run (`examples/dec01/a3t-v2-e1`, 3 workers) has finished, which keeps the memo's cap of 3 concurrent workers. Finished means that E1's driver is no longer running and that E1's completion receipt, `examples/dec01/a3t-v2-e1/results/dev_summary.json`, exists. E1's summary step writes that receipt, and E1's operator runs it only after every PLAN instance of E1 is recorded, the descriptive 6140 arm included. So the receipt marks E1's completion. An E1 killed by a container restart has not finished, and neither has one whose summary step has not been run;
- the user has given the go-ahead.

Both registered commands enforce the E1 condition: they refuse while E1's driver runs and until its completion receipt exists (section 5). E1 is not resumed while a registered a3s-fill run is in progress (section 5).

**What has run so far.** No registered measurement. Section 13 lists the code checks.

## 1. Question

This study replaces A3.0, which the next-steps memo shows to be nearly null. It asks two questions in A1's steady-state harness, in A1's units and on A1's calibration.

1. **Mode-aware role-1 fill.** Today's receiver fills role 1's six hidden bytes whatever the frame's mode. The mode-aware alternative works like this:
   - it fills role-1 frames whose clear mode byte says ACELP (INA included);
   - it conceals role-1 TCX20/HQ frames;
   - roles 2–3 stay concealed.

   Does it beat the mode-blind fill (`role1_donor`) by at least 3 equivalent-erasure points on music, while speech eSTOI stays at 0.48 or above? It is also compared with all-conceal.
2. **A3.S Stage 1, the speech bit budget.** On role-2/3 ACELP frames, which small classes of early mask bits must be exact for intelligibility? Everything else is filled only from frames a receiver has, never from an oracle donor:
   - role 2 from role-1 j0–j4 and role 0;
   - role 3 from the following role 0.

   Does any of the memo's small classes reach median speech eSTOI 0.60?

**What part (i) can add.** Part (i) mostly re-measures A1's contrast between concealment and the donor fill:
- On music, role 1 is 94.0–99.5% MDCT, so `r1_mode` is nearly `conceal`.
- On speech, role 1 is 95.5–99.3% ACELP-core, so `r1_mode` is nearly `r1_donor`.

Its only new information lies in two groups of frames:
- the 8–58 role-1 ACELP-core frames per music source, which it fills instead of concealing;
- the 0.7–4.5% of speech role-1 frames that are MDCT, which it conceals instead of filling.

A1's rows already put the music statistic near the 3-point line (section 6).

## 2. Background

- **What A1 measured** (`examples/nov30/byte-sensitivity/results.md`, steady-state table; A1 registered at commit `32b10d9`).

  | Strategy | Speech eSTOI | Music equivalent erasure (LSD < 8 kHz) |
  |---|---:|---:|
  | Conceal roles 1–3 | 0.317 | 64% |
  | Mode-blind role-1 neighbour fill (`r1_donor`) | 0.490 | 68% |
  | Oracle j ≤ 4 exact, late bytes from the clean neighbouring frame | 0.758 | 65% |
  | Oracle j ≤ 4 exact, late bytes random | 0.717 | 65% |

  A receiver cannot build the 0.758 row for roles 2–3: its late bytes copy hidden bytes of the clean preceding frame.
- **Which bits matter.** A1's impulse map (`impulse-analysis.json`) gives bit-flip medians in equivalent erased role frames:
  - in GEN/VOI frames, flips of j2 bits 5–7 cost 21–61, and flips of j0 bits 5–7 cost 8–20;
  - in INA(GSC) frames, only j2 bit 1 matters (61); every other j2 bit costs 2 or less.

  These motivate the memo's classes.
- **The shipped receiver.** `scripts/kcbs_decode_audio.py` fills role 1 whatever the mode.
  - Its default fill is `role1_smooth`, a per-group byte search.
  - When a run has more than 60 keyed groups in total (`len(counters) > 60`), it uses `role1_donor` instead, for cost (lines 407–427).
  - `role1_donor` copies the six hidden positions from the preceding role-0 frame (`scripts/partial_frame_quality.py`, `apply_strategy`). A1's `r1_donor` is the same fill.
  - This study compares only with `role1_donor`. `role1_smooth` is not implemented in A1's harness and is not compared (section 12).
- **The plan.** The memo is `docs/next-steps-memo-2026-12-01.md`: section 1 "Side item", section 3 step 4, and section 4 "Side item".

## 3. Data

**Streams.** The nine syn-dev evaluation streams written by `examples/nov30/common/prepare_streams.py` (EVS 13.2 kbps SWB, `EVS_cod -q -max_band SWB 13200 32`, −20 dBFS). The files are listed explicitly, never globbed. Each SHA-256 equals `npz_sha256` in `work/phase1/streams/receipt.json` and is pinned in the manifest.

| Source | Kind | Frames (s) | File SHA-256 |
|---|---|---:|---|
| `work/phase1/streams/eval/librivox-en-spc160-anticipation.npz` | speech | 2,422 (48.4) | `b63c93c1…` |
| `work/phase1/streams/eval/librivox-en-spc160-duringmusic.npz` | speech | 2,284 (45.7) | `e82f2824…` |
| `work/phase1/streams/eval/librivox-en-spc160-withaflower.npz` | speech | 2,412 (48.2) | `6ea7cb86…` |
| `work/phase1/streams/eval/librivox-ko-hyun-01.npz` | speech | 7,500 (150.0) | `23e3759f…` |
| `work/phase1/streams/eval/librosa-brahms.npz` | music | 2,292 (45.8) | `e06838c0…` |
| `work/phase1/streams/eval/librosa-fishin.npz` | music | 4,500 (90.0) | `7da4d352…` |
| `work/phase1/streams/eval/librosa-vibeace.npz` | music | 3,073 (61.5) | `728e35f5…` |
| `work/phase1/streams/eval/nov27-programme.npz` | music | 1,500 (30.0) | `932ac653…` |
| `work/phase1/streams/eval/wangjaesan-02-seashore.npz` | music | 7,500 (150.0) | `fb2e422c…` |

Full hashes are in `scripts/fill_lib.py` (`SOURCE_SHA256`) and in the manifest. A source counts as speech if its name starts with `librivox` (A1's rule). The unit of analysis is the source, and every median is over the 4 speech or the 5 music sources.

**Nothing else is read by the registered run.** No DEV or TEST capture, no key file, no syn-test source, no transfer data. The code checks also read two prior-pool streams: `work/phase1/streams/prior/librivox-ko-hyun-02.npz` (`4ff65bb2…`) and `work/phase1/streams/prior/wjs-01-happy-country.npz` (`1b163507…`).

**Mode mix.** These are input properties, counted in the design phase from the clear mode bytes only. Role-1 counts are over the full groups.
- **Music:** role 1 is 94.0–99.5% MDCT (TCX20/HQ). The role-1 ACELP-core frames (INA included) that the mode-aware fill fills are:

  | Source | Role-1 ACELP-core frames | MDCT share |
  |---|---:|---:|
  | brahms | 31 of 570 | 94.6% |
  | fishin | 58 of 1,125 | 94.8% |
  | vibeace | 46 of 765 | 94.0% |
  | nov27 | 8 of 375 | 97.9% |
  | seashore | 9 of 1,875 | 99.5% |
- **Speech:** role 1 is 0.7–4.5% MDCT, so 95.5–99.3% ACELP-core.
- **Roles 2–3** follow the same mix. In speech, 96–100% of their frames are ACELP-core (INA included), and 17–38% are INA. In music they are mostly MDCT, like role 1.
- No frame of the nine streams has an unknown mode index (21–28).
- **This is not a broadcast mix.** These sources are near-pure: music is nearly all MDCT and speech nearly all ACELP. The broadcast is about 35% ACELP-family (section 12).

## 4. Method

**Harness.** `scripts/fill_lib.py` is a copy of A1's `steady.py`.
- These parts are verbatim, and the code check proves it: the constants, the A1 strategy function (renamed `a1_strategy_frames`), `decode` (stock `EVS_dec -q 32`), `metrics`, and `equivalent_erasure`.
- `write_g192` is imported from `scripts/evs_candidates.py`, as A1 does.
- **Knowledge state of every group (A1's):**
  - role 0 exact;
  - role-1 j0–j4 exact;
  - role-3 j10 clear;
  - the clear mode byte (frame byte 0) known for every frame;
  - the 27 hidden bytes (role 1 j5–j10, role 2 j0–j10, role 3 j0–j9) set by the strategy.
- **Decoding.** Whole streams are decoded from reset and compared with the stored clean decode. Frames after the last full group are left as A1 leaves them: unmodified and decoded.

**Mode classes**, from the clear mode byte. The index is mode >> 3. The table is `MODE_NAMES` from `scripts/build_mask_benchmark.py`, copied verbatim and checked, never imported.
- **MDCT:** index 29 or above (TCX20 if bit 2 is set, otherwise HQ).
- **ACELP:** index 20 or below. This covers GEN, VOI, TRA, AUD(GSC), INA(GSC) and the BWE variants.
  - **INA** is the subset whose table name contains "INA".
  - The task text says "ACELP (or inactive/INA)". Transition (TRA) and audio-GSC (AUD) frames are ACELP-core coder types, so they count as ACELP here (departure 11).
- **Unknown:** indices 21–28. These are treated as non-ACELP (concealed) and counted. None occur in these streams.
- The mode byte is clear on air for every frame of every role. The receiver reads it from a separate position in the data unit, outside the scrambled packet bytes (`scripts/kcbs_decode_audio.py`, `MODE_POSITIONS`).

**Strategies.** A "donor" is a frame the receiver knows at that byte position. Fills read a receiver view in which every hidden byte is scrambled. Class bits are the only truth used.

| Name | Role 1 | Roles 2–3 | Status |
|---|---|---|---|
| `conceal` | erased | erased | A1 row, reproduced (today's receiver without substitutes) |
| `r1_donor` | j5–j10 from the preceding frame (role 0), every mode | erased | A1 row, reproduced (**mode-blind fill**, the receiver's `role1_donor`) |
| `r1_exact` | exact | erased | A1 oracle row, reproduced (reference only) |
| `r1_mode` | ACELP frames: j5–j10 from the preceding frame (role 0), as `r1_donor`. MDCT and unknown frames: erased | erased | **mode-aware fill**, part (i) |
| `a3s_<class>` | as `r1_mode` | MDCT frames erased. ACELP frames are decoded with the class's mask bits exact, and every other hidden bit comes from the buildable donor (below) | part (ii), primary (**the memo's donor fill**) |
| `a3sr_<class>` | as `r1_mode` | as `a3s_<class>`, but every non-class hidden bit gets a wrong mask value: one uniform nonzero value over the non-class bits per (group, role, j), as A1's random strategies. 2 draws | part (ii), secondary comparator. It never counts for the gate |

The buildable donor for `a3s_<class>`:
- role 2 j0–j4 from the role-1 frame just before it;
- role 2 j5–j10 from the same cycle's role-0 frame;
- role 3 j0–j9 from the following role-0 frame. In the last cycle of the stream, which has no following frame, it is the same cycle's role-0 frame.

**The wrong-mask arm (`a3sr_`).** Each non-class hidden bit of a role-2/3 ACELP frame is the plaintext XOR a value v, drawn per (group, role, j). The draw is uniform over the nonzero values whose class bits are zero. Applying a guessed mask byte to the ciphertext gives the same result when the guess is right on the class bits and wrong elsewhere. So a receiver could build this arm, apart from that conditioning. Two consequences follow:
- **It conditions on a wrong guess.** A real random guess over the k non-class bits of a byte is right with probability 1/2^k: 1/16 for j2 under `j2hi_inab1`, and 1/256 for a byte without class bits. The arm excludes that case, as A1's random strategies do (`integers(1, 256)`). It is therefore slightly pessimistic compared with a real random guess.
- **It is not the memo's fill.** The memo's Stage 2 condition (section 3 step 4, section 4) names the buildable donor fill. So `a3sr_` is reported and flagged but never counts for the part (ii) gate (section 7).

**Classes.** A class is a set of mask bits, known per (group, role, j). A mask byte is shared by a role's 15 frames, so a known mask bit is exact on every ACELP frame of that role. Bit b is value 1 << b, as in A1's bit flips.

| Class | Mask bits exact (per role 2 and role 3) | Exact bits per role | Source |
|---|---|---:|---|
| `fill0` | none | 0 | control: buildable fill alone |
| `ina_b1` | j2 bit 1 | 1 | memo "INA bit 1" |
| `j2hi` | j2 bits 5–7 | 3 | memo |
| `j2hi_inab1` | j2 bits 1, 5–7 | 4 | added: the union of the two smallest memo classes. **Report-only**, not a gate class |
| `j0hi_j2hi` | j0 bits 5–7, j2 bits 5–7 | 6 | memo |
| `j2` | all of j2 | 8 | memo |
| `j0j2` | all of j0 and j2 | 16 | memo |
| `j0to4` | all of j0–j4 | 40 | memo |
| `acelp_exact` | every hidden byte | 88 (80 for role 3) | added ceiling (no `a3sr_` variant) |

**Gate classes.** The gate's small classes are the memo's five: `ina_b1`, `j2hi`, `j0hi_j2hi`, `j2` and `j0j2`. Their registered order is by exact bits per role (`summarize_fill.GATE_CLASS_ORDER`).
- The added union `j2hi_inab1` is measured and reported in every table, but it is report-only: it can never be the Stage 2 target. `fill_lib.SMALL_CLASS_ORDER` lists all six for reporting, and the summarizer asserts that removing `j2hi_inab1` from it gives the gate order.
- `j0to4` is the full early prefix.
- `fill0` is a control and `acelp_exact` a ceiling. Neither is a class for the Stage 2 rule.

**Calibration.**
- **A1's grid:** decodes with i.i.d. random frame erasures at p = 0, 2, 5, 10, 25, 50 and 75%, 3 seeds each, with A1's seeding. The calibration is therefore identical to A1's, as control C1 checks.
- **Sensitivity grid:** 60, 65 and 70% added (3 seeds each). The tcx20-value verifier showed that A1's grid is coarse above 50%, where every music strategy here lies.
- **Equivalent erasure:** computed by A1's `equivalent_erasure`. Every decision uses A1's grid; the dense grid is for sensitivity only. A value worse than the 75% point is infinite. In a difference, two infinite values count as 0.

**Seeds.**
- A1 rows and every erasure row: `default_rng([20261130, draw, Σord(source), Σord(strategy)])`, A1's formula.
- New strategies: `default_rng([20261201, draw, crc32(source), crc32(strategy)])`.
- Only `a3sr_` and the erasure rows use randomness.
- All other strategies are deterministic. A second draw would be bit-identical, and the construction check verifies determinism, so they run once.

**Metrics** (A1's, unchanged):
- ESR;
- segmental SNR;
- LSD below 8 kHz (`lsd_lo`) and above 8 kHz;
- overshoot;
- for speech, eSTOI (pystoi, extended) over the whole excerpt (`estoi`, the primary speech metric and A1's table column), and the median over 6 s windows.

For `a3sr_` rows, each source's metric is the mean of its two draws before any median is taken.

## 5. Run plan and run rules

**Plan per source** (`fill_lib.plan`, 59 decodes):
- 3 A1 rows;
- `r1_mode`;
- 9 `a3s_` rows;
- 8 `a3sr_` classes × 2 draws;
- 10 erasure levels × 3 seeds.

Total: 531 decodes over the nine sources.

**Run** (after E1 has finished):
```bash
PYTHONDONTWRITEBYTECODE=1 python3 examples/dec01/a3s-fill/scripts/run_fill.py --registered --workers 1
PYTHONDONTWRITEBYTECODE=1 python3 examples/dec01/a3s-fill/scripts/summarize_fill.py --registered
```
`--tmp DIR` sets where the temporary decoder files go (default: the system temporary directory).

**Run rules.**
- **Refusal (enforced).** The driver refuses unless the freeze conditions above hold. Sources are the nine above, by explicit path, each hash-checked again before it is read. Each source writes `results/registered/<source>.json` atomically and never overwrites one. The summarizer requires a result or a FAILED file for all nine, with one manifest hash and one protocol hash, both equal to the committed files.
- **E1 gate (enforced).** Registered runs wait until E1 has finished. Both registered commands refuse unless both of these hold:
  - **No E1 driver process is running.** An E1 driver process is a Python process (the basename of its `argv[0]` is `python`, `python3` or `python3.N`) with an argument whose basename is exactly `e1_adapter.py`. The command itself and its ancestors are excluded (`run_fill.e1_driver_script`, `e1_processes`). Helper processes do not match, so they do not block: E1's launcher shell, a `tail` of its log, a wait loop, and E1's summarizer.
  - **E1's completion receipt exists.** The receipt is `examples/dec01/a3t-v2-e1/results/dev_summary.json`, checked at that explicit path (`run_fill.e1_receipt_exists`). Only its existence is checked; the file is never opened or hashed.
    - **What the receipt means.** E1's driver does not write it; E1's separate summary step does. E1's operator runs that step only after every PLAN instance of E1 is recorded, the descriptive 6140 arm included. So the receipt marks E1's completion.
    - **An absent receipt after E1's driver has exited** means that E1 has not finished. Either the driver was killed, or E1's summary step has not been run yet. Container restarts have killed E1 twice, and it was resumed by hand both times. In both cases the gate keeps refusing until E1 has completed and its summary step has written the receipt.
    - **What the gate relies on.** It relies on that order. A receipt written before every PLAN instance is recorded would let the gate pass while E1 is unfinished. So E1's summary step is not run early. If it ever was, the registered run waits until E1's driver has completed every PLAN instance. Both are operator rules; the gate cannot see E1's progress.

  They also refuse if either check cannot be made: the process table cannot be read, or the receipt's path cannot be checked. Each gate receipt records the E1 driver processes found (pid, interpreter and script path only) and whether E1's receipt existed.
  - `--allow-beside-e1` bypasses both conditions and permits `--workers 1` only. It is recorded in the `start` line of `results/registered/run_log.jsonl` and in the registration block of every file that invocation writes. The summary lists it under `run_departures` and in its headline.
  - Using `--allow-beside-e1` is a departure that needs the owner's explicit OK (section 10, departure 13).
  - If E1 is abandoned without a receipt, the gate cannot pass. The run then goes ahead only with `--allow-beside-e1` and the owner's OK, or not at all (NOT_RUN, below).
- **Do not resume E1 while a registered a3s-fill run is in progress (operator rule).** The gate is checked only when a command starts, so it cannot see an E1 started later. Resuming E1 during a registered invocation would exceed the memo's cap of 3 workers without any record. Normally this cannot arise, because the run starts only after E1 has completed. It matters if `--allow-beside-e1` was used while E1 was stopped: E1 is then resumed only after that invocation has ended.
- **Workers.** One process per decode, with BLAS threads pinned to 1. 1 worker by default. `--workers 2` is allowed only after E1 has finished. That much is enforced: without `--allow-beside-e1` the E1 gate requires it, and with the flag only 1 worker is allowed. It is also allowed only if all registered jobs running at the same time stay within the memo's cap of 3 workers. That last condition is the operator's rule; the driver cannot see other studies' jobs.
- **Pre-decode checks (enforced).** Before anything of a source is decoded, two things must pass on that source:
  - the construction checks:
    - determinism;
    - known bytes unchanged;
    - no read of a hidden position in the receiver view;
    - no use of truth beyond the class bits;
    - class bits exact;
    - erased frames exactly as defined;
    - role 1 identical to `r1_mode` and, on ACELP frames, to A1's `r1_donor`;
  - the leak-test positive control: A1's `early_late_donor` must be flagged and `r1_donor` must pass.

  If either fails, nothing is decoded and `results/registered/<source>.FAILED.json` is written (reason `construction`).
- **Crashes, restarts and the incomplete-run rule (enforced).** Every source is deterministic: fixed seeds, a fixed decoder binary and fixed inputs, all pinned. A crash therefore loses only the sources in progress. The operator reruns the same command, which decodes only the sources without a result or FAILED file. This gives the same decoder output as one uninterrupted run, and metrics equal to within about 1e-16 (pystoi's floating-point noise, section 8). Every invocation appends `start` and `end` lines to `results/registered/run_log.jsonl`, and every start of a source appends an `attempt` line. Then:
  - **Hash mismatch.** A stream whose SHA-256 does not match gets `<source>.FAILED.json` at once (reason `sha256_mismatch`), and nothing of it is decoded.
  - **Errors.** An error in a source appends an `attempt_error` line with the traceback, and the source is retried on the next invocation. Errors include a decoder crash or nonzero exit, a memory error raised as an exception, and any other exception.
  - **Three attempts.** A source that has not completed after 3 attempts gets a FAILED record that carries the logged tracebacks. The attempts may have ended in errors, or in kills by container restarts or by the system. On an error in the third attempt the record is written at once (reason `error`); otherwise it is written by the next invocation (reason `incomplete`).
  - **Killed worker.** A worker killed outright ends the invocation with an `end` line that names the broken pool. Its attempt is counted.

  The run is complete when each of the nine sources has a result or a FAILED file, and the summarizer refuses until then. Any FAILED record makes both outcomes INVALID (section 8). No completed source file is deleted, edited or rerun. Leftover `*.partial` files from an interrupted write are ignored and overwritten. The write-up reports every invocation, attempt and error, from the summary's `run_log` digest.
- **If the gate cannot pass after the freeze.** This covers a pinned file or the environment changing in a way that cannot be restored. It also covers an E1 abandoned without a completion receipt, unless the owner OKs `--allow-beside-e1`. Then nothing is measured:
  - both parts are reported NOT_RUN;
  - the receiver keeps its current fills;
  - a repeat needs a new registration.
- **Who and when.** Any session, after the freeze commit, after E1 has finished (its completion receipt exists), and with the user's go-ahead.

## 6. Part (i): mode-aware fill. Quantities and decision rule

**Primary statistics** (unrounded values):
- **Dm** = the median over music sources of [EE_lsd_lo(`r1_donor`) − EE_lsd_lo(`r1_mode`)]. It is a paired per-source difference on A1's grid; a positive value means mode-aware is better.
- **Sa** = the median over the 4 speech sources of eSTOI(`r1_mode`).

Music sources whose `lsd_lo` calibration is non-monotone (control C2) are left out of Dm.

**Reported next to Dm:**
- per music source, the role-1 ACELP-core frames the fill fills (`music_role1_acelp_frames_filled`). The census gives 31, 58, 46, 8 and 9 for brahms, fishin, vibeace, nov27 and seashore;
- per speech source, the role-1 MDCT frames it conceals (`speech_role1_mdct_frames_concealed`).

**Also reported:**
- **Cm** = the median music [EE(`conceal`) − EE(`r1_mode`)];
- A1's style of difference: the difference of the two strategies' medians;
- the number of music sources where mode-aware is better;
- the paired speech eSTOI difference, mode-aware minus mode-blind, per source and its median;
- a source-resampling bootstrap 95% interval for Dm;
- Dm on the dense grid;
- for `conceal`, `r1_donor`, `r1_mode` and `r1_exact`, per source and in medians:
  - speech eSTOI, eSTOI over 6 s windows, and equivalent erasure (eSTOI and LSD);
  - music equivalent erasure (LSD < 8 kHz, and ESR);
- the role-1 mode census, and the role-1 ACELP frames whose donor is an MDCT frame.

The rows are evaluated in this order: INVALID first, then INCONCLUSIVE_CAL, then the three ship rows, which are mutually exclusive.

| Outcome | Condition | Consequence |
|---|---|---|
| **SHIP** | Dm ≥ 3.0 and Sa ≥ 0.48 | Recommend replacing `role1_donor` with the mode-aware fill (details below the table). |
| **NO_SHIP_MUSIC** | Dm < 3.0 (Sa any) | The receiver keeps its current fills: `role1_smooth` for runs of 60 keyed groups or fewer, `role1_donor` above that. The baselines stay as in A1: the role-1 neighbour fill for speech, concealment for music. Dm is reported with its reading: "small gain, below threshold" if 0 < Dm < 3, "no gain" if Dm ≤ 0. |
| **NO_SHIP_SPEECH** | Dm ≥ 3.0 and Sa < 0.48 | Not shipped. The receiver keeps its current fills, and the speech cost of concealing role-1 MDCT frames is reported. A content-switched policy needs its own registration. |
| **INCONCLUSIVE_CAL** | `lsd_lo` calibration non-monotone in 2 or more music sources | No ship decision. The receiver keeps its current fills. A denser-calibration repeat may be registered. |
| **INVALID** | control C1 or C4 fails, or any source has a FAILED record | No decision (section 8). |

**What SHIP recommends, and its limits:**
- **What is replaced.** `role1_donor` is the fill compared here. It is A1's `r1_donor`, and the receiver uses it when a run has more than 60 keyed groups in total.
- **Content.** The change is justified on near-pure content only (section 12). Broadcast mixes were not tested.
- **Not compared.** `role1_smooth`, the receiver's default for runs of 60 keyed groups or fewer, was not compared. Replacing it, or making it mode-aware (conceal role-1 MDCT frames, smooth the ACELP ones), needs its own check.
- **The receiver change.** It is a separate, reviewed change to `scripts/kcbs_decode_audio.py` and `partial_frame_quality.py`. This study does not make it.
- **Baseline.** In A1's harness, the mode-aware fill becomes the no-recovery baseline for A3 value comparisons in speech and music.

**Headline flags.** These never change the outcome. Every write-up must state them in its headline next to the verdict (the summary's `headline.part_i_flags`). The memo's thresholds decide as registered; the robustness checks are flags, not co-criteria (operator decision).
- **ROBUSTNESS, sign count:** more than one of the music sources used has a paired difference ≤ 0. With all 5 used, that means fewer than 4 of 5 favour mode-aware.
- **ROBUSTNESS, interval:** the bootstrap 95% interval of Dm includes 0 or 3, or cannot be computed. It resamples sources 10,000 times with seed 20261201 and uses finite differences only.
- Cm ≤ −3: mode-aware is worse than all-conceal on music.
- The A1-style difference of medians falls on the other side of 3 points from Dm.
- The dense grid gives a different outcome from A1's grid.

**Expected from A1's receipts, stated before the run.**
- **Music.** Role 1 is 94.0–99.5% MDCT, so on music `r1_mode` is close to `conceal`.
  - In A1's `steady.json`, `r1_donor` − `conceal` per music source is: brahms +4.05, fishin +0.65, vibeace −2.33, nov27 +3.52, seashore +5.85. The median is 3.52, and the A1-style difference of medians is 68.29 − 64.25 = 4.05.
  - So Dm is expected near the 3-point line, and a SHIP would rest on the third-ranked of five sources. In two of the five (fishin, vibeace), the mode-blind fill is about as good or better.
  - The outcome will turn on the 8–58 role-1 ACELP-core frames per music source.
  - On the prior-pool music code-check slice (one source, 14 filled role-1 ACELP frames), Dm was 4.88 (section 11).
- **Robustness flags.** On these proxies, the interval flag is expected to fire whatever the outcome: the bootstrap interval of the five A1 differences is [−2.33, 5.85], which includes 0 and 3. The sign-count flag is borderline: 4 of 5 are positive, with fishin at +0.65.
- **Speech.** A1's `r1_donor` gives per-source eSTOI 0.478–0.505 (median 0.490).
  - `r1_mode` differs from it only on the 0.7–4.5% of role-1 frames that are MDCT, so Sa is expected near A1's 0.490, close to the 0.48 line.
  - On the prior-pool code-check slice, `r1_mode` was 0.02 below `r1_donor`. That slice's role 1 is 12.7% MDCT (19 of 150 frames; 10.8% over the whole stream).
- **Threshold.** The memo's 3-point threshold was itself set after A1's 68% against 64% was known.

## 7. Part (ii): A3.S Stage 1. Quantities and decision rule

**Primary statistic.** E(c) = the median over the 4 speech sources of eSTOI(`a3s_<c>`), whole excerpt.

**What counts for the gate.** Only the memo's donor fill counts (memo section 3 step 4: role 2 from role-1 j0–j4 and role 0, role 3 from the following role 0). Two things do not count:
- the wrong-mask rest (`a3sr_`): it conditions on the guess being wrong, and it is not the memo's fill (section 4);
- the report-only class `j2hi_inab1`.

**Also reported, for every class and both fill kinds** (`acelp_exact` has no wrong-mask variant):
- speech eSTOI per source and the median;
- eSTOI over 6 s windows;
- speech equivalent erasure (eSTOI and LSD < 8 kHz);
- the eSTOI gain over `r1_mode` (paired, per source, and its median);
- the gain over `fill0`: the class's median eSTOI minus the median eSTOI of `fill0` with the same fill kind (`a3s_fill0` for the donor fill, `a3sr_fill0` for the wrong-mask rest);
- music equivalent erasure (LSD < 8 kHz) and its change against `r1_mode`, the median over music sources of the paired per-source difference. It is descriptive; only the donor fill's value for the Stage 2 target can raise a flag (the music guard below);
- the classes reaching 0.60 with each fill kind.

**Fill diagnostics, without decoding**, on role-2/3 ACELP frames per role:
- the share whose donor has the same coder family;
- per j, the share where the buildable fill equals the true byte;
- the shares where it equals the true j0 and j2 bits 5–7, and the true j2 bit 1.

INVALID is evaluated first; the other rows follow in table order.

| Outcome | Condition (evaluated in this order) | Consequence |
|---|---|---|
| **FILL_SUFFICES** | E(`fill0`) ≥ 0.60 | No hidden-byte recovery is needed for the 0.60 line. Stage 2 is not run under this registration. A small class adding 0.10 or more over the fill is flagged, and a later registration may still propose Stage 2. The roles 2–3 ACELP fill becomes a receiver candidate for its own registered test. |
| **STAGE2_PILOT (class X)** | some memo small class has E ≥ 0.60; X is the first in the gate order | X is the Stage 2 target. Next is a separately registered syn-dev pilot in the true geometry, testing whether X can be told apart from receiver-available evidence. Stage 2 runs only if that pilot passes (memo section 4). Every class reaching 0.60 is listed. |
| **DROP_J0TO4_ONLY** | no memo small class reaches 0.60, but E(`j0to4`) ≥ 0.60 | Drop speech hidden-byte recovery (memo kill). A3.S closes, and speech stays at the no-recovery baseline. Reopening it, for example with a random-mask fill or the union class, needs a new registration. |
| **DROP_NONE** | E(`j0to4`) < 0.60 as well | Drop speech hidden-byte recovery. A3.S closes. The contrast with A1's oracle-donor (0.758) and random-late (0.717) rows is reported. Reopening it needs a new registration. |
| **INVALID** | control C1 or C4 fails, or any source has a FAILED record | No decision (section 8). |

**Headline flags.** These never change the outcome. Every write-up states them next to the verdict (`headline.part_ii_flags`).
- **The wrong-mask rest beats the donor fill** by 0.03 eSTOI or more for a class. A Stage 2 pilot, if any, must then compare both fills.
- **A small class (memo or union) reaches 0.60 only with the wrong-mask rest.** That does not meet the gate, and the outcome stands. Under DROP_*, A3.S closes unless a new registration adopts a random-mask fill.
- **The report-only class `j2hi_inab1` reaches 0.60 while no memo small class does.** The outcome stands, and testing that class needs a new registration.
- **Under FILL_SUFFICES, a small class adds 0.10 eSTOI or more over `fill0`.** Stage 2 is not run here, but a later registration may still propose it.
- **The target class worsens median music** equivalent erasure by 3 points or more against `r1_mode`. The pilot registration must then include a music guard.

`acelp_exact` is reported as the ceiling for any role-2/3 ACELP recovery under this policy.

## 8. Controls

| Control | Test | If it fails |
|---|---|---|
| **C1 · A1 reproduction** | All nine sources: every `conceal`, `r1_donor` and `r1_exact` row and every A1-grid erasure row equals A1's `steady.json` within 1e-6 absolute, on every raw metric and on A1-grid equivalent erasure. Decoder output is bit-exact, but pystoi's eSTOI varies at about 1e-16 between identical runs (seen in the code checks), so a tolerance is used rather than equality | **INVALID**: the run is not in A1's units. Investigate before any decision |
| **C2 · Calibration monotone** | A1's rule, per source and metric | That metric is withdrawn for that source, as in A1. For music `lsd_lo`, part (i) uses the remaining sources, and 2 or more withdrawals give INCONCLUSIVE_CAL. Speech decisions use raw eSTOI and need no calibration |
| **C3 · Construction** | The pre-decode checks of section 5, plus the leak-test positive control, on every source | The source is not decoded and gets a FAILED record. The summarizer writes an **INVALID** summary that lists the failing checks |
| **C4 · Zero change** | Every `erasure_0` decode is sample-identical to the stored clean decode | **INVALID** |
| **Completeness** | Each of the nine sources has a result file and none has a FAILED record. A FAILED record comes from a failed pre-decode check, a stream hash mismatch, an error on the third attempt, or 3 attempts without completing (section 5) | **INVALID**. The summary lists every FAILED source with its reason |

**C1's remaining risk.** C1 has so far been reproduced on 2 of the 9 sources (section 13): `nov27-programme` (largest deviation 0) and `librivox-en-spc160-duringmusic` (1.4e-14). The other 7 have not been reproduced. A C1 failure on any of them makes the run INVALID and needs an amended registration. The risk looks low: the A1 code is a copy with an identical syntax tree, and the decoder binary, streams and versions are pinned.

## 9. Every reported quantity (all from `summarize_fill.py`; anything else is labelled exploratory)

**Headline** (`headline`): both outcomes, Dm, Sa, the part (i) and part (ii) flags, the filled role-1 ACELP frames per music source, the Stage 2 target, departures that happened in the run, and the number of reruns.

**Controls:**
- C1: values compared, the largest deviation and where it occurs, missing rows;
- C2: the monotone flags for every source and metric;
- C3: per source, every strategy's pre-decode check result, the failing properties of any failing strategy, and the leak-test positive control;
- C4: identity flags;
- completeness: every FAILED source with its reason, detail, the number of logged errors and the last line of each.

**Part (i):**
- the outcome, its consequence and, for NO_SHIP_MUSIC, the Dm reading;
- Dm, Sa, Cm, A1's style of difference, the number of music sources where mode-aware is better, the paired speech eSTOI difference, and the bootstrap interval for Dm;
- the robustness block (sources used, sources better, interval, and whether it includes 0 or 3);
- the role-1 counts per source (ACELP-core filled, MDCT concealed, ACELP with an MDCT donor);
- the dense-grid Dm and outcome;
- the per-source table of section 6;
- the flags.

**Part (ii):**
- the outcome, the target, the gate order, the report-only class, and every class reaching 0.60 with each fill kind;
- E(c) and the wrong-mask E(c) for every class, per source and in medians;
- the base eSTOI (`r1_mode`) and the paired gains over it, per source and in medians, for both fill kinds; the gains over `fill0`, for both fill kinds (section 7);
- the median music change against `r1_mode`, for both fill kinds;
- the fill diagnostics;
- the flags.

**Strategy table.** For every strategy, as medians on A1's grid and on the dense grid: speech eSTOI, 6 s eSTOI, equivalent erasure (eSTOI, LSD), and music equivalent erasure (LSD, ESR).

**Per source:**
- every strategy's draw-averaged raw metrics and equivalent erasures;
- the mode census and the fill diagnostics (`describe`);
- the run time of every decode (`decode_seconds`).

**Provenance:**
- the manifest and protocol hashes the files recorded, the git HEADs they recorded, and the HEAD at summary time (`registration`);
- the versions the files recorded: each distinct set, with the sources that recorded it (`versions`);
- the summarizer's own receipts: its registration-gate receipt, preflight included (`registration_gate`), and its E1-gate receipt (`summary_e1_gate`);
- the driver's receipts (`driver_gate_receipts`), copied from every registered result file and FAILED file and from the `start` lines of `run_log.jsonl`:
  - each distinct registration-gate receipt of the driver, preflight included, with the sources that recorded it;
  - each distinct E1-gate receipt of the driver, with the sources and the run-log start lines that recorded it. An E1-gate receipt lists the E1 driver processes found (pid, interpreter and script path only), whether E1's completion receipt existed, and whether `--allow-beside-e1` was given;
  - for each run-log start line: its time, workers and sources, and the hashes and git HEAD it recorded;
- the `run_log.jsonl` digest: invocations, attempts and errors per source, and lines cut by a kill;
- `run_departures`.

**The INVALID summary.** When a source has a FAILED record, the summary carries a headline with both outcomes (INVALID), the failed sources, the departures and the number of reruns; the completeness list; and every provenance item above. It carries no part (i) or part (ii) quantity.

## 10. Departures from the next-steps memo (and from the task text that set up this track)

1. **"Previous frame."** The fill takes j5–j10 from the preceding frame of the same cycle, which is the role-0 frame. That is what A1's `r1_donor` and the receiver's `role1_donor` do.
   - The memo says "the previous frame". The task text said "the previous frame of the same role".
   - A receiver cannot build the previous role-1 frame, because that frame's j5–j10 are hidden themselves.
   - The operator confirmed this reading for this registration.
2. **The comparator.** The mode-blind comparator is `role1_donor` (A1's `r1_donor`), not `role1_smooth`. The receiver uses `role1_smooth` by default, for runs of 60 keyed groups or fewer. It is a per-group search that A1's harness does not implement. SHIP is therefore limited to replacing `role1_donor` (section 6).
3. **"3 points" made precise.** It is the median of paired per-source differences in A1-grid equivalent erasure (LSD < 8 kHz), unrounded. The A1-style difference of medians is reported beside it.
4. **"2 draws".** Deterministic strategies run once, because a second draw is bit-identical, as checked. Two draws are used where there is randomness: the `a3sr_` arm. Calibration keeps A1's 3 seeds.
5. **Added rows:**
   - the `fill0` control;
   - the `j2hi_inab1` union class (report-only);
   - the `acelp_exact` ceiling;
   - the `a3sr_` wrong-mask comparator (never counts for the gate);
   - the `r1_exact` reference;
   - the dense-calibration sensitivity grid.

   Only `fill0` can change a decision, by deciding FILL_SUFFICES. The others are reported and may raise headline flags.
6. **Classes are mask bits per role, not per frame.** "INA bit 1" means j2 mask bit 1 of the role, exact on all of the role's ACELP frames (per A1, it only matters on INA frames). Likewise, j2 and j0 bits 5–7 apply to INA frames too.
7. **Role 1 in part (ii)** is in the mode-aware state; the memo does not say. Roles 2–3 MDCT frames are concealed in every `a3s_` and `a3sr_` strategy.
8. **The last cycle of each stream.** Role 3 takes its donor from the same cycle's role-0 frame there, because no following frame lies inside the full groups.
9. **Compute and timing.** 1 worker and about 14 CPU-minutes (section 14), against the memo's "2 workers, under 1 CPU-hour". The memo says this side item "can run now". It is scheduled after E1 instead, to keep the memo's cap of 3 concurrent workers (operator decision).
10. **Not run here.** The memo's Stage 2 gate also needs a syn-dev pilot ("the class can be told apart"). That pilot is not part of this study.
11. **What counts as ACELP.** The memo and the task text say "ACELP/INA". Here every ACELP-core coder type in the mode table counts, which includes transition (TRA) and audio-GSC (AUD) frames, not only GEN, VOI and INA.
12. **"0.60" made precise.** It is the median over the 4 speech sources of whole-excerpt eSTOI (A1's speech column), unrounded. The class's mask bits are exact and every other hidden bit comes from the buildable donor fill. The 6 s window median is reported, not used.
13. **`--allow-beside-e1`, if used.** The flag bypasses both E1 conditions (section 5). The run may then overlap E1, which uses 3 workers, and exceed the memo's 3-worker cap. The flag exists only for an explicit OK from the owner.
    - If it is used, the run log, the records and the summary record it.
    - The write-up must then list it as a departure and cite the owner's OK.
    - It is not used by default.
14. **Robustness flags.** The memo's rule has no robustness requirement. The sign-count and interval checks are added as headline flags only, and the memo's thresholds decide (operator decision).

## 11. Prior uses of the data (this is not held-out data)

**Every stream is development data used before this study:**
- A1's impulse and steady-state runs (all nine);
- A2's identifiability ladder (22 groups from these nine);
- the mask benchmark's syn-dev split;
- the round-1 and round-2 TCX20 studies (the five music sources, now spent for A3.1-T v2);
- the tcx20-value study and the HQ value studies, both in A1's harness on all nine.

So every result here is a development measurement. Its decisions choose a receiver default and gate a further pilot; neither is a held-out claim.

**What the design phase looked at:**
- A1's published per-source rows (`steady.json`) for `conceal`, `r1_donor`, `r1_exact`, `early_late_donor` and `early_late_rand`. These give section 6's expectation, including the bootstrap interval of the five A1 differences, computed in the first review round from those published values.
- A1's impulse bit-flip medians for the ACELP families (`impulse-analysis.json`);
- the mode census per role of the nine streams, from the clear mode bytes only (column 0 of `frames`; no decoding, no hidden byte);
- the A1 reproduction (section 13): A1's three published strategies and A1's 21 calibration decodes on the whole `nov27-programme` and `librivox-en-spc160-duringmusic` streams.

**Disclosure: the A1 reproduction ran on whole eval streams.** The design-phase rule allowed code checks on tiny inputs only.
- The reproduction decoded two whole eval streams (30 s and 46 s), but only with strategies whose values A1 had already published.
- It matched `steady.json` to within 1.4e-14 on every compared value. So it revealed nothing beyond A1's receipt, apart from per-decode timings.
- No new strategy (`r1_mode`, `a3s_`, `a3sr_`, or the dense calibration points) has been decoded on any eval stream.
- The operator accepted this disclosure in the second review round. The acceptance is recorded in `addenda.md` at the freeze (section 14).

**The code checks decoded every new strategy on the first 10 groups (12 s) of two prior-pool streams.** Those values are in `results/codecheck_*`. They come from other sources (the prior pool), but they were seen before registration. They are stated here so that no one mistakes them for a prediction made blind. They are CODECHECK values, not results:
- **speech** (`librivox-ko-hyun-02`; the slice's role 1 is 12.7% MDCT, 19 of 150 frames, and 10.8% over the whole stream, more than any eval speech source):
  - `r1_mode` 0.454 against `r1_donor` 0.474;
  - `fill0` 0.369, below `r1_mode`;
  - small classes from 0.371 (`ina_b1`) to 0.529 (`j0j2`), with `j2hi_inab1` at 0.399;
  - `j0to4` 0.646 and `acelp_exact` 0.768;
- **music** (`wjs-01-happy-country`; the slice has 14 filled role-1 ACELP frames):
  - Dm 4.88: `r1_donor` 65.93 against `r1_mode` 61.05, in A1-grid equivalent erasure (LSD < 8 kHz). With one source, the bootstrap interval cannot be computed. The dense grid gave 6.57;
  - `r1_mode` was close to `conceal` (Cm 0.59);
- **labels of the CODECHECK summary:** part (i) NO_SHIP_SPEECH (Dm 4.88 is above 3, but the speech slice's `r1_mode` eSTOI of 0.454 is below 0.48), and part (ii) DROP_J0TO4_ONLY. They are code-check labels on one 12 s prior-pool slice of each kind, not results.

The reruns after each review round gave the same values (section 13).

**History of the plan.**
- The classes and thresholds come from the memo.
- The 59-row plan in the current scripts is identical to the plan in the earliest preserved code-check output, `results/attempt1-stale/codecheck_prior-speech-10g.json`. That output comes from the first attempt at this design, which a container restart killed.
- The union class `j2hi_inab1` was already in that plan, so it was not added after any Stage 1 value was seen. It has been report-only since the first review round anyway.
- No revision changed a class definition, a threshold, a fill, or the order of the memo's classes.
- The second attempt changed the run rules, the summarizer's provenance and INVALID handling, the reported quantities, and the text.
- The first review round changed:
  - the gate (the union class is now report-only);
  - the run rules (the E1 gate and the incomplete-run rule);
  - the summarizer's gate;
  - the headline flags;
  - the SHIP consequence;
  - the text (section 15).
- The second review round changed:
  - the E1 gate: it also requires E1's completion receipt, and it counts only E1's Python driver;
  - two reported quantities for `a3sr_`: the gain over `fill0` and the music change against `r1_mode`;
  - the code checks;
  - the text (section 15).
- The third round, before the freeze, changed:
  - the summarizer's provenance: the summary now copies the driver's gate receipts and the recorded versions, and carries every quantity section 9 lists;
  - the text on what E1's completion receipt means;
  - the code checks;
  - the text (section 15).

**The superseded outputs.** `results/attempt1-stale/` holds the first attempt's four code-check outputs. They stay in the tree, labelled superseded, by the operator's decision; a `README.md` there says so.
- They are byte-identical to the files of the same names under `results/` in commit `0394a2a`, for example `git show 0394a2a:examples/dec01/a3s-fill/results/codecheck_prior-speech-10g.json`.
- The second attempt's outputs were written over those paths in the working tree, so git showed them as modified, not deleted. The designer's earlier note said "deleted"; that was wrong.
- The second attempt's outputs (`results/codecheck_static.json`, `codecheck_prior-speech-10g.json`, `codecheck_prior-music-10g.json` and `codecheck_summary_prior.json`) are in turn superseded by the post-review receipts (`*-postreview.json`, section 13).
- The post-review receipts were refreshed in the second review round and again in the third, under the same names. The first round's versions are in commit `e1fb858`, for example `git show e1fb858:examples/dec01/a3s-fill/results/codecheck_static-postreview.json`, and the second round's are in commit `141b14e`.
- The A1 reproduction files are the exception: they were not rerun and remain current.

## 12. Known limits

- **Synthetic encodes.** The nine sources are synthetic encodes, and families are confounded with content: MDCT comes from music, ACELP from speech.
- **Near-pure content only; mixed-mode content is never tested.** Music role 1 is 94.0–99.5% MDCT and speech role 1 is 95.5–99.3% ACELP-core, while the broadcast is about 35% ACELP-family.
  - The ACELP half of the mode-aware policy is barely exercised on music: 8 frames on nov27 and 9 on seashore.
  - Generalising either part to broadcast mixes is an assumption. A SHIP is justified on near-pure content only.
  - The filled role-1 ACELP frames are reported next to Dm for this reason.
- **`role1_smooth` is not compared.** The receiver's default for runs of 60 keyed groups or fewer is outside this study (departure 2).
- **Part (i) is nearly settled by A1's rows.** Its new information lies in few frames (section 1), and its expected Dm sits near the threshold (section 6).
- **Speech share.** The speech sources are 96–100% ACELP-core in roles 2–3, so the part (ii) results apply to speech programmes, not to the broadcast mix.
- **eSTOI** ignores everything above 8 kHz. No listening test is done.
- **Steady state.** Every group is assumed keyed. For one of role 3's 15 frames per group (the frame in the group's last cycle), the following role-0 donor lies in the next group. Using it needs that group's key on air.
- **Classes are oracle bits.** Stage 1 prices exact bits only. Whether a receiver can find them is the question for Stage 2's pilot.
- **Thresholds.** The 0.48 and 0.60 thresholds and the 3-point margin come from the memo, and they were set after A1's results were known.

## 13. Code checks before registration

**Current round, the third (before the freeze).**
- **When and where.** The checks ran on 2026-12-01 after this text was finished, so the preflight snapshots in the static and prior-slice receipts record this file's final hash and the final hash of every pinned file. The code-check summary carries no snapshot. They ran on the git HEAD recorded in the prior-slice receipts (`git_head`), plus the uncommitted changes to this folder.
- **Script versions.** The SHA-256 prefixes recorded in the receipts' preflight snapshots are:
  - `fill_lib.py` `eb61ce71`, unchanged since the A1 reproduction;
  - `run_fill.py` `34d83713`;
  - `summarize_fill.py` `03be2e4f`;
  - `preflight.py` `433f8418`, unchanged since the first review round;
  - `codecheck.py` `964259cc`.
- **Load.** 1 process at a time, at `nice -n 19`, with BLAS threads pinned to 1, beside E1 without touching it. `TMPDIR` and `--tmp` pointed outside the repository; two checks use self-removing temporary folders inside `results/`.
- **Status.** Every output is in `results/`, and none is a registered measurement.

1. **Static checks** → `results/codecheck_static-postreview.json` (`scripts/codecheck.py static`). All passed.
   - **Copies:**
     - the syntax trees of the copied A1 functions (`strategy_frames` as `a1_strategy_frames`, `decode`, `metrics`, `equivalent_erasure`) and constants equal `steady.py`'s;
     - `write_g192` is the same object as `scripts/evs_candidates.py`'s;
     - the copied `MODE_NAMES` and `mode_family` equal `scripts/build_mask_benchmark.py`'s on all 256 mode bytes. That module is read through its syntax tree, never imported or run.
   - **Construction checks** on two whole prior-pool streams (`librivox-ko-hyun-02`, 7,500 frames; `wjs-01-happy-country`, 6,000 frames), for all 59 plan rows each:
     - every property held;
     - A1's strategies, including 5 that are not in the plan, are bit-identical to the original `steady.strategy_frames`;
     - the leak-test positive control flagged `early_late_donor` and passed `r1_donor`.
   - **Mutation tests.** Four deliberately broken builders were all caught, each by its intended property:
     - reading a hidden receiver-view byte (`no_rx_leak`);
     - copying a truth byte (`no_truth_leak`);
     - forgetting to conceal role-1 MDCT frames (`erase_set`);
     - taking class bits from the donor (`class_exact`).
   - **Decision self-test.** 21 synthetic tables reach every outcome of both rules, at and around each threshold. They include an infinite equivalent erasure, four infinite paired differences, and one or two withdrawn calibrations.
     - Every headline flag of the two rules fires where it should and nowhere else:
       - part (i): the sign-count flag; the interval flag, in both forms ("includes 0 or 3", and "not computable", from four infinite paired differences); the Cm flag; the A1-style flag. The dense-grid flag is tested end to end (next item);
       - part (ii): both wrong-mask flags, the report-only flag, the FILL_SUFFICES flag, and the music guard (a STAGE2_PILOT target whose donor fill worsens music by 4 points against `r1_mode`).
     - The union class never becomes the target.
     - Both NO_SHIP_MUSIC readings occur.
   - **`summarize()` end to end** on fully synthetic records for all nine sources, with a synthetic A1 receipt:
     - the valid baseline gives NO_SHIP_MUSIC (Dm 2.0) and the dense-grid flag (the dense outcome is SHIP);
     - the wrong-mask (`a3sr_`) quantities of the 8 wrong-mask classes take their expected values: the median eSTOI, the paired gain over `r1_mode` per source and in the median, the gain over `a3sr_fill0`, and the music change against `r1_mode`;
     - **the wrong-mask check discriminates.** The synthetic `a3sr_` eSTOI and `lsd_lo` differ from `a3s_` by class, so values taken from the donor fill would fail. Four mutants of the summarizer each take one wrong-mask quantity from the donor fill (its source edited and run in memory), and all four are caught (`summarize_synthetic.wrongmask_mutants`);
     - a 1e-5 change to one A1 row fails C1 and turns both outcomes INVALID;
     - one non-identical `erasure_0` decode fails C4 and turns both outcomes INVALID.
   - **`registered_summary()` end to end** (`registered_summary`). It runs on a temporary folder in the system temporary directory, with synthetic records, a synthetic run log and synthetic gate receipts; no gate, preflight or E1 check runs. The run log holds three invocations: one ordinary, one with `--allow-beside-e1` while E1 runs, and a rerun with nothing left to do.
     - The summary carries the summarizer's two receipts. Copied from the files and the run log, it also carries the driver's two distinct registration-gate receipts, each with its preflight, and the driver's three distinct E1-gate receipts, each with the processes found, the receipt flag and the `--allow-beside-e1` flag, and with the sources and start lines that recorded it.
     - It carries every key section 9 lists, the recorded versions, the run time of every decode, the per-strategy C3 results, the departure and the rerun count.
     - With one FAILED file, the INVALID summary carries the same receipts, with the FAILED file's, and the last line of the logged error.
     - A file that recorded another protocol hash, and a missing source, are refused.
   - **Incomplete-run rule**, tested on `run_fill.one_source` with dummy stand-in files in a temporary folder (no eval stream opened):
     - three logged attempts give a FAILED record with reason `incomplete`;
     - a hash mismatch gives `sha256_mismatch` at once;
     - an error logs tracebacks on attempts 1 and 2 without a FAILED record, and gives `error` on attempt 3;
     - a fourth call reports "failed earlier";
     - the run-log digest counts attempts, errors and a line cut by a kill;
     - the INVALID summary gives the reason, and a missing source is reported as missing.
   - **Refusals:**
     - the registered driver's gate refused (manifest missing; scripts modified since HEAD);
     - the registered summarizer refused when run as a subprocess (at its E1 gate, since E1's driver is running and its receipt is absent), and refused at its registration gate when called in-process (manifest missing, files modified);
     - `preflight.py --write` refused an existing manifest, tested on a temporary stand-in that was left unchanged;
     - no `MANIFEST.sha256` and no `results/registered/` folder exist.
   - **E1 gate** (`refusals.e1_gate`):
     - **Driver match**, on 11 synthetic argument lists. E1's Python driver matched in three spellings. These did not match: E1's launcher shell, a `tail` of its log, a `pgrep` wait loop in a shell and in Python, E1's summarizer, a file with a longer name, a `timeout` wrapper (its Python child matches) and an empty argument list.
     - **Process table**, a synthetic one. Only the two driver entries were found, and a matching entry with the parent's pid was excluded. A table without the command's own pid, or no table at all, gave "cannot check".
     - **Receipt**, on synthetic paths in a temporary folder. An absent file, a directory, or a path under a file counted as no receipt; a regular file counted as a receipt. The gate refused on the absent path and passed on the present one.
     - **All 10 combinations.** It refused with E1 running (receipt present or absent), with no E1 process and no receipt (E1 killed by a restart), when either check could not be made, and with `--allow-beside-e1` and 2 workers. It passed when E1 had finished (1 or 2 workers), and with `--allow-beside-e1` and 1 worker, with the departure recorded, whether E1 was running or killed.
     - **Live.** It found E1's Python driver only (its launcher shell, whose command line also names `e1_adapter.py`, was not counted), found no receipt, and refused.
2. **Pipeline check on tiny prior-pool slices** → `results/codecheck_prior-speech-10g-postreview.json` and `results/codecheck_prior-music-10g-postreview.json`, from `run_fill.py --codecheck NAME --pool prior --source S --groups 10`.
   - All 59 plan rows were decoded on the first 10 groups (600 frames, 12 s) of `librivox-ko-hyun-02` and `wjs-01-happy-country`, against the decode of the unmodified slice. The construction checks passed first, on the slices. The wall times are in the receipts (`seconds`).
   - **Against the second review round's receipts** (commit `141b14e`): ESR, segmental SNR, overshoot and both LSDs are identical on all 59 rows of both slices. eSTOI agrees to within 1e-15, which is pystoi's floating-point noise.
   - **Summary.** The summarizer ran on both slices → `results/codecheck_summary_prior-postreview.json`, labelled CODECHECK. Both rules applied end to end, and the values are those of section 11. Apart from that noise, it equals the second round's summary plus the keys added in the third round. The noise is at most 4e-16 in eSTOI values and 3e-14 in eSTOI equivalent erasure, where the calibration slope magnifies it. The added keys are `versions`, `decode_seconds`, the per-strategy C3 results (`C3_construction.per_source`) and the per-source wrong-mask gains over `r1_mode`.
     - With one music source the bootstrap interval cannot be computed, and the interval flag says so.
     - The music slice has 14 filled role-1 ACELP frames.
3. **A1 reproduction (C1, C4)** → `results/codecheck_a1repro.json`, from `results/codecheck_a1repro-nov27.json` and `results/codecheck_a1repro-duringmusic.json` (`run_fill.py --codecheck NAME --pool eval --source S --a1-only`).
   - **When.** It ran once, on 2026-12-01 at about 02:16 UTC (file times 02:16:09–02:16:39). It was not rerun.
   - **Versions recorded in the files:** git HEAD `67a8656`, `run_fill.py` `d1da4822`, `fill_lib.py` `eb61ce71`, `summarize_fill.py` `1085c05c`, `codecheck.py` `e0ff059c`. `fill_lib.py` is unchanged since, so the reproduction applies to the current harness. The driver's `--pool eval --a1-only` path is unchanged apart from surrounding code.
   - **What ran.** Only A1's three published strategies and A1's 21 calibration decodes, on the whole `nov27-programme` and `librivox-en-spc160-duringmusic` streams, compared with A1's `steady.json`.
   - **Result.** C1 passed: 240 and 312 values compared, largest deviation 0 and 1.4e-14, no missing rows. C4 passed: every `erasure_0` decode was sample-identical to the stored clean decode.
   - Section 11 discloses that these were whole eval streams, and the operator accepted that disclosure.

**Earlier rounds (superseded).**
- The second review round's checks ran 04:46–04:47 UTC at HEAD `690357b` plus uncommitted changes, with this file at `1e90fc31`, `run_fill.py` `f76a50f3`, `summarize_fill.py` `a2fcf8c2` and `codecheck.py` `607a0c97`. Their receipts had the same `*-postreview.json` names and were replaced by this round's. They are in commit `141b14e`.
- The first review round's checks ran 03:28–03:30 UTC at HEAD `77237af` plus uncommitted changes, with `run_fill.py` `8c6d0f1d`, `summarize_fill.py` `1fd17a60` and `codecheck.py` `c4a65891`. Their receipts had the same `*-postreview.json` names, recorded an earlier draft's hash for this file, and were replaced by this round's. They are in commit `e1fb858`.
- The second attempt's checks ran 02:28–02:32 UTC, on `0394a2a` plus uncommitted changes → `results/codecheck_static.json`, `codecheck_prior-speech-10g.json`, `codecheck_prior-music-10g.json` and `codecheck_summary_prior.json`.
- The first attempt's outputs are in `results/attempt1-stale/` (section 11).

Not run: no new strategy on any eval stream, and nothing with `--registered`.

## 14. Reproduction and run time

- **Rebuild:**
  - the EVS reference: TS 26.443 16.3.0, `26443-g30.zip`, SHA-256 `ca1db258…`;
  - `EVS_dec`, SHA-256 `3e81f982…`, the benchmark registration's binary;
  - the streams, with `examples/nov30/common/prepare_streams.py work/phase1/streams`.
- **Freeze** (by the operator):
  1. `python3 examples/dec01/a3s-fill/scripts/preflight.py --write`. It refuses if a manifest exists.
  2. Commit this folder's protocol, scripts and `MANIFEST.sha256`.
  3. `python3 examples/dec01/a3s-fill/scripts/preflight.py` must report no mismatch.

  The operator has accepted the disclosure in section 11 (the A1 reproduction on two whole eval streams). The acceptance is recorded in `addenda.md` at the freeze. That file exists with a header only, and the operator writes the freeze entry.
- **Run:** after E1 has finished. Both registered commands refuse otherwise (section 5).
  - **Waiting for E1.** Wait on the pid of E1's Python driver (the `python3 … e1_adapter.py` process), for example `while kill -0 PID 2>/dev/null; do sleep 300; done`. Do not wait with a `pgrep -f e1_adapter` loop run through `bash -c`: the loop's own shell matches that pattern, so the loop never ends.
  - **Then check the receipt.** `examples/dec01/a3t-v2-e1/results/dev_summary.json` must exist. If it does not, E1 has not finished: its driver was killed, or E1's summary step has not been run. E1's operator tells which from E1's own records. If every PLAN instance is recorded, the descriptive 6140 arm included, E1's operator runs E1's summary step, which writes the receipt. Otherwise E1's operator resumes E1. The a3s-fill run waits until the receipt exists.
  - Helper processes, such as E1's launcher shell, tails and wait loops, need not be ended: the gate ignores them.
  - Do not resume E1 while a registered a3s-fill invocation is running (section 5).
- **Run time at 1 worker: about 14 CPU-minutes (range 12–25).**
  - The rates were measured on full-stream decodes during the A1 reproduction, with E1 using 3 of the 4 cores:
    - music, 0.0151 s per audio-second per decode (nov27: 24 decodes of 30.0 s in 10.9 s);
    - speech with eSTOI, 0.0267 s per audio-second per decode (duringmusic: 24 decodes of 45.7 s in 29.3 s).
  - The plan is 59 decodes per source, over 377.3 s of music and 292.4 s of speech. That gives 377.3 × 59 × 0.0151 ≈ 337 s for music and 292.4 × 59 × 0.0267 ≈ 461 s for speech, about 800 s in all.
  - The construction checks add about 10 s.
  - The longest source, `librivox-ko-hyun-01` (150 s of speech), takes about 4 minutes.
  - After E1 has finished, the run should be no slower.
- **Summary.** The summarizer takes seconds.

## 15. Changes after the design review

### Round 1: the design review

The review (`design_review.json`) found no blocker, seven should-fix items and seven nits. Every finding is listed below, together with the operator decisions that bound that revision. Round 2 changed the E1 gate again (R2-1 and R2-6 below).

| # | Severity | Finding | What changed |
|---|---|---|---|
| 1 | should-fix | The registered summarizer checked only the protocol and manifest, not its own file, `fill_lib.py` or the preflight | `summarize_fill.py --registered` now calls `run_fill.registered_gate()`: the manifest and every pinned tracked file must be committed and unmodified, and the strict preflight must pass. Only then does it compare the recorded hashes. The receipt is stored as `registration_gate`. Code check: `refusals.summarize_provenance_gate`. "What enforces it" is rewritten |
| 2 | should-fix | The part (ii) wrong-mask flag contradicted the DROP consequences; `a3sr_` was not explained | Section 7 now states that only the memo's donor fill counts. Section 4 explains `a3sr_`: a guessed mask, conditioned on being wrong, and not the memo's fill. The flag now says the outcome stands (under DROP_*, A3.S closes unless a new registration adopts a random-mask fill), and the DROP consequences say that reopening needs a new registration. In code: the `decide_stage1` flags and `CONSEQUENCES` |
| 3 | should-fix | Part (i) is nearly settled by A1's rows; no robustness requirement | Thresholds kept (operator decision). Two headline flags added, the sign count and the bootstrap interval (`decide_fill`, `robustness` block, `ROBUSTNESS:` flags, `headline`). Section 1 says what part (i) can add. Section 6 states before the run that the interval flag is expected to fire |
| 4 | should-fix | The SHIP consequence claimed more than the study tests | SHIP is limited to replacing `role1_donor`. Replacing `role1_smooth`, or a mode-aware `role1_smooth`, needs its own check. The wording of the switch is fixed to total keyed groups (`len(counters) > 60`) in sections 2, 6 and 10 and in `CONSEQUENCES` |
| 5 | should-fix | Mixed-mode content is never tested | Limit added (section 12). The per-source filled role-1 ACELP frames are reported next to Dm (`music_role1_acelp_frames_filled`, also in the headline), and the concealed speech role-1 MDCT frames likewise. SHIP says the change is justified on near-pure content only |
| 6 | should-fix | A planned run beside E1 would exceed the memo's 3-worker cap | Operator decision: the run comes after E1. Both registered commands refuse while `pgrep -f e1_adapter` lists a process (`run_fill.e1_gate`). `--allow-beside-e1` permits 1 worker only, is recorded in the run log, the records and the summary, and is departure 13. `--workers 2` is allowed only after E1, within the cap. Round 2 replaced this check (R2-1, R2-6) |
| 7 | should-fix | No rule for a run that cannot complete | Incomplete-run rule (section 5), implemented in `run_fill.one_source`: `attempt` and `attempt_error` lines, try/except, and FAILED reasons `sha256_mismatch`, `error` and `incomplete`, plus handling of a broken worker pool. Completeness control in section 8. The INVALID summary lists the reasons, and a NOT_RUN rule covers a gate that can no longer pass. Code check: `incomplete_rule` |
| 8 | nit | The self-test never reached INVALID through C1 or C4, or the dense flag | New `check_summarize_synthetic`: `summarize()` on synthetic records with a C1 failure, a C4 failure and a dense-grid outcome change |
| 9 | nit | Numeric and record inaccuracies | (a) Speech role-1 MDCT is 0.7–4.5% (sections 1, 3 and 6). (b) The prior slice is 12.7% (19 of 150), the whole stream 10.8%. (c) 14 CPU-minutes throughout. (d) Section 13 item 3 has its own date, HEAD and script hashes. Also, the music census is given exactly (seashore 99.5%, not 100%) |
| 10 | nit | `results/attempt1-stale/` duplicates git history | Not removed, by operator decision: the folder is kept and labelled superseded (`README.md` added). The designer's note is corrected (the old paths were modified, not deleted), and section 11 cites `git show 0394a2a:…` |
| 11 | nit | `j2hi_inab1` and FILL_SUFFICES widen the Stage 2 gate | `j2hi_inab1` is now report-only, and the gate is the memo's five classes (`GATE_CLASS_ORDER`). The protocol states the class was in the earliest preserved plan. FILL_SUFFICES now flags a class adding 0.10 or more, and its consequence no longer excludes Stage 2 from a later registration |
| 12 | nit | The `a3sr_` arm conditions on a wrong guess | Disclosed in section 4 (A1's convention; slightly pessimistic) |
| 13 | nit | `preflight.py --write` overwrote an existing manifest | It now refuses unless `--force` is given. Tested in `refusals.preflight_write_existing` |
| 14 | nit | The whole-stream A1 reproduction needs explicit acceptance; C1 has residual risk | C1's remaining risk is stated in section 8. Section 14 asked the operator to accept or reject the disclosure at the freeze; in round 2 the operator accepted it |

**Operator decisions applied in round 1:**
- The run is scheduled after E1, with the E1 gate and `--allow-beside-e1` as a recorded departure.
- The memo's thresholds are kept, with the robustness checks as headline flags only.
- The "previous frame" reading is kept as departure 1, with its reason.
- `results/attempt1-stale/` is kept and labelled superseded.

Not changed: no class definition, threshold, fill, seed, plan row or calibration point. `fill_lib.py` is unchanged (`eb61ce71`).

### Round 2: the independent check

An independent checker verified the round-1 fixes and found one should-fix item and five nits. It rated finding 10 "partly", which is expected under the operator's decision. Every point is listed below.

| # | Severity | Point | What changed |
|---|---|---|---|
| R2-1 | should-fix | The protocol said that both commands enforce "E1 has finished", but the code only checked that no `e1_adapter` process was running. Between a container restart that kills E1 and its resumption, the gate passed and recorded no departure; resuming E1 during a run would then exceed the 3-worker cap without any record | Operator decision: the gate enforces what the protocol says. Both registered commands refuse unless no E1 driver process is running AND E1's completion receipt `examples/dec01/a3t-v2-e1/results/dev_summary.json` exists. Only the receipt's existence is checked (`run_fill.e1_receipt_exists`, `e1_gate`). `--allow-beside-e1` still bypasses both, with `--workers 1`, as departure 13. New run rule: do not resume E1 while a registered a3s-fill run is in progress. Text: the header, and sections 5, 9, 10 and 14. Code checks: `refusals.e1_gate`, its `receipt` and `combinations` parts |
| R2-2 | nit | "On a third error the record is written at once" did not match the code | Section 5 now says "On an error in the third attempt" |
| R2-3 | nit | The decision self-test never exercised the part (ii) music-guard flag or the part (i) "interval not computable" flag | Two synthetic tables added, 21 in all: a STAGE2_PILOT target whose donor fill worsens music by 4 points against `r1_mode`, and four infinite paired differences. An existing STAGE2_PILOT table now also checks that the music guard stays silent |
| R2-4 | nit | Section 11 did not disclose the music slice's code-check Dm (4.88) or the part (i) label | Section 11 states them (Dm 4.88, NO_SHIP_SPEECH), with the part (ii) label and the dense-grid Dm |
| R2-5 | nit | The gain over `fill0` and the music change against `r1_mode` were computed for `a3s_` only, although section 7 claimed both fill kinds | `summarize_fill.decide_stage1` now reports both for `a3sr_` too: `speech_estoi_median_gain_over_fill0_wrongmask_rest` (against `a3sr_fill0`) and `music_eq_lsd_lo_delta_vs_r1_mode_wrongmask_rest`. Section 7 defines both quantities, and they stay descriptive. Checked in `summarize_synthetic` |
| R2-6 | nit | `pgrep -f e1_adapter` matched helper processes too: E1's launcher shell, a tail of its log, or a wait loop whose own shell matches. That fails safe, but it can stall the scheduled run | Operator decision: the gate counts only E1's Python driver, a Python interpreter with an argument whose basename is `e1_adapter.py` (`run_fill.e1_driver_script`, `e1_processes`). The command and its ancestors are excluded. Section 14 says to wait on the driver's pid. Code checks: `refusals.e1_gate`, its `argv_match`, `process_table` and `live` parts |
| 10 (partly) | nit | `results/attempt1-stale/` duplicates git history | Unchanged, by operator decision. The folder stays, labelled superseded |

**Operator decisions applied in round 2** (binding for this round):
- The E1 gate (R2-1, R2-6).
- All nits are applied.
- The freeze is done by the operator (section 14), as for A3.1-T v2 and E1. The user was told before the freeze.
- The operator accepts the disclosure in section 11: the whole-stream A1 reproduction on two eval streams, of strategies already published, matched to 1.4e-14. The acceptance is recorded in `addenda.md` at the freeze. `addenda.md` now exists with a header only, and the operator writes the freeze entry.
- The code checks were rerun after this text was finished, and the `*-postreview.json` receipts were refreshed under the same names, so the static and prior-slice receipts record this file's final hash (section 13).

**Still open, as before:**
- C1 has been reproduced on 2 of the 9 sources only. The risk is stated in section 8.
- Keeping `--workers 2` within the memo's 3-worker total across studies is the operator's rule (section 5).
- NOT_RUN is a protocol rule, not code (section 5).

Not changed in round 2: no class definition, threshold, fill, seed, plan row or calibration point. `fill_lib.py` (`eb61ce71`) and `preflight.py` (`433f8418`) are unchanged.

### Round 3: before the freeze

A second independent check of the round-2 fixes rated the draft ready to freeze and found three nits. The operator's round-3 list applied all three and added two items. Every point is listed below.

| # | Severity | Point | What changed |
|---|---|---|---|
| R3-1 | nit | Section 9 listed the driver's registration-gate receipt (preflight included) and the driver's E1-gate receipts among the summary's provenance, but the summary copied only the hashes and git HEADs from the files, beside the summarizer's own receipts. The driver's receipts were only in each file's `registration` block and in the run log's `start` lines | Operator decision: the summary carries what section 9 lists. `summarize_fill.registered_summary` now copies the driver's receipts from every result and FAILED file and from the run log's `start` lines into `driver_gate_receipts`: each distinct registration-gate receipt with its preflight, each distinct E1-gate receipt (the E1 driver processes found, whether E1's completion receipt existed, whether `--allow-beside-e1` was given), and each start line. They sit beside the summarizer's own `registration_gate` and `summary_e1_gate`. A check of every section-9 item against the summary found four more gaps, now closed: the recorded versions (`versions`), the run time of every decode (`decode_seconds`), the per-strategy C3 results (`C3_construction.per_source`) and the per-source wrong-mask gains over `r1_mode`. An INVALID summary also gives the last line of each logged error. Section 9 names each key. Code check: `registered_summary` (section 13) |
| R3-2 | nit | Sections 5 and 14 read an absent receipt as "E1 was killed". But E1's separate summary step writes the receipt, not E1's driver, so an absent receipt after the driver exits can also mean the summary step has not been run. The gate also relies on that step running only after E1 has completed | Sections 5 and 14 and the header reworded, as the operator stated it. An absent receipt after E1's driver exits means E1 is not finished: it was killed, or its summary step has not been run. E1's operator runs E1's summary only after every PLAN instance is recorded, the descriptive 6140 arm included, so the receipt marks E1's completion. Section 5 states that the gate relies on this order, and section 14 says how E1's operator tells the two cases apart. The driver's refusal message and docstring say the same (`run_fill.e1_gate`) |
| R3-3 | nit | The synthetic `a3sr_` check could not fail if the code used the donor fill's values: synthetic `a3sr_` eSTOI was `a3s_` minus 0.01 for every class, and both had `r1_mode`'s music `lsd_lo` | The synthetic `a3sr_` eSTOI and `lsd_lo` now differ from `a3s_` by class (`codecheck.SYN_SR_ESTOI_OFFSET`, `SYN_SR_LSD_DELTA`). The expected values are computed from the synthetic construction and differ from the donor fill's. Four in-memory mutants of the summarizer, each taking one wrong-mask quantity from the donor fill, are all caught (`summarize_synthetic.wrongmask_mutants`) |
| R3-4 | — | Hygiene text | `hygiene.md` (not pinned) now cites the handoff's items: its round-2 items are recorded in `docs/handoff-2026-12-01.md` items 10 and 13, or were reads by explicit path. A round-3 section lists this round's items |
| R3-5 | — | Receipts must record the final hashes | This text was finished first. Then the cheap code checks were rerun, and the four `*-postreview.json` receipts were refreshed under the same names. The static and prior-slice receipts record the final hash of every pinned file (section 13) |

**Operator decisions applied in round 3** (binding):
- The summary carries what section 9 lists (R3-1).
- The receipt semantics as stated in R3-2.
- The synthetic `a3sr_` check is made discriminating (R3-3).
- The standing decisions are not reopened: the registered run comes after E1, and `--allow-beside-e1` needs the owner's explicit OK; the memo's thresholds stay, with the robustness checks as headline flags; the "previous frame" donor stays (departure 1); `results/attempt1-stale/` stays, labelled superseded.

**Still open:**
- C1 has been reproduced on 2 of the 9 sources only. The risk is stated in section 8.
- Keeping `--workers 2` within the memo's 3-worker total across studies is the operator's rule (section 5).
- NOT_RUN is a protocol rule, not code (section 5).
- The E1 gate relies on E1's summary step running only after E1 has completed (section 5). That is E1's operator rule.

Not changed in round 3: no class definition, threshold, fill, seed, plan row, calibration point, decision rule, headline flag or gate condition. `fill_lib.py` (`eb61ce71`) and `preflight.py` (`433f8418`) are unchanged.
