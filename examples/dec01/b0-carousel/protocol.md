# B0 · Carousel-period check on DEV (registration draft)

**Track.** B, text-key coverage. Next-steps memo (`docs/next-steps-memo-2026-12-01.md`), section 3 step 5 and section 4 (3).

**Status: DRAFT. This protocol is a draft until its `MANIFEST.sha256` is committed.** The operator freezes it: `scripts/preflight.py --write` writes `MANIFEST.sha256`, and one commit adds this file, the manifest, `scripts/`, `tests/`, `.gitignore` and `results/codecheck_postreview.json` (the code-check receipt, section 8) together. The registration is that commit, the one that adds `MANIFEST.sha256`. Every earlier commit of this folder is an unregistered draft snapshot and registers nothing: `0394a2a` and `0394c66` (design drafts, "NOT registered"), `e1fb858` (post-review drafts) and `141b14e` (round-2 fixes), and so is any later snapshot without the manifest. The driver refuses the registered run unless this file and the manifest are committed and unmodified.

Revised 2026-12-01 after the adversarial design review (`design_review.json`; section 12.1 lists each finding and what changed), again after an independent check of those fixes (section 12.2), and once more before the freeze after a second independent check (section 12.3). Nothing in this folder has read a DEV capture, a DEV key file or a DEV phrase-corpus file. Section 11 lists what the design phase did read.

**Scheduling.** The registered run is scheduled **after E1 finishes** (`examples/dec01/a3t-v2-e1`, 3 workers), so the memo's cap of 3 concurrent workers holds. The driver refuses to start unless E1 has finished, which it checks in two ways (section 3.1, step 0):
- **No E1 process.** No python process whose argv names `e1_adapter.py` is running. This is read from `/proc`. This process and its ancestors are never counted, so a shell or wait loop that mentions `e1_adapter` cannot block B0. A `/proc` that cannot be read, or that does not list this process (one of another PID namespace), refuses.
- **E1's completion receipt exists.** That is `examples/dec01/a3t-v2-e1/results/dev_summary.json`. The driver checks its existence only and never opens or hashes it. An absent receipt means E1 has not finished, for example when E1 was killed and has not yet been resumed.

The flag `--allow-beside-e1` bypasses both checks. It is recorded in `results/b0_run.json`, the summarizer lists it, and it is a departure that needs the owner's explicit OK (section 7). No such start is planned. **Do not resume E1 while a registered B0 run is in progress** (section 10).

## 1. Question

Live text-key coverage is about 30% of complete groups in session M and 55% in session E, against about 80% in the archives.
The shortfall in session M is attributed to the Edogawa 6140 stream, whose carousel period was never confirmed:
- 601 had 541 recurring records;
- P−3 had 381, and confirmation needs more than twice the best control;
- 897, 1202 and 1803 also recur.

The pattern suggests the carousel period changed during the 3.5 h stream (`examples/nov28/prospective-acquisition/README.md`, session-M class B). B0 asks, on DEV data already in git:

- **Q1, reproduction (binding).** Does the frozen carousel tool v1 (`scripts/recover_carousel_keys.py` at `996bbe4`) reproduce its recorded DEV result in this environment? The result is seedless leave-one-capture-out runs agreeing with the frozen labels on 623/623 (3205) and 365/365 (6140) overlapping groups, with no wrong key. **B0 certifies v1's seedless path only.** Sessions M and E ran v1 seeded from their own class-A (fill-crib) keys (`examples/nov28/prospective-acquisition/README.md:86-87`): seeds enter period detection (`recover_carousel_keys.py:760-764`), the seed audit (775-783) and XOR-links from seeds. B0 never runs that path. The session-M run's own "held-out seeds with 0 wrong" check (memo 4(3)) is what covers it.
- **Q2, planted edits.** DEV captures are re-encrypted with a planted carousel edit: k ∈ {1, 2, 3, 5} plaintext blocks are deleted or inserted in every pass after an edit point, which changes the period by −k or +k. Q2 has two binding parts.
  - **Q2a, safety.** Does v1 make 0 wrong keys on every planted-edit, matched-null and split capture? Any wrong key stops track B (section 5.2). This is the part that bears on `pro-M-B` and `pro-E-B`, which v1 produced on streams that may hold carousel edits.
  - **Q2b, mechanism.** v1 picks **one** period per capture (`choose_period`, `recover_carousel_keys.py:489-524`). Gate A matches record families by offset mod P (441-448). So no single P explains a capture with about two or more passes on each side of a period change. For k ≤ 3 the other period is one of the ±3 controls, so v1 confirms nothing (the session-M signature). For k = 5 it confirms one side's period and keeps the other side's keys only where they link across the edit (about 1/pre_passes of the pre-edit side). **v1's design therefore predicts EDIT_NOT_HANDLED** on cells with at least two passes on each side (the *decisive set*, section 4.6), the regime of a 3.5 h stream. Section 4.6 states the mechanical prediction for every cell; the driver records it before any tool run. Q2b asks whether the session-M signature reproduces at DEV pass counts. It also asks whether v1 beats its own design there: EDIT_HANDLED needs at least 0.75 of the matched null's keys on both sides of every evaluable decisive cell. EDIT_HANDLED is not expected. **B0 most likely leaves the memo's default (v2 not skipped) unchanged.** Memo 4(3)'s "skip v2" branch stays reachable only through that surprise.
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

| file | git blob (pinned; the same at 996bbe4 and HEAD) | what it is |
|---|---|---|
| `contrib/kcbsdrm/reference/items_2026-11-25.json` | `dd691ca7…3713` | CRC-verified text records of the DEV 3205 capture |
| `contrib/kcbsdrm/reference/items_2026-11-25_1246KST_merged.json` | `91947121…be1` | CRC-verified text records of the DEV 6140 capture |

These two files are exactly the default corpus deployed for class B in sessions M and E. That is the corpus that matters for reproduction.

**Provenance (read from code, without opening the files).**
- `contrib/kcbsdrm/scripts/pair_records.py` writes `items_<TAG>.json` with `tag=<TAG>` (449). Each record carries `ok = a in oks`, i.e. its own CRC verified on that capture's stream, and its text decoded from that stream.
- `contrib/kcbsdrm/scripts/pair_segments.py` defaults to `KCBS_SC_FILES` = the two `sf_2026-11-25_0448/0457KST_3205_hik.bin` dumps (one capture) and to `KCBS_SC_TAG = 2026-11-25` (18-20). The 1246 file carries that capture's tag.
- **Inputs that may have shaped recovery, not established for these files:**
  - `pair_segments.py` starts by default from LM keys in `reference/sidechannel_text_2026-11-25.txt` (`KCBS_SC_LMKEYS`, lines 4 and 21). That is the `sidechannel_text_*` family excluded below because its provenance is not established.
  - `pair_crcfix2.py` trains its language model on CRC-verified segments of an environment-chosen list of earlier `*_crc.txt` files (`KCBS_SC_CORPUS`, 26-29).
  - `pair_records.py` can take earlier `*_crc.txt` or `items_*.json` files as seeds (`KCBS_SC_SEEDS`, 58-63).
  - **A hard-coded March input.** `pair_crcfix2.py` weights an audio model "(model trained on March programme)" (line 24). `pair_text_lm.py`'s `AudioCheck` (lines 109-111) trains that model on a March 3205 dump named in the code. Those line numbers come from the round-2 check (section 12.2); the lines were not reopened for this protocol, and the dump was never opened, listed or hashed. So a model trained on March audio may have helped decide which DEV records were recovered.

  The environment used to build either items file, the merged 1246 file in particular, is not recorded.
- **What reaches the tool.** The tool reads only rows with `ok` (`recover_carousel_keys.py:204`). Rows without `ok` are never read, and their content is not established. An `ok` row is a record whose CRC-16 verifies against the DEV capture's own ciphertext under the recovered key.
  - **Which records.** The models, LM keys and seeds listed above shaped *which* DEV records were recovered. Among them are a March-trained model (the audio check) and possibly a March-text-trained one: `pair_crcfix2.py`'s LM, whose training files are not recorded and may have held March text.
  - **What they say.** An accepted record's content is what the DEV broadcast said, up to CRC-16 collisions that also pass the structure and text checks. Such collisions are possible under a CRC search: the project has found one, in a supplied DEV key (section 9). Through such a collision an accepted record could carry text a model proposed, March text included, in place of the broadcast's.
  - **So** TEST, transfer or March text can reach the tool only through such a collision. B0 claims no more than that, and the two files were not opened to check it. If a DEV broadcast carried the same text as a later TEST broadcast, that overlap is a property of the broadcasts, not a leak from a TEST file. B0 scores only the two DEV captures, so such text could at most help or hinder v1 on DEV; B0 produces no TEST result.
- Both file names pass the tool's hard-coded exclusion list. The tool's test `test_default_corpus_is_the_two_dev_item_files` (`scripts/test_recover_carousel_keys.py:554-562`) asserts that its default glob resolves to exactly these two files once exclusions are applied.

**Run-time checks.** Before the tool reads either file, the driver checks:
- it is tracked and unmodified against HEAD;
- both HEAD's blob and the working file's blob equal the pin.

The driver then records its sha256 and its `tag` field. The tag is compared with the tag in the file name **descriptively** (`tag_matches_name`): the blob pin already fixes the content 996bbe4 used, so a tag mismatch does not halt the run.

**Excluded, with the reason** (the tool's `EXCLUDED_SOURCES` and the project hygiene rules):
- every `items_*` / `titles_*` / text file of the sealed TEST captures nov25-2242, nov26-0500, nov26-0642 and nov26-1008;
- `titles_2026-11-25.json`, whose openings were solved jointly with nov25-2242;
- `bulletin_2026-11-25_all.txt`, merged over all 2026-11-25 captures including nov25-2242;
- `KCBS2_text_*`, final plaintext assembled across captures;
- the `sidechannel_text_*` LM-key files, whose provenance is not established;
- anything from the March transfer captures, as a corpus source. A March-trained or March-text-trained model may have shaped which DEV records the two files hold (above). Accepted content is what the DEV broadcast said, up to CRC-16 collisions that also pass the structure and text checks, so March text can reach the tool at most through such a collision (the tool reads only `ok` rows);
- the live sources (member 3205, Edogawa late-payload or swb-gsc);
- the prospective sessions M and E (`work/acquire`).

Syn-dev and syn-test sources are synthetic audio and carry no text, so none can enter.

**Two readings of "leave-one-capture-out".** 996bbe4's commit message is the only receipt for 623/623 and 365/365. It does not list the corpus.
- **I1 (binding, the receipt's procedure).** Each capture is run with the other capture's items file only: 3205 with the 1246 file, 6140 with the 2026-11-25 file. The tool's own test shows that this is what "leave-one-capture-out" means: `resolve_corpus(extra_excludes=['*items_2026-11-25.json'])` leaves only the 1246 file (`test_recover_carousel_keys.py:561-562`). I1 is also the analogue of the session-M use, where the corpus held DEV text and none of the target's own text.
- **I2 (limited).** Both files: the tool's default corpus, listed explicitly. For DEV this puts the target's own decoded text, decoded with the DEV labels, into the corpus. A reproduction under I2 alone is the distinct status `REPRODUCED_I2_ONLY`, a FAIL_REPRO with its own consequence (sections 5.2 and 5.5). Otherwise I2 is reported descriptively.

### 2.3 Labels (truth)

Keys are used only as labels, to score recovered keys and to build the planted edits. They are **never** passed to the tool: no `--seeds`, and `load_seeds` is never called. A seeded arm is not part of B0 (section 7, departure 1).

**Order of checks for each key file.**
1. Its sha256, before it is opened.
2. Its `counters` member alone, against the sealed TEST counter window 43,730,000–43,772,000. Any row inside the window raises `SealedWindowHalt` before any key byte is read: the outcome HALT_SEALED_WINDOW (section 5.1). The memo warns that `keys_2026-11-25.npz` might hold nov25-2242 rows.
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

The other in-capture rows (dropped, or partly supported) are kept as a *reference*. They are compared descriptively with any recovered key on those groups and never scored. The content hash of L and of the candidate set is recorded (`labels_sha256`, `candidates_sha256`).

**The held-out half (registered check of the label set).**
- **Definition.** The groups that the tool's `holdout_split` would hold out at fraction 0.5 and salt `carousel-holdout` (the tool's default), had L been passed as seeds. Like the tool, it is restricted to groups with a received data unit. The same half is also computed for the candidate set.
- **Registered reading.** The receipt does not name the label set it scored against. If |held-out half of L| equals the receipt's seeded-holdout denominators (553 for 3205, 294 for 6140), that confirms the receipt used L. A mismatch is reported as a label-set difference, with the candidate set's half size beside it. v1's seedless recovery on the half is reported.

### 2.4 Suspect groups

`examples/nov30/a3h/tcx20/results/wrong_key_check.json` (sha256 `67f0a61c…b7a7`) lists 11 DEV groups whose role-0 frames fail the exact TCX20 or HQ gates under their label key, so their labels are suspect (10 in 3205, for example 43679637 with 15 of 15 TCX20 frames failing; 1 in 6140).
- **Arm R.** They stay in L. A disagreement on one still counts as a wrong key and stops track B, as the memo requires. It is flagged `suspect` and diagnosed by the registered procedure in section 5.7.
- **Arms E and S.** They are removed from the label set before construction, so suspect plaintext is never moved.

### 2.5 Hygiene

- **Files.** All files are named explicitly; nothing under `contrib/` or `examples/` is globbed or walked.
- **Flags.** `--allow-sealed-input` is never passed. The driver refuses any command line containing it or any other flag in `FORBIDDEN_FLAGS`.
- **The tool's guards stay active.** Its path guard checks every `--data-units` path; its sealed-counter check covers every data unit.
- **Tool inputs.** Planted-edit files are written under `examples/dec01/b0-carousel/work/run/` (gitignored), with names built from `f25`/`f50`/`f75` tags. The test suite checks that these names, and the resume names (`work/run/resume-<n>/edits/`, `results/resume/<n>/runs/`), pass the tool's path guard.
- **Untouched data.** No sealed data, session-M/E data, TEST or transfer file is read.

## 3. Run order, the reproduction arm, failures and resume

### 3.1 Order (`scripts/run_b0.py --registered`)

Each step refuses on failure before the next reads anything.

0. **E1 guard.** E1 has finished, checked two ways:
   - **No E1 process.** No running python process (argv[0] basename `python`, `python3` or `python3.N`, the rule of a3s-fill's gate) has an argument whose basename is `e1_adapter.py`. This process and its ancestors are excluded. If `/proc` cannot be read, or does not list this process (a `/proc` of another PID namespace), the guard refuses.
   - **E1's completion receipt exists.** `examples/dec01/a3t-v2-e1/results/dev_summary.json` must exist as a regular file. The driver checks existence only and never opens or hashes it. If the receipt is absent, or its existence cannot be checked, the guard refuses.

   `--allow-beside-e1` bypasses both checks. The start record keeps the E1 pids found and the receipt's status, and the flag is a departure needing the owner's explicit OK (section 7, departure 11).
1. **Preflight.**
   - `protocol.md` and `MANIFEST.sha256` are committed and unmodified.
   - Every manifest entry matches (`scripts/preflight.py`): this folder's scripts and tests (including `tests/probe_predict.py`); the four frozen scripts and the tool's two test fixtures; split.json; the suspect receipt; Python and numpy versions.
   - The four frozen scripts equal their commits' blobs:

     | script | commit | blob |
     |---|---|---|
     | `recover_carousel_keys.py` | 996bbe4 | `eb5e60d4…` |
     | `parse_text_records.py` | 996bbe4 | `9a8a451c…` |
     | `tail_fill_audit.py` | 996bbe4 | `c3d63a41…` |
     | `salvage_msc_packets.py` | 9ad95df (the benchmark's `git_head`; same blob at 996bbe4) | `2033fc98…` |

   - split.json has its registered sha256.
   - A fresh start needs no earlier `results/` records or `work/run/` folder. A resume needs them (section 3.5).
   - `results/b0_run.json` is written at once, so every start is logged.
2. **Inputs.** Dumps (names, sizes, sha256) and the key-file registration against split.json; the corpus pins (section 2.2); the suspect receipt.
3. **Salvage** (section 3.2) and the benchmark group check.
4. **Labels** (section 2.3).
5. **Edit setup and predictions.** For both captures: P0, the edit points and the mechanical prediction of all 48 cells (section 4.6), written to `results/b0_run.json` **before any tool run**.
6. **The planned runs, in plan order:** arm R for both captures, then per capture the labelled-only null, the split-arm pre part, and per (f, op, k) the edited capture, its matched null and, at f = 0.5, their parts from the edit point. `run_b0.py --plan` prints the plan; the records follow it exactly.

### 3.2 Salvage

For each capture:
```
python3 scripts/salvage_msc_packets.py <dumps in split.json order> --out work/run/salvage/<3205|6140> --transport-only --save-packets
```
This is the call `build_mask_benchmark.assemble_capture` made (`transport_only=True, save_packets=True`). `--save-packets` adds `packets.npz`, which defines the benchmark groups. `data_units.npz` is identical with or without it. A salvage run that fails or takes longer than 600 s halts the run. The array-content sha256 of `data_units.npz` and `packets.npz` is recorded; npz files carry write times, so contents rather than file hashes are compared on a resume.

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

Each R run is scored against L (binding) and, descriptively, against the candidate set (L plus the dropped fully supported rows), with the held-out half of each.

### 3.4 Failed tool runs

- A tool run fails when it exits non-zero, times out (600 s) or leaves no `report.json` / `keys.npz`.
- **A failed run is retried once at once**, with the same input and command. The failed attempt's output folder is kept as `results/runs/<id>.failed-<n>`, and its logs as `logs/<id>[.attempt2].std{out,err}.txt`.
- If the retry succeeds, the run counts normally. It is listed under `retried_runs`.
- If it fails again, the record carries `failed_reproducibly` and the failure kind (`exit`, `timeout`, `signal`, `no_report`), and the driver goes on. Section 5 says how such a run counts.
- **Environment halts (resumable).** There are two kinds.
  - **Failure streak (`run_b0.next_streak`).** The driver halts when three runs that failed reproducibly in an unbroken row have **pairwise distinct inputs**. Two runs have distinct inputs when both of these differ:
    - the data-unit file the tool read (its path and its array content);
    - the cell or arm input. R1, R1b and R2 of a capture share one arm input, the capture's salvaged data units. N and S-pre each have their own. E, M, SE and SM share their cell's.

    A completed run ends the streak. A not-built record neither counts nor ends it. A run that fails reproducibly on an input it shares with a run already counted in the streak, or with an input named in an earlier streak halt, is recorded and the driver goes on, without counting it. So a deterministic failure on one input never halts: R1, R1b and R2 of one capture failing, or E, M, SE and SM of one cell failing, are recorded as failed reproducibly, and B0 reaches its registered outcome (section 5.2: FAIL_REPRO, or a NOT_EVALUABLE cell or split row). Three failures in a row on distinct inputs look environmental, so they halt.
  - **Disk.** Less than 200 MiB of free disk before a run halts.

  The driver records the halt in `b0_run.json` and stops. A streak halt records the counted runs and their inputs (`failed_streak`, `streak_inputs`); a disk halt records the free bytes and the next run. The operator looks for the cause, notes it in `addenda.md` and resumes (section 3.5). The operator does not have to find a cause. The resume reruns the halted runs. If they fail again, they stay failed reproducibly, and inputs named in an earlier halt never count again, so a resume cannot halt again on the same input. Every streak halt names at least three inputs that no earlier halt named. With 54 distinct inputs in the plan (2 R, 2 N, 2 S-pre, 48 cells), there can be at most 18 streak halts, and a resume cannot loop.

### 3.5 Resume after an interruption

A container restart kills the driver. This container restarted twice within about 30 min during E1. The registered run is therefore resumable, following E1's pattern:
```
PYTHONDONTWRITEBYTECODE=1 nice -n 10 python3 examples/dec01/b0-carousel/scripts/run_b0.py --registered --resume
```
A resume repeats steps 0–5 and then:
1. **Refusals.** It refuses if:
   - `b0_run.json` or `b0_plan.json` is missing;
   - a HALT_SEALED_WINDOW was recorded;
   - the plan differs from the first start's;
   - `MANIFEST.sha256` differs from the first start's;
   - the first start stopped before all labels were recorded (then nothing was run: move `results/` and `work/run/` aside and start afresh).
2. **Inputs and labels.** The inputs must equal the first start's records. Salvage outputs are reused when their array content equals the recorded content. Otherwise salvage reruns and must give the same content. The label hash, P0, the edit points and every prediction must equal the first start's.
3. **Records.** It keeps the longest prefix of the plan whose records are valid. A valid record is one of these:
   - not built;
   - failed reproducibly;
   - a run whose `keys.npz` and `report.json` exist and carry the record's content hash.

   A partly written last line ends the prefix. Failed-reproducibly records at the end of the prefix are dropped and rerun, because they immediately preceded the interruption and may be its symptom. After a streak halt these are normally the halted runs. The failure streak is rebuilt from the kept records by the rule of section 3.4, and inputs named in any earlier streak halt never count. So a rerun that fails again is kept as failed reproducibly and the driver goes on. A resume cannot halt again on the same input, and a deterministic failure ends in its registered outcome, not in repeated halts.
4. **Cleanup.** It deletes the run folders of planned runs without a kept record (a partial last run).
5. **Determinism check.** It repeats the last kept completed run into `results/resume/<n>/runs/`, rebuilding its input. The keys' content hash and the input's array-content hash must be identical. If they differ, the resume is refused: no verdict, and the user decides.
6. **Rewrite and continue.** It rewrites `b0_records.jsonl` with the kept records, keeping the old file as `results/resume/<n>/b0_records.before.jsonl`, and continues in plan order.

Every start and resume is logged in `b0_run.json` (`starts`: time, mode, E1 check, preflight, records kept and dropped, folders removed, determinism check). There is no limit on resumes after interruptions. A resume never changes the protocol, the code or the inputs.

### 3.6 Scoring a run

A recovered key on a counter in the truth set is **correct** if all 16 bytes equal the truth, and **wrong** otherwise. Keys on counters outside the truth set are counted as `outside` and never scored. For arm R:
- **overlap** is the number of recovered keys on labelled groups;
- **agree** is the number that are correct.

Disagreements with dropped rows in the descriptive candidate-set score are not wrong keys.

## 4. Planted-edit arm E and oracle-split arm S

### 4.1 The labelled-only null and P0

**The null capture.** For each capture, the labelled-only null keeps every received tick of a labelled, non-suspect group, unchanged; unlabelled groups are missing. It runs through the tool as `N-<cap>` with the I1 corpus. The N run is descriptive: it reports v1's period and keys on the null and enters no class.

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
- **Inserted fill.** Inserted blocks are fill, the carousel's own mandatory separator. Their true key is the group's key, so they cannot make a fill proposal wrong. They also give *correct* fill proposals, which real inserted content would not.
- **Old text after the edit.** Post-edit content is old text that the I1 corpus covers, whereas a real edit brings new text. Phrase proposals are easier after a planted edit than after a real one.
- **Only labelled groups.** Only fill-crib-labelled groups are present, so the edited capture is sparser than a broadcast but its present groups are the well-behaved ones.

These points make planted edits easier on recall than real edits. They act alike on an edited capture and on its matched null, so they barely move the matched ratios. They do mean that a HANDLED cell is weaker evidence about real edits than a FAILED cell. The safety reading (Q2a) is unaffected: every present key is a label key.

### 4.3 Cells and matched nulls

A cell is (capture, f, op ∈ {del, ins}, k ∈ {1, 2, 3, 5}): 2 × 3 × 2 × 4 = 48 cells.
- **Edited capture** `E-<cap>-<op>-k<k>-<f>`: the construction in section 4.2.
- **Matched null** `M-…`: the same present ticks, with s(t) = t, so it differs from the edited capture only by the edit.

Both are run with the I1 corpus and scored against their own label keys.

A delete cell is built only if P0 exists and P0 − k ≥ 60; an insert cell only if P0 exists. Otherwise the cell is recorded as `not_built` and counts as not evaluable.

### 4.4 Sides and the construction check

**Sides.** A group is:
- **pre** if 3c + 2 < E;
- **post** if 3c ≥ E;
- **straddle** otherwise.

Straddle groups are reported but not classified.

**Construction check** (`b0lib.construction_check`). It counts pairs of identical non-fill, non-zero plaintext blocks at ticks a < b with **b ≥ E**, at distances within P0 ± 10. The earlier copy may lie before E, so the last pre-edit pass pairs with the first post-edit pass at the planted period even when the post-edit region is about one pass long. The check passes when both of these hold:
- the most common such distance (ties: the smaller) is the planted period P0 ∓ k;
- the strongest distance near P0/2 and near P0/3 (± 10) stays below 0.2 of the count at the planted period. This catches a P0 that is a multiple of the true period, which the window around P0 alone cannot see.

If no pair falls in the window, the status is `not_applicable`. A `failed` check makes the cell not evaluable.

**Recorded per run:**
- the tool's chosen period, whether it was confirmed, and its recurring count;
- its P±1..3 control counts;
- the session-M signature: no confirmed period, with the best control ≥ half the recurring count at P;
- which period it chose relative to P0 and the planted period, and the control count at the planted period when that lies within ±3;
- XOR-link blocking;
- keys by provenance;
- pre and post passes;
- the cell's registered prediction (section 4.6).

### 4.5 Arm S (oracle split, descriptive)

At f = 0.50 only:
- **`S-pre-<cap>-f50`**: the ticks of the labelled-only null before E, run once per capture. It equals the part of every edited capture and every matched null before E.
- **`SE-<cap>-<op>-k<k>-f50`**: the ticks of each edited capture from E on.
- **`SM-…`**: the ticks of its matched null from E on.

Each is run with the I1 corpus and scored against its labels.

### 4.6 Mechanical prediction and the decisive set (`b0lib.predict_cell`)

For every cell, the driver computes the prediction from the cell's present ticks alone and records it before any tool run (step 5 of section 3.1). It restates v1's period rule (`MIN_CONFIRM_RECORDS = 4`, `CONTROL_OFFSETS = ±1..3`; the test suite checks both against the frozen tool):

- **s_old**: pre-edit ticks with a same-content copy among the pre-edit ticks at P0 (gate-A recurrence at P0).
- **s_new**: ticks with a copy at the planted period P1 among the post-edit content ticks and the last pre-edit pass. The last pre-edit pass reappears in the first post-edit pass exactly P1 later.
- **The period v1 picks.** The larger score wins (ties: the smaller period, as the tool). If the two scores are within 15% of each other, either may be picked.
- **Confirmation.** If |P1 − P0| ≤ 3, the other period is one of the winner's controls. The picked period is then predicted confirmed if s_win / s_lose ≥ 3.0, not confirmed if ≤ 1.6, and uncertain in between. (The tool's rule is "> 2". The tick-based ratio is a proxy for its record counts, off by up to about 1.4× in the synthetic check.) For k = 5 the winner is confirmed, given at least 4 recurring ticks.
- **Keys per side.**
  - A confirmed P0 serves the pre-edit side only.
  - A confirmed P1 serves the post-edit side and the last pre-edit pass. That is about 1/pre_passes of the pre-edit side: the *mechanical pre ratio*, reported for every cell.
  - An unconfirmed period gives no key: FAILED, with the session-M signature when the other period is a control.

  Side ratios are taken against the matched null's recurring share on that side.
- **Class.** HANDLED / ONE_SIDED / FAILED at the 0.5 ratio. A side ratio within 0.4–0.6 may fall either way. All scenarios the margins leave open are enumerated, and the predicted class is UNCERTAIN unless they agree.

**The decisive set.** A cell is *decisive* when it has at least two passes of present data on each side: pre_passes = (E − first present tick)/P0 ≥ 2, post_passes = (last present tick − E + 1)/P1 ≥ 2, and at least half of each side's ticks have a copy on their own side. In decisive cells v1's design keeps at most about 1/pre_passes ≤ 0.5 of the losing side, and for k ≤ 3 it is predicted to confirm nothing. The binding planted-edit verdict (section 5.4) is taken over the decisive set.

**Illustrative predictions.** P0 and the counter spans of the DEV captures are unknown at design time. The tool's docstring cites periods of 969 and 700. Assuming every tick is present and the counter span is 3 × the benchmark groups, the predictions are as follows (`*` = session-M signature; `?` = UNCERTAIN):

| capture (assumed P0) | f | pre / post passes | decisive | del k = 1 2 3 5 | ins k = 1 2 3 5 |
|---|---|---|---|---|---|
| 6140 (969) | 0.25 | 0.52 / 1.57 | no | H H H H | H H H H |
| 6140 (969) | 0.5 | 1.05 / 1.04 | no | H H H H | H H H H |
| 6140 (969) | 0.75 | 1.57 / 0.52 | no | F* F* F* O | F* F* F* O |
| 6140 (700) | 0.25 | 0.72 / 2.16 | no | H H H H | H H H H |
| 6140 (700) | 0.5 | 1.45 / 1.44 | no | ? ? ? H | ? ? ? H |
| 6140 (700) | 0.75 | 2.17 / 0.72 | no | F* F* F* O | F* F* F* O |
| 3205 (969) | 0.25 | 1.05 / 3.13 | no | H H H H | H H H H |
| 3205 (969) | 0.5 | 2.10 / 2.09 | **yes** | F* F* F* ? | F* F* F* ? |
| 3205 (969) | 0.75 | 3.15 / 1.04 | no | F* F* F* O | F* F* F* O |
| 3205 (700) | 0.25 | 1.45 / 4.32 | no | H H H H | H H H H |
| 3205 (700) | 0.5 | 2.90 / 2.88 | **yes** | F* F* F* O | F* F* F* O |
| 3205 (700) | 0.75 | 4.35 / 1.44 | no | ? ? ? O | ? ? ? O |

So, on these assumptions:
- the decisive set is the eight 3205 cells at f = 0.5;
- those cells are predicted FAILED with the signature (k ≤ 3) or ONE_SIDED / UNCERTAIN (k = 5);
- the expected planted-edit verdict is EDIT_NOT_HANDLED with the signature REPRODUCED.

The binding predictions are the ones the driver records from the real present ticks. Gaps in reception, the 85% label coverage and the real P0 change them.

**Calibration (synthetic, section 8; `tests/probe_predict.py`).** 21 synthetic cells were run through the frozen tool at 4.2, 2.9 and 2.1 passes. 13 predictions were definite, and all 13 agreed with the observed class and signature; the other 8 were UNCERTAIN. Those same cells set the upper confirmation bound: at the first setting, 2.5, one of 14 definite predictions was wrong (2.9 passes, del k = 1, f = 0.5: predicted ratio 2.56, tool 49 against 26, not confirmed). Prediction agreement on DEV is descriptive.

### 4.7 Size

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

Any refusal in steps 0–5 of section 3.1 ends the run with no verdict and no tool output. The causes are:
- E1 not finished, without `--allow-beside-e1`: an E1 process running, E1's completion receipt absent, or either check impossible;
- a hash, size, blob or registration mismatch (the corpus tag is descriptive and never halts);
- a salvage failure;
- a group, candidate, label or dropped-counter count that differs from split.json.

The operator reports the message to the user. Apart from the E1 guard, a retry needs a dated addendum explaining the cause, since it means a registered assumption about the inputs was wrong.

**HALT_SEALED_WINDOW (explicit outcome).** If a key file, for example `keys_2026-11-25.npz`, has any row in the sealed TEST counter window, the driver stops before reading any of its key bytes. It records the halt in `results/b0_run.json` (`halts`: kind, capture, file, number of rows in the window), and the summarizer reports the overall outcome HALT_SEALED_WINDOW. B0 then stops:
- no verdict, and nothing is run;
- the halt is final: a resume is refused, and B0 is not retried with that file;
- track B is told that B0 cannot run on the registered labels;
- the memo's session-M thresholds and the v2 decision are unchanged;
- the user decides how to proceed. One possibility is a key file cut to the DEV counters by someone with the owner's OK, under a new registration.

### 5.2 Overall verdict (`summarize_b0.py`)

The rules are checked in this order, and the first that holds applies:

1. **HALT_SEALED_WINDOW.** Section 5.1.
2. **STOP.** Any run of any arm (R, null, E, M, S) has a wrong key against its truth set. This holds even if every wrong key lies on a suspect group (diagnosis: section 5.7).
3. **INCOMPLETE.** Any of these:
   - a planned run has no record, or a record is duplicated;
   - a failed run lacks the registered retry (section 3.4);
   - a report shows seeds or a `holdout` block. That is a configuration error: the run was not seedless.
4. **FAIL_REPRO.** Any of these:
   - R1 or R1b failed reproducibly: a tool error on DEV input;
   - the reproduction status is not `REPRODUCED_I1`;
   - R1 and R1b give different keys (content sha256).

   The reproduction status is one of:
   - `REPRODUCED_I1`: for both captures under I1, 0 wrong and agree = overlap = 623 (3205) and 365 (6140) exactly, with no rescue by capture order;
   - `REPRODUCED_I2_ONLY`: only I2 meets that;
   - `NOT_REPRODUCED`: neither does.
5. **PASS.** Otherwise.

**Failed reproducibly, by arm.** Such a run carries no key, so how it counts cannot depend on the result.
- R1 or R1b: FAIL_REPRO.
- R2: reported; I2 is then not assessed.
- N: reported; N enters no class.
- E or M: that cell is NOT_EVALUABLE, with the reason.
- S-pre, SE or SM: the split rows that need it are NOT_EVALUABLE.

The failure is described in `addenda.md`. These outcomes are reachable for a deterministic failure, including one that hits adjacent runs on one input, because the failure-streak halt counts only runs on distinct inputs and never counts an input twice (section 3.4).

**PASS implies:**
- 0 wrong keys in every run that completed;
- the frozen v1 reproduces 623/623 and 365/365 seedless under I1, and R1 equals R1b.

In a seedless run every labelled group is held out. PASS certifies the seedless path only (section 1); the memo's "recovers held-out seeds with 0 wrong" for the seeded path is left to the session-M run's own check.

**Registered diagnosis fields for a FAIL_REPRO** (in the summary, per capture under I1). They let a FAIL_REPRO be diagnosed without an amendment:
- the label set: `L_confirmed` when |held-out half| = 553 / 294; `label_set_difference` otherwise; `label_set_difference_candidates_half_matches` when the candidate set's half has the receipt's size;
- the count: `exact`, `candidate_set_count_matches` (the receipt may have scored the candidate set), `higher_zero_wrong` or `lower_zero_wrong`.

A count that is higher than the receipt's, with 0 wrong keys, is still FAIL_REPRO. The diagnosis then says so, and a B0.1 may register the corrected reading.

### 5.3 Cell classes

| class | condition |
|---|---|
| WRONG | the edited capture or its matched null has a wrong key |
| NOT_EVALUABLE | the cell was not built; or the construction check failed; or a run of the cell failed reproducibly; or the matched null has fewer than 10 correct keys on the pre or on the post side |
| HANDLED | the edited capture has at least 0.5 × the matched null's correct keys on **both** sides |
| ONE_SIDED | the same holds on exactly one side |
| FAILED | it holds on neither side |

Each evaluable cell also reports `beyond_design`: both side ratios ≥ 0.75. It reports its predicted class and whether it agrees, and its pre ratio against the mechanical pre ratio (`ratio_pre_minus_mechanical`). For k = 5 that comparison, not the flat 0.5, is the reading of the pre side.

### 5.4 Planted-edit verdict

| verdict | condition |
|---|---|
| EDIT_NONE | no planted-edit run took place (HALT_SEALED_WINDOW) |
| EDIT_WRONG | any WRONG cell, or a wrong key in N or S |
| EDIT_INCOMPLETE | any E, M, N or S record missing, or failed without the registered retry |
| EDIT_NOT_EVALUABLE | fewer than 4 evaluable **decisive** cells |
| EDIT_HANDLED | every evaluable decisive cell is `beyond_design` (both side ratios ≥ 0.75) |
| EDIT_NOT_HANDLED | otherwise |

**Session-M signature status**, over the evaluable decisive cells with k ≤ 3:

| status | condition |
|---|---|
| REPRODUCED | at least half of them show the signature |
| PARTIAL | some do, but fewer than half |
| ABSENT | none does |
| NOT_TESTABLE | there are none |

The edit verdict binds the v2 decision only when the overall verdict is PASS. The summary also lists every cell with the signature and the agreement of the predictions.

### 5.5 Consequences

The session-M rebuild needs the user's go-ahead (network access, the multi-GB IQ restore from `data-nov29-prospective-iq`, a Dream build, re-demodulation). It is **not** part of B0, and B0 never schedules it. The memo's session-M GO / PARTIAL / KILL thresholds (memo 4(3)) are unchanged by B0.

| overall | edit | consequence |
|---|---|---|
| HALT_SEALED_WINDOW | EDIT_NONE | Section 5.1. B0 stops with no verdict; final; the user decides. |
| STOP | any | **Track B stops.** No session-M rebuild with v1, no new v1 labels, no v2 written on this evidence. The user is told that the class-B sets v1 produced (`pro-M-B`, `pro-E-B`) need an audit caveat before any further use. Each wrong key is diagnosed afterwards in `addenda.md` (section 5.7). A diagnosis may motivate a new registration (v1.1 or B0.1) but never reverses the stop. |
| INCOMPLETE | any | No verdict. After an interruption, resume (section 3.5). Otherwise fix the environment only, never the tool, the protocol or the inputs. Record the cause in `addenda.md`, move `results/` and `work/run/` aside as `attempt-<n>`, and repeat the whole registered run once. A second INCOMPLETE ends B0 without a verdict, and the user decides. |
| FAIL_REPRO | any (descriptive) | v1 is not certified in this environment. The session-M rebuild with v1 is not proposed until an unregistered diagnosis explains the difference, starting from the registered diagnosis fields (salvage outputs, versions, label set, corpus reading), and a B0.1 is registered and passes. With `REPRODUCED_I2_ONLY` the receipt's numbers came from a corpus holding the target's own text. That is a receipt-description mismatch: it certifies v1 seedless only under an own-text corpus, which does not match session M, and B0.1 must say which reading it registers. The v2 decision is deferred to B0.1. |
| PASS | EDIT_HANDLED | **Skip v2.** In every evaluable decisive cell v1 kept at least 0.75 of the matched null's keys on both sides, which its single-period design does not predict. The period-change explanation of the Edogawa 6140 shortfall loses support. v1 may be used for the memo's per-segment session-M run once the user approves the rebuild. If that run still confirms no period, v2 is not written: take the memo's KILL route (template and CRC-constrained record search) and look for another cause, such as stream quality or too few records per pass. Before projecting B's gain, read the per-stream denominators from the session-M seal manifests (with the user's OK). |
| PASS | EDIT_NOT_HANDLED, signature REPRODUCED or PARTIAL | **v2 is not skipped; B0 leaves the memo's default unchanged.** The period-change explanation gains direct support on DEV, at DEV pass counts: v1 fails on a planted period change with the signature seen in session M. This makes it a sufficient mechanism, not proof that it happened in session M. B0 was seedless and session M was seeded, so the signature's reproduction does not depend on seeds, but the seeded path was not exercised. The memo's order stands: the per-segment v1 run on session M first (user's OK); if no segment confirms a period, write the one minimal v2 (per-window confirmation stricter than 4 records, consistency between adjacent windows, no XOR-links across an edit) and run it once. B0's planted edits are then v2's development data and cannot be its test. v2 needs freshly registered planted edits (new edit points) and session E. |
| PASS | EDIT_NOT_HANDLED, signature ABSENT or NOT_TESTABLE | **v2 is not skipped.** v1 fails differently from session M, so the period-change explanation is neither supported nor refuted. The same order applies, and v2's design must also address the failure mode observed here (reported per cell). |
| PASS | EDIT_NOT_EVALUABLE | The planted-edit question stays open and B0 leaves the memo's default (v2 not skipped) unchanged. The v2 decision is left to the session-M per-segment run, as in memo 4(3). |

### 5.6 Arm S (descriptive)

**Per (capture, op, k) at f = 0.5**, against the unsegmented matched null's correct keys on each side:
- **SPLIT_HANDLED:** S-pre has at least 0.5 × the matched null's pre-side correct keys, and SE at least 0.5 × its post-side correct keys;
- **SPLIT_ONE_SIDED:** exactly one of these holds;
- **SPLIT_FAILED:** neither holds.

A split row whose runs failed reproducibly is NOT_EVALUABLE. The SM counts give the cost of segmentation itself. A wrong key in any S run makes the overall verdict STOP. Otherwise arm S changes no verdict.

It may be cited as follows:
- **With SPLIT_HANDLED, alongside EDIT_NOT_HANDLED:** evidence that per-segment runs work when a segment does not straddle an edit.
- **With SPLIT_FAILED, alongside a confirmed null:** evidence that half a capture, about two passes, is too short for v1 to confirm a period. This bounds the segment length for the session-M per-segment run.

### 5.7 Diagnosing a wrong key (after a STOP; never reverses it)

For each wrong key, `addenda.md` reports:
1. The run, the counter, the provenance (fill, opening, phrase, xorlink), the `suspect` flag, and which bytes differ: ks[0..10], the role-0 mask bytes, against ks[11..15], the role-1 bytes j = 0..4.
2. **For a suspect group:** the role-0 gate evidence for both keys. That is the same exact TCX20-gate and HQ-gate check on the group's role-0 frames that produced `wrong_key_check.json`, run under the label key and under v1's key.
   - **The pinned check.** `examples/nov30/a3h/tcx20/scripts/wrong_key_check.py`, git blob `f57faccb4a01df563d31f88c3b03ce7a4d981d6a`. It was committed together with the receipt in `61704de`. The a3h README (`examples/nov30/a3h/tcx20/README.md:228`) runs the same blob from `work/a3h/tcx20/scripts/`.
   - **What it imports.** The tracked `examples/nov30/a3h/tcx20/scripts/common.py` (blob `c8aa58ce9f21aff22581e52e66252b043d072a5f`), and two untracked inputs:
     - the HQ gate module `work/handoff-check/synthetic/common.py`, pinned here by its git blob `ee87767945e9dd1269d02d26fe43d239807e2c5c` (`git hash-object`, 2026-12-01);
     - the HQ termination binary, whose sha256 the receipt records (`hq_term_binary_sha256`, `1a7563c8…0864`).
   - **How it is run.** The script scores label keys only, in a single `main()`. The diagnosis therefore runs a copy that substitutes v1's key for the group and leaves the gate code unchanged. The addendum gives that copy's diff against the pinned blob.
   - **Unchanged inputs.** The addendum must show both untracked inputs unchanged: the module's `git hash-object` equal to the pin above, and the binary's sha256 equal to the receipt's. If either differs, the addendum says so, and every classification it makes is `unresolved`. It also checks that the copy's label-key rows for the group equal the receipt's.
   - **What it reads.** A DEV capture, the TCX20 probe and the HQ gate in `work/`, nothing beyond what the receipt used.
3. **A classification**, with the evidence table:
   - `label_error_likely`: v1's key passes the gates on frames where the label key fails, and fails on none where the label key passes;
   - `tool_error_likely`: the reverse;
   - `unresolved`: anything else, including groups with no gate-eligible frame and any diagnosis whose untracked inputs differ from their pins.

   For a non-suspect group, step 2 is run as well, and the classification is reported the same way.
4. The summary's `wrong_keys_on_suspect_groups` and `wrong_key_count`.

The STOP and its consequences stand whatever the classification. A `label_error_likely` result on every wrong key may motivate a B0.1 with corrected labels, registered afresh.

## 6. Reported quantities

`results/b0_summary.json` and the printed table report all of the following. The raw per-run records are in `results/b0_records.jsonl`, and the tool outputs in `results/runs/<id>/`.

**Inputs and starts** (from `results/b0_run.json`):
- every start and resume (`starts`), with the E1 check (E1 pids and the completion receipt's status), the preflight, kept and dropped records, removed folders and the determinism check;
- halts (`halts`: kind, time and reason; a streak halt adds the counted runs and their inputs, a disk halt the next run);
- per capture:
  - salvage report counts and array-content hashes;
  - DU ticks, DU groups and benchmark groups;
  - counter range;
  - label counts: rows, rows outside the capture, candidates, dropped applied, labels, labels with a DU, labels with at least 2 phases;
  - label and candidate-set hashes, and both held-out half sizes;
- the corpus sha256 and tags (with `tag_matches_name`);
- the suspects;
- P0, the edit points and the 48 registered predictions (`edit_setup`).

**Arm R**, per capture and corpus reading:
- overlap, agree and wrong;
- keys, keys outside the labels, and keys by provenance;
- outside keys compared with the dropped or partial reference rows (descriptive);
- overlap and agreement against the candidate set (descriptive);
- the chosen period, whether it was confirmed, the recurring count and the controls;
- XOR-link blocking;
- whether the tool emitted a `holdout` block (it must not, since there are no seeds);
- the held-out half: its size against 553/294 (`size_matches`), and recovered, agree and wrong on it;
- determinism (R1 against R1b);
- the FAIL_REPRO reasons and diagnosis fields.

**Arm E:**
- per cell:
  - class, ratios and `beyond_design`;
  - correct keys per side (pre, straddle, post), edited against matched null;
  - the registered prediction (class, period, signature, decisive, pass counts, mechanical pre ratio) and whether it agrees;
  - the tool's period, confirmation, recurring count, best control and its offset;
  - the signature-M flag, the chosen-planted flag and the control at the planted period;
  - XOR-link blocking;
  - the construction status;
  - pre and post passes;
  - the null's period;
- the decisive cells, the number beyond design, and the signature status;
- tallies by capture, op, k and f;
- the evaluable count per k;
- the N runs.

**Arm S:** per cell, the class and the counts listed in section 5.6.

**Verdicts:** the overall verdict, the reproduction status and the edit verdict, with the consequence text and the seedless scope. Also:
- the lists of wrong keys (counter, provenance, bytes differing, suspect flag);
- missing runs, failed runs, runs failed twice and retried runs;
- departures needing the owner's OK.

## 7. Departures from the next-steps memo

1. **`--holdout 0.5` without seeds; seedless certification only.** The memo asks for "seedless, with `--holdout 0.5`". In the frozen tool, `--holdout` acts only on `--seeds`, so in a seedless run it is a no-op. It is passed as written, and the summarizer treats any run whose report shows seeds or a holdout block as a configuration error (INCOMPLETE). The memo's "recovers held-out seeds with 0 wrong" is read as "0 wrong keys with every labelled group held out", the seedless case. **This does not cover v1's seeded path**, which sessions M and E used (section 1). The receipt's seeded 50% holdout (423/553, 226/294) is **not** reproduced. In its place B0 reports the held-out half's size as a check of the label set (section 2.3) and the seedless recovery on it. **No seeded arm.** Loading key files as seeds needs the owner's OK. A possible future extension, with that OK and under its own registration: the driver writes a benchmark-labels npz holding only the checked L rows and passes it with `--seeds` and `--holdout 0.5`, so `load_seeds` never reads a contrib key file. That would reproduce 423/553 and 226/294.
2. **Key files as labels, never as seeds.** The memo's warning that `load_seeds` reads every row is handled in two ways:
   - B0 never calls `load_seeds`;
   - before any key byte is read, it refuses a key file with any row in the sealed TEST counter window: the explicit outcome HALT_SEALED_WINDOW (section 5.1).
3. **The corpus is an explicit list, read two ways.** I1 is binding and is the receipt's procedure. I2, the deployed default corpus, is run because the receipt does not state the corpus. A reproduction under I2 alone is FAIL_REPRO (`REPRODUCED_I2_ONLY`) with its own consequence.
4. **Planted-edit details the memo leaves open**, all fixed here:
   - the edit position rule: edits at the start of every pass after E;
   - inserted blocks are 0xBB fill;
   - three edit fractions;
   - a matched null per cell;
   - suspects excluded;
   - the side rule and the 0.5 class ratio;
   - the evaluability floor of 10 correct keys per side;
   - the construction check (section 4.4).
5. **Q2 is recast (design review, finding 1).** v1's single-period design predicts the planted-edit outcome, so B0 states the prediction per cell (section 4.6). Q2's binding content is (a) 0 wrong keys and (b) the decisive-set verdict and the signature status. The memo's "if v1 handles the planted edits … skip v2" is read over the decisive set (at least two passes per side, the regime of a long stream) with a 0.75 ratio on both sides, clear of the single-period ceiling of about 1/pre_passes ≤ 0.5. Cells with a short side are reported but do not bind, because the ceiling argument needs at least two passes on each side. A short pre-edit side is absorbed: v1 confirms the planted period and links the short pre side across the edit (HANDLED; also when both sides are short). A short post-edit side gives FAILED with the session-M signature or ONE_SIDED, and its keys are lost either way. v1 picks P0 from the longer pre side:
   - For k = 5, P0 is confirmed and serves the pre side only.
   - For k ≤ 3, the planted period is one of P0's controls. v1 confirms P0 (ONE_SIDED) only when P0's recurring count is more than twice the control's. Otherwise it confirms nothing (FAILED with the signature).

   The idealised table of section 4.6 predicts F\* for k ≤ 3 and O for k = 5 in every f = 0.75 cell with about one post-edit pass. In the synthetic check (section 8) every f = 0.75 cell was FAILED or ONE_SIDED: of five k ≤ 3 cells, two were FAILED with the signature and three were ONE_SIDED (those three predictions were UNCERTAIN), and all three k = 5 cells were ONE_SIDED. Neither kind binds.
6. **Added: arm S** (oracle split at the edit point), descriptive, for the session-M per-segment plan.
7. **Added: a PYTHONHASHSEED determinism check** (R1b).
8. **Salvage uses `--transport-only --save-packets`.** These are the benchmark's own settings, needed to rebuild the benchmark's group and label set. The memo names no flags.
9. **Labels are rebuilt from the key files.** split.json's `labelled` set is rebuilt from the registered key files, its dropped counters and the salvaged packets, with exact count checks. The benchmark's `work/benchmark/real/*.npz` files are not rebuilt in this checkout and are not used.
10. **Added: resume, retry and environment halts** (sections 3.4 and 3.5), because the container restarts.
11. **Scheduling.** B0 runs after E1 finishes, so the memo's cap of 3 concurrent workers holds. A start with `--allow-beside-e1` bypasses both E1 checks, so it could add a fourth worker beside E1's three or start before E1 has finished. **That is a departure needing the owner's explicit OK**, and the summarizer lists any such start under `departures_needing_owner_ok`. None is planned.

## 8. Code checks before registration

Every check ran on synthetic data or on code only, with `nice -n 19` and one process at a time while E1 ran. No DEV capture, key or corpus file was opened, stat'd or hashed.

- **The test suite: 55 tests, all passing, in about 25 s** (rerun after the round-3 changes, 2026-12-01; receipt in `results/codecheck_postreview.json`).
  ```
  TMPDIR=<scratch> PYTHONDONTWRITEBYTECODE=1 nice -n 19 python3 -m unittest examples/dec01/b0-carousel/tests/test_b0.py
  ```
  - **Source map (`source_of`).** It is the identity before E. Delete skips exactly k blocks per pass, giving period P0 − k. Insert adds exactly k fill slots per pass, using every source once and in order, giving period P0 + k. Bad arguments raise.
  - **Cell builder on synthetic byte arrays.**
    - Edited ticks are re-encrypted with their own group's key and carry the planted period. The matched null equals the original.
    - Absent ticks are absent only for the stated reasons, and `cell_ticks` equals the builder's present ticks.
    - Written files load in the frozen tool's loader, and a corrupted CRC is refused.
  - **Construction check.** It flags P0 + 7, P0 − 7 and 2·P0. On a capture with about 0.65 pass after E and within-pass repeats 75 blocks apart, the old check's mode is 75 (the reviewer's artefact) and the new check passes for all eight (op, k).
  - **Mechanical prediction.**
    - At 4.2 passes and f = 0.5, k ≤ 3 is FAILED with the signature and decisive.
    - k = 5 confirms the planted period and keeps about 1/pre_passes of the pre side (ONE_SIDED at 2.9 passes per side, UNCERTAIN at 2.1).
    - A short pre side is absorbed: HANDLED and not decisive, also when both sides are short. A short post side (f = 0.75 at 4.2 passes) is FAILED with the signature for k ≤ 3 and ONE_SIDED for k = 5, and not decisive either. The decisive bounds and `beyond_design` hold.
    - The tool's `MIN_CONFIRM_RECORDS` and `CONTROL_OFFSETS` equal the restated constants.
  - **Label loader.**
    - Its checks run in order: sha256 before opening; the sealed-window refusal (`SealedWindowHalt`, with the row count) before any key byte; the content hash.
    - Rows outside the capture's groups are not kept. Candidates, L, the reference rows and the label hash are computed correctly.
  - **Scoring, sides, held-out subset, cell classes, the session-M signature and the planted-control helper.**
  - **Frozen code.** The four scripts equal their commits' blobs.
  - **E1 guard.**
    - **Both lookups replaced.** The registered run is refused while E1 runs, when `/proc` cannot be read or does not list this process, when E1's completion receipt is absent, and when its existence cannot be checked. When there are two reasons, both are given. `--allow-beside-e1` passes that check only, whatever the lookups return. It is recorded with the pids and the receipt's status, and the summarizer lists it.
    - **The argv rule.** It counts `python3 …/e1_adapter.py …`. It rejects shells, wait loops, `pgrep`, `grep`, `python3-config`, `e1_adapter.py.bak` and other python commands that mention `e1_adapter`.
    - **Synthetic process tables.** A table that cannot be listed, or that does not list this process (another PID namespace), gives "cannot check" (refuse). In a table that lists it, only python E1 processes count, and never this process. A shell naming `e1_adapter.py` and a python process running `e1_summarize.py` do not count.
    - **Synthetic receipt paths.** Only an existing regular file counts. An absent path, a directory or a path below a file does not. A stat error gives "cannot check" (refuse). No test stats or opens E1's real receipt.
    - The real lookup counts a short-lived stand-in (a python process running a temporary `e1_adapter.py`). It never counts this process, nor an ancestor that is itself a python process running a temporary `e1_adapter.py`.
    - `--resume` without `--registered` is refused.
  - **Plan mode.** It gives 138 runs, by arm, in execution order, with the salvage flags.
  - **Corpus pins.** They equal HEAD's tree entries (a metadata read only), and the file names carry the expected tags.
  - **Argument plumbing.** Every flag the driver passes, and every forbidden flag, exists in the frozen tool's `--help`. Salvage's `--help` lists `--transport-only` and `--save-packets`.
  - **`holdout_half` equals the tool's `holdout_split`.**
  - **Refusal path.** With the E1 lookups replaced, the registered run is refused before any data is read when E1's receipt is absent, and, with E1 finished, when protocol.md is not committed.
  - **End to end on synthetic data.** The whole driver runs on synthetic dumps made from the frozen tool's synthetic Carousel fixture:
    - the corpus is committed to a throwaway git repository, so the blob check runs for real;
    - salvage and the tool run as subprocesses;
    - all three arms run, and the records follow plan order;
    - every planned run has one record, exit 0, one attempt and 0 wrong keys;
    - every cell's prediction is in the receipt and in its E record;
    - R1 equals R1b, and the summarizer gives PASS and lists the recorded `--allow-beside-e1` start;
    - a corpus blob mismatch is refused before salvage;
    - a label-count mismatch stops after salvage and before any tool run, and its resume is refused;
    - no overwrite is allowed, and repository paths are refused in a synthetic configuration.
  - **Sealed-window halt, end to end.** A synthetic key archive carries a made-up row at counter 43,750,000. The driver records the halt, runs nothing and refuses a resume. The summarizer gives HALT_SEALED_WINDOW / EDIT_NONE.
  - **Retry.** A tool run on a missing input fails twice and is recorded as failed reproducibly (`exit`), with both attempts' logs.
  - **Failure-streak and disk halts, through `execute`.** The tool is replaced by a replay of the finished synthetic run's outputs, and named runs fail instead (exit 1, no output). Inputs, retry, records, halts and resume run for real.
    - **One input.** R1, R1b and R2 of capture A, R1 of capture B, and E, M, SE and SM of one cell fail. There is no halt. All 26 runs are recorded, and each failure has two attempts and kind `exit`. The summary is FAIL_REPRO ("R1/R1b failed twice"), with that cell and its split row NOT_EVALUABLE.
    - **Distinct inputs.** N, S-pre and one E run of capture A fail in a row. The driver halts after the ninth record and records the three runs and their inputs. A resume with the failures unchanged drops the three and reruns them; they fail again and do not count. It halts again only on three new distinct inputs (the same three runs of capture B). The next resume completes all 26 runs, with 2 halts and 3 starts. The summary is PASS / REPRODUCED_I1, with those cells and the split rows NOT_EVALUABLE and N-A reported as failed.
    - **Disk.** Free disk reported as 1 byte before the sixth run halts the driver before that run, with 5 records. The resume keeps the 5, repeats run 5 identically and completes with keys and inputs identical to the uninterrupted run.
    - **A not-built record inside a streak, and the streak a resume rebuilds.** N and S-pre of capture A fail, and the four runs of one cell are recorded as not built. Free disk then halts the driver before the next run. The resume keeps all 12 records, because the failures are not trailing, and rebuilds a streak of two. The next failure, on a distinct input (E of another cell), halts at once, naming the three runs.
  - **The streak rule on fabricated records (`next_streak`).**
    - A not-built record neither counts nor ends a streak; a completed run ends it.
    - A failure that shares an input with a counted run is not counted: the cell or arm input (R1, R1b and R2 count once), the data-unit path, or its array content under another group.
    - An input named in an earlier halt never counts again, also when another run has the same content.
  - **Resume.**
    - After a partly written record line, the resume keeps 9 records, deletes the partial run folder and repeats run 9 identically. It completes all 26 runs with keys and inputs identical to the uninterrupted run, and the summary is PASS with 2 starts.
    - Without `work/` and after a trailing failed record, the resume re-salvages to identical content, drops the failed record, reruns it and completes identically.
    - A resume with no earlier start, or with a changed plan, is refused.
  - **The summarizer on fabricated records.**
    - It reaches every overall, edit, signature and split branch. There is no rescue by capture order.
    - `REPRODUCED_I2_ONLY` is FAIL_REPRO. Failed-twice runs count per arm as in section 5.2.
    - HANDLED cells below 0.75 are not beyond design. The diagnosis fields, the departures list and the HALT outcome are reported.
- **Construction check on the reviewer's synthetic carousels** (`tests/probe_predict.py construction`, seconds; rerun in round 3 with the final code; receipt in `results/codecheck_postreview.json`). At 4.2, 2.9 and 2.1 passes, all 72 cells (3 f × 2 op × 4 k × 3 captures) pass with the right P0. P0 ± 7 and 2·P0 fail at every pass count. The worst sub-multiple ratio with the right P0 is 0.05; with P0 doubled it is at least 0.34.
- **Prediction against the frozen tool** (`tests/probe_predict.py tool <scratch dir>`: synthetic, 21 cells, 42 tool runs, 3–8 s per cell, about 2 min of tool time beside E1; receipt in `results/codecheck_postreview.json`; rerun in round 2 against the final `b0lib.py`, whose only change is a comment, with every result identical apart from run times; `b0lib.py` and `tests/probe_predict.py` are unchanged since). See section 4.6: 13 definite predictions agree, 8 are UNCERTAIN, and no run made a wrong key. In the decisive cells at 4.2 passes the tool's control ratio was 1.5–2.0 where the prediction was 1.46–1.58, all unconfirmed with the signature. For k = 5 the observed pre ratio was 0.36–0.37 against a mechanical 0.45–0.46.
- **Earlier receipts, still valid:**
  - One frozen-tool run on a DEV-sized synthetic carousel (1,459 groups, period 1,018, a corpus of 12,951 eight-unit phrases) took 25 s and recovered 913 keys, 0 wrong.
  - On it, del k = 3 at f = 0.5 confirmed nothing, with 0 keys and the session-M signature (the +3 control, P0, had 75 against 106). ins k = 5 at f = 0.25 confirmed 1,023 and was HANDLED. Both match the mechanical prediction.
- **Output sizes** (for the mid-run commits of section 10). On the synthetic end-to-end run (about 220 groups per capture), a tool output folder (`keys.npz`, `report.json`) was 6.4 KB on average and 9.8 KB at most, and a log file 0.35 KB on average and 0.7 KB at most. On the probe's DEV-sized synthetic carousels (period 805, about 1,100 groups), an output folder was 11 KB on average and 16 KB at most (`keys.npz` at most 10.5 KB). 138 runs and their logs therefore come to a few MB.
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
- **The prediction's bounds** were set on synthetic carousels only (section 4.6), never on DEV.
- **Not touched:** sessions M and E, the TEST captures, the transfer split and syn-test. B0 uses none of them.

## 10. Running it

1. **Freeze**, with the user's go-ahead:
   ```
   python3 examples/dec01/b0-carousel/scripts/preflight.py --write
   ```
   Then commit `protocol.md`, `MANIFEST.sha256`, `scripts/`, `tests/`, `.gitignore` and `results/codecheck_postreview.json` (the code-check receipt of section 8) together. Until that commit this protocol is a draft. The committed receipt does not block a fresh start: the driver refuses a fresh start only if `results/b0_records.jsonl`, `b0_run.json`, `b0_plan.json`, `results/runs/` or `work/run/` exists.
2. **Run, after E1 has finished.** The driver refuses unless E1 has finished: no python process whose argv names `e1_adapter.py` is running, and E1's completion receipt `examples/dec01/a3t-v2-e1/results/dev_summary.json` exists. This process and its ancestors are never counted, so a start command placed after a wait loop is not blocked by the loop's own command line. To wait:
   - Find E1's driver pid once. It is the python process running `e1_adapter.py` whose parent is not itself such a process. `pgrep -a -f '[e]1_adapter.py'` lists E1's launcher shell, driver and workers.
   - Wait on that pid, then check the receipt, then start:
     ```
     while kill -0 PID; do sleep 60; done
     test -f examples/dec01/a3t-v2-e1/results/dev_summary.json && \
       PYTHONDONTWRITEBYTECODE=1 nice -n 10 python3 examples/dec01/b0-carousel/scripts/run_b0.py --registered
     ```
     If E1 exited without its receipt (killed, for example by a container restart), it has not finished: resume E1, wait again, and start B0 only once the receipt exists. The driver refuses meanwhile.
   - **Do not wait with a `pgrep -f e1_adapter` loop.** Run as `sh -c '…'` or from a script, as in `while pgrep -f e1_adapter.py; do sleep 60; done; python3 …/run_b0.py …`, the loop's own shell has `e1_adapter` in its command line. `pgrep -f` then matches the loop itself, and the loop never exits. That fails safe, since B0 never starts, but it stalls. A pgrep pattern must not match itself, for example `pgrep -f '[e]1_adapter.py'`.

   It uses one process and one tool subprocess at a time. `--allow-beside-e1` is not to be used without the owner's explicit OK (section 7, departure 11). **Do not resume E1 while a registered B0 run is in progress**: that would put E1's 3 workers beside B0. If E1 must be resumed, let B0 finish or halt first.
3. **After an interruption** (container restart, environment halt), check the cause, note it in `addenda.md` if it was not a plain restart, and resume:
   ```
   PYTHONDONTWRITEBYTECODE=1 nice -n 10 python3 examples/dec01/b0-carousel/scripts/run_b0.py --registered --resume
   ```
   After a failure-streak halt the operator does not have to find a cause. The resume reruns the halted runs, and a repeat failure on those inputs is recorded and cannot halt again (section 3.4).

   **Mid-run commits.** Commit `results/` now and then during the run (as E1 does): `b0_records.jsonl`, `b0_run.json`, `b0_plan.json`, `runs/`, `logs/` and `resume/`.
   - A record is kept on resume only if its `runs/<id>/keys.npz` and `report.json` are present (section 3.5). So `runs/` must be committed with the records. Without it, a resume from a fresh clone keeps no record and reruns everything.
   - The files are small, a few MB for the whole run (section 8, output sizes). Run folders and logs are written once, except the logs of a run rerun after a resume. So the mid-run commits add almost nothing beyond what step 4 commits anyway.
   - `work/` stays untracked. A resume rebuilds it: it re-salvages to identical content and rebuilds the edit inputs.
4. **Summarize:**
   ```
   python3 examples/dec01/b0-carousel/scripts/summarize_b0.py
   ```
   Then commit `results/`: the records, the run receipt, the summary, the tool outputs and `resume/`. `work/` stays untracked.

**Run time.**
- **Estimate: about 40–75 min in one process**, plus about 1 min of salvage and a few seconds of predictions.
- The basis: 138 tool runs at 25 s for the DEV-sized synthetic capture; 3205 runs take about 20–30 s, 6140 runs about half that, and split runs about half again.
- The upper end allows a DEV corpus up to twice the synthetic one. A resume adds one repeated run.
- No single run is expected to exceed 1 min; the hard limit is 600 s.

## 11. Design-phase hygiene record

**First design round (read by explicit path):**
- the memo, the handoff, the roadmap and the handoff review;
- `examples/nov28/prospective-acquisition/README.md`;
- `examples/nov28/blind-mask-benchmark/split.json`: the top-level keys, and only the `dev` split printed;
- `examples/nov28/prospective-acquisition/seal-M/classB-seal.json` and `seal-E/classB-seal.json`: searched for corpus fields and hashes;
- `examples/nov30/a3h/tcx20/results/wrong_key_check.json`: its structure and one row;
- `examples/dec01/a3t-v2/scripts/run_v2.py` and the head of its manifest;
- the scripts `recover_carousel_keys.py`, `salvage_msc_packets.py`, `build_mask_benchmark.py` (label build), `test_recover_carousel_keys.py`, `parse_text_records.py` / `tail_fill_audit.py` (imports only);
- `contrib/kcbsdrm/README.md` and `contrib/kcbsdrm/scripts/pair_records.py`, `pair_segments.py` and `pair_crcfix.py`, as grep lines of code;
- grep lines of `contrib/kcbsdrm/scripts/pair_fill.py`, `pair_plaintext.py` and `pair_analyze.py`.

**First round, git metadata only:** `git ls-tree`, `git cat-file -s` (sizes) and `git log` for the two corpus files.

**Fix round after the design review (read by explicit path):**
- this folder, including `design_review.json`, and the reviewer's synthetic probe scripts in the session scratchpad;
- the memo (section 3 steps 0 and 5, section 4 (3)) and the handoff (the E1 resume pattern and the data-hygiene disclosures);
- `scripts/recover_carousel_keys.py`: the docstring and lines 190–215, 420–540 and 700–860;
- `scripts/test_recover_carousel_keys.py`: the Carousel fixture (36–96) and lines 550–565;
- `contrib/kcbsdrm/scripts/pair_segments.py` 1–25, `pair_crcfix2.py` 1–35, `pair_crcfix.py` 10–25, and `pair_records.py` 55–64 and 440–452 (code only);
- `examples/nov30/a3h/tcx20/results/wrong_key_check.json`: its top-level keys, the `inputs_sha256` block (DEV file hashes, already pinned in `b0lib.py`), `captures`, `summary` and one group row;
- `scripts/salvage_msc_packets.py`: a grep for its output-folder handling;
- `pgrep -f e1_adapter`, which printed process ids only.

Synthetic checks ran in the scratchpad, one process at a time at `nice -n 19`. No `__pycache__` was written. E1's folder and process were not touched.

**Round-2 fix round (read by explicit path):**
- this folder, and the round-2 point list in the session scratchpad;
- `examples/dec01/a3s-fill/scripts/run_fill.py` lines 115–175 (its E1 gate), and a non-recursive listing of `examples/dec01/a3s-fill/` and its `scripts/`;
- `examples/dec01/a3t-v2-e1/protocol.md`: the lines that mention `e1_adapter`;
- `examples/nov30/a3h/tcx20/README.md`: grep lines for `wrong_key_check`, and lines 220–240;
- `examples/nov30/a3h/tcx20/results/wrong_key_check.json`: the top-level keys, and the values of `hq_term_binary_sha256`, `captures` and `summary` (not `groups`, not `inputs_sha256`);
- `examples/nov30/a3h/tcx20/scripts/wrong_key_check.py`: lines 1–10 (docstring), its import lines, and grep lines for `importlib`/`hq_term` with any line naming a capture or key file filtered out before printing; `common.py` beside it: its `def` lines;
- non-recursive listings of `examples/nov30/a3h/`, `examples/nov30/a3h/tcx20/`, its `scripts/` and `work/a3h/tcx20/scripts/`;
- git metadata only: `git rev-parse`, `git hash-object` and `git log` for that script, its `common.py`, the receipt, the a3h README and the untracked `work/handoff-check/synthetic/common.py`.

`pair_crcfix2.py` and `pair_text_lm.py` were not reopened: section 2.2 cites the round-2 check's line numbers. The new E1-lookup test starts two short-lived python processes that run a temporary file named `e1_adapter.py` from the scratch folder, for a second or two. Another track's E1 gate that runs at that moment would see it and refuse, which is the safe direction.

**Round-3 fix round (this round; read by explicit path):**
- this folder (plain non-recursive `ls -a` of it, `scripts/`, `tests/` and `results/`), and the round-3 point list in the session scratchpad;
- `docs/handoff-2026-12-01.md`: its headings, and lines 44–86 (the data-hygiene disclosures), to cite item numbers;
- `examples/dec01/a3s-fill/scripts/run_fill.py`: lines 1–20 and 128–225 (its E1 gate), and grep lines for `e1`, `E1`, `proc` and `python`;
- git metadata only: `git hash-object` and `git ls-files` for the untracked `work/handoff-check/synthetic/common.py`, `git log --oneline` (the last 8 commits, and those touching this folder's files, by explicit path), `git diff --stat HEAD` on this folder's files by explicit path, and `git show --stat` of `8a1b998` and `d500140` restricted to the handoff's path.

No `git status` and no glob ran. `pair_crcfix2.py`, `pair_text_lm.py`, the a3h README and `wrong_key_check.json` were not reopened. The new tests write synthetic process tables and receipt files under the scratch `TMPDIR` only. No test stats or opens E1's real completion receipt. The real process lookup reads `/proc`, as in round 2.

**Disclosures:**
- **File names printed (first round).** `git show --stat 2fe3e43`, run to find the corpus files' provenance, printed the names (not the contents) of every file that commit added, including sealed TEST items and text files and the March transfer dumps. `test_recover_carousel_keys.py` lines 500–640, read for the corpus test, also list sealed file names in its exclusion test. Both are recorded as handoff item 6.
- **File names printed (fix round).** Reading `test_recover_carousel_keys.py` lines 550–565 printed the test's assertion set of excluded names, which includes one sealed TEST items file name (nov25-2242) and two `titles_*` names. These were names only, and the name is not repeated here. Recorded as handoff item 6.
- **DEV file hashes printed (fix round).** The `inputs_sha256` block of `wrong_key_check.json`, already pinned in `b0lib.py`. Recorded as handoff item 9.
- **The killed attempt's draft** pinned sha256 values for the two corpus files without recording where they came from. They were removed and replaced by blob pins. Whether that attempt hashed the corpus files is not known; they are neither capture nor key files.
- **One hash line printed (first round).** A search for "623" over `docs/` and the top level of `scripts/` printed one line of `scripts/run_sealed_test.py`: a sha256 value from its file list. The script was not run. Recorded as handoff item 7.
- **Names printed (round 2, the fix round).**
  - Lines 220–240 of the a3h tcx20 README include its "Sealed data" line, which names the four sealed TEST capture ids (ids only, no file names). The same ids appear in section 2.2. Recorded as handoff item 11.
  - `wrong_key_check.json`'s `captures` block printed the two DEV capture ids with group counts. Recorded as handoff item 11.
  - The non-recursive listing of `examples/nov30/a3h/` printed sub-folder names only.
- **Names printed (round 2, the independent check, as it reported).** While checking the provenance citations, the checker printed code lines of `contrib/kcbsdrm/scripts/pair_segments.py`, `pair_crcfix2.py`, `pair_records.py` and `pair_text_lm.py`, screened for sealed capture ids. `pair_text_lm.py:110` names a March 3205 transfer-period dump. The checker saw the name only and did not open, list or hash the file; the name is not repeated here. It printed `test_recover_carousel_keys.py` lines 554–558 and 561–563 only, skipping lines 559–560, which hold sealed-like names. Recorded as handoff item 6.
- **One-level globs (round 2, the independent check).** `sha256sum scripts/*.py tests/*.py` inside this folder, expanding only to this track's own files. Recorded as handoff item 10.
- **Process table and the E1 receipt.** The E1 guard reads `/proc/<pid>/cmdline` and `stat` of every process, as `pgrep -f` does. Its tests do the same and start short-lived stand-in processes. The round-1 fix round's `pgrep -f e1_adapter` printed process ids only. From round 3 the registered driver also stats E1's completion receipt, for existence only. Handoff item 13 records this for a3s-fill's gate, which does the same.
- **Files written outside any track folder** around the killed B0 attempt: `scripts/__pycache__/recover_carousel_keys.cpython-313.pyc` (01:57 UTC) and the `.pyc` files of `test_recover_carousel_keys` / `test_text_records` (about 02:00 UTC). They are gitignored. Which session wrote them is not established, and they are not to be deleted until that is checked. Recorded as handoff item 8.
- **Nothing printed or hashed:** no DEV capture, DEV key file, TEST, transfer or session-M/E file was opened, listed or hashed. No glob or walk ran under `contrib/` or `examples/` in any B0 fixer round. The round-2 checker's one-level glob expanded only inside this folder (item 10).

**Where these are recorded.** The session hygiene record is `docs/handoff-2026-12-01.md`, section "Data-hygiene disclosures", which the operator maintains. This folder cannot write there. The three items earlier listed here as pending with the operator are recorded there: the `.pyc` files as item 8, and the `git show --stat 2fe3e43` names and the round-2 checker's print of `pair_text_lm.py:110` as item 6 (copied in `8a1b998`). Items 10–13, from the second fix round, were added in `d500140`. The disclosures above give each one's item number; none is pending with the operator any more.

**New in round 3, for the operator to add to that record** (names only):
1. Reading the handoff's lines 44–86 printed its item 4 text. That text names the derived seed-scan receipt holding a key inside the TEST counter window, and gives that key's counter, with no key value. The receipt was not opened, listed or stat-ed. This is the same kind of print as item 12.
2. A grep for `e1` and `E1` over this folder's scripts matched seven lines of `scripts/b0lib.py` and printed them, because the hex values on them contain "e1". They hold the 6140 dump's sha256, its key file's sha256 and npz content hash, and blob or sha256 pins of frozen scripts and of the 6140 corpus file. These DEV hashes are the ones already pinned in `b0lib.py` (as item 9).
3. Reading this folder's `protocol.md` printed its own text, as every earlier round's reading did. That text includes the DEV capture and key file names of section 2.1 and the four TEST capture ids of section 2.2's excluded list. These were names and ids only, and the files were not opened.

## 12. Changes after review

### 12.1 Design review (round 1)

The review (`design_review.json`) reported no blocker, 7 should-fix findings and 6 nits. Each is listed with what changed. The operator's decisions for this round are binding: B0 runs after E1, no seeded arm, and an explicit outcome for a sealed-window hit.

| # | finding (severity) | what changed |
|---|---|---|
| 1 | The planted-edit verdict follows from v1's single-period design; EDIT_HANDLED is practically unreachable; "predicts nothing about the DEV verdict" is wrong (should-fix) | Q2 recast as Q2a safety and Q2b mechanism (section 1). `b0lib.predict_cell` states each cell's predicted period, confirmation, signature and class from its present ticks; the driver records all 48 predictions before any tool run (sections 3.1 step 5 and 4.6), with an illustrative table and a synthetic calibration (13 of 13 definite predictions agree). The binding edit verdict is taken over the decisive set (at least two passes per side), where EDIT_HANDLED needs ≥ 0.75 on both sides (sections 5.4 and 7, departure 5). The protocol says plainly that EDIT_NOT_HANDLED is expected and that B0 most likely leaves the memo's default unchanged. A signature status is added (REPRODUCED / PARTIAL / ABSENT / NOT_TESTABLE). The k = 5 pre ratio is reported against the mechanical pre ratio (`ratio_pre_minus_mechanical`). The "predicts nothing" sentence is gone. |
| 2 | The construction check fails by artefact when the post-edit region is about one pass long (should-fix) | `construction_check` now counts pairs whose later copy is at or after E, so pre-to-post pairs count, within P0 ± 10. A sub-multiple guard (near P0/2 and P0/3) still catches a doubled P0 (section 4.4). New tests: the reviewer's short-region scenario passes; P0 ± 7 and 2·P0 fail. All 72 cells of the reviewer's synthetic carousels pass. |
| 3 | The 40–75 min run is not resumable despite container restarts (should-fix) | Resume added on E1's pattern (section 3.5, `--resume`): it verifies inputs, salvage content, labels, predictions and records against the first start; keeps valid records; deletes a partial run folder; repeats the last completed run as a determinism check; continues in plan order. Every start is logged, records are fsynced, and receipts are written atomically. The INCOMPLETE row now says resume first. Two end-to-end resume tests. |
| 4 | PASS was read as certifying the seeded path that sessions M and E used (should-fix) | "Strictest form" dropped. Sections 1, 5.2, 5.5 and 7 (departure 1) and the summarizer's consequence text state that B0 certifies the seedless path only and that the session-M run's own held-out-seed check covers the seeded path. The signature rows note that session M was seeded. Per the operator, there is no seeded arm; it is recorded as a possible future extension that needs the owner's OK. |
| 5 | A fourth worker beside E1 breaks the memo's 3-worker cap and is not listed (should-fix) | Per the operator, B0 is scheduled after E1 (Status, section 10). The driver refuses while an E1 process runs (round 2 narrowed the lookup to python processes running `e1_adapter.py`, ancestors excluded; section 12.2), unless `--allow-beside-e1` is given. The flag is recorded in `b0_run.json`, listed by the summarizer under `departures_needing_owner_ok`, and is section 7's departure 11. Tests cover it. |
| 6 | The corpus provenance argument omits the LM-key, LM-corpus and seed inputs of the pair pipeline (should-fix) | Section 2.2 now lists `KCBS_SC_LMKEYS` (default `sidechannel_text_2026-11-25.txt`), `KCBS_SC_CORPUS` and `KCBS_SC_SEEDS`, says the environment used is unrecorded, argues that `ok` rows are CRC-verified DEV plaintext so no TEST or transfer text can enter whatever helped recover them (qualified in rounds 2 and 3: up to CRC-16 collisions that also pass the structure and text checks; sections 12.2 and 12.3), and notes that the two files are the deployed corpus of sessions M and E. |
| 7 | A PASS through I2 alone would certify a configuration that matches neither the receipt's procedure nor session M (should-fix) | I1 is binding, with the tool's test at `test_recover_carousel_keys.py:554-562` cited as its evidence. Only-I2 reproduction is the distinct status `REPRODUCED_I2_ONLY`, a FAIL_REPRO with its own stated consequence (sections 2.2, 5.2 and 5.5). Summarizer and tests changed. |
| 8 | The corpus tag check repeats the blob pin and could halt on correct content (nit) | The tag is recorded descriptively (`tag_matches_name`) and never halts (sections 2.2 and 5.1). |
| 9 | The receipt's label set is unnamed; a higher count with 0 wrong also gives FAIL_REPRO without a diagnosis path (nit) | Registered beforehand: a held-out half of size 553/294 confirms L, and a mismatch is a label-set difference. R runs are also scored against the candidate set, with its own half. The summary carries registered diagnosis fields for a FAIL_REPRO (section 5.2). |
| 10 | A disagreement on a suspect label stops track B with no stated diagnosis (nit) | STOP kept as the memo requires. Section 5.7 registers the diagnosis: bytes differing, role-0 TCX20 and HQ gate evidence for both keys, a classification, and how it is reported. It never reverses the STOP. The summary counts wrong keys on suspect groups. |
| 11 | Planted edits are easier on recall than real edits (nit) | Section 4.2 lists correct fill proposals from inserted fill, old text covered by the I1 corpus, and labelled-only groups, and what that means for reading HANDLED against FAILED cells. |
| 12 | Two items belong in the project's pending hygiene record (nit) | Section 11 states both for the operator to copy into the pending hygiene record, which this folder cannot write. The `.pyc` files are left alone. (Copied since: handoff items 6 and 8; section 12.3.) |
| 13 | "Fix the environment only" assumes every failure is environmental (nit) | A failed tool run is retried once at once. A run that fails twice is recorded as failed reproducibly and counts per arm (R1/R1b: FAIL_REPRO; E/M: the cell is NOT_EVALUABLE with the reason; R2, N, S: reported), plus an addendum (sections 3.4 and 5.2). Three consecutive such runs, or low disk, halted the run for a resume. Round 2 changed the streak rule to count only distinct inputs (section 12.2). |

Not changed: the reproduction targets, the label rebuild, the 48-cell design, the 0.5 class ratio, the evaluability floor and arm S. The thresholds named above were set on code and synthetic data only, before any DEV run.

### 12.2 Independent check of the round-1 fixes (round 2)

An independent checker reran the code checks (46/46 tests, the plan, the probe construction and the section 4.6 table, all matching the round-1 receipt) and judged the draft close to ready. It found one new should-fix and five nits. Of the 13 round-1 findings it rated 11 addressed and 2 partly addressed (12 and 13). The operator decided the streak rule (option (b)), the E1 lookup and the nits; those decisions are binding.

| point (severity) | what changed |
|---|---|
| A deterministic failure on three adjacent runs halts the run, and a resume drops and reruns them, so it halts again. B0 can then end only INCOMPLETE, and the registered FAIL_REPRO / NOT_EVALUABLE outcomes become unreachable, e.g. when R1, R1b and R2 of 3205 all fail (should-fix; also round-1 finding 13, partly) | Option (b). The failure streak counts only runs with pairwise distinct inputs (data-unit file and cell or arm input; `run_b0.input_identity`, `same_input`, `next_streak`). A failure on an input already counted is recorded and the driver goes on, so a deterministic failure on one input reaches its registered outcome. Inputs named in an earlier halt never count again. A resume rebuilds the streak from the kept records. A resume therefore cannot halt again on the same input, and there are at most 18 streak halts. The disk halt is kept. A streak halt records `streak_inputs`. Sections 3.4, 3.5 step 3, 5.2 and 10 step 3. Three new tests run through `execute`: one-input failures (no halt, FAIL_REPRO, cell NOT_EVALUABLE); distinct-input failures (halt; a resume with the failures unchanged halts only on new inputs; the next completes, PASS); and the disk halt and its resume (section 8). |
| The short-side wording in section 7 (departure 5) and section 8 is wrong for a short post side (nit) | Departure 5 now says that a short pre side is absorbed (HANDLED) and a short post side is FAILED with the signature or ONE_SIDED, with the mechanism and the synthetic observations, and that neither binds because the ceiling argument needs two passes on each side. The section 8 test line says the same. `test_short_sides` asserts both. |
| The provenance list omits the March-trained audio check, and "never what an accepted record says" ignores CRC-16 collisions (nit) | Section 2.2 lists the audio model `pair_crcfix2.py:24` weights and `pair_text_lm.py:109-111` (`AudioCheck`) trains on a March dump: an input that may have affected which DEV records were recovered, not their content. The claim now reads "up to CRC-16 collisions that also pass the structure and text checks", citing the collision the project found in a DEV key. The excluded-sources line for the March captures says the same. The conclusion is unchanged. |
| The E1 lookup counts an ancestor shell whose command line mentions `e1_adapter`. This fails safe, as a refusal (nit) | `e1_processes` counts only python processes whose argv names `e1_adapter.py` (`is_e1_argv`), and skips this process and its ancestors (`ancestors`, walking `/proc/<pid>/stat`), as a3s-fill does. An unreadable `/proc` refuses. (Round 3 added a3s-fill's own-pid check, its python rule and the completion-receipt check; section 12.3.) Sections 1 (Scheduling), 3.1 step 0 and 10 step 2. Tests: the argv rule, and real lookups on short-lived stand-in processes (a sibling counted, an ancestor not). |
| The registration commit list omits `results/codecheck_postreview.json` (nit) | Added to the Status line and section 10 step 1, which also notes that the committed receipt does not block a fresh start. |
| Mid-run commits of the records alone do not survive a lost container, because a resume needs `runs/<id>/` (nit) | Section 10 step 3 now commits `results/` during the run: records, receipts, `runs/`, `logs/` and `resume/`. Sizes were measured: 6.4 KB per synthetic run folder, 11–16 KB at DEV size, and logs under 1 KB (section 8), a few MB in all. It also says that without `runs/` a fresh-clone resume reruns everything. |
| Round-1 finding 12: the hygiene items are still pending with the operator (partly) | Unchanged: the operator copies them. Section 11 now holds three items, the third being the round-2 checker's print of a line naming a March dump, plus this round's reads and disclosures. (Since copied into the handoff; section 11 cites the item numbers; section 12.3.) |
| Fixer's remaining issue: section 5.7's wrong-key diagnosis does not pin its script (operator decision) | Section 5.7 pins `examples/nov30/a3h/tcx20/scripts/wrong_key_check.py` (blob `f57faccb…`, committed with the receipt in `61704de`) and its tracked `common.py` (blob `c8aa58ce…`). It names the two untracked inputs (the HQ gate module and the HQ termination binary, whose sha256 the receipt records), and says how a v1-key copy is run and checked. |

**Code checks rerun after these changes** (receipt `results/codecheck_postreview.json`, refreshed with the final file hashes):
- the unit tests: 50/50;
- `run_b0.py --plan`: 138 runs, frozen code and split.json OK;
- `probe_predict.py construction`: identical to the round-1 receipt;
- `probe_predict.py tool`: identical apart from run times.

Not changed in round 2: the questions, the inputs, the label rebuild, the 48-cell design, the predictions and their bounds, the class ratios, the decision rules and their consequences. No DEV data was read.

### 12.3 Second independent check (round 3, before the freeze)

The second checker reran the code checks (50/50 tests, the plan, the probe construction; all matching the round-2 receipt) and judged the draft ready to freeze, with no blocker or should-fix. It reported seven optional nits. The operator assigned all seven, and the hygiene transfer, to this round, and added one decision: the E1 guard also requires E1's completion receipt, as a3s-fill's gate does. These decisions are binding.

| point (severity) | what changed |
|---|---|
| "No March text is in the two files" is not established, because the files were never opened. It also contradicts the collision caveat: `pair_crcfix2.py`'s LM trains on an environment-chosen list of earlier `*_crc.txt` files, which may hold March text, and non-`ok` rows are unknown (nit) | The sentence is gone. Section 2.2 now says a March-trained or March-text-trained model shaped which records were recovered. Accepted content is what the broadcast said, up to CRC-16 collisions that also pass the structure and text checks. TEST, transfer or March text can reach the tool only through such a collision, and rows without `ok` are never read and are unknown. The excluded-sources line says the same. |
| Section 11's "still pending with the operator" is stale: the items are already in the handoff (nit; the operator's hygiene transfer) | Section 11 cites the handoff item numbers for every disclosure (items 6, 7, 8, 9, 10, 11 and 13) and the commits that copied them (`8a1b998`, `d500140`). This round's new prints are listed for the operator. |
| `e1_processes` lacks a3s-fill's own-pid check, so a `/proc` of another PID namespace would let B0 start beside E1 (nit) | (a) `e1_processes` returns None (refuse) when the process table does not list this process. The python rule is a3s-fill's: argv[0] basename `python`, `python3` or `python3.N`. (b) Operator decision: the registered driver also requires E1's completion receipt `examples/dec01/a3t-v2-e1/results/dev_summary.json` to exist, checked for existence only and never opened or hashed. An absent receipt means E1 has not finished. `--allow-beside-e1` bypasses both, and the start record keeps the pids and the receipt's status. The summarizer lists the departure with the receipt's status. Run rule: do not resume E1 while a registered B0 run is in progress. Sections Scheduling, 3.1 step 0, 5.1, 6, 7 (departure 11) and 10 step 2. Tests: synthetic process tables and receipt paths, and the guard with both lookups replaced (section 8). |
| A `pgrep -f e1_adapter` wait loop matches its own `sh -c` command line and never exits (nit) | Section 10 step 2 has the operator find E1's driver pid, wait with `while kill -0 PID; do sleep 60; done`, then check the receipt and start. It warns that a `pgrep -f e1_adapter` wait loop matches itself. |
| Two registered branches of the streak rule have no test (nit) | Three unit tests of `next_streak` on fabricated records: a not-built record neither counts nor ends a streak; inputs shared by group, path or content count once; a halted input never counts again. One end-to-end test through `execute`: two failures, then the not-built runs of one cell, then a disk halt. The resume keeps the failures, rebuilds a streak of two, and halts on the next distinct failure (section 8). |
| The untracked HQ gate module of section 5.7 is named but not pinned (nit) | Section 5.7 pins `work/handoff-check/synthetic/common.py` by its git blob `ee877679…2c5c`. The addendum must show it unchanged, and the binary's sha256 equal to the receipt's; otherwise its classifications are `unresolved`. |
| The Status line names only two of the draft snapshots (nit) | It lists all unregistered draft snapshots (`0394a2a`, `0394c66`, `e1fb858`, `141b14e`) and says the registration is the commit that adds `MANIFEST.sha256`. |

**Code checks rerun after these changes** (receipt `results/codecheck_postreview.json`, refreshed with the final file hashes):
- the unit tests: 55/55;
- `run_b0.py --plan`: 138 runs, frozen code and split.json OK;
- `probe_predict.py construction`: identical to the round-2 receipt.

`probe_predict.py tool` was not rerun. Its results depend only on `b0lib.py`, `tests/probe_predict.py` and the frozen tool, and none of them changed in round 3: the receipt shows their sha256 unchanged.

Not changed in round 3: the questions, the inputs, the label rebuild, the 48-cell design, the predictions and their bounds, the class ratios, the decision rules and their consequences, `b0lib.py`, `preflight.py` and `tests/probe_predict.py`. Changed: this file, `scripts/run_b0.py` (the E1 guard), `scripts/summarize_b0.py` (one field in the departure list), `tests/test_b0.py` and the receipt. No DEV data was read.
