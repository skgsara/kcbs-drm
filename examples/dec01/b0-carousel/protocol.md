# B0 · Carousel-period check on DEV (registered protocol)

**Track.** B, text-key coverage. Next-steps memo (`docs/next-steps-memo-2026-12-01.md`), section 3 step 5 and section 4 (3).
**Status.** Written 2026-12-01 for registration. It is frozen by the commit that adds this file together with
`MANIFEST.sha256` (written by `scripts/preflight.py --write`), the scripts and the tests. The driver refuses the
registered run unless this file and the manifest are committed and unmodified. Nothing in this folder has read a
DEV capture, a DEV key file or a DEV phrase-corpus file. Section 11 lists what the design phase did read.

## 1. Question

Live text-key coverage is about 30% of complete groups in session M and 55% in session E, against about 80% in the archives.
The shortfall in session M is attributed to the Edogawa 6140 stream, whose carousel period was never confirmed:
- 601 had 541 recurring records;
- P−3 had 381, and confirmation needs more than twice the best control;
- 897, 1202 and 1803 also recur.

The pattern suggests the carousel period changed during the 3.5 h stream (`examples/nov28/prospective-acquisition/README.md`, session-M class B). B0 asks, on DEV data already in git:

- **Q1, reproduction (binding).** Does the frozen carousel tool v1 (`scripts/recover_carousel_keys.py` at `996bbe4`) reproduce its recorded DEV result in this environment? The result is seedless leave-one-capture-out runs agreeing with the frozen labels on 623/623 (3205) and 365/365 (6140) overlapping groups, with no wrong key. Every labelled group is held out, because no seed is loaded.
- **Q2, planted edits (binding).** On DEV captures re-encrypted with a planted carousel edit, where k ∈ {1, 2, 3, 5} plaintext blocks are deleted or inserted in every pass after an edit point (a period change by −k or +k), does v1 keep its keys on both sides of the edit, with 0 wrong keys? Memo 4(3): if v1 handles the planted edits, the period-change explanation loses support and v2 is skipped.
- **Q3, oracle split (descriptive).** With the edited capture cut at the edit point, does v1 run separately on each part recover both sides? This is the per-segment use the memo plans for session M.

## 2. Data

### 2.1 Captures (the registered DEV split)

Source: `examples/nov28/blind-mask-benchmark/split.json` (sha256 `b9708ca4…ebeb`, checked by the driver), split `dev`.
No other capture is used.

| id | dumps (bytes, sha256 from split.json) | key file (sha256 / npz content sha256) | groups / candidates / labelled / dropped |
|---|---|---|---|
| `nov25-0448+0457-3205-hik` ("3205") | `contrib/kcbsdrm/reference/sf_2026-11-25_0448KST_3205_hik.bin` (1,267,824, `5d1630fd…0be0`); `contrib/kcbsdrm/reference/sf_2026-11-25_0457KST_3205_hik.bin` (2,262,612, `c0ff7cfb…811e`) | `contrib/kcbsdrm/keys/keys_2026-11-25.npz` (`4f09ba2d…ece8` / `8cec166f…c5ec0`) | 1,357 / 1,114 / 1,104 / 10 |
| `nov25-1246-6140-merged` ("6140") | `contrib/kcbsdrm/reference/sf_2026-11-25_1246KST_6140_merged.bin` (1,498,404, `d2568929…d321`) | `contrib/kcbsdrm/keys/keys_2026-11-25_1246KST_merged.npz` (`719f10b1…6cbe6` / `fa6dd54c…c3288`) | 682 / 586 / 582 / 4 |

The full hashes are in `scripts/b0lib.py` (`CAPTURES`) and are checked against split.json at run time. Each dump's size and sha256 are checked before salvage opens it. Each key file's sha256 is checked before `np.load` opens it.

### 2.2 Phrase corpus: which sources are allowed

The frozen tool's default `--phrase-corpus` is a glob over `contrib/kcbsdrm/reference/` (`recover_carousel_keys.py:83`). B0 never uses it. It passes an explicit file list taken from these two files only:

| file | git blob (pinned) | what it is |
|---|---|---|
| `contrib/kcbsdrm/reference/items_2026-11-25.json` | `dd691ca7…3713` | CRC-verified text records of the DEV 3205 capture |
| `contrib/kcbsdrm/reference/items_2026-11-25_1246KST_merged.json` | `91947121…be1` | CRC-verified text records of the DEV 6140 capture |

**Provenance (checked in code, without opening the files).**
- `contrib/kcbsdrm/scripts/pair_records.py` writes `items_<TAG>.json` with `tag=<TAG>`.
- `contrib/kcbsdrm/scripts/pair_segments.py` defaults to `KCBS_SC_FILES` = the two `sf_2026-11-25_0448/0457KST_3205_hik.bin` dumps (one capture) and to `KCBS_SC_TAG = 2026-11-25`.
- The 1246 file carries that capture's tag.
- Both file names pass the tool's hard-coded exclusion list. The tool's own test `test_default_corpus_is_the_two_dev_item_files` asserts that its default glob resolves to exactly these two files once exclusions are applied.

**Run-time checks.** Before the tool reads either file, the driver checks:
- it is tracked and unmodified against HEAD;
- both HEAD's blob and the working file's blob equal the pin;
- its `tag` field equals the tag in its file name.

The driver then records its sha256.

**Excluded, with the reason** (the tool's `EXCLUDED_SOURCES` and the project hygiene rules):
- every `items_*` / `titles_*` / text file of the sealed TEST captures nov25-2242, nov26-0500, nov26-0642 and nov26-1008;
- `titles_2026-11-25.json`, whose openings were solved jointly with nov25-2242;
- `bulletin_2026-11-25_all.txt`, merged over all 2026-11-25 captures including nov25-2242;
- `KCBS2_text_*`, final plaintext assembled across captures;
- the `sidechannel_text_*` LM-key files, whose provenance is not established;
- anything from the March transfer captures;
- the live sources (member 3205, Edogawa late-payload or swb-gsc);
- the prospective sessions M and E (`work/acquire`).

Syn-dev and syn-test sources are synthetic audio and carry no text, so none can enter.

**Two readings of "leave-one-capture-out".** 996bbe4's commit message is the only receipt for 623/623 and 365/365, and it does not list the corpus.
- **I1 (primary, the receipt's wording).** Each capture is run with the other capture's items file only: 3205 with the 1246 file, 6140 with the 2026-11-25 file.
- **I2 (alternative).** Both files: the tool's default corpus, as deployed in sessions M and E, listed explicitly. For DEV this puts the target's own decoded text in the corpus.

### 2.3 Labels (truth)

Keys are used only as labels, to score recovered keys and to build the planted edits. They are **never** passed to the tool: no `--seeds`, and `load_seeds` is never called.

**Order of checks for each key file.**
1. Its sha256, before it is opened.
2. Its `counters` member alone, against the sealed TEST counter window 43,730,000–43,772,000. Any row inside the window halts the run before any key byte is read (section 5.1). The memo warns that `keys_2026-11-25.npz` might hold nov25-2242 rows.
3. Its npz content hash.

**The label set.** It is rebuilt exactly as `build_mask_benchmark.build_real` built split.json's `labelled` set:
- **Rows taken.** Only rows whose counter is a benchmark group of the capture take part. A benchmark group is a counter with any CRC-good packet in salvage's `packets.npz`. Other rows are counted, never kept.
- **candidates** = those rows with all 16 bytes `crc_supported`.
- **L** = candidates minus split.json's `label_check.dropped_counters`.

**Hard checks before any tool run.**
- Benchmark groups = 1,357 / 682.
- Candidates = 1,114 / 586.
- |L| = 1,104 / 582.
- Every registered dropped counter is a candidate.

The other in-capture rows (dropped, or partly supported) are kept as a *reference*. They are compared descriptively with any recovered key on those groups and never scored.

**The held-out half (descriptive).**
- **Definition.** The groups that the tool's `holdout_split` would hold out at fraction 0.5 and salt `carousel-holdout` (the tool's default), had L been passed as seeds. Like the tool, it is restricted to groups with a received data unit.
- **Its use.** Its size is compared with the seeded-holdout denominators of the receipt (553 and 294). v1's seedless recovery on it is reported.

### 2.4 Suspect groups

`examples/nov30/a3h/tcx20/results/wrong_key_check.json` (sha256 `67f0a61c…b7a7`) lists 11 DEV groups whose role-0 frames fail the exact TCX20 or HQ gates, so their labels are suspect.
- **Arm R.** They stay in L. A disagreement on one still counts as a wrong key, and is flagged `suspect`.
- **Arms E and S.** They are removed from the label set before construction, so suspect plaintext is never moved.

### 2.5 Hygiene

- **Files.** All files are named explicitly; nothing under `contrib/` or `examples/` is globbed or walked.
- **Flags.** `--allow-sealed-input` is never passed. The driver refuses any command line containing it or any other flag in `FORBIDDEN_FLAGS`.
- **The tool's guards stay active.** Its path guard checks every `--data-units` path; its sealed-counter check covers every data unit.
- **Tool inputs.** Planted-edit files are written under `examples/dec01/b0-carousel/work/run/` (gitignored), with names built from `f25`/`f50`/`f75` tags. The test suite checks that these names pass the tool's path guard.
- **Untouched data.** No sealed data, session-M/E data, TEST or transfer file is read.

## 3. Run order and the reproduction arm

### 3.1 Order (`scripts/run_b0.py --registered`)

Each step refuses on failure before the next reads anything.

1. **Preflight.**
   - `protocol.md` and `MANIFEST.sha256` are committed and unmodified.
   - Every manifest entry matches (`scripts/preflight.py`): this folder's scripts and tests; the four frozen scripts and the tool's two test fixtures; split.json; the suspect receipt; Python and numpy versions.
   - The four frozen scripts equal their commits' blobs:

     | script | commit | blob |
     |---|---|---|
     | `recover_carousel_keys.py` | 996bbe4 | `eb5e60d4…` |
     | `parse_text_records.py` | 996bbe4 | `9a8a451c…` |
     | `tail_fill_audit.py` | 996bbe4 | `c3d63a41…` |
     | `salvage_msc_packets.py` | 9ad95df (the benchmark's `git_head`; same blob at 996bbe4) | `2033fc98…` |

   - split.json has its registered sha256.
   - No earlier `results/` records or `work/run/` folder exist.
2. **Inputs.** Dumps (names, sizes, sha256) and the key-file registration against split.json; the corpus pins (section 2.2); the suspect receipt.
3. **Salvage** (section 3.2) and the benchmark group check.
4. **Labels** (section 2.3).
5. **Arm R** (section 3.3).
6. **Arms E and S** (section 4).

### 3.2 Salvage

For each capture:
```
python3 scripts/salvage_msc_packets.py <dumps in split.json order> --out work/run/salvage/<3205|6140> --transport-only --save-packets
```
This is the call `build_mask_benchmark.assemble_capture` made (`transport_only=True, save_packets=True`). `--save-packets` adds `packets.npz`, which defines the benchmark groups. `data_units.npz` is identical with or without it. A salvage run that fails or takes longer than 600 s halts the run.

### 3.3 Arm R (reproduction)

The tool is always run as a subprocess of the frozen file:
```
python3 scripts/recover_carousel_keys.py --data-units <data_units.npz> --phrase-corpus <explicit files> --holdout 0.5 --out results/runs/<run_id>
```
- No `--seeds`, no `--allow-sealed-input`.
- Everything else is at the tool's defaults: strict2 linking, ambiguous-source filter, record-backed sources, seed audit, P±1..3 controls, 12 rounds, no EVS check.
- Each run has a 600 s timeout.

Per capture there are three runs:

| run | corpus | PYTHONHASHSEED |
|---|---|---|
| `R1-<cap>` | I1 | 0 |
| `R1b-<cap>` | I1 | 1, determinism check |
| `R2-<cap>` | I2 | 0 |

### 3.4 Scoring a run

A recovered key on a counter in the truth set is **correct** if all 16 bytes equal the truth, and **wrong** otherwise. Keys on counters outside the truth set are counted as `outside` and never scored. For arm R:
- **overlap** is the number of recovered keys on labelled groups;
- **agree** is the number that are correct.

## 4. Planted-edit arm E and oracle-split arm S

### 4.1 The labelled-only null and P0

**The null capture.** For each capture, the labelled-only null keeps every received tick of a labelled, non-suspect group, unchanged; unlabelled groups are missing. It runs through the tool as `N-<cap>` with the I1 corpus.

**The edit points.**
- P0 is the most common repeat distance (at least 60 blocks; ties go to the smaller) between identical non-fill, non-zero plaintext blocks of the null.
- For f ∈ {0.25, 0.50, 0.75}, the edit point is the tick E = lo + ⌊f·(hi − lo + 1)⌋ over the null's present ticks.

### 4.2 Construction (`b0lib.source_of`, `b0lib.build_cell`)

**Mapping.** Output tick t takes the plaintext of source tick s(t):
- before the edit point (t < E), s(t) = t;
- **delete k:** s = E + j + k·(⌊j / (P0 − k)⌋ + 1), with j = t − E. The k blocks at E + nP0 … E + nP0 + k − 1 are skipped in every pass, so the period from E on is P0 − k.
- **insert k:** with n, r = divmod(j, P0 + k):
  - if r < k, the block is an inserted 0xBB fill block;
  - otherwise s = E + nP0 + (r − k).

  The period from E on is P0 + k.

Every output tick is re-encrypted with **its own group's** label key, and its DU CRC is recomputed. A tick is present only if:
- it was received;
- its group is labelled and not suspect;
- its source plaintext is known (the source tick was received and the source group is labelled).

An inserted fill block needs only the first two. Unlabelled groups are missing.

**Consequences of the construction.**
- **One broken record per pass.** The edit falls at an arbitrary tick, so one record per post-edit pass is broken. Real edits replace whole records.
- **Inserted fill.** Inserted blocks are fill, the carousel's own mandatory separator. Their true key is the group's key, so they cannot make a fill proposal wrong.

### 4.3 Cells and matched nulls

A cell is (capture, f, op ∈ {del, ins}, k ∈ {1, 2, 3, 5}): 2 × 3 × 2 × 4 = 48 cells.
- **Edited capture** `E-<cap>-<op>-k<k>-<f>`: the construction in section 4.2.
- **Matched null** `M-…`: the same present ticks, with s(t) = t, so it differs from the edited capture only by the edit.

Both are run with the I1 corpus and scored against their own label keys.

A cell is built only if P0 exists and P0 − k ≥ 60. Otherwise it is recorded as `not_built`, and counts as not evaluable.

### 4.4 Sides and the construction check

**Sides.** A group is:
- **pre** if 3c + 2 < E;
- **post** if 3c ≥ E;
- **straddle** otherwise.

Straddle groups are reported but not classified.

**Construction check.** The repeat-distance mode of the edited plaintext from E on must equal the planted period P0 ∓ k when it recurs at all. If it does not, the cell is not evaluable.

**Recorded per run:**
- the tool's chosen period, whether it was confirmed, and its recurring count;
- its P±1..3 control counts;
- the session-M signature: no confirmed period, with the best control ≥ half the recurring count at P;
- which period it chose relative to P0 and the planted period, and the control count at the planted period when that lies within ±3;
- XOR-link blocking;
- keys by provenance;
- pre and post passes.

### 4.5 Arm S (oracle split, descriptive)

At f = 0.50 only:
- **`S-pre-<cap>-f50`**: the ticks of the labelled-only null before E, run once per capture. It equals the part of every edited capture and every matched null before E.
- **`SE-<cap>-<op>-k<k>-f50`**: the ticks of each edited capture from E on.
- **`SM-…`**: the ticks of its matched null from E on.

Each is run with the I1 corpus and scored against its labels.

### 4.6 Size

| arm | runs |
|---|---|
| R | 6 |
| null | 2 |
| E + M | 96 |
| S | 2 + 32 |
| **total** | **138** |

`run_b0.py --plan` prints this plan.

## 5. Decision rules

### 5.1 Halts before any tool run

Any refusal in steps 1–4 of section 3.1 ends the run with no verdict and no tool output. The causes are:
- a hash, size, blob, tag or registration mismatch;
- a salvage failure;
- a group, candidate, label or dropped-counter count that differs from split.json.

The operator reports the message to the user. A retry needs a dated addendum explaining the cause, since it means a registered assumption about the inputs was wrong.

A sealed-window hit in a key file (section 2.3) is a **hygiene halt**:
- the key bytes are not read;
- B0 is not retried with that file;
- the user decides how to proceed.

### 5.2 Overall verdict (`summarize_b0.py`)

The rules are checked in this order, and the first that holds applies:

1. **STOP.** Any run of any arm (R, null, E, M, S) has a wrong key.
2. **INCOMPLETE.** A planned run is missing or failed (non-zero exit, timeout, no report), or a record is duplicated. A run whose report shows seeds or a `holdout` block counts as failed: it would mean the configuration was not seedless.
3. **FAIL_REPRO.** Reproduction fails: neither I1 nor I2 gives, for both captures, 0 wrong and agree = overlap = 623 (3205) and 365 (6140) exactly. FAIL_REPRO also covers R1 and R1b giving different keys (content sha256).
4. **PASS.** Otherwise. The reproduction status is `REPRODUCED_I1`, or `REPRODUCED_I2` if only I2 reproduces.

PASS implies:
- 0 wrong keys over all 138 runs;
- the frozen v1 reproduces 623/623 and 365/365 seedless.

In a seedless run every labelled group is held out, so this is the memo's "recovers held-out seeds with 0 wrong" in its strictest form: 100% held out.

### 5.3 Cell classes

| class | condition |
|---|---|
| WRONG | the edited capture or its matched null has a wrong key |
| NOT_EVALUABLE | the cell was not built; or the construction check failed; or the matched null has fewer than 10 correct keys on the pre or on the post side |
| HANDLED | the edited capture has at least 0.5 × the matched null's correct keys on **both** sides |
| ONE_SIDED | the same holds on exactly one side |
| FAILED | it holds on neither side |

### 5.4 Planted-edit verdict

| verdict | condition |
|---|---|
| EDIT_WRONG | any WRONG cell, or a wrong key in N or S |
| EDIT_INCOMPLETE | any E, M, N or S run missing or failed |
| EDIT_NOT_EVALUABLE | fewer than half of the 48 cells evaluable, or some k with no evaluable cell |
| EDIT_HANDLED | every evaluable cell HANDLED |
| EDIT_NOT_HANDLED | otherwise |

The edit verdict binds the v2 decision only when the overall verdict is PASS. The summary lists the cells with the session-M signature.

### 5.5 Consequences

The session-M rebuild needs the user's go-ahead (network access, the multi-GB IQ restore from `data-nov29-prospective-iq`, a Dream build, re-demodulation). It is **not** part of B0, and B0 never schedules it. The memo's session-M GO / PARTIAL / KILL thresholds (memo 4(3)) are unchanged by B0.

| overall | edit | consequence |
|---|---|---|
| STOP | any | **Track B stops.** No session-M rebuild with v1, no new v1 labels, no v2 written on this evidence. The user is told that the class-B sets v1 produced (`pro-M-B`, `pro-E-B`) need an audit caveat before any further use. Each wrong key is diagnosed afterwards in `addenda.md` (label error, suspect group, or tool error). A diagnosis may motivate a new registration (v1.1 or B0.1) but never reverses the stop. |
| INCOMPLETE | any | No verdict. Fix the environment only, never the tool, the protocol or the inputs. Record the cause in `addenda.md`, move the partial `results/` aside as `results/attempt-<n>/`, and repeat the whole registered run once. A second INCOMPLETE ends B0 without a verdict, and the user decides. |
| FAIL_REPRO | any (descriptive) | v1 is not certified in this environment. The session-M rebuild with v1 is not proposed until an unregistered diagnosis explains the difference (salvage outputs, versions, corpus reading) and a B0.1 is registered and passes. The v2 decision is deferred to B0.1. |
| PASS | EDIT_HANDLED | **Skip v2.** The period-change explanation of the Edogawa 6140 shortfall loses support. v1 may be used for the memo's per-segment session-M run once the user approves the rebuild. If that run still confirms no period, v2 is not written: take the memo's KILL route (template and CRC-constrained record search) and look for another cause, such as stream quality or too few records per pass. Before projecting B's gain, read the per-stream denominators from the session-M seal manifests (with the user's OK). |
| PASS | EDIT_NOT_HANDLED, signature M in at least one cell | **v2 is not skipped.** The period-change explanation gains direct support on DEV: v1 fails on a planted period change exactly as it did in session M. This makes it a sufficient mechanism, not proof that it happened in session M. The memo's order stands: the per-segment v1 run on session M first (user's OK); if no segment confirms a period, write the one minimal v2 (per-window confirmation stricter than 4 records, consistency between adjacent windows, no XOR-links across an edit) and run it once. B0's planted edits are then v2's development data and cannot be its test. v2 needs freshly registered planted edits (new edit points) and session E. |
| PASS | EDIT_NOT_HANDLED, no signature-M cell | **v2 is not skipped.** v1 fails differently from session M, so the period-change explanation is neither supported nor refuted. The same order applies, and v2's design must also address the failure mode observed here (reported per cell). |
| PASS | EDIT_NOT_EVALUABLE | The planted-edit question stays open. The v2 decision is left to the session-M per-segment run, as in memo 4(3). |

### 5.6 Arm S (descriptive)

**Per (capture, op, k) at f = 0.5**, against the unsegmented matched null's correct keys on each side:
- **SPLIT_HANDLED:** S-pre has at least 0.5 × the matched null's pre-side correct keys, and SE at least 0.5 × its post-side correct keys;
- **SPLIT_ONE_SIDED:** exactly one of these holds;
- **SPLIT_FAILED:** neither holds.

The SM counts give the cost of segmentation itself. A wrong key in any S run makes the overall verdict STOP. Otherwise arm S changes no verdict.

It may be cited as follows:
- **With SPLIT_HANDLED, alongside EDIT_NOT_HANDLED:** evidence that per-segment runs work when a segment does not straddle an edit.
- **With SPLIT_FAILED, alongside a confirmed null:** evidence that half a capture, about two passes, is too short for v1 to confirm a period. This bounds the segment length for the session-M per-segment run.

## 6. Reported quantities

`results/b0_summary.json` and the printed table report all of the following. The raw per-run records are in `results/b0_records.jsonl`, and the tool outputs in `results/runs/<id>/`.

**Inputs** (from `results/b0_run.json`):
- per capture:
  - salvage report counts;
  - DU ticks, DU groups and benchmark groups;
  - counter range;
  - label counts: rows, rows outside the capture, candidates, dropped applied, labels, labels with a DU, labels with at least 2 phases;
- the corpus sha256 and tags;
- the suspects;
- P0 and the edit points.

**Arm R**, per capture and corpus reading:
- overlap, agree and wrong;
- keys, keys outside the labels, and keys by provenance;
- outside keys compared with the dropped or partial reference rows (descriptive);
- the chosen period, whether it was confirmed, the recurring count and the controls;
- XOR-link blocking;
- whether the tool emitted a `holdout` block (it must not, since there are no seeds);
- the held-out half: its size against 553/294, and recovered, agree and wrong on it;
- determinism (R1 against R1b).

**Arm E:**
- per cell:
  - class and ratios;
  - correct keys per side (pre, straddle, post), edited against matched null;
  - the tool's period, confirmation, recurring count, best control and its offset;
  - the signature-M flag, the chosen-planted flag and the control at the planted period;
  - XOR-link blocking;
  - the construction status;
  - pre and post passes;
  - the null's period;
- tallies by capture, op, k and f;
- the evaluable count per k;
- the N runs.

**Arm S:** per cell, the class and the counts listed in section 5.6.

**Verdicts:** the overall verdict, the reproduction status and the edit verdict, with the consequence text; the lists of wrong keys (counter, provenance, bytes differing, suspect flag), missing runs and failed runs.

## 7. Departures from the next-steps memo

1. **`--holdout 0.5` without seeds.** The memo asks for "seedless, with `--holdout 0.5`". In the frozen tool, `--holdout` acts only on `--seeds`, so in a seedless run it is a no-op. It is passed as written. The summarizer treats any run whose report shows seeds or a holdout block as failed (section 5.2). The memo's "recovers held-out seeds with 0 wrong" is read as "0 wrong keys with every labelled group held out", the seedless case. The receipt's seeded 50% holdout (423/553, 226/294) is **not** reproduced, because B0 loads no seeds. In its place B0 reports the denominator check and the seedless recovery on the same held-out half (descriptive).
2. **Key files as labels, never as seeds.** The memo's warning that `load_seeds` reads every row is handled in two ways:
   - B0 never calls `load_seeds`;
   - before any key byte is read, it refuses a key file with any row in the sealed TEST counter window (section 2.3).
3. **The corpus is an explicit list, read two ways.** I1 is primary. I2 is the deployed default corpus, run because the receipt does not state the corpus.
4. **Planted-edit details the memo leaves open**, all fixed here:
   - the edit position rule: edits at the start of every pass after E;
   - inserted blocks are 0xBB fill;
   - three edit fractions;
   - a matched null per cell;
   - suspects excluded;
   - the side rule and the 0.5 survival ratio;
   - the evaluability floor of 10 correct keys per side;
   - the construction check.
5. **Added: arm S** (oracle split at the edit point), descriptive, for the session-M per-segment plan.
6. **Added: a PYTHONHASHSEED determinism check** (R1b).
7. **Salvage uses `--transport-only --save-packets`.** These are the benchmark's own settings, needed to rebuild the benchmark's group and label set. The memo names no flags.
8. **Labels are rebuilt from the key files.** split.json's `labelled` set is rebuilt from the registered key files, its dropped counters and the salvaged packets, with exact count checks. The benchmark's `work/benchmark/real/*.npz` files are not rebuilt in this checkout and are not used.

## 8. Code checks before registration

Every check ran on synthetic data or on code only. No DEV capture, key or corpus file was opened, stat'd or hashed.

- **The test suite: 31 tests, all passing, in about 10 s.**
  ```
  TMPDIR=<scratch> PYTHONDONTWRITEBYTECODE=1 python3 -m unittest examples/dec01/b0-carousel/tests/test_b0.py
  ```
  - **Source map (`source_of`).** It is the identity before E. Delete skips exactly k blocks per pass, giving period P0 − k. Insert adds exactly k fill slots per pass, using every source once and in order, giving period P0 + k. Bad arguments raise.
  - **Cell builder on synthetic byte arrays.** Edited ticks are re-encrypted with their own group's key and carry the planted period. The matched null equals the original. Absent ticks are absent only for the stated reasons. The construction check flags a wrong P0. Written files load in the frozen tool's loader, and a corrupted CRC is refused.
  - **Label loader.** Its checks run in order: sha256 before opening; the sealed-window refusal before any key byte; the content hash. Rows outside the capture's groups are not kept. Candidates, L and the reference rows are computed correctly.
  - **Scoring, sides, held-out subset, cell classes, the session-M signature and the planted-control helper.**
  - **Frozen code.** The four scripts equal their commits' blobs.
  - **Plan mode.** It gives 138 runs and the salvage flags.
  - **Corpus pins.** They equal HEAD's tree entries (a metadata read only), and the file names carry the expected tags.
  - **Argument plumbing.** Every flag the driver passes, and every forbidden flag, exists in the frozen tool's `--help`. Salvage's `--help` lists `--transport-only` and `--save-packets`.
  - **`holdout_half` equals the tool's `holdout_split`.**
  - **Refusal path.** The registered run is refused before any data is read while protocol.md is not committed.
  - **End to end on synthetic data.** The whole driver runs on synthetic dumps made from the frozen tool's synthetic Carousel fixture:
    - the corpus is committed to a throwaway git repository, so the blob check runs for real;
    - salvage and the tool run as subprocesses;
    - all three arms run, and every planned run has one record, exit 0 and 0 wrong keys;
    - R1 equals R1b;
    - the summarizer gives PASS;
    - a corpus blob mismatch is refused before salvage;
    - a label-count mismatch stops after salvage and before any tool run;
    - no overwrite is allowed, and repository paths are refused in a synthetic configuration.
  - **The summarizer on fabricated records.** It reaches every overall, edit and split branch, and refuses rescue by capture order.
- **Timing.** One frozen-tool run on a DEV-sized synthetic carousel (1,459 groups, period 1,018, a corpus of 12,951 eight-unit phrases) took 25 s and recovered 913 keys, 0 wrong.
- **Power check on the same synthetic carousel** (85% of groups labelled):

  | cell | the tool's period | outcome |
  |---|---|---|
  | del k=3, f=0.50 | chose the planted 1,015; not confirmed (the +3 control = P0 had 75 against 106) | 0 keys, session-M signature; matched null: 1,018 confirmed, 321 pre / 253 post correct |
  | ins k=5, f=0.25 | chose the planted 1,023; confirmed | 126 / 299 correct, against the matched null's 133 / 338: HANDLED |

  No run made a wrong key. So the planted-edit control can distinguish handled from failed cells. Synthetic carousels are cleaner than DEV, so this predicts nothing about the DEV verdict.
- **Not run:** anything on DEV data; the registered run; `preflight.py --write`.

## 9. Prior uses of the data

- **The DEV captures and key files** are the registered DEV split of the blind mask benchmark (split.json, 2026-11-28). They were used:
  - to fit and develop the mask methods (params was fitted on DEV labels);
  - to develop A3.1-T and the a3h TCX20 wrong-key check (`wrong_key_check.json`);
  - in the running E1 study, on role-0 TCX20 frames.
- **The carousel tool v1 was developed on these two captures.** Its seed audit, ambiguous-source filter, record-backed sources and the strict2 rule were all designed against failures seen on them (one seed audit found a CRC-16 collision in a supplied DEV key), and the receipt's numbers come from them. Arm R is therefore a reproduction and environment check, not an independent test of v1's precision. The planted edits are new constructions on the same data, so their outcome is development evidence for any v2.
- **The phrase-corpus files** were:
  - the default corpus of sessions M and E (class B);
  - used in v1's development.
- **Not touched:** sessions M and E, the TEST captures, the transfer split and syn-test. B0 uses none of them.

## 10. Running it

1. **Freeze**, with the user's go-ahead:
   ```
   python3 examples/dec01/b0-carousel/scripts/preflight.py --write
   ```
   Then commit `protocol.md`, `MANIFEST.sha256`, `scripts/`, `tests/` and `.gitignore` together.
2. **Run.** It must not overlap E1 beyond one worker:
   ```
   PYTHONDONTWRITEBYTECODE=1 nice -n 10 python3 examples/dec01/b0-carousel/scripts/run_b0.py --registered
   ```
   It uses one process and one tool subprocess at a time.
3. **Summarize:**
   ```
   python3 examples/dec01/b0-carousel/scripts/summarize_b0.py
   ```
   Then commit `results/` (records, run receipt, summary and the tool outputs); `work/` stays untracked.

**Run time.**
- **Estimate: about 40–75 min in one process**, plus about 1 min of salvage.
- The basis: 138 tool runs at 25 s for the DEV-sized synthetic capture; 3205 runs take about 20–30 s, 6140 runs about half that, and split runs about half again.
- The upper end allows a DEV corpus up to twice the synthetic one.
- No single run is expected to exceed 1 min; the hard limit is 600 s.

**Container restarts.** The run is not resumable. An interrupted run is INCOMPLETE (section 5.5): move `results/` aside as `results/attempt-<n>/`, delete `work/run/`, note it in `addenda.md`, and rerun once from the start.

## 11. Design-phase hygiene record

**Read by explicit path:**
- the memo, the handoff, the roadmap and the handoff review;
- `examples/nov28/prospective-acquisition/README.md`;
- `examples/nov28/blind-mask-benchmark/split.json`: the top-level keys, and only the `dev` split printed;
- `examples/nov28/prospective-acquisition/seal-M/classB-seal.json` and `seal-E/classB-seal.json`: searched for corpus fields and hashes;
- `examples/nov30/a3h/tcx20/results/wrong_key_check.json`: its structure and one row;
- `examples/dec01/a3t-v2/scripts/run_v2.py` and the head of its manifest;
- the scripts `recover_carousel_keys.py`, `salvage_msc_packets.py`, `build_mask_benchmark.py` (label build), `test_recover_carousel_keys.py`, `parse_text_records.py` / `tail_fill_audit.py` (imports only);
- `contrib/kcbsdrm/README.md` and `contrib/kcbsdrm/scripts/pair_records.py`, `pair_segments.py` and `pair_crcfix.py`, as grep lines of code;
- grep lines of `contrib/kcbsdrm/scripts/pair_fill.py`, `pair_plaintext.py` and `pair_analyze.py`.

**Git metadata only:** `git ls-tree`, `git cat-file -s` (sizes) and `git log` for the two corpus files.

**Disclosures:**
- **File names printed.** `git show --stat 2fe3e43`, run to find the corpus files' provenance, printed the names (not the contents) of every file that commit added, including sealed TEST items and text files and the March transfer dumps. `test_recover_carousel_keys.py` lines 500–640, read for the corpus test, also list sealed file names in its exclusion test.
- **The killed attempt's draft** pinned sha256 values for the two corpus files without recording where they came from. They were removed and replaced by blob pins. Whether that attempt hashed the corpus files is not known; they are neither capture nor key files.
- **One hash line printed.** A search for "623" over `docs/` and the top level of `scripts/` printed one line of `scripts/run_sealed_test.py`: a sha256 value from its file list. The script was not run.
- **Nothing printed or hashed:** no DEV capture, DEV key file, TEST, transfer or session-M/E file was opened, listed or hashed. No glob or walk ran under `contrib/` or `examples/`.
