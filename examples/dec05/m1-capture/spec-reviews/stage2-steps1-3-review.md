# Stage 2, steps 1 to 3: independent verification record (2026-12-06)

Status: WIP (not frozen). The build (clock/arrival/merge/context; keys and rule LA; `receiver_m8.py`) was done by
builder agents against the WIP specs, verified by an independent verifier, fixed, and re-verified by a second
independent verifier. Each re-verifier re-derived the fixture numbers from the spec text without importing the
code under test and planted single-line mutants on a copy. Workflow `wf_2816fbdd-00f`, 12 agents.

| step | gate ids | re-verifier verdict | suite | mutants planted / caught |
|---|---|---|---|---|
| 1 clock, arrival, merge, context | T1 T2 T3 T4 T5 T6 T15 T19 T23 T24 | accept | 243 passed, 0 skipped (14 devdata tests run the real strace pass) | 261 / 224 (16 of 37 survivors cannot change an output) |
| 2 keys and rule LA | T7 T17 T20 | accept | 117 passed (step 2 gate) | 47 / 43 (4 minor survivors, none on the decision path) |
| 3 `receiver_m8.py` | T21, B13, UT23 | accept_with_changes (minor test gaps only) | 112 passed, 1 skipped (opt-in regeneration); tests directory in one process 484 passed, 1 skipped | 80 / 66 (11 survivors in defensive or optional paths) |

Independent re-derivations (no import of m1lib): E from the five real Dec-4 strace logs equals `timing_E.csv`; Kd
equals `kd_cells.csv`; the pair merge gives complete_in 552, jl1edu alone 249, edo alone 341, mixed 1 (table 4.8);
K1 map integer-for-integer on 32 scout csvs; Dec-4 merged pair replay: 552 groups, 506 accepted, 548 choice 0,
4 choice -1, 0 rescue, 416 prev_used, 0 mismatches over 552 rows; rule RF strata 495 / 0 / 11 with 46 unaccepted,
fill_m8lo 161; FC18 seven solver-record runs equal the reference.

No frozen script, model, spec, pin or core file was touched. The pinned receiver and scheduler are unchanged.

## Environment note for the pin step

The pinned scheduler builder (`examples/dec03/syn/syn_listen.py`, `put_gain`) raises OverflowError under the system
python3 (3.13, numpy 2.5.3) and works under `work/venv311` (python 3.11.18, numpy 1.26.4, scipy 1.13.1). Every
step-3 test that runs the pinned scheduler and every registered render must use the pinned interpreter; the
pin script and `session-manifest.json` must name it.

## Residual minor findings (none blocks; test additions proposed by the re-verifiers)

### Step 1: clock, arrival, merge, context

- (minor) `m1lib/clock.py validate_timing_rows (V4, per-segment scope); tests/test_step1_clock.py`: Spec 1.2 V4 says timestamps must increase strictly within a segment. No test shows that a decrease across a break is allowed. Only forward steps are tested. Change: Add a test: H.synth_rows(n, step_ns=-20_000_000) -> validate_timing_rows == (True, []) and MapK1.from_rows gives 2 segments with the break at the step sample.
- (minor) `m1lib/clock.py MapK2.spans; tests`: Spec 1.5 says the K2 cell span is [M(0), M(sample_pairs)]. No test pins the end of a K2 span. Change: Add assert k2.spans() == [(k2.map(0), k2.map(sample_pairs))] for a receipt with last_s < sample_pairs.
- (minor) `m1lib/arrival.py parse_strace; tests/test_step1_arrival.py (T2)`: Spec 2.2 says pread64(WAV,...,n,off) = r does not move the file offset. No test discriminates this. The real Dec-4 logs contain no pread64 on the wav. Change: Add that 4-line case with expected [(4096-44)//4].
- (minor) `m1lib/merge.py _merge_events; tests/test_step1_merge.py (T5)`: Byte conflicts are only tested with copies that differ from the first byte. Nothing shows that the whole 716 bytes are compared. Change: Add a conflict test where two copies differ only in byte 715 and only in byte 699, and expect the unit dropped.
- (minor) `m1lib/arrival.py parse_strace and _join_unfinished; tests (T2)`: Three path and pid-matching behaviours of the strace parser are not discriminated: wav identity taken from the strace -y annotation, full-path equality, and pairing of an unfinished call with its resumed line by pid. The real dev logs contain no unfinished or resumed lines at all. Change: Add three small cases: an openat whose quoted path differs from the annotation (symlink); the same basename in another directory must not reset or count; two interleaved unfinished calls of different pids resumed in swapped order.
- (minor) `m1lib/arrival.py prepare_cell, finish_cell, check_E plumbing; m1lib/merge.py; m1lib/cells.py; m1lib/clock.py (readers)`: A set of plumbing and robustness behaviours has no assertion. None changes a verdict on development data. Change: Add one-line asserts for each: prepare_cell with mismatched n_msc_records has 'len_E_ne_msc_records' in e_reasons; kd_flags equals ['kd_prior'] for a prior cell; n_events; summarize with counters; load_receipt of '{}' is None; read_timing_csv raises on a wrong header; utc_to_ms and stamp_to_ns raise on '...Zx'.
- (minor) `m1lib/arrival.py finish_cell (n_outlier); ANALYSIS-SPEC 2.5`: The spec does not say whether a unit that is both an outlier and implausible counts in n_outlier. The builder counts only kept units, and no test pins either choice. Change: Spec text proposal for 2.5: 'n_outlier counts outliers among the units kept in the store; a unit dropped as implausible is counted only in implausible.' Then add the assertion fin.n_outlier == 0 to that test.
- (minor) `m1lib/cells.py check_wav; ANALYSIS-SPEC 1.1 (sample_rate_hz must be 48000)`: Carry-over of previous finding 7: still open. No code or test reads receipt sample_rate_hz, and the spec names no state for a violation. Change: Owner decision on the proposed text 'a receipt whose sample_rate_hz is present and not 48000 fails V1 (reason receipt_rate_not_48000)', or an amendment that the wav-header check covers the clause. Not blocking.

### Step 2: Step 2: keys and rule LA

- (minor) `m1lib/keys.py margin_passes (and tests/test_step2_keys.py)`: The documented behaviour 'a Python float is first rounded to float32' of the public helper margin_passes is not pinned by any Step 2 test. Production is unaffected, because decide_group passes an already-float32 margin5. Change: Optional: add assert keys.margin_passes(4.9999999) is True and keys.margin_passes(4.999999) is False.
- (minor) `m1lib/interface.py groups_required_for, tests/test_step2_interface.py`: The conditional columns (window_ms, edge) are keyed to the frequency read, but only frequency 6140 is tested with a labels file. A hard-coded 6140 in the label file name is not detected. Change: Optional: in the 3205 block test, write labels_3205.json and drop window_ms and edge, and expect missing_column_window_ms and missing_column_edge.
- (minor) `m1lib/keys.py build_keys_arrays (counter upper bound)`: A counter of exactly 2**32 is not refused by the writer's bound test. It would wrap to 0 on the uint32 cast. The boundary is not pinned. Change: Optional: a record with counter 2**32 must raise ValueError, and 2**32 - 1 must be accepted.
- (minor) `m1lib/keys.py _ks16`: The key length check is not pinned for keys longer than 16 bytes. Production is unaffected, because the solver returns 16 bytes. Change: Optional: test _ks16 with 15 and 17 bytes, expecting ValueError both times.

### Step 3: Step 3: receiver_m8.py wrapper (rules RF and LA)

- (minor) `tests/test_step3_wrapper.py, test_T21_facts_from_keys_npz_refuses_a_file_without_margin8; receiver_m8.py facts_from_keys_npz`: The keys-file entry point of rule LA is not tested. facts_from_keys_npz can stop reading choice, margin5 or prov, or stop refusing a file with a missing field, and no test fails. Change: Add a test that writes an npz with choice=[0,1] (and another with margin5 below 5.0 on an accepted non-idle row), loads it with facts_from_keys_npz, asserts facts.choice and facts.margin5 equal the stored arrays, and asserts check_la raises legacy_choice and accepted_below_margin5. Also assert missing_field_counters and missing_field_accepted refusals, and that prov passes through.
- (minor) `receiver_m8.py accept_margin(); tests/test_step3_wrapper.py test_T21_constants_mismatch_and_shadowed_module_are_refused`: The constants_mismatch refusal is tested only with an ACCEPT_MARGIN below 5.0, so a check that refuses only values below 5.0 passes. Change: Parametrize the test over 4.5, 5.5 and 5.000001 and assert constants_mismatch for each.
- (minor) `tests/test_step3_wrapper.py test_T21_m8lo_group_with_a_kept_slot_of_unknown_kind_is_refused`: The refusal of a kept non-role-0 slot of unknown kind in an M8LO group is tested for a role-1 slot only. Change: Parametrize over roles 1, 2 and 3, setting a kept row with an unknown treatment (exact, fill on role 2 or 3), and assert ValueError.
- (minor) `tests/test_step3_wrapper.py test_T21_rows_must_cover_every_slot_exactly_once_in_order; receiver_m8.py wrap_schedule frames/keep shape check`: The frames/keep shape check is untested. The existing case passes frames[:-1] and keep[:-1] together with the full rows, so the rows check fires instead. Change: Add cases with frames of n-1 rows and keep and rows of n, with frames of n+1 rows, and with a 1-D frames array, each expecting ValueError.
- (minor) `tests/test_step3_wrapper.py; receiver_m8.py GroupFacts.stratum_of`: The prov column is exercised only through stratum() and check_la(). No test sends an idle-by-provenance group through GroupFacts, group_strata and wrap_schedule. Change: Add a wrap_schedule test with GroupFacts(prov=['text','idle',...]) where the idle row has margin8 = 2.0: it must be untouched and counted in S1_idle.

## Spec issues found by the builders and fixers (for the freeze commit; numbered text changes, none edited silently)

1. Step 1, section 1.2 V4 (timing csv checks) vs 1.1 (first rows may be untimestamped) (blocking: False).
   Issue: The clause 'at least 99 percent of rows timestamped' is length dependent. The spec says 3 to 9 leading rows without a timestamp are normal, so any csv under about 300 to 900 rows fails the clause by construction. Literal result on the real Dec-5 scout csvs with a readable receipt: 11 of 30 fail ONLY this clause (4 of them among the 22 cells of fixture clock_scout.csv, which the spec's own feasibility check treats as K1 cells; 61 to 102 rows, 3 to 9 empty rows). They get K2 under the literal rule. Effect is small (K1 minus K2 below 30 us) and registered 1200 s cells (about 6000+ rows) are not affected, but 1.2 and the 1.5 feasibility text disagree.
   Proposed text: V4: the rows without a timestamp are exactly the leading rows (at most 16 of them); of the remaining rows at least 99 percent are timestamped; rows contiguous; sum(sample_pairs) == receipt.sample_pairs; timestamps strictly increasing within a segment.

2. Step 1, section 1.2 V4 (strictly increasing within a segment) (blocking: False).
   Issue: The clause is vacuous for 240 or 360 sample packets: a timestamp decrease of any size already produces a level change above 1 ms (a break and a new segment) or is covered by the 1 ms scatter bound, so no csv of such packets can violate it. I could only build a violating case with a 1-sample packet followed by a packet timestamped 100 us earlier.
   Proposed text: Either delete the clause or state it per packet: receiver_unix_ns of consecutive timestamped rows within one segment increases (a decrease of any size is a V4 failure, evaluated before the segment split).

3. Step 1, section 1.5 K2 / 1.2 (receipt without a usable timestamp pair) (blocking: False).
   Issue: Only the receipt max_abs_timestamp_jump_ns >= BREAK_NS case has a name (clock_break_no_csv). A receipt with no first/last timestamp pair is not covered: 7 of the 39 Dec-5 scout cells are zero-length wavs (44 bytes, sample_pairs 0, csv without rows) with a receipt that passes V1/V2 and no K2 points. Implemented as flag no_clock_points: no clock map, tier A3, no span (covers nothing, so the groups are S7), the cell counts as recorded/no_lock. The flag csv_unusable for a failed V4 is likewise not named.
   Proposed text: Add to 1.5 after K2: 'A receipt without first/last timestamp pairs gives no K2 (flag no_clock_points); a csv that fails V4 is flagged csv_unusable.' Add to 1.2: 'A cell with sample_pairs == 0 has no recording: it is excluded like a V1 failure (its time is S7) and is not counted as no_lock.'

4. Step 1, section 1.2 V1/V3 for a no_receipt cell (blocking: False).
   Issue: V1 compares the wav length with receipt.sample_pairs; with no receipt there is nothing to compare and V2 cannot be evaluated, so a truncated or corrupt no_receipt wav cannot be detected. Implemented: header check plus a whole number of sample pairs, otherwise v1_failed.
   Proposed text: V3: for a no_receipt cell V1 checks only the 44-byte PCM header and a whole number of sample pairs; the cell is kept with tier A3 and K3, and listed as unverified (neither length nor hash is checked).

5. Step 1, section 1.2 V1 (shorter wav = truncated) / 1.1 stem regex (blocking: False).
   Issue: Two small literal-reading points settled in code. (a) 'A shorter wav is truncated' is applied by byte length, so a wav cut inside a sample pair is truncated, not v1_failed (both are excluded). (b) The stem regex ^...Z$ in Python also accepts a trailing newline; implemented with fullmatch.
   Proposed text: V1: a wav whose PCM payload has fewer bytes than 4 * receipt.sample_pairs is truncated (including a cut inside a sample pair); more bytes is a failure. Stem: match with fullmatch (or \Z), not '$'.

6. Step 1, section Fixture kd_cells.csv, column spread_1p4826_mad_s (blocking: False).
   Issue: For the one cell with an even n (jl1edu 22:00:59, 920 units) the column reads 0.039314 (an averaging median); the rule of 2.4 / check C1 (lower median, index (n-1)//2, integer ns) and fixture c1_spread.json give 0.039313, which m1lib reproduces for all five cells. The other four cells agree in both fixtures to 6 decimals.
   Proposed text: Regenerate the column with the lower median, or note in MANIFEST.json that kd_cells.csv uses numpy.median for the spread and c1_spread.json is the normative value.

7. Step 1, section Fixture dryrun_keys.csv, column complete_lag_ms (blocking: False).
   Issue: The column is not defined in any spec text; 2.8 only says 'lag 0 ms' for t_complete vs t_ref. I read it as (t_complete - t_ref) // 10^6; it is 0 for all 552 groups of the pair run and for all 279 overlap groups.
   Proposed text: Add to 6.2 or the fixture notes: complete_lag_ms = (t_complete - t_ref) in whole ms (0 when phase 2 is the last phase to arrive).

8. Step 1, section 3.3 (late conflicts and merged_any) (blocking: False).
   Issue: A copy that conflicts only beyond the cutoff is dropped from merged_any but not from merged_in, so complete_in can be true while complete_any is false (a group 'IN' whose unit is later missing from the labels, which use merged_any). The spec states 'conflict is a retrospective integrity rule' only for copies admitted by the cutoff; behaviour beyond the cutoff is the literal reading (and matches GroupStore for complete_any). Expected 0 on real data (conflicts 0 on Dec-4).
   Proposed text: State in 3.3: 'complete_in does not imply complete_any when a conflicting copy arrives after the cutoff (late_conflict); the group stays IN, the unit is dropped from the label units, and late_conflicts is counted in check C8.'

9. Step 1, section 1.1 receipt fields (sample_rate_hz) / 1.2 V1 (blocking: False).
   Issue: The text says sample_rate_hz 'must be 48000' but names no state for a receipt that violates it, and no code or test reads the field (the wav header rate IS checked in V1, reason bad_header). Policy invented by the builder would be a spec decision, so nothing was implemented.
   Proposed text: V1: a receipt whose sample_rate_hz is present and not 48000 fails V1 (reason receipt_rate_not_48000); a receipt without the field is not failed by it. (Alternative: say that the clause is covered by the 44-byte wav header check.)

10. Step 1, section 1.2 V4 (strictly increasing within a segment) (blocking: False).
   Issue: The clause is nearly vacuous for 240 or 360 sample packets: a timestamp decrease of any size either produces a level change above 1 ms (a break and a new segment) or is a small level step. A violating case needs a 1-sample packet followed by a packet timestamped 100 us earlier (used in test_T1_v4_refusals).
   Proposed text: Either delete the clause or state it per packet: receiver_unix_ns of consecutive timestamped rows within one segment increases (a decrease of any size is a V4 failure, evaluated before the segment split).

11. Step 1, section 1.2 V1 (a wav shorter than 44 bytes; shorter wav = truncated) / 1.1 stem regex (blocking: False).
   Issue: (a) A wav shorter than the 44-byte header has no stated state: the code gives v1_failed (reason bad_header), while 'a shorter wav is truncated' could also be read to cover it (both are excluded, so the effect is the label only). (b) 'A shorter wav is truncated' is applied by byte length, so a wav cut inside a sample pair is truncated, not v1_failed. (c) The stem regex ^...Z$ in Python also accepts a trailing newline; implemented with fullmatch.
   Proposed text: V1: a wav shorter than 44 bytes fails V1 (reason bad_header). A wav whose PCM payload has fewer bytes than 4 * receipt.sample_pairs is truncated (including a cut inside a sample pair); more bytes is a failure. Stem: match with fullmatch (or \Z), not '$'.

12. Step 1, section 2.2 (failed read, pread64 or lseek results) (blocking: False).
   Issue: The rule for a syscall on the wav that returns a negative value is stated for read only by the words 'read(WAV,...,n) = r advances the file offset' and the r >= 0 condition; a negative pread64 or lseek result is unstated. The code ignores any such call (no offset change, no pos change), and the new tests pin that. Real strace logs of the Dec-4 cells contain none.
   Proposed text: Add to 2.2: 'A read, pread64 or lseek on the wav that returns a negative value (an error) changes neither the file offset nor pos; it is ignored.'

13. Step 2, section 6.2 (units_<kHz>.json npz_sha256) and 6.7 byte-identity of outputs (blocking: False).
   Issue: The spec records npz_sha256 and speaks of reproducible outputs, but does not say how the npz containers are written. numpy.savez and savez_compressed stamp the wall-clock time into every zip member, so the same arrays give a different sha256 on every run and npz_sha256 and any manifest hash of it would never repeat. Not blocking: I wrote a deterministic writer (fixed member date 1980-01-01, fixed create_system and external_attr, deflate level 6, member order as in the 6.2 field lists, no extra fields).
   Proposed text: Add to 6.2: 'keys_<kHz>.npz and units_<kHz>.npz are written by a deterministic zip writer: members in the order of the field lists above, each stored as .npy with fixed member timestamp 1980-01-01 00:00:00, fixed create_system and permissions, deflate level 6. The same arrays give the same sha256 on every run and python/numpy version.'

14. Step 2, section 6.2 (keys_<kHz>.npz rescue) and 3.6 item 4 (blocking: False).
   Issue: rescue is both a stored field and a rule recomputable from choice, alt_choice and margin5. The spec says consumers test rescue and never choice > 0, but not what happens when the stored rescue disagrees with the rule (a hand-edited or buggy file). I implemented it as a reported anomaly (rescue_field_mismatch, listed counters, no effect on any status) and use the stored field as the count. That is a policy choice and not a spec requirement, hence the flag. Not blocking.
   Proposed text: Add to 6.2: 'A consumer recomputes rescue from choice, alt_choice and margin5 (float32 value) and compares it with the stored field; a difference is reported as the anomaly rescue_field_mismatch with the counters, it does not refuse the file and the stored field is the one counted' (or, if the owner prefers, state that it refuses with a named reason).

15. Step 2, section 3.5 and 6.2 (prev_used, context hint ownership) (blocking: False).
   Issue: The context rule R_complete is described in 3.5 and the keys file stores prev_used, but the spec does not name the module that owns the hint computation (pass-1 of c-1 without chaining). Step 1 (context.py) and Step 2 (keys.pass1_prev_unit, needed for real-data replay tests) each compute it. Both are pinned to the worked example (prev_unit 48372) but could drift apart. Not blocking.
   Proposed text: State in 3.5 that context.py owns R_complete and that keys.key_group only receives prev_unit (or None) and records prev_used; a test in the driver step compares the two computations on the 552-group pair.

16. Step 2, section ROLE1-TRUTH-SPEC 3.1 (groups_<kHz>.csv, conditional required columns) (blocking: False).
   Issue: The spec requires window_ms and edge 'when labels_<kHz>.json exists' but does not say where that file is looked for. Implemented in interface.groups_required_for as the literal reading: a file labels_<kHz>.json in the block output directory next to groups_<kHz>.csv. An alternative reading is 'listed in report.json outputs for that frequency'; the two can differ for a block whose report lists the file but whose directory lacks it. Not blocking.
   Proposed text: Add to 3.1: 'labels_<kHz>.json exists' means a file of that name is present in the block output directory that holds groups_<kHz>.csv (state instead 'is listed under outputs in report.json for that frequency' if that is the intent).

17. Step 2, section ROLE1-TRUTH-SPEC 3.1 (sidecar checks) and LISTEN-SESSION-SPEC 2.2 item 3 (blocking: False).
   Issue: The spec names the reason manifest_mismatch only for a sha256 that does not match. It names no reason id for a units sidecar whose frequency_khz differs from the frequency read, or whose cutoff D_MS or LAMBDA_MS (or base) differs from {t_ref, 4000, 0}. The builder chose manifest_mismatch for a frequency_khz mismatch and constants_mismatch for a cutoff mismatch, both run-level (exit 2); the choice lives only in the units.check_sidecar docstring and in tests. Not blocking.
   Proposed text: Add to 3.1: 'a sidecar frequency_khz that differs from the frequency read is the refusal manifest_mismatch; a sidecar cutoff that differs from {base: t_ref, D_MS: 4000, LAMBDA_MS: 0} is the refusal constants_mismatch; both exit 2.'

18. Step 2, section ANALYSIS-SPEC 6.2 and ROLE1-TRUTH-SPEC 3.1 (units_<kHz>.json member names) (blocking: False).
   Issue: The spec lists the sidecar contents in words (frequency_khz, cutoff {base, D_MS, LAMBDA_MS}, npz_sha256, the cell stems with their input hashes, the manifest commit and the spec sha256) but gives no key names for the cell list or the per-cell input hashes. The builder chose: cells (list of objects with stem, wav_sha256, receipt_sha256, timing_csv_sha256 (may be null), data_units_npz_sha256, msc_bin_sha256), manifest_commit (40 hex or null for an uncommitted manifest such as the Dec-4 dry run) and spec_sha256; the reader requires exactly these keys. They are checked against dev_inputs.json for the Dec-4 cells but not against any spec text. Not blocking, but the driver and the consumers must agree on them.
   Proposed text: Add to 6.2: 'units_<kHz>.json has exactly the members frequency_khz, cutoff, npz_sha256, cells, manifest_commit and spec_sha256; cells is a list sorted by stem of objects with exactly stem, wav_sha256, receipt_sha256, timing_csv_sha256 (null when the cell has no timing csv), data_units_npz_sha256 and msc_bin_sha256; manifest_commit is the 40-hex commit id of the committed block manifest (null only for an uncommitted manifest).'

19. Step 3, section ANALYSIS-SPEC 3.12 (rule RF wording) (blocking: False).
   Issue: The text speaks of ks[11..15] being withheld, but the pinned receiver (keyed_timeline plus scheduler) builds role-1 fill words and, through them, role-2/3 solved words from ks[11..15] before any gate. A wrapper cannot withhold the bytes from the receiver. It can only discard the slots afterwards. The spec should say this explicitly, and should say that frames of non-kept slots must not carry ks[11..15] content (which this wrapper enforces by zeroing).
   Proposed text: RF is a post-filter on the pinned scheduler output: in every accepted group that is not M8-usable, role-1 FILL and role-2/3 SOLVED slots become CONCEAL with keep cleared, and the frame of every non-role-0 slot of that group is zero.

20. Step 3, section LISTEN-SESSION-SPEC 3.5 and ANALYSIS-SPEC 6.5 (pin row, pins.json) (blocking: False).
   Issue: pins.json lists receiver_m8.py only under not_yet_pinned (exists false). There is no pin row and I did not write one. The pin step needs a sha256 after the final edit of the module. The current sha256 is aa838673bdedb6fb8e4b0bf3baa5326d692818d8746775e48c1fd4a478e65344, and it changes with any edit.
   Proposed text: Pin receiver_m8.py at the freeze step by the pin script, after the last edit, and add its row to LISTEN 3.5.

21. Step 3, section LISTEN-SESSION-SPEC 3.3 (interpreters) (blocking: False).
   Issue: The pinned scheduler's solved-word builder (examples/dec03/syn/syn_listen.py put_gain) raises OverflowError under python3 (3.13, numpy 2.5.3) and works only under work/venv311 (numpy 1.26.4). Any test or tool that runs the pinned scheduler with solver output must use venv311. The wrapper itself is numpy-1/2 neutral, and both interpreters give identical output.
   Proposed text: State in 3.3 that the generator and any code that runs scheduler.schedule with solver records runs under work/venv311/bin/python, and that receiver_m8.py is interpreter-neutral.

22. Step 3, section LISTEN-SESSION-SPEC 4.2 item 3 and B13/UT23 (FC18 fixtures) (blocking: False).
   Issue: The FC18 fixtures in results/spec-evidence/listen/ hold counts only, not per-slot data. The development sets store no usable margin8. The FC18 strata are therefore declared (the perturbed groups are called M8LO) rather than computed. I reproduced the counts with the pinned receiver and the stored solver records. Separately, real margin8 from the pinned solve_group gives 9 accepted rows below 5.0 on the span (5 genuine M8LO and 4 alternative-candidate acceptances, as in stage 1e).
   Proposed text: Record in the spec that the FC18 strata are declared, and that real-margin8 behaviour is tested on the Dec-4 merged pair (495 / 0 / 11) and on the real-margin span.

23. Step 3, section ANALYSIS-SPEC 3.12 and 4.2 (what an M8LO group's log should show) (blocking: False).
   Issue: The spec does not say what the decision rows and their reason text must be in an M8LO group. Slots the pinned policy concealed itself keep solver-dependent reason text and evidence columns (lsf_solved, v1_pass, v3_conf, gain_solved), which depend on ks[11..15] through the role-1 fill word. If the log must also be invariant, a rule is needed.
   Proposed text: Decisions are slot, treatment and kept frame. Reason text and evidence columns of an M8LO group are solver log and are not part of the invariance gate, or alternatively are overwritten with a role-only constant.

24. Step 3, section ANALYSIS-SPEC 3.12 rule RF and LISTEN-SESSION-SPEC 4.2 item 3 (reason strings) (blocking: False).
   Issue: Neither text names a reason string or a treatment name for a slot the wrapper conceals. The builder chose treatment 'conceal' with reasons m8lo_role1_fill, m8lo_role2_solved and m8lo_role3_solved. The generator's fill_m8lo and null-pair logic read treatments only, so this is harmless today, but the choice should be recorded so a later reader does not look for a treatment named fill_m8lo.
   Proposed text: A slot concealed by rule RF has treatment conceal and the reason m8lo_role1_fill, m8lo_role2_solved or m8lo_role3_solved (a function of the role alone); consumers read the treatment, never the reason text.

25. Step 3, section LISTEN-SESSION-SPEC 4.2 item 4 and 6.3 (fill_m8lo) (blocking: False).
   Issue: Item 4 defines fill_m8lo as the role-1 ACELP-class slots of M8LO groups, what the ungated receiver would have filled. 6.3 defines fill_slots as role-1 slots of mode class ACELP or INACTIVE and fill_m8lo as the same count over the M8LO groups. 'ACELP-class' in item 4 is not said to include INACTIVE, and the text does not say which module owns the counter. The wrapper report carries fill_m8lo per 6.3 over the schedule it is given (class ACELP or INACTIVE, independent of what the wrapper removed). The per-excerpt and per-programme figures stay with the generator.
   Proposed text: fill_m8lo = the number of role-1 slots of the M8LO groups of the window whose mode class is acelp or inactive (frame_policy.is_acelp_class), as in 6.3; receiver_m8.py reports it for the schedule it wraps and the generator reports it per excerpt from its own window count.

26. Step 3, section LISTEN-SESSION-SPEC B13 (last clause) and ANALYSIS-SPEC T21 (blocking: False).
   Issue: 'The wrapper changes no slot' on a re-pinned scheduler with the gate built in is true for the keep flag, the treatment, the reason and every kept frame. It is not true byte for byte on the frame array, because the wrapper zeroes the frames of not-kept non-role-0 slots of M8LO groups (a gated scheduler that leaves content in them keeps it otherwise). No emitted bit differs: write_g192 ignores frames with keep False. The new test pins this exactly.
   Proposed text: If a pinned scheduler is ever re-pinned with the gate built in, the wrapper changes no keep decision, treatment or kept frame (the frames of not-kept slots are not part of the output stream and the wrapper zeroes them in M8LO groups).

27. Step 3, section LISTEN-SESSION-SPEC 3.5 and ANALYSIS-SPEC 6.5 (pin row, pins.json) (blocking: False).
   Issue: pins.json lists receiver_m8.py only under not_yet_pinned and no pin row exists. The pin step needs a sha256 after the final edit of the module. The current sha256 is 2718b57387e9e35a81605e5bfac1ad142b558fee3b305b935ce3f01fa0cee6f5 and changes with any edit.
   Proposed text: Pin receiver_m8.py at the freeze step by the pin script, after the last edit, and add its row to LISTEN 3.5.

28. Step 3, section LISTEN-SESSION-SPEC 4.2 item 3 and B13/UT23 (FC18 fixtures) (blocking: False).
   Issue: The FC18 fixtures hold counts only, not per-slot data, and the development sets store no usable margin8. The FC18 strata are therefore declared (the perturbed groups are called M8LO). Real-margin8 behaviour is tested separately on the Dec-4 merged pair (495 / 0 / 11) and on the real margin8 of the span (9 accepted rows below 5.0).
   Proposed text: Record in the spec that the FC18 strata are declared, and that real-margin8 behaviour is tested on the Dec-4 merged pair and on the real-margin span.

