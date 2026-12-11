# scripts/

This folder has the project's Python tools. It has no subfolders. The tools work on
[KCBS-2](../docs/glossary.md#kcbs-2), the DRM (Digital Radio Mondiale) shortwave service of North Korea's Korean
Central Broadcasting Station (KCBS). They read I/Q (in-phase and quadrature) recordings and receiver dumps, rebuild
data units and groups, recover the scrolling text and the text keys, read and decode EVS (Enhanced Voice Services)
words, render audio, and run the audits and benchmarks that the results under [`../examples/`](../examples/) cite.
Most scripts are run from the repository root, for example
`python scripts/receive_drm_iq.py recording.wav work/my-reception`; how to run the receiver is on the
[front page](../README.md#receive-a-recording-from-iq). Terms are defined in the [glossary](../docs/glossary.md).
The terms this page uses most are [group](../docs/glossary.md#group), [data unit](../docs/glossary.md#data-unit),
[word](../docs/glossary.md#word), [role](../docs/glossary.md#role), [key](../docs/glossary.md#key) and
[mask](../docs/glossary.md#mask).

This page was generated on 2026-12-11 from each script's own docstring. For three scripts whose docstring is one line,
`estimate_kcbs_music.py`, `estimate_kcbs_speech.py` and `kcbs_music_waveform.py`, the row also uses facts from the
code. A script's docstring is the authority; if the two differ, trust the docstring and correct this page.

## What may be changed

Every script has one of these statuses. Frozen, pinned and M1-pipeline scripts are not edited, and clean-room scripts
are not read (rules in the brief named below). [M1](../docs/glossary.md#m1) is the project milestone for shipping
the music path. The readability pass of 2026-12-11 edited only free scripts, and only their docstrings, with their
tests run before and after.

| Status | Meaning | Count |
|---|---|---|
| frozen, pinned | Frozen since 2026-12-02 and hash-pinned: `group_text_keys.py` (`ACCEPT_MARGIN = 5.0`). Never edited. It is also offered under GPL-2.0-or-later through [`group_text_keys.py.license`](group_text_keys.py.license). | 1 |
| pinned | Its sha256 is in a pin table of the M1 pipeline (`examples/dec05/m1-capture/results/spec-evidence/*/pins.json` or `*/MANIFEST.json`, or the pin tables of `ANALYSIS-SPEC.md`, `ROLE1-TRUTH-SPEC.md`, `LISTEN-SESSION-SPEC.md`) or in a committed `MANIFEST.sha256`. Editing it breaks that pin. Not edited. | 19 |
| M1 pipeline | Not pinned, but the registered M1 pipeline imports or runs it, so its output is part of a registered result. Not edited. | 3 |
| hash recorded | A results file under `examples/` or `docs/` records its sha256 (for example a `runtime-files.json`). Editing it makes that recorded sha256 stale, so the readability pass left these unchanged. Two of them were later edited so that they run under NumPy 2 ([below](#two-hash-recorded-scripts-edited-for-numpy-2-2026-12-11)). | 69 |
| clean room | Under the clean-room rule: no agent reads its source (hashing and running it as a black box are allowed), so it is listed by name only. Four of them are also hash-pinned and marked "clean room, pinned": `parse_text_records.py`, `recover_carousel_keys.py`, `salvage_msc_packets.py` and `tail_fill_audit.py` (in `examples/dec01/b0-carousel/MANIFEST.sha256`; `tail_fill_audit.py` also in the M1 listening-session pins). | 9 |
| free | None of the above. It may be edited, with its tests run before and after. | 36 |

The status was computed from the pin tables and manifests on 2026-12-11. The full rules are in the current brief,
[`../docs/next-session-upstream-prep-2026-12-11.md`](../docs/next-session-upstream-prep-2026-12-11.md) ("Do not
change").

### Two hash-recorded scripts edited for NumPy 2 (2026-12-11)

With the owner's go-ahead, two hash-recorded scripts were edited on 2026-12-11 so that they run under NumPy 2:
`evs_direct_fd_bwe.py` and `evs_direct_tbe.py`. Both read fields from `uint8` octets with `np.where` and used -1 to
mark an absent field. NumPy 1 widened the result to a signed type. NumPy 2 keeps `uint8`, so every call to
`fd_bwe_fields` and `superhighband_spectral_tail` stopped with `OverflowError: Python integer -1 out of bounds for
uint8`. Through `received_acoustic_fields.py`, this also stopped `receive_drm_iq.py` where it writes the acoustic
fields. The edit casts the octets to `int16` before the four `np.where` calls in each file that pair a `uint8` field
with -1, and adds a comment. Nothing else changed.

| Script | sha256 before the edit | sha256 after the edit |
|---|---|---|
| `evs_direct_fd_bwe.py` | `e972f7df2c0efa196bf3bdb7879a3047b291641df2c69fd6acf27cdcb89a6467` | `3e91d0bf508312cec1061b818657c7ebe106e53efcd2f198c29882f76a17cb11` |
| `evs_direct_tbe.py` | `2a9c84394b2383cc8eec812f42671c0ade9a6b83c641b48ace42a7ecd80571b0` | `9903dc11714c9e517184201c2cf55d1a275aebbbc42fbbc2d35d26e8a5151c54` |

The results files that record a sha256 of these scripts are not changed, because they name the code that produced
those results. Ten record the "before" sha256 of `evs_direct_fd_bwe.py` and nine that of `evs_direct_tbe.py`. Six
more record another sha256 of `evs_direct_tbe.py`, `caf61198f20de0adf128db617c104c1ddeccbbb34abc2ee9a910be65db82e718`,
which no commit on this branch has.

The edit changes no output. A one-off check, not kept in the repository, ran every field reader of both modules on
the same inputs. The inputs held every value of the octets that the edited lines read (octets 29 and 30 together, or
octet 32), under every combination of the mask bits that gate them, with mode octets that select the field and mode
octets that do not; the other octets were random. The old code under NumPy 1.26.4 and the new code under NumPy
1.26.4 and under NumPy 2.5.5 gave byte-identical results: 100 output arrays, 47,228,940 values. The old code under
NumPy 2.5.5 stopped with the error on every call to `fd_bwe_fields` and `superhighband_spectral_tail`, even with no
input rows. The six test files that reach the edited lines (37 tests) gave the same result for each test under NumPy
1.26.4 before and after the edit. One difference between the NumPy versions remains, on lines the edit did not touch:
for a single slot (an input of shape (33,)), `fd_bwe_fields` returns `codebook0` and `codebook1` as `int64` under
NumPy 1 and as `int16` under NumPy 2, with the same values. For a batch of slots, which is what the receiver passes,
both are `int16` under either version.

The environment note of [`../docs/handoff-2026-12-03.md`](../docs/handoff-2026-12-03.md) ("Python 3.11 with NumPy
1.x for the receiver") predates this edit. Some pinned code still needs NumPy 1: the docstring of
[`../examples/dec05/m1-capture/tests/step3_runner.py`](../examples/dec05/m1-capture/tests/step3_runner.py) says so for
`examples/dec03/syn/syn_listen.py`.

## Scripts by purpose

The "Test" column names the test file named after the script, where one exists. Other test files can cover a script
too; where a docstring has a "Tests:" line, it names them. Twelve free scripts have a blank "Test" column and such a
line:

- [`test_aio_pipeline.py`](test_aio_pipeline.py) covers `kcbs_decode_audio.py` and `partial_frame_quality.py`.
- [`test_capture_layout.py`](test_capture_layout.py) covers `audit_capture_layout.py` and `rf_pulse_check.py`.
- [`test_drm_diversity.py`](test_drm_diversity.py) also covers `drm_msc_cells.py`.
- [`test_key_recovery.py`](test_key_recovery.py) covers `exact_frame_key_attack.py` and `mode_key_attack.py`.
- [`test_march_playback.py`](test_march_playback.py) covers `march_listening_filter.py`.
- [`test_november_recovery.py`](test_november_recovery.py) covers `align_november_evs.py`, `expand_verified_text.py`
  and `repeated_text_keys.py`.
- [`test_speech_reconstruction.py`](test_speech_reconstruction.py) covers `november_speech_reconstruction.py`.

Clean-room scripts are listed by name only.

### Receiver: from I/Q to data units

| Script | What it does | Status | Test |
|---|---|---|---|
| [`demod_iq_window.py`](demod_iq_window.py) | Demodulates an I/Q window or a whole recording and keeps source sample provenance; a timeout of the [Dream](../docs/glossary.md#dream) receiver is recorded, not taken as proof of reception. | hash recorded |  |
| [`drm_diversity.py`](drm_diversity.py) | Clean-room file; not documented here. | clean room | [`test_drm_diversity.py`](test_drm_diversity.py) |
| [`drm_msc_cells.py`](drm_msc_cells.py) | Reads deinterleaved Dream MSC (Main Service Channel) observer blocks ('MSCObs1' format), combines equalized cells and runs the stock 16-QAM (16-point quadrature amplitude modulation) decoder. | free |  |
| [`drm_narrow_lines.py`](drm_narrow_lines.py) | Measures persistent off-grid carriers and subtracts them from pilot-centred DRM I/Q. | hash recorded | [`test_drm_narrow_lines.py`](test_drm_narrow_lines.py) |
| [`drm_row_alignment.py`](drm_row_alignment.py) | Clean-room file; not documented here. | clean room | [`test_drm_row_alignment.py`](test_drm_row_alignment.py) |
| [`drm_sample_clock.py`](drm_sample_clock.py) | Corrects the sample clock of signed 12 kHz pilot-centred I/Q while keeping sample zero. | hash recorded | [`test_drm_sample_clock.py`](test_drm_sample_clock.py) |
| [`drm_sample_clock_measure.py`](drm_sample_clock_measure.py) | Measures the sample-clock error of one centred stereo DRM I/Q file. | hash recorded | [`test_drm_sample_clock_measure.py`](test_drm_sample_clock_measure.py) |
| [`extract_iq_channel.py`](extract_iq_channel.py) | Prepares a stereo I,Q channel from a WAV container or declared raw CF32 file. | pinned | [`test_extract_iq_channel.py`](test_extract_iq_channel.py) |
| [`inspect_drm_signalling.py`](inspect_drm_signalling.py) | Inspects public FAC and SDC blocks in a DRM30 receiver's signalling.bits file, per ETSI ES 201 980 V4.3.1 sections 6.3-6.4. | hash recorded | [`test_inspect_drm_signalling.py`](test_inspect_drm_signalling.py) |
| [`kcbs_decode_audio.py`](kcbs_decode_audio.py) | Takes a signed .cs8 or KiwiSDR I/Q .wav through resumable stages (demod, salvage, keys, Korean text) to EVS audio at 13.2 kb/s. | free |  |
| [`observe_drm_iq.py`](observe_drm_iq.py) | Observes deinterleaved MSC cells during one cold Wiener/MLC1 pass over an exact stereo I/Q interval. | free |  |
| [`receive_drm_iq.py`](receive_drm_iq.py) | Receives a complete stereo I/Q container or raw interleaved CS8/CF32 recording. | pinned | [`test_receive_drm_iq.py`](test_receive_drm_iq.py) |
| [`resample_iq.py`](resample_iq.py) | Converts I/Q to PCM16 WAV at 48 kHz for Dream or 12 kHz for the Kiwi I/Q pipeline. | hash recorded | [`test_resample_iq.py`](test_resample_iq.py) |
| [`track_drm_pilots.py`](track_drm_pilots.py) | Centres a DRM A/B recording from its three standard frequency-reference pilots. | hash recorded | [`test_track_drm_pilots.py`](test_track_drm_pilots.py) |

### Transport: packets, data units and groups

| Script | What it does | Status | Test |
|---|---|---|---|
| [`compare_dus.py`](compare_dus.py) | Compares complete 716-byte DRM data units, each checked by its CRC (cyclic redundancy check), from two archives by (counter, phase) and writes a receipt of matches, disagreements and one-sided coordinates. | free | [`test_compare_dus.py`](test_compare_dus.py) |
| [`du_groups.py`](du_groups.py) | Assembles complete three-phase groups (counters, du N x 3 x 716) from per-data-unit archives and drops conflicting copies. | free |  |
| [`kcbs_decode_fast.py`](kcbs_decode_fast.py) | Clean-room file; not documented here. | clean room |  |
| [`locate_evs_slots.py`](locate_evs_slots.py) | Locates supplied EVS words using the mode octet and 21 directly transmitted payload octets. | free | [`test_locate_evs_slots.py`](test_locate_evs_slots.py) |
| [`project_evs_group.py`](project_evs_group.py) | Projects the directly transmitted EVS octets from received data units or packet receipts. | pinned | [`test_project_evs_group.py`](test_project_evs_group.py) |
| [`received_evs_packets.py`](received_evs_packets.py) | Reads the receiver's counter-aligned four-packet snapshots. | pinned | [`test_received_evs_packets.py`](test_received_evs_packets.py) |
| [`repair_corpus_modes.py`](repair_corpus_modes.py) | Rebuilds corpus modes from the source data units, checking payloads and March idle keys; any conflict stops the export. | free |  |
| [`salvage_msc_packets.py`](salvage_msc_packets.py) | Clean-room file; not documented here. | clean room, pinned | [`test_salvage_msc_packets.py`](test_salvage_msc_packets.py) |
| [`tail_fill_audit.py`](tail_fill_audit.py) | Clean-room file; not documented here. | clean room, pinned |  |

### Scrolling text and keys

| Script | What it does | Status | Test |
|---|---|---|---|
| [`direct_kcbs_text.py`](direct_kcbs_text.py) | Scans the 16 literal scrolling-text bytes of each intact A00002 data unit. | hash recorded | [`test_direct_kcbs_text.py`](test_direct_kcbs_text.py) |
| [`exact_frame_key_attack.py`](exact_frame_key_attack.py) | Tests exact clear-byte codeword reuse against CRC-supported March keys. It reports held-out tests and collisions, and proposes key bytes for roles 1, 2 and 3 that are not verified. | free |  |
| [`expand_verified_text.py`](expand_verified_text.py) | Expands CRC-supported 92-byte text cribs across the November data-unit corpus, needing 24 or more agreeing redundant bytes and full 96-byte header/CRC checks. | free |  |
| [`hangul_key_filter.py`](hangul_key_filter.py) | Validates fill-crib keys by requiring at least 18 (the default) of the 24 code units of a group's decrypted text tails to be Hangul syllables. It propagates passing keys to carousel repeats, then CRC-16 checks 112-byte segments. | free |  |
| [`kcbs_tail_key.py`](kcbs_tail_key.py) | Recovers ks[0..15] of the KCBS-2 audio keystream from the March idle text tail and decrypts all 11 keyed bytes of role 0 and payload bytes 0, 3, 6, 9 and 12 of role 1 from an MSC dump. | free |  |
| [`mask_method_acoustic.py`](mask_method_acoustic.py) | Recovers mask bytes by trying all 256 values per byte with the exact EVS decoder and scoring acoustic continuity at frame boundaries. | hash recorded | [`test_mask_method_acoustic.py`](test_mask_method_acoustic.py) |
| [`mask_method_learned_disc.py`](mask_method_learned_disc.py) | Ranks the 256 candidate values of each mask byte with a learned conditional-logit discriminator on per-candidate inputs. | hash recorded | [`test_mask_method_learned_disc.py`](test_mask_method_learned_disc.py) |
| [`mask_method_params.py`](mask_method_params.py) | Recovers mask bytes by codec-parameter likelihood, using an instrumented build of patched copies of EVS reference files. | pinned | [`test_mask_method_params.py`](test_mask_method_params.py) |
| [`mask_method_rule_prior.py`](mask_method_rule_prior.py) | Makes blind mask-byte predictions from EVS field-rule consensus plus a context-conditioned plaintext prior; it never reads truth files. | hash recorded | [`test_mask_method_rule_prior.py`](test_mask_method_rule_prior.py) |
| [`mode_key_attack.py`](mode_key_attack.py) | Evaluates mode-conditioned byte likelihoods for XOR keys on a time-ordered holdout, learning only from CRC-supported role-0 plaintext. | free |  |
| [`native_text_records.py`](native_text_records.py) | Clean-room file; not documented here. | clean room |  |
| [`parse_text_records.py`](parse_text_records.py) | Clean-room file; not documented here. | clean room, pinned |  |
| [`phrase_text_keys.py`](phrase_text_keys.py) | Proposes per-group text prefixes from earlier bulletins and checks them against received record CRCs to set 16-byte masks. | free | [`test_phrase_text_keys.py`](test_phrase_text_keys.py) |
| [`recover_carousel_keys.py`](recover_carousel_keys.py) | Clean-room file; not documented here. | clean room, pinned | [`test_recover_carousel_keys.py`](test_recover_carousel_keys.py) |
| [`repeated_text_keys.py`](repeated_text_keys.py) | Tests repeated text segments with key-cancelling XOR byte differences; a key backed only by 0xBB fill blocks or by repetition stays a candidate. | free |  |

### EVS words and the codec

The rows use these EVS codec abbreviations. ACELP (algebraic code-excited linear prediction) is the EVS
speech coder. TCX (transform coded excitation) and HQ (high quality) are the two transform modes, used for music. The
others are GSC (generic signal coding), SWB (super-wideband), TBE (time-domain bandwidth extension), FD-BWE
(frequency-domain bandwidth extension), LSF (line spectral frequency), LTP (long-term prediction), FEC (frame-erasure
concealment) and PVQ (pyramid vector quantization). The glossary has
[ACELP and inactive](../docs/glossary.md#acelp-and-inactive) and [TCX20 and HQ](../docs/glossary.md#tcx20-and-hq).

| Script | What it does | Status | Test |
|---|---|---|---|
| [`benchmark_loss_handling.py`](benchmark_loss_handling.py) | Compares 7 offline frame-loss handling methods (EVS packet-loss concealment, replay, packing) on genuine EVS control encodes from 32 kHz input. Speech controls are scored with STOI (short-time objective intelligibility) and eSTOI (extended STOI), instrumental controls with spectral similarity. | free |  |
| [`build_evs_candidate_decoder.py`](build_evs_candidate_decoder.py) | Builds the EVS candidate decoder from evs_candidate_decoder.c and the unmodified 3GPP EVS float reference into work/evs_candidate/, with a build.json of SHA-256 hashes. | hash recorded |  |
| [`build_evs_gcc_independent.py`](build_evs_gcc_independent.py) | Builds the unmodified EVS reference C code with GCC outside the source tree. | pinned |  |
| [`check_evs_group_boundary.py`](check_evs_group_boundary.py) | Checks the directly carried HQ predecessor flag at adjacent EVS group boundaries from data-unit or packet archives. | free | [`test_check_evs_group_boundary.py`](test_check_evs_group_boundary.py) |
| [`clear_service_audio.py`](clear_service_audio.py) | Decodes complete native groups of the file-only EF0201 test service. | hash recorded | [`test_clear_service_audio.py`](test_clear_service_audio.py) |
| [`compare_evs_evidence.py`](compare_evs_evidence.py) | Compares a saved --field-checks projection with reference EVS words or individually labelled bits, per slot and per field check. | free | [`test_compare_evs_evidence.py`](test_compare_evs_evidence.py) |
| [`evs_bit_labels.py`](evs_bit_labels.py) | Compares bit labels supplied in a CSV with direct EVS observations and published field predicates, and reports agreements, disagreements and conflicting labels per slot; compare_evs_evidence.py --bit-labels calls it. | free | [`test_evs_bit_labels.py`](test_evs_bit_labels.py) |
| [`evs_candidates.py`](evs_candidates.py) | Is the Python client for the persistent EVS candidate decoder; FEED commits frames, EVAL decodes alternatives from fork() snapshots, bit-identical to EVS_dec. | pinned | [`test_evs_candidates.py`](test_evs_candidates.py) |
| [`evs_core_history.py`](evs_core_history.py) | Checks conditional 13.2 kb/s EVS core-switch signalling using adjacent received mode octets. | hash recorded | [`test_evs_core_history.py`](test_evs_core_history.py) |
| [`evs_direct_acoustics.py`](evs_direct_acoustics.py) | Has the direct acoustic parameters in 13.2 kb/s EVS primary SWB/TBE ACELP words. | pinned | [`test_evs_direct_acoustics.py`](test_evs_direct_acoustics.py) |
| [`evs_direct_adaptive_filter.py`](evs_direct_adaptive_filter.py) | Reads adaptive-codebook excitation filter selectors in 13.2 kb/s primary EVS words. | hash recorded | [`test_evs_direct_adaptive_filter.py`](test_evs_direct_adaptive_filter.py) |
| [`evs_direct_fd_bwe.py`](evs_direct_fd_bwe.py) | Reads direct SWB FD-BWE fields, zero-based MSB-first, for the 11.6 kb/s GSC core. Edited on 2026-12-11 so that it runs under NumPy 2, with no change of output ([NumPy 2 edit](#two-hash-recorded-scripts-edited-for-numpy-2-2026-12-11)). | hash recorded | [`test_evs_direct_fd_bwe.py`](test_evs_direct_fd_bwe.py) |
| [`evs_direct_fec.py`](evs_direct_fec.py) | Reads the directly signalled FEC class in a primary 13.2 kb/s SWB/TBE GENERIC word. | hash recorded |  |
| [`evs_direct_gain_bounds.py`](evs_direct_gain_bounds.py) | Gives public-codebook bounds for observed parts of 13.2 kb/s EVS ACELP joint gains. | hash recorded | [`test_evs_direct_gain_bounds.py`](test_evs_direct_gain_bounds.py) |
| [`evs_direct_gains.py`](evs_direct_gains.py) | Reads direct ACELP joint gain indices in 13.2 kb/s EVS primary SWB/TBE words. | hash recorded | [`test_evs_direct_gains.py`](test_evs_direct_gains.py) |
| [`evs_direct_gsc_envelope.py`](evs_direct_gsc_envelope.py) | Reads direct spectral gain targets on two stock 13.2 kb/s SWB GSC branches. | hash recorded | [`test_evs_direct_gsc_envelope.py`](test_evs_direct_gsc_envelope.py) |
| [`evs_direct_gsc_inactive.py`](evs_direct_gsc_inactive.py) | Reads signed stock GSC INACTIVE spectral pulses from physically carried EF0201 octets. | hash recorded | [`test_evs_direct_gsc_inactive.py`](test_evs_direct_gsc_inactive.py) |
| [`evs_direct_gsc_inactive_band6.py`](evs_direct_gsc_inactive_band6.py) | Reads group-six PVQ support in two directly observed 13.2 kb/s SWB INACTIVE layouts. | hash recorded | [`test_evs_direct_gsc_inactive_band6.py`](test_evs_direct_gsc_inactive_band6.py) |
| [`evs_direct_hq_harmonic.py`](evs_direct_hq_harmonic.py) | Reads exact high-band extension fields in ordinary 13.2 kb/s SWB HQ_HARMONIC words. | hash recorded |  |
| [`evs_direct_hq_switch.py`](evs_direct_hq_switch.py) | Reads signed ACELP innovation tracks carried on 13.2 kb/s SWB 0xFA HQ switch words. | hash recorded | [`test_evs_direct_hq_switch.py`](test_evs_direct_hq_switch.py) |
| [`evs_direct_lsf.py`](evs_direct_lsf.py) | Reads directly signalled midpoint LSF interpolation weights in 13.2 kb/s EVS. | hash recorded | [`test_evs_direct_lsf.py`](test_evs_direct_lsf.py) |
| [`evs_direct_lsf_residual.py`](evs_direct_lsf_residual.py) | Reads directly determined low-eight-dimensional EVS endpoint lattice residual fields. | hash recorded | [`test_evs_direct_lsf_residual.py`](test_evs_direct_lsf_residual.py) |
| [`evs_direct_partial_pulses.py`](evs_direct_partial_pulses.py) | Reads exact samples of primary EVS GENERIC/VOICED fixed-codebook tracks. | hash recorded |  |
| [`evs_direct_pulses.py`](evs_direct_pulses.py) | Reads signed, unshaped fixed-codebook pulses from directly observed primary EVS bits. | hash recorded | [`test_evs_direct_pulses.py`](test_evs_direct_pulses.py) |
| [`evs_direct_subframe_pitch.py`](evs_direct_subframe_pitch.py) | Reads direct adaptive-codebook pitch indices and unambiguous lags at 13.2 kb/s. | hash recorded | [`test_evs_direct_subframe_pitch.py`](test_evs_direct_subframe_pitch.py) |
| [`evs_direct_tbe.py`](evs_direct_tbe.py) | Reads direct SWB time-domain bandwidth-extension parameters in 13.2 kb/s EVS. Edited on 2026-12-11 so that it runs under NumPy 2, with no change of output ([NumPy 2 edit](#two-hash-recorded-scripts-edited-for-numpy-2-2026-12-11)). | hash recorded | [`test_evs_direct_tbe.py`](test_evs_direct_tbe.py) |
| [`evs_direct_tcx.py`](evs_direct_tcx.py) | Reads direct gains, noise filling and long-term prediction in 13.2 kb/s SWB TCX20 words. | pinned |  |
| [`evs_direct_tcx_pitch.py`](evs_direct_tcx_pitch.py) | Gives 12.8 kHz TCX-LTP period intervals from directly received SWB word octets. | hash recorded |  |
| [`evs_dll_cli.py`](evs_dll_cli.py) | Calls evs_main in a locally built EVS codec DLL through ctypes, in its own process. | free |  |
| [`evs_flag_test_gcc.py`](evs_flag_test_gcc.py) | Re-runs the EVS error-flag test on a GCC build of the reference decoder with one added trace line. It compares November role-0 words under CRC-supported keys with same-mode wrong-key controls. The script has no encoded-reference control. | free |  |
| [`evs_generic_pitch.py`](evs_generic_pitch.py) | Reads direct late-subframe pitch alternatives in 13.2 kb/s GENERIC SWB/TBE EVS words. | hash recorded | [`test_evs_generic_pitch.py`](test_evs_generic_pitch.py) |
| [`evs_gsc_codebooks.py`](evs_gsc_codebooks.py) | Has the quantizer constants for GSC gain decoding from 3GPP TS 26.443 rom_com.c (2021-11-04). | hash recorded |  |
| [`evs_gsc_excitation.py`](evs_gsc_excitation.py) | Reads direct pitch, gain and signed innovation in noisy SWB AUDIO/TBE GSC words. | hash recorded | [`test_evs_gsc_excitation.py`](test_evs_gsc_excitation.py) |
| [`evs_gsc_fields.py`](evs_gsc_fields.py) | Predicts and checks directly transmitted super-wideband GSC fields at 13.2 kb/s. | hash recorded |  |
| [`evs_gsc_spectral_innovation.py`](evs_gsc_spectral_innovation.py) | Gives certified signed components of two stock noisy SWB GSC spectral innovation vectors. | hash recorded | [`test_evs_gsc_spectral_innovation.py`](test_evs_gsc_spectral_innovation.py) |
| [`evs_hq_neighbors.py`](evs_hq_neighbors.py) | Tests a central SWB HQ class hypothesis against an independently carried successor bit. | hash recorded | [`test_evs_hq_neighbors.py`](test_evs_hq_neighbors.py) |
| [`evs_hq_switch_gain.py`](evs_hq_switch_gain.py) | Reads direct synthesis parameters in a 13.2 kb/s SWB ACELP-to-HQ switch word. | hash recorded | [`test_evs_hq_switch_gain.py`](test_evs_hq_switch_gain.py) |
| [`evs_intra_word.py`](evs_intra_word.py) | Has field constraints for ordinary 264-bit EVS words in MSB-first wire order. | hash recorded | [`test_evs_intra_word.py`](test_evs_intra_word.py) |
| [`evs_lsf_endpoint_bounds.py`](evs_lsf_endpoint_bounds.py) | Gives conservative absolute endpoint LSF intervals for received 12.8 kHz EVS speech. | hash recorded | [`test_evs_lsf_endpoint_bounds.py`](test_evs_lsf_endpoint_bounds.py) |
| [`evs_roundtrip_aligned.py`](evs_roundtrip_aligned.py) | Round-trips known speech through each EVS build at 13.2 kb/s, corrects codec delay by cross-correlation lag and reports STOI at 16 kHz. | free |  |
| [`evs_transition_glottal.py`](evs_transition_glottal.py) | Reads the direct glottal onset from 13.2 kb/s primary SWB/TBE TRANSITION words. | hash recorded | [`test_evs_transition_glottal.py`](test_evs_transition_glottal.py) |
| [`evs_transition_innovation.py`](evs_transition_innovation.py) | Reads directly determined signed ACELP innovation samples in 13.2 kb/s SWB/TBE transition words. | hash recorded |  |
| [`evs_transition_tags.py`](evs_transition_tags.py) | Infers the high two bits of p0 from the 13.2 kb/s SWB ACELP transition tag and reserved suffix. | hash recorded | [`test_evs_transition_tags.py`](test_evs_transition_tags.py) |
| [`evs_voiced_pitch_bounds.py`](evs_voiced_pitch_bounds.py) | Reads VOICED adaptive pitch ranges and exact lag changes from packet-receipted data. | hash recorded | [`test_evs_voiced_pitch_bounds.py`](test_evs_voiced_pitch_bounds.py) |
| [`received_acoustic_fields.py`](received_acoustic_fields.py) | Exports 13.2 kb/s EVS acoustic fields wholly contained in directly received octets. | hash recorded | [`test_received_acoustic_fields.py`](test_received_acoustic_fields.py) |
| [`received_gsc_excitation.py`](received_gsc_excitation.py) | Exports directly observed excitation fields for noisy SWB AUDIO frames. | hash recorded |  |
| [`received_hq_ranked_gains.py`](received_hq_ranked_gains.py) | Gives fine-gain constraints for the four highest allocation ranks in ordinary SWB HQ words. | hash recorded | [`test_received_hq_ranked_gains.py`](test_received_hq_ranked_gains.py) |
| [`received_innovation.py`](received_innovation.py) | Exports directly observable 13.2 kb/s EVS algebraic innovation tracks. | hash recorded | [`test_received_innovation.py`](test_received_innovation.py) |
| [`received_transition_glottal.py`](received_transition_glottal.py) | Exports directly received ACELP transition glottal prototypes at native coordinates. | hash recorded |  |
| [`received_transition_innovation.py`](received_transition_innovation.py) | Exports exact signed fixed-codebook samples of EVS TRANSITION speech frames. | hash recorded | [`test_received_transition_innovation.py`](test_received_transition_innovation.py) |
| [`received_transition_tbe.py`](received_transition_tbe.py) | Gives sparse SWB TBE index constraints in observed KCBS ACELP transition words. | hash recorded | [`test_received_transition_tbe.py`](test_received_transition_tbe.py) |
| [`receiver_acelp_layout.py`](receiver_acelp_layout.py) | Maps directly observed words to equivalent EVS field layouts using receiver data only. | hash recorded | [`test_receiver_acelp_layout.py`](test_receiver_acelp_layout.py) |

### Audio rendering and estimation

| Script | What it does | Status | Test |
|---|---|---|---|
| [`estimate_kcbs_music.py`](estimate_kcbs_music.py) | Renders a music-trained spectral estimate as WAV files on the received KCBS word clock, using models/kcbs-music-estimator-v1.npz. | pinned | [`test_estimate_kcbs_music.py`](test_estimate_kcbs_music.py) |
| [`estimate_kcbs_repeat_rate.py`](estimate_kcbs_repeat_rate.py) | Renders a mono sonification of the estimated repeat rate on the native word clock. | hash recorded |  |
| [`estimate_kcbs_speech.py`](estimate_kcbs_speech.py) | Renders a speech-trained waveform estimate at 32 kHz, 640 samples per word, on the received KCBS counter timeline from a direct-octet projection. | pinned | [`test_estimate_kcbs_speech.py`](test_estimate_kcbs_speech.py) |
| [`estimated_voiced_pitch.py`](estimated_voiced_pitch.py) | Exports acoustic pitch estimates on the native coordinates of complete VOICED words. | hash recorded | [`test_estimated_voiced_pitch.py`](test_estimated_voiced_pitch.py) |
| [`evs_pitch_trajectory.py`](evs_pitch_trajectory.py) | Applies fixed, bounded pitch-period smoothing to contiguous VOICED words. | hash recorded |  |
| [`finish_listening_wav.py`](finish_listening_wav.py) | Applies gain and an oversampled ffmpeg peak limiter to a rendered mono 16-bit listening WAV at 16, 32 or 48 kHz, checked against its timeline report. | free |  |
| [`interpolate_evs_audio.py`](interpolate_evs_audio.py) | Conceals missing EVS frames by spectrally blending two synchronized mono 16 kHz KCBS receiver WAVs (a render of fully received frames and a partial-frame listening render) into a listening reconstruction. | free | [`test_interpolate_evs_audio.py`](test_interpolate_evs_audio.py) |
| [`kcbs_glottal_waveform.py`](kcbs_glottal_waveform.py) | Shapes directly received TC_0_0 glottal impulses for estimated speech playback. | hash recorded |  |
| [`kcbs_harmonic_speech.py`](kcbs_harmonic_speech.py) | Restores the observed pitch to the contextual speech waveform on native KCBS word times. | hash recorded | [`test_kcbs_harmonic_speech.py`](test_kcbs_harmonic_speech.py) |
| [`kcbs_music_refinement.py`](kcbs_music_refinement.py) | Applies a seven-donor coarse spectral correction on the continuous native music word clock. | hash recorded | [`test_kcbs_music_refinement.py`](test_kcbs_music_refinement.py) |
| [`kcbs_music_repeat_rate.py`](kcbs_music_repeat_rate.py) | Runs data-only CPU inference for the frozen observable broadcast repeat-rate model. | hash recorded | [`test_kcbs_music_repeat_rate.py`](test_kcbs_music_repeat_rate.py) |
| [`kcbs_music_waveform.py`](kcbs_music_waveform.py) | Synthesizes an estimated 32 kHz music waveform from one continuous 22-octet projection, using the hash-verified kcbs-music-estimator-v1 model. | pinned |  |
| [`kcbs_station_fields.py`](kcbs_station_fields.py) | Computes the local physical field inputs of the fixed station speech-envelope model. | hash recorded |  |
| [`kcbs_station_speech.py`](kcbs_station_speech.py) | Applies the fixed KCBS-2 speech-band estimator to one receiver's signed speech. | hash recorded | [`test_kcbs_station_speech.py`](test_kcbs_station_speech.py) |
| [`listen_kcbs_iq.py`](listen_kcbs_iq.py) | Produces speech and music estimates for listening from one complete KCBS I/Q recording. | hash recorded | [`test_listen_kcbs_iq.py`](test_listen_kcbs_iq.py) |
| [`march_listening_filter.py`](march_listening_filter.py) | Attenuates repetitive four-slot loudness variation in the March listening render. | free |  |
| [`render_continuous.py`](render_continuous.py) | Renders one capture as a single continuous decode, mixing keyed, unkeyed and erased evidence tiers recorded per group. | pinned |  |
| [`render_measured_evs.py`](render_measured_evs.py) | Replays measured November DRM frames into an uninterrupted 16 kHz EVS decode, with G.192 erasures for unavailable slots. | hash recorded | [`test_render_measured_evs.py`](test_render_measured_evs.py) |
| [`render_partial_variants.py`](render_partial_variants.py) | Renders November runs with each role-1 fill strategy that a partial_frame_quality.py report lists as confirmed on held-out genuine-speech controls. These controls are not the [ROLE1 audit](../docs/glossary.md#role1-audit) of the registered M1 capture; its result is under [Role-1 fill](../docs/glossary.md#role-1-fill). | free |  |
| [`render_supported_nonidle.py`](render_supported_nonidle.py) | Clean-room file; not documented here. | clean room |  |
| [`render_window_best.py`](render_window_best.py) | Decodes one counter window as a continuous stream, with role 0 exact and the six unknown role-1 bytes filled by the continuity choice that scored best on held-out genuine controls; the filled bytes are substitutes, not keys. As committed, a window with a keyed group stops with an AttributeError before the decode: smooth_fill calls role1_key_search.decode_batch, which role1_key_search.py does not define (caveat in the docstring). | free |  |
| [`tcx_music_level.py`](tcx_music_level.py) | Estimates 20 ms TCX music levels in dB relative to each complete reception run. | hash recorded | [`test_tcx_music_level.py`](test_tcx_music_level.py) |

### Used by the M1 pipeline

| Script | What it does | Status | Test |
|---|---|---|---|
| [`group_key_audit.py`](group_key_audit.py) | Role-0 EVS syntax audit of candidate 16-byte text-tail keys using a traced stock TS 26.443 decoder. Zero flags is a necessary condition only. | pinned |  |
| [`group_store.py`](group_store.py) | In-memory store of CRC-checked KCBS data units from one or more receivers: within one source the first copy of a (counter, phase) wins, and a (counter, phase) whose copies differ between sources is dropped. | pinned | [`test_group_store.py`](test_group_store.py) |
| [`group_text_keys.py`](group_text_keys.py) | Recovers one KCBS-2 group's 16-byte text-tail key from that group alone, using a Korean character model, a per-column beam and Viterbi over 8 columns. | frozen, pinned |  |
| [`keyed_listen.py`](keyed_listen.py) | Decodes KCBS-2 audio from one I/Q recording, or from one or more receiver outputs given with --transport (two or more are merged first), with per-group text-tail keys into an ITU-T G.192 EVS stream. | pinned |  |
| [`merge_transports.py`](merge_transports.py) | Merges the CRC-checked data units of several receiver transports into one. Units are matched by (counter, phase); when two inputs hold different bytes for one unit, both copies are dropped and counted. | M1 pipeline | [`test_merge_transports.py`](test_merge_transports.py) |
| [`review_supplied_records.py`](review_supplied_records.py) | Rechecks existing text-tail prefixes against received records; it does not infer keys. | M1 pipeline |  |
| [`scheduled_listen.py`](scheduled_listen.py) | Decodes KCBS-2 audio with a per-frame treatment schedule from one I/Q recording, a keyed_listen.py output or one or more transports. | M1 pipeline |  |

### Capture and recording

| Script | What it does | Status | Test |
|---|---|---|---|
| [`record_ubersdr_iq.py`](record_ubersdr_iq.py) | Records a granted UberSDR iq48 stream to a new stereo I/Q WAV and prints its receipt. | pinned | [`test_record_ubersdr_iq.py`](test_record_ubersdr_iq.py) |

### Validation and audits

| Script | What it does | Status | Test |
|---|---|---|---|
| [`audit_capture_layout.py`](audit_capture_layout.py) | Reports phase/trailer layout and gap-aware mode edges in complete CRC-good 3x716-byte groups at 50 frames/s. | free |  |
| [`audit_march_contribution.py`](audit_march_contribution.py) | Checks a contributed March spectral observation against the raw RF dumps by decoding them and reporting band RMS, peak frequency and 1 kHz narrowband share. | free |  |
| [`build_mask_benchmark.py`](build_mask_benchmark.py) | Builds the labelled benchmark for blind KCBS-2 mask-byte recovery: real and synthetic sets, tasks, baselines and a SHA-256 split.json. | hash recorded | [`test_build_mask_benchmark.py`](test_build_mask_benchmark.py) |
| [`check_evs_origin.py`](check_evs_origin.py) | Checks a declared EVS group origin against the directly transmitted octets of a capture. | pinned | [`test_check_evs_origin.py`](test_check_evs_origin.py) |
| [`compare_evs_group.py`](compare_evs_group.py) | Compares 60 EVS word slots of one KCBS counter in G.192 or mono EVS storage files. | pinned | [`test_compare_evs_group.py`](test_compare_evs_group.py) |
| [`eval_mask_predictions.py`](eval_mask_predictions.py) | Scores blind mask-byte predictions against the mask benchmark truth files. | hash recorded | [`test_eval_mask_predictions.py`](test_eval_mask_predictions.py) |
| [`evs_evidence.py`](evs_evidence.py) | Accounts for observed EVS bits and the five existing projector field checks. | hash recorded | [`test_evs_evidence.py`](test_evs_evidence.py) |
| [`run_sealed_test.py`](run_sealed_test.py) | Is the driver for the one sealed TEST (T1) run under amendment 1 of the blind mask benchmark, with a --run mode for the sealed run and --dry-run, --self-test, --resume and --rescore modes among others. | hash recorded | [`test_run_sealed_test.py`](test_run_sealed_test.py) |
| [`speech_presence_test.py`](speech_presence_test.py) | Tests whether a decoded candidate carries speech structure by comparing it with wrong-key and genuine encoded speech under the same 75% loss. | hash recorded |  |
| [`validate_evs_candidates.py`](validate_evs_candidates.py) | Validates and benchmarks the EVS candidate decoder against reference EVS_dec for exactness and snapshot correctness. | free |  |
| [`validate_november_alignment.py`](validate_november_alignment.py) | Checks counter-based alignment on a known EVS/loss control and on held-out runs. | free |  |

### One-off experiments

| Script | What it does | Status | Test |
|---|---|---|---|
| [`align_november_evs.py`](align_november_evs.py) | Exploratory November EVS-to-reference alignment test that scores log spectral shape correlation at role-0 frame times, with wrong-key controls and one counter-derived offset. | free |  |
| [`november_speech_reconstruction.py`](november_speech_reconstruction.py) | Tests packet-loss reconstruction for November audio by copying whole role-0 words of groups whose key bytes ks[0..10] are CRC-supported, scored by STOI/eSTOI against controls. | free |  |
| [`partial_frame_quality.py`](partial_frame_quality.py) | Tests strategies that fill unknown keyed bytes instead of erasing frames, judged by STOI/eSTOI on genuine 13.2 kb/s reference speech. | free |  |
| [`rf_pulse_check.py`](rf_pulse_check.py) | Looks for a repeated, shared amplitude pulse in two overlapping RF I/Q recordings. | free |  |
| [`role1_key_search.py`](role1_key_search.py) | Tests on genuine encoded speech whether role 1's six unknown key bytes can be recovered exactly, scoring each value on decoder flags and log-mel roughness over 15 frames. | free | [`test_role1_key_search.py`](test_role1_key_search.py) |
| [`role1_smooth_fill.py`](role1_smooth_fill.py) | Is meant to pick per-group role-1 substitute bytes that minimise log-mel discontinuity and to check STOI/eSTOI on genuine speech; it does not recover keys. As committed, main() stops with a TypeError at the first excerpt, and smooth_fill() calls role1_key_search.decode_batch, which role1_key_search.py does not define (caveat in the docstring). | free |  |

## Tests

The folder has 98 test files, `test_*.py`. Most use synthetic inputs. Some read committed files under
`examples/`, for example `examples/nov27/programme.192.gz`. The Python packages they need are in
[`../requirements.txt`](../requirements.txt). Tests that need a built EVS decoder or the EVS reference source are
skipped when it is missing. The long-recording test runs only with `KCBS_LONG_IQ_TEST=1`, and the stock-EVS replay
tests only with `EVS_DIRECT_STOCK=1`. Run them all from the repository root:

```sh
python -m unittest discover -s scripts -p 'test_*.py'
```

Two test files are hash-pinned in
[`../examples/dec01/b0-carousel/MANIFEST.sha256`](../examples/dec01/b0-carousel/MANIFEST.sha256) and are not edited:
`test_recover_carousel_keys.py` and `test_text_records.py`. Four more have their sha256 recorded in results files
under `examples/dec01/direct-acoustics/`, so they are left unchanged: `test_estimated_voiced_pitch.py`,
`test_evs_direct_subframe_pitch.py`, `test_received_hq_ranked_gains.py` and `test_received_transition_tbe.py`.

On 2026-12-11 the full suite (Python 3.13, NumPy 2.5.5) was run before and after the docstring edits of the
readability pass, 601 tests each time. In every run 15 were skipped and 21 stopped with the error
`Python integer -1 out of bounds for uint8`, which NumPy 2 raises. The 21 are in `test_evs_direct_fd_bwe.py`,
`test_evs_direct_tbe.py`, `test_receive_drm_iq.py`, `test_received_acoustic_fields.py`,
`test_received_hq_ranked_gains.py` and `test_receiver_acelp_layout.py`; the pass did not touch the scripts they test.
The first run after the edits was made while other jobs loaded the machine, and before two later docstring line
rewraps. It also had one failure: the `rate=11998` case of
`test_flac_preserves_signed_precision_through_native_channel_filter` in `test_drm_sample_clock.py`, where the
filtered outputs of the WAV and FLAC copies of one input differed. That test passed in four runs of its own file and
in two later runs of the full suite, which matched the run before the edits. The pass did not edit
`drm_sample_clock.py`, `receive_drm_iq.py` or that test.

The cause of the 21 errors was removed later on 2026-12-11 by the
[NumPy 2 edit](#two-hash-recorded-scripts-edited-for-numpy-2-2026-12-11) of `evs_direct_fd_bwe.py` and
`evs_direct_tbe.py`. The full suite then ran 601 tests under NumPy 2.5.5: 15 skipped, no error and no failure.

A test file named `test_<name>.py` covers `<name>.py`. These 19 test files have no script of the same
name. Most cover the scripts they import. Three of them test code under `examples/` instead: `test_same_carrier_receipt.py`
runs `examples/nov28/same-6140-1232/check.py`, `test_stable_music_phase.py` loads `anchor.py` under
`examples/dec01/direct-acoustics/music-donor-spectrum/artist-diversity/half-hop/bass-phase-origin/`, and
`test_utc_iq_window.py` imports `examples/nov28/yokohama-1300/window_bounds.py`. The 19 files are: [`test_aio_pipeline.py`](test_aio_pipeline.py), [`test_capture_layout.py`](test_capture_layout.py), [`test_demod_iq_real_if.py`](test_demod_iq_real_if.py), [`test_discover_ef0201.py`](test_discover_ef0201.py), [`test_evs_clear_frame_control.py`](test_evs_clear_frame_control.py), [`test_evs_storage.py`](test_evs_storage.py), [`test_key_recovery.py`](test_key_recovery.py), [`test_long_iq.py`](test_long_iq.py), [`test_march_playback.py`](test_march_playback.py), [`test_november_recovery.py`](test_november_recovery.py), [`test_packet_projection.py`](test_packet_projection.py), [`test_receive_cf32.py`](test_receive_cf32.py), [`test_receive_cs8.py`](test_receive_cs8.py), [`test_same_carrier_receipt.py`](test_same_carrier_receipt.py), [`test_speech_reconstruction.py`](test_speech_reconstruction.py), [`test_stable_music_phase.py`](test_stable_music_phase.py), [`test_supplied_records.py`](test_supplied_records.py), [`test_text_records.py`](test_text_records.py), [`test_utc_iq_window.py`](test_utc_iq_window.py).

## Other files in this folder

| File | What it is |
|---|---|
| [`evs_candidate_decoder.c`](evs_candidate_decoder.c) | The C harness of the persistent EVS candidate decoder: it decodes many alternative frame sequences from one shared decoder state, bit-exactly. It links against the unmodified 3GPP EVS reference, which is not in this repository; `build_evs_candidate_decoder.py` builds it. Its sha256 is recorded as `harness_sha256` in `examples/nov28/blind-mask-benchmark/method-panel/params.freeze.json`, so it is not edited. |
| [`evs_fd_bwe_levels.npz`](evs_fd_bwe_levels.npz) | A lookup table read by `evs_direct_fd_bwe.py` and by `examples/dec01/direct-acoustics/hq-harmonic-suffix/clean.py`. Its sha256 is recorded in results files, for example `examples/dec01/direct-acoustics/hq-harmonic-suffix/runtime-manifests.json`, so it is not edited. |
| [`evs_lsf_endpoint_limits.npz`](evs_lsf_endpoint_limits.npz) | LSF endpoint limits read by `evs_lsf_endpoint_bounds.py`, rebuilt and compared in [`examples/dec01/direct-acoustics/lsf-trajectory/README.md`](../examples/dec01/direct-acoustics/lsf-trajectory/README.md). Its sha256 is recorded in results files, for example `examples/dec01/direct-acoustics/lsf-trajectory/portable.json`, so it is not edited. |
| [`group_text_keys.py.license`](group_text_keys.py.license) | The licence sidecar of `group_text_keys.py`: `GPL-3.0-only OR GPL-2.0-or-later` (owner decision of 2026-12-11). |
