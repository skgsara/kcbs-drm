# Stage 2, step 6 (role1_audit.py): independent verification record (2026-12-06)

Status: accepted by an independent re-verifier after one fix round. Workflow `wf_aec32e11-f0b` (4 agents: builder,
verifier, fixer, re-verifier). Files: `role1_audit.py`, `test_role1_audit.py` (both in `examples/dec05/m1-capture/`).

| item | value |
|---|---|
| re-verifier verdict | accept |
| tests | 48 passed, 0 failed, 0 skipped (about 70 s; from the module directory and from the repo root) |
| first verifier | accept_with_changes, 15 findings, mutation 156 planted / 127 caught |
| re-verifier mutation sampling | 86 planted / 84 caught; the 2 survivors are provably equivalent (X27: 0xBB & 0x58 is nonzero; Z11: redundant condition) |
| all 10 earlier major findings | closed (each re-planted and caught by the named test) |

Independent re-derivation (a script that does not import the module) reproduces counts, bounds and planted-control
figures with 0 mismatches: dev0448 H_g 1.07 %, H_c 4.44 %; dev1246 H_g 0.86 %, H_c 5.06 %; Dec-4 merged pair H_g 2.63 %,
H_c 7.86 %, tier partial, RR1; the three planted-key sha256 values are reproduced.

Not run, as declared by the builder: the pytest suite under the pinned interpreter (work/venv311 has no pytest; only
`--selftest` ran there, exit 0, ok true for the three sets); the suite runs under python 3.13 / numpy 2.5.3 with the
interpreter pin satisfied through a seam, and the CLI under python 3.13 correctly refuses with interpreter_mismatch.
`--rf-gate gated` is refused until the pin script adds a receiver_m8 row; the gated path is tested through a stand-in.

## Residual minor findings

- (minor) `role1_audit.py role0_gate (stratum rows of role0_gate); ROLE1-TRUTH-SPEC 3.8 (role0_gate key list) and 4.5`: The e8f7 count is closed, but the stratum rows of role0_gate now carry two keys that the 3.8 key list does not name: groups_no_transform_word and no_transform_e8f7_words. TS25 allows them as an optional pair. Change: Spec edit, not code: add the two keys to the role0_gate row key list in 3.8, and state the population as the role-0 present words of modes 0xE8-0xF7 in the groups of the stratum with no TCX20 or HQ role-0 word. The module's groups_no_transform_word counts every group with no TCX20 or HQ role-0 word, and fixture role0_gate.json defines it the same way. 4.5 glosses it more narrowly as groups whose only transform-like words are 0xE8-0xF7.
- (minor) `role1_audit.py t8_rows, condition 's not in edge_starts and s * 1000 in music' in the programme loop`: The edge_starts test in the programme loop is redundant, because music already excludes edge windows. Z11 (condition dropped) survives all 48 tests. Change: No action needed. Optionally drop the redundant condition, or keep it as a guard.
- (minor) `mutant X27 (record may start at a fill block)`: X27 survives and is provably equivalent: a fill block has b0 = 0xBB, and 0xBB & 0x58 = 0x18 is nonzero, so the header test rejects it anyway. Change: None.
- (minor) `test_role1_audit.py spec_plant and PLANTED_KEY_SHA256`: The planted-key pin is a hash of an in-file transcription of 4.1 and covers only the three development sets. Change: None.

## Spec issues for the freeze commit (numbered text changes; none edited into the specs)

1. Section 6.5 template P1S versus 6.7 W1 (blocking: False).
   Issue: The P1S template 'This CRC-verifies the 16-byte key of the <V> verified groups, which contains bytes 12-15.' contains the bare word 'verified'. W1 allows 'verified' only as 'CRC-verified groups, <count>'. The generated sentence is therefore the literal template and the TS20 wording check needs a special case.
   Proposed text: P1S: 'This CRC-verifies the 16-byte key of the <V> CRC-verified groups, which contains bytes 12-15.' (and the same in sentences_dev.json).

2. Section 6.6 FB3 versus fixture sentences_dev.json (blocking: False).
   Issue: sentences_dev.json shows the FB2 sentence for the variant dev0448_planted_control_failed, while 6.6 and the fb_statement in role1_truth_dev.json give FB3 for a failed planted control. The two fixtures disagree.
   Proposed text: Regenerate the variant row of sentences_dev.json so that fb_sentences holds FB3 for dev0448_planted_control_failed (or state that the variant is FB2 and change the truth fixture).

3. Section 3.8 rescue (blocking: False).
   Issue: 3.8 says the rescue entries are 'each as counter, alt_choice, margin5', but the fixture (choice_minus1 in the Dec-4 row) also holds accepted, and the T2 print of rescue rows needs choice and margin8.
   Proposed text: rescue ({count, list, choice_minus1}): list entries are {accepted, alt_choice, choice, counter, margin5, margin8}; choice_minus1 entries are {accepted, alt_choice, counter, margin5}.

4. Section 3.8 and 3.13 outputs of a frequency that is not measured (blocking: False).
   Issue: The spec says role1_truth_<kHz>.json is also written for a frequency that is not measured, but does not say whether status_<kHz>.csv, role1_report_<kHz>.txt and the manifest entries exist for it. I write the truth json and the report text only, with status_csv_sha256 null, and role1_manifest.json lists exactly the files written.
   Proposed text: A frequency that is not measured writes role1_truth_<kHz>.json (measured false, reasons, fb_statement) and role1_report_<kHz>.txt; it writes no status_<kHz>.csv and its status_csv_sha256 is null.

5. Section 3.12 and 3.13 run-level refusal ids and selftest exit codes (blocking: False).
   Issue: The refusal list names 'session-manifest.json missing or malformed' and the gated rf gate without a receiver_m8 pin row, but gives no reason ids, and no exit code is fixed for a --selftest fixture mismatch. I used session_manifest_missing, session_manifest_malformed and rf_gate_refused (exit 2, role1_refusal.json {reasons}), and exit 1 for a selftest mismatch.
   Proposed text: Add the ids session_manifest_missing, session_manifest_malformed and rf_gate_refused to the refusal list of 3.13, and state: --selftest exits 0 when every fixture reproduces, 1 when one does not, 2 on a refusal.

6. Section 7.5 visibility of a wrong byte of ks[0..10] (blocking: False).
   Issue: The text says 'one wrong byte per draw, numpy default_rng([20261207, set_index, counter, j])' but not how the wrong byte is drawn. The visibility table reproduces only when the new byte is drawn with rng.integers(0, 256) and redrawn until it differs from the true byte, as 4.1 does for the planted bytes.
   Proposed text: 7.5 and TS19: 'one wrong byte per draw: new = int(rng.integers(0, 256)), redrawn until different from ks[j]'.

7. Section 6.5 P1S vs 6.7 W1 (blocking: False).
   Issue: The P1S template contains the bare word 'verified', which W1 forbids outside CRC-verified wording.
   Proposed text: Add P1S to the W1 exception list, or reword the P1S template.

8. Section 6.6 FB3 vs sentences_dev.json FB2 (planted_control_failed variant) (blocking: False).
   Issue: The fixture labels the planted_control_failed variant FB2, but 6.6 assigns it FB3. I generate FB3.
   Proposed text: Align the fixture label and the 6.6 sentence id.

9. Section 6.6 FB3 (blocking: False).
   Issue: 'Its output is withheld' conflicts with what 3.8 and 3.13 imply is written (truth JSON with null bounds, report text, status csv).
   Proposed text: State exactly which of the five outputs are written when planted_control_failed.

10. Section 3.8 rescue entries (blocking: False).
   Issue: The field list of a rescue.list entry is not given. I write accepted, alt_choice, choice, counter, margin5 and margin8.
   Proposed text: List the fields of a rescue.list entry.

11. Section 3.8 / 3.13 not-measured frequency (blocking: False).
   Issue: The spec does not say which outputs, if any, a not-measured frequency writes (status csv, manifest entry).
   Proposed text: State that a not-measured frequency writes the truth JSON and report text, and that no status csv is written (or the opposite).

12. Section 3.12 / 3.13 refusals and selftest exit codes (blocking: False).
   Issue: Run-level refusal ids (session_manifest_missing, session_manifest_malformed, rf_gate_refused) and the --selftest exit codes (0, 1, 2) are not named.
   Proposed text: Add these ids and codes to the refusal list and the CLI section.

13. Section 7.5 draw of the wrong byte (blocking: False).
   Issue: It is not stated what happens when the drawn wrong byte equals the true byte. I redraw until it differs.
   Proposed text: Add 'redraw until different'.

14. Section 3.8 / 4.5 role0_gate row keys (blocking: False).
   Issue: 4.5 says the no-transform e8f7 word count is printed and T11 is generated from the JSON, but the 3.8 role0_gate row key list has no key for it (nor for groups_no_transform_word).
   Proposed text: Add groups_no_transform_word and no_transform_e8f7_words to the role0_gate stratum row keys in 3.8.

15. Section 4.5 (blocking: False).
   Issue: 'the number of such words' is ambiguous (which roles, which groups, present words or all words). I count the role-0 present words of modes 0xE8-0xF7 over all untested groups of the stratum.
   Proposed text: State the population: role-0 present words of modes 0xE8-0xF7 in untested groups of the stratum.

16. Section 3.1 / 3.12 key names (blocking: False).
   Issue: The key names of block.json ('manifest') and of the report 'pins' object (hard_pins, info_only) are not named in this spec. I took them from ANALYSIS-SPEC.
   Proposed text: Name the keys or cite the ANALYSIS-SPEC section.

17. Section 3.1 constants_mismatch (blocking: False).
   Issue: 'Equal across blocks' is redundant with 'equal to the values above', so the cross-block refusal cannot be reached as a distinct case unless the cross-block check runs first. The module now does that and gives its own detail.
   Proposed text: Say that the cross-block comparison is made first and reports its own detail, or drop the cross-block clause.

## Conformance gaps listed by the re-verifier

- 3.8: the role0_gate stratum rows hold two keys beyond the spec list (groups_no_transform_word, no_transform_e8f7_words). They are needed by 4.5 and T11 and are allowed in TS25. The spec should name them.
- 4.5: 'the number of such words' is ambiguous. The module counts the role-0 present words of modes 0xE8-0xF7 in all untested groups of the stratum.
- 6.5 P1S template contains the bare word 'verified', while W1 allows it only as CRC-verified. The tests allow it in P1S.
- 6.6 FB3 versus the sentences_dev.json variant label FB2 for planted_control_failed (module generates FB3). The FB3 'output is withheld' wording also conflicts with the files 3.8 and 3.13 imply.
- 3.8 and 3.13: the outputs of a not-measured frequency (no status csv) and the field list of a rescue.list entry are not specified.
- Run-level refusal ids (session_manifest_missing, session_manifest_malformed, rf_gate_refused) and the --selftest exit codes are not named in the spec.
- 3.1 constants_mismatch: 'equal across blocks' is redundant with 'equal to the values above'. The module now compares across blocks first and gives its own detail, so the cross-block refusal is reachable (Z06, the old order, is caught by TS13).

## Deviations declared by the builder and fixer

- Tests run under python 3.13 / numpy 2.5.3 / scipy 1.18.1 (the available pytest stack). The interpreter pin of 3.12 (py3.11, numpy 1.26.4, scipy 1.13.1) is satisfied through the `interpreter` seam of run_audit and main; the CLI run under py3.13 correctly refuses with interpreter_mismatch (exit 2). Under the pinned venv311 only `--selftest` was run (ok true).
- A frequency that is not measured writes role1_truth_<kHz>.json (measured false, reasons, fb_statement) and role1_report_<kHz>.txt but no status_<kHz>.csv; its status_csv_sha256 is null (spec silent, see spec_issues).
- rescue.list entries carry accepted, alt_choice, choice, counter, margin5 and margin8, and choice_minus1 entries carry accepted, alt_choice, counter, margin5. This follows the fixture role1_truth_dev.json (which has accepted) and the report text, and is a superset of the spec's counter, alt_choice, margin5.
- Run-level refusal ids session_manifest_missing, session_manifest_malformed and rf_gate_refused are my own: the spec names the cases but gives no ids.
- `--selftest` exits 0 when all three sets reproduce, 1 when a fixture does not reproduce, and 2 on a refusal (the spec fixes no code for a mismatch). It prints a JSON result on stdout and writes nothing under results/.
- The planted_control_failed variant of 6.6 is generated as FB3, following the spec text and role1_truth_dev.json (fb_statement). sentences_dev.json shows FB2 for that variant; TS20 compares that variant against the truth fixture's fb_statement and checks only headline and rr_sentence against sentences_dev.json.
- TS20 accepts 'CRC-verified', 'CRC-verifies' and the fixed P1S wording 'the <V> verified groups' as the only uses of 'verified', because the P1S template itself contains 'verified groups' (see spec_issues).
- TS13 and the tree-based tests use good_root(): copies of the six pinned files plus a stand-in decoder whose sha is injected through the traced_sha seam. The real decoder sha 7d3027db...f834ce and the real pin table are checked separately in test_TS13_real_decoder (need_dev).
- Tests run under py3.13 / numpy 2.5.3 / scipy 1.18.1. The 3.11 pin is satisfied through the interpreter seam. test_role1_audit.py also runs --selftest under work/venv311, and it passes.
- A frequency that is not measured writes the truth JSON and the report text but no status csv.
- rescue.list entries carry accepted, alt_choice, choice, counter, margin5 and margin8.
- The run-level refusal ids session_manifest_missing, session_manifest_malformed and rf_gate_refused are my own.
- --selftest exit codes are 0, 1 and 2.
- planted_control_failed is generated as FB3.
- TS20 allows the word 'verified' only in CRC-verified wording and in the P1S template.
- The tests use a good_root() stand-in decoder.
- The role-0 gate e8f7 count is the role-0 present words of modes 0xE8-0xF7 over all untested groups of the stratum. The two extra keys on each stratum row (groups_no_transform_word, no_transform_e8f7_words) go beyond the 3.8 key list. TS25 allows them as optional role0_gate keys.
- load_session checks that constants are equal across blocks before it checks them against the expected values. The refusal id is the same, constants_mismatch, but the detail differs ('what': 'constants differ across blocks').
- X27 (mutant that lets a record start at a fill block) is equivalent, because 0xBB & 0x58 != 0. No test is added.
- Test infrastructure additions: BlockSpec.group_windows (window_ms and edge columns in the groups csv) and a FakeAudit stub of ra.audit_table for the planted-control test.
- The selected synthetic planted-control tests use many contiguous groups (n_junk=800), because spacing >4 on contiguous counters leaves only about 1/7 of groups plantable.
