# M1 registered capture - analysis spec: causal replay, three-number coverage scorer, gate drift log

Status: SPEC (stage 1, revision 1 after the independent stage-1 review of 2026-12-05; examples/dec05/m1-capture/spec-reviews/
replay-review-stage1.txt), for freezing by a commit that precedes the first registered block being analysed. Nothing in
this file has been run on registered data; there is none yet. This document specifies; it does not implement. The
implementation (stage 2) must reproduce every formula, constant and worked example below to the digit, and the tests of
section 6.8 are the acceptance bar. Choices that belong to the owner or to Mythos are applied here with the
recommended option, marked inline as [PENDING DECISION <id>: owner|Mythos|both], and listed with question,
recommendation and cost of each option in the table "Pending decisions" in 8.5; a frozen spec has that table empty.

Interface with the sibling specs (ROLE1-TRUTH-SPEC.md, LISTEN-SESSION-SPEC.md, same directory). Names fixed by the
orchestrator: statuses S1..S7 are the group statuses of 4.2 (S5 = partial); the margin strata of ROLE1-TRUTH-SPEC are
M8HI (margin over all eight columns, margin8 >= ACCEPT_MARGIN = 5.0) and M8LO (margin8 < 5.0); this spec writes
S1_m8 for the groups of S1 that are M8HI. Consumers read the outputs of 6.2 (keys_<kHz>.npz, units_<kHz>.npz,
groups_<kHz>.csv, report.json); a frequency whose report has valid = false is not measured and consumers refuse it.

Plan rows this spec closes (docs/M1-capture-plan-2026-12-05.md section 5): "causal replay at a stated playout
deadline", "three-number coverage scorer per class", "gate drift log (accept rate, margin histogram)". It instantiates
the frozen protocol (docs/M1-protocol-2026-12-05.md sections 0, 3, 7) and the keying consult
(docs/consult/mythos-keying-reply-2026-12-05.md Q1, Q6). It changes no word of either.

Labelling convention: every number below that comes from a prototype is marked "FEASIBILITY CHECK ON DEVELOPMENT
DATA" (Dec-4 recordings, Dec-5 scout cells). None is a registered result, none tunes a rule that is not already
written as a constant here. The expected tables the stage-2 implementation must reproduce are committed as small
fixtures in examples/dec05/m1-capture/results/spec-evidence/analysis/ (called "the fixtures" below; index and
generating method in section 8.3); this spec cites the fixtures, not any session scratch file.

## 0. Conventions, status and frozen inputs

0.1 Frozen by earlier sign-off, used here unchanged:
- D = 4 s, measured from the arrival of the group's phase-2 data unit at the first-arriving receiver (plan section 5;
  owner confirmed 2026-12-05). The group's key must be ready by then, else the group is concealed live. Plan section 5
  adds: "any later data (a second receiver, a late key) is used only if it arrives within D of that moment". This spec
  applies that text literally: the admission cutoff of a group is t_ref + D with no safety margin (3.3). The effective
  admission window is therefore exactly the plan text, and the replay does not charge the key latency (solver plus
  live transport finalisation, 3.7) against D. That is optimistic by the key latency for a group that completes close
  to the cutoff. Checks C10 and C2 (section 7) print the latency measures and a sensitivity table for margins of 0, 0.5 and
  1 s as output only, with no consequence for any verdict. [PENDING DECISION A1: owner] keep the literal D (recommended) or add a fixed
  0.5 s margin (cutoff = t_ref + 3.5 s).
- Programme rule and thresholds: the code in `examples/dec05/m1-capture/mode_mix.py` (300 s windows; speech if
  transform share < 50 percent; TCX-heavy / HQ-heavy at 60 percent of transform words; at least 2000 words; programme =
  maximal run of at least 2 consecutive windows with the same music label). Imported, never re-implemented. The
  thresholds are frozen by plan section 3 (revision 2, owner sign-off 2026-12-05) and by this spec; the header comment
  of mode_mix.py, which still called them a proposal, was corrected to say so (comment text only; the output on the
  Dec-4 and DEV test inputs is byte-identical before and after, fixture mode_mix_identity.json) and its pin in 6.5 was
  recomputed.
- Key acceptance: `scripts/group_text_keys.py` (frozen) with ACCEPT_MARGIN = 5.0 (value read from the module at run
  time and asserted equal to 5.0), role-0 EVS audit (`scripts/group_key_audit.py role0_flags`, decoder TRACED),
  min_phases = 3.
- Committer ships off (plan section 4). Condition 4 needs no commit bound.
- Receivers: JL1EDU and Edogawa (site ids `jl1edu`, `edo`), bands 6140 and 3205 kHz, 1200 s grid cells.

0.2 Fixed here (every choice that would otherwise be made after seeing data). The constants table is normative.

| symbol | value | meaning |
|---|---|---|
| T_REF_MS, C_REF | 1795934381232, 44000000 | counter clock: T(c) = T_REF_MS + 1200*(c - C_REF) ms (integer) |
| W_MS | 300000 | analysis window; window index = floor(T(c) / W_MS); 250 counters per window |
| D_MS | 4000 | frozen playout deadline after phase-2 arrival at the first-arriving receiver; admission cutoff = t_ref + D_MS (3.3) |
| LAMBDA_SENS_MS | 0, 500, 1000 | margins of the latency sensitivity table (3.7); OUTPUT ONLY, never used to admit a unit or decide a status |
| S1_MS | 150 | pass-1 budget for the previous-group context (section 3.5) |
| KD_PRIOR_S | 3.72 | last-resort receiver-to-counter-clock offset, from five Dec-4 cells (section 2.4) |
| KD_MIN_UNITS | 20 | least number of E-based units for a per-cell Kd (2.4) and for the C1 evaluation of a cell |
| KD_BAND_S | 0.40 | INFO band of check C1 (section 7): abs(Kd_cell - KD_PRIOR_S) beyond it is printed, never gates |
| SPREAD_MAX_S | 0.10 | C1 validity limit on the spread of K(u) within a cell (section 7) |
| OUTLIER_S | 0.25 | a unit whose E-based arrival is further than this from the counter-clock model is re-placed |
| BREAK_NS | 1000000 | clock-map break threshold (1 ms) |
| ANCHOR_SAMPLES | 192000 | clock-map anchor spacing (4 s at 48 kHz) |
| MEDIAN_HALF_SAMPLES | 96000 | half-width of the anchor median window (2 s) |
| COVER_LEAD_S, COVER_TAIL_S | 0.8, 0.8 | margins of the "recorded span" test (section 4.2, S6/S7) |
| MODEL | models/kcbs-text-keys-v1.npz | text-key model (pinned by sha256 in section 6.5) |

Windows come from the counter clock alone. A group belongs to the window floor(T(c) / W_MS) (1.4); no receiver
timestamp, Kd or clock map enters that assignment, so no clock error of any size can move a group into another window.
T_REF_MS is a constant of this spec: it is never re-estimated from registered data, whatever C1 shows (7, C1). Since
W_MS / 1200 = 250 exactly, every window holds 250 counters; with T_REF_MS = 1795934381232 the values T(c) mod 300000 are
432, 1632, ..., 299232 ms (a fact of the constant, fixture window_arithmetic.json, not a tolerance).

0.3 Arithmetic. Every timestamp is an integer count of nanoseconds since the Unix epoch, computed with Python ints.
numpy int64 is NOT safe for the clock map: (sample - first_sample) * (last_ns - first_ns) reaches 1.7e19 for a 600 s
cell (6.9e19 for 1200 s) and overflows int64 (limit 9.2e18) (it did in a prototype; the symptom was a spurious 640 s error). Products of that kind use
Python ints or an explicit float slope. Comparisons "arrival <= cutoff" are integer comparisons (T4 tests the
boundary: exactly cutoff is admitted, cutoff + 1 ns is late).

0.4 Hygiene. The analysis driver reads only: the block directory, the committed block manifest (1.6), the per-cell
outputs it makes under its own OUT directory, the repo files pinned in section 6.5 and the canary inputs of 6.5. It never opens anything under contrib/kcbsdrm/reference or
contrib/kcbsdrm/keys, never recurses over the repo root, never writes under examples/dec03, models, or
scripts/group_text_keys.py. No wav/flac enters a tracked directory. No decision below depends on the outcome of
any registered number (section 8.1 lists the decisions and where each is fixed).

0.5 Order of operations on a registered block (fixes what may be looked at before what):
0. The block manifest (1.6) is committed: block span B0 B1 equal to the start_block.sh START and END, the explicit list
   of cell stems with sha256 of wav, receipt and timing file, and the frequencies present. It is made from file names
   and file hashes only (no decoding, no mode mix). The driver refuses to run without it (6.10).
1. block.json (copy of the manifest, pins, canary result) is written and checked against the freeze commit. The canary
   of 6.5 passes, else the run is refused. No registered decoding yet.
2. Cold pass per cell (receive_drm_iq.py) and timing pass per cell (section 2.2). Output: transports, E positions.
3. labels.json: window labels and programmes, from clear mode bytes of the union transport only (no key, no keying
   outcome is read). Written and hashed BEFORE step 4 runs, so selection cannot be steered by outcome.
4. Causal replay (section 3), then scoring (section 4), then drift log (section 5).
5. First-block checks (section 7) on the first block only; results are written into report.json, never fed back.

## 1. Inputs, layout, cell/block mapping, clock handling

1.1 Recorder output (read-only, as produced by examples/dec05/m1-capture/start_block.sh and
examples/dec03/capture/amend3/record_loop_grid.sh; cell file names follow ${LABEL}-${stamp}.wav):

```
BLOCKDIR/
  <site>-<kHz>-<stamp>.wav          48 kHz stereo 16-bit I/Q, 44-byte header, 4 bytes per sample pair
  <site>-<kHz>-<stamp>.wav.json     receipt (scripts/record_ubersdr_iq.py)
  <site>-<kHz>-<stamp>.wav.timing.csv   header sample_offset,sample_pairs,receiver_unix_ns
  (loop.log, watch.log and *.err files are not read)
```

Cell identity = file stem, which must match the regular expression ^(jl1edu|edo)-(6140|3205)-[0-9]{8}T[0-9]{6}Z$:
site = text before the first "-", kHz = second field, stamp = the trailing field. A *.wav in BLOCKDIR whose stem does
not match (a scout cell carries an extra field such as "r1") is not parsed as a cell: it makes the manifest step and the
driver refuse (1.6, 6.10), so no scout or foreign file can enter a block silently. The cell's nominal grid slot is not
used for anything; a cell's span comes from its own clock map (1.5).

Receipt fields used (names as in the Dec-4 and scout receipts): started_utc, sample_pairs, sample_rate_hz (must be
48000), packets, timestamped_packets, timestamp_jumps_over_one_sample, max_abs_timestamp_jump_ns,
first_timestamp_sample_and_unix_ns [sample, ns], last_timestamp_sample_and_unix_ns [sample, ns], iq_pcm_sha256,
packet_timing_file (resolved relative to the receipt's directory), sample_target_reached.

Timing csv: one row per websocket packet, sample_offset = index (in the wav) of the packet's first sample pair,
sample_pairs = 240 or 360 on every cell seen, receiver_unix_ns = receiver timestamp. The first few rows may have an
empty timestamp (3 to 9 rows in the scout cells; the receipt's first_timestamp_sample is the first row with one).
sample_offset is contiguous (checked on three scout csvs of 600 s, 384 s and 13 s: zero gaps; feasibility check on development data).

1.2 Cell validation (written into block.json, per cell; a failed cell is reported and excluded, never repaired):
- V1 the wav header is 44 bytes of PCM stereo 16-bit 48000 Hz and (file_bytes - 44) / 4 == receipt.sample_pairs
  (a shorter wav is a truncated cell: usable up to its real length, flagged `truncated`; longer is a failure);
- V2 sha256 of the PCM bytes (everything after the 44-byte header) equals receipt.iq_pcm_sha256 (verified on the Dec-4
  jl1edu cell: equal; 0.27 s for 230 MB with the file cached);
- V3 receipt missing or empty (the scout had two): the cell is `no_receipt`: span and clock come from the stamp in the
  file name (resolution 1 s) and the wav length; only arrival tier A3 (2.5) is available; reported as such;
- V4 csv checks (if the csv exists): rows contiguous, sum(sample_pairs) == receipt.sample_pairs, at least 99 percent of
  rows timestamped, timestamps strictly increasing within a segment (segments: 1.5). Failure -> csv unusable, flagged,
  receipt-linear map used.

1.3 Per-cell derived products (OUT/cells/<stem>/):
- rx/: the cold pass, `work/venv311/bin/python scripts/receive_drm_iq.py CELL.wav OUT/cells/<stem>/rx` with default
  options (this is how work/reflabel/keyed/* were made: offset 0 Hz, mlciter 1, wiener profile, start_sample 0). It
  writes rx/transport/data_units.npz (counters, phases, du) and rx/transport/provenance.json, and rx/rf/msc.bin,
  rx/rf/Dream.ini. A transport is the unit of "source" for the GroupStore merge (3.3): one source per cell.
- timing/: the timing pass (2.2): emit.npy (int64, E[r] = input sample pair index at which record r was written),
  timing.json (record count, sha256 of msc.bin and of E, wall seconds). strace.log is deleted after parsing unless
  the driver is run with --keep-strace (10.7 MB per cell).
Both passes are deterministic functions of the wav. Re-running them is always allowed and must give identical hashes.

Cold-pass state of a cell, decided by the artefacts on disk and never by the exit code of receive_drm_iq.py (FEASIBILITY
CHECK ON DEVELOPMENT DATA: every Dec-5 scout cell that did not lock has rx/report.json status no_msc_output, an rf/
directory without msc.bin and no transport directory at all; the scout report script died on the missing
rx/transport/data_units.npz. By the reviewer's reading of receive_drm_iq.py the transport is written before the later
exporter modules run, so an exception in one of them exits with code 1 although a complete transport is on disk):
| state | artefacts | consequence |
|---|---|---|
| ok | rf/msc.bin non-empty with size a multiple of 732, and transport/data_units.npz and transport/provenance.json load (counters, phases, du of shape (N, 716) uint8, equal lengths N >= 0) | the cell has its units. If the exit code was not 0 the cell is also flagged cold_exit_nonzero (printed, no other effect) |
| no_lock | wav valid (V1, V2 pass) and rf/msc.bin absent or of size 0 | zero units; timing pass skipped; the cell counts as RECORDED (its span is a covered span, so its groups are S6 where no other cell holds them); reported as no_lock; C5 and C1 are "not applicable" for it |
| cold_pass_failed | msc.bin non-empty but the transport is absent or does not load, or msc.bin size is not a multiple of 732, or the pass was killed by the time limit | zero units; timing pass skipped; counted as RECORDED (S6 where nothing else holds the groups), reported as cold_pass_failed and counted separately from no_lock; never repaired |
A cell whose wav fails V1 or V2 has no valid recording at all and is excluded (its time is S7 unless another cell covers
it); that is not a cold-pass state. No cell state stops the block. The Kd of a cell with zero units comes from 2.4
(sibling cells, block, prior).

1.4 Block, window and group mapping. A block is a pre-fixed UTC span [B0, B1) of one night, fixed in advance and
written in the committed block manifest (1.6); B0 and B1 are never taken from the command line or from the data. The
analysis windows of a frequency are all 300 s windows [w*300 s, (w+1)*300 s) wholly inside [B0, B1) (a 6 h block
has 72). A window that is only partly inside the span is an EDGE window: it appears in the per-window table and in
labels_<kHz>.json with edge=true and is excluded from every class, programme and total row (rule fixed here; no window
is dropped for any outcome). Edge windows are labelled (a row is generated for them like for any window) but are
REMOVED from the list of rows before mode_mix.programmes() is called, so an edge window never starts, extends or
splits a programme; because windows are consecutive in start_epoch, removal only cuts a run at the block edge.
A group (counter c) belongs to the window floor(T(c)/300000 ms); a group is atomic, all 60 words belong
to that window. The 250 counters of window w are c = ceil((w*300000 - T_REF_MS)/1200) + C_REF + (0..249). The two
frequencies are scored separately, never pooled (protocol section 6); within one frequency the two sites are merged.
Reception ends at B1 while a group on air at T(c) arrives about 3.7 s later (Kd), so the last non-edge window of a block
loses the groups with T(c) + Kd + 0.8 s > B1 (COVER_TAIL_S, 4.2): at most 4 of its 250 groups (1.6 percent of that
window) are S7 by construction (not reception loss); this is stated, not corrected, and N1_rec (4.4) excludes them.

1.5 Clock handling: the map M_cell from a wav sample index to unix ns, in decreasing order of preference.
- Tier K1, csv map (default when V4 passes). Packets are the csv rows in file order; packet i has first sample s_i
  (sample_offset) and timestamp t_i (receiver_unix_ns); rows with an empty timestamp are not timestamped packets: they
  carry no level and never create a break. Level of a timestamped packet: L_i = t_i - (s_i * 10^9 // 48000) (integer
  ns, Python floor division). A BREAK lies between two consecutive timestamped packets i-1, i when |L_i - L_{i-1}| >
  BREAK_NS (strictly greater). Breaks cut the cell into SEGMENTS of consecutive timestamped packets. The segments TILE
  the wav: segment j covers the sample indices [a_j, b_j) with a_0 = 0, b_j = a_{j+1} = s_i of the first timestamped
  packet after the break, and b_last = sample_pairs. Hence every sample index of the wav lies in exactly one segment
  and is placeable; "break gap" means a TIME gap (or overlap) between M_j(b_j) and M_{j+1}(b_j), never a gap in
  samples. Inside a segment j with timestamped packets from sample f_j (first) to e_j (last) the anchors are: f_j, then
  every multiple k*ANCHOR_SAMPLES strictly between f_j and e_j, then e_j (a segment with one timestamped packet has one
  anchor). The level of an anchor at sample x is the lower median (sorted ascending, index (n-1)//2, integer) of L_i
  over the segment's timestamped packets with abs(s_i - x) <= MEDIAN_HALF_SAMPLES; if there is none, the level of the
  single nearest timestamped packet of the segment (tie: the one with the smaller s_i). For a sample s in segment j:
  between the first and last anchor, level(s) = l0 + ((s - x0) * (l1 - l0)) // (x1 - x0) with (x0, l0), (x1, l1) the
  neighbouring anchors (Python ints, floor); below the first anchor and above the last anchor, constant extrapolation
  (the level of the first resp. last anchor). M_j(s) = (s * 10^9 // 48000) + level(s). A cell without breaks and with
  the first and last timestamped packet near the ends has 301 anchors per 1200 s. The time span of segment j is
  [M_j(a_j), M_j(b_j)]. K1 and K2 differ by less than 30 us on every scout csv (FEASIBILITY CHECK ON DEVELOPMENT DATA,
  fixture clock_scout.csv), far below any tolerance of this spec, so these details change no status; they are fixed
  so that two implementations give the same integers.
  Why medians and breaks: the per-packet timestamp scatter is a few microseconds to 30 microseconds (scout cells:
  steps between -17 and +30 us versus nominal), a step is therefore either scatter (< 1 ms) or a real clock step;
  an edge-preserving level keeps a real step sharp where a plain linear fit would smear it over the whole cell.
- Tier K2, receipt-linear map (csv absent or invalid): M(s) = first_ns + ((s - first_s) * (last_ns - first_ns)) // (last_s - first_s)
  with the receipt's first/last timestamp pairs, Python ints. Valid only if receipt.max_abs_timestamp_jump_ns < BREAK_NS;
  otherwise the cell has no usable clock map and only arrival tier A3 applies (flagged `clock_break_no_csv`).
- Tier K3, none (no_receipt cell): span from the stamp; only tier A3.
Cell span in unix ns: [M(0), M(sample_pairs)] for K2; for K1 each segment j has its own span [M_j(a_j), M_j(b_j)] and
the cell span is the set of those spans (time between segments counts as unrecorded: covered(c), 4.2, requires its
whole test interval inside ONE segment span).
Receiver clock offsets between sites are NOT corrected (a measured offset is tens of milliseconds, 2.8; check C3).

FEASIBILITY CHECK ON DEVELOPMENT DATA (clock): no timing csv survives for the Dec-4 cells, so the Dec-4 dry run can only
use the receipt-linear map K2. On the 22 Dec-5 scout csvs with at least 50 timestamped rows (scout rounds 1 and 2; the
check uses the csv only, no unit is involved) sample_offset is contiguous, the largest per-packet step against the
nominal rate is 29.7 us, no step exceeds 1 ms, no break is found, and K1 as written above minus K2 lies in -29.5..+23.9 us
over the timestamped packets (fixture clock_scout.csv, one row per csv). On the 600 s, 384 s and 13 s cells of scout
round 1 the receipt-linear map differs from the raw csv timestamps by -8.8..+11.6 us, -29.4..+6.4 us and -4.3..+12.6 us;
the same computation in int64 gave a bogus 640 s on the 600 s cell, the reason for 0.3. No clock break has been seen in
any csv; the break logic is exercised by synthetic tests only (T1; a synthetic 1200 s csv with 10 us noise, 5 ms step
and five untimestamped first rows gives 2 segments tiling the wav and a maximum K1 error of 1.1 us).

1.6 Block manifest and the refusal rules (fixes what may be chosen after seeing data: the block span, the cell list and
the frequency list). Before step 1 of 0.5 the block manifest is COMMITTED to the repository at
examples/dec05/m1-capture/blocks/<block_id>/manifest.json (block_id = START as YYYYMMDDTHHMMSSZ). It is made from file
names and file hashes only (no decoding, no mode mix, no look at any content), and has these keys:
```
{"manifest_version": 1, "block_id": str,
 "start_utc": "YYYY-MM-DDTHH:MM:SSZ",   # B0 = the START argument of start_block.sh, verbatim
 "end_utc":   "YYYY-MM-DDTHH:MM:SSZ",   # B1 = date of START plus the END HH:MM argument of start_block.sh, seconds 00
 "frequencies_khz": [int, ...],         # sorted ascending, the frequencies of the cells below (3205 and/or 6140)
 "cells": [{"stem": str, "site": "jl1edu"|"edo", "khz": int, "wav_bytes": int, "wav_sha256": hex,
            "receipt_sha256": hex|null, "timing_csv_sha256": hex|null}, ...]}   # sorted by stem, every cell once
```
Rules: (1) the cell list is every *.wav file of BLOCKDIR, none omitted and none added later; a stem that does not match
the regular expression of 1.1 or whose stamp lies outside [B0, B1) stops the manifest step (the owner removes the
foreign file first, and nothing is analysed meanwhile). (2) sha256 are of the files as they lie on disk (the wav hash is
of the whole file; the PCM hash of V2 is a separate check against the receipt). (3) The span in the manifest equals the
arguments the recording was started with; the driver has no --span and no --freqs option. (4) The manifest is the only
source of B0, B1, the cell list and the frequency list: the analysis reports EVERY frequency of frequencies_khz and
states any of 6140, 3205 that has no cell ("not recorded"); it never drops a frequency or a cell for an outcome.
(5) A manifest that is not tracked by git, or differs from its committed version (git diff against HEAD), makes the
driver refuse (6.10); block.json records the commit id of the manifest and the HEAD commit id. Cells recorded but unusable (no_lock, cold_pass_failed, failed V1
or V2) stay in the manifest and in the report with their state.

## 2. Arrival model

2.1 What the transport records give. Dream (offline patch, build/apply_kcbs_patch.py) writes one record per 400 ms
DRM frame to the dump: 732 bytes = u32 length + 728 bytes, holding one 716-byte data unit (DU, 4 packets x 182
bytes with CRCs). A record carries NO timestamp. rx/transport/provenance.json maps each key "counter,phase,packet"
(packet 0..3) to a list of [dump path, record index], one entry per CRC-valid copy of that packet. A unit of
rx/transport/data_units.npz (first row of its (counter, phase) key in file order) exists only when all four of its
packets are CRC-valid, but the packets of one unit may in principle come from different records (the salvage pools
packets by (counter, phase, packet)). For every Dec-4 cell all packets of a unit point to the same single record
(FEASIBILITY CHECK ON DEVELOPMENT DATA, fixture kd_cells.csv: 5 cells, 2975 units in data_units.npz, 3406 (counter,
phase) keys in provenance of which the other 431 have fewer than four valid packets, zero units with more than one
record). The record index r and the unit's tick t = 3*c + phase are related by t - r = constant within a lock segment;
the constant was one value per cell on all 5 Dec-4 cells (offsets 133218195, 133219243, 133216260, 133221211,
133222266). Hence record order IS air order; what is unknown is only the wall time at which each record was produced.

Record of a unit (causal definition): a unit exists at the receiver when its LAST needed packet is in. For each packet
q = 0..3 of the unit let rec_q = the smallest record index among the provenance entries of (c, p, q) (the earliest
valid copy of that packet; an entry whose dump path is not this cell's rf/msc.bin voids E for the cell, flag multi_dump,
tier A3). Then rec(u) = max over q of rec_q. A missing provenance key for a packet of a unit makes rec(u) missing (tier
A3 for that unit). When all four packets point to one record, rec(u) is that record. The cell is flagged
`multi_record_units` with the count of units whose entries list more than one distinct record. The smallest-index
variant rec_min(u) = the smallest index over all packets and copies is NON-causal (it can place a unit before its last
packet exists) and is used only as a sensitivity report: C4 prints the number of units whose in-time status would
change under rec_min(u).

2.2 Exact emission position E(r) (tier E). Dream is a causal, deterministic decoder: record r is written at a fixed
input position. The timing pass re-runs it on the cell wav in the same configuration as the cold pass and observes
how much of the wav it had read when it wrote each record:
- command (cwd = OUT/cells/<stem>/timing, Dream.ini copied from rx/rf/Dream.ini):
  `nice -n 10 env QT_QPA_PLATFORM=offscreen KCBS_DUMP_MSC=$PWD/msc.bin DREAM_FILE_OFFLINE=1 strace -f -y -s 0
  -e trace=openat,read,pread64,write,lseek -o strace.log build/dream-src/dream -c 6 --sigsrate 48000 -m 1 -f CELL.wav --mlciter 1`
  (this is the command of the prototype; it reproduces the cold pass's msc.bin byte for byte on all five Dec-4 cells,
  which is the validation, and the driver re-checks that identity on every cell);
- integrity: sha256(timing/msc.bin) must equal sha256(rx/rf/msc.bin). If not the timing pass is void for that cell
  (tier A3 applies) and the mismatch is reported;
- parsing (examples/dec05/m1-capture, stage 2 implements). Rule, exact: let WAV be the path of the cell wav as strace -y
  prints it. Scan the log in file order; every successful openat of WAV (return value >= 0) RESETS the state (pos = 0,
  file offset = 0, list of emissions emptied), so only the LAST open counts. After the last open: a read(WAV, ..., n) =
  r with r >= 0 advances the file offset by r; a pread64(WAV, ..., n, off) = r does not move the file offset and
  contributes off + r; an lseek(WAV, ...) = x ONLY sets the file offset to x (strace prints the resulting absolute
  offset for SEEK_SET, SEEK_CUR and SEEK_END alike) and NEVER raises pos. `pos` = the largest value of (file offset
  after a read) or (off + r of a pread64), i.e. the largest end offset of bytes actually read by read and pread64 after
  the last open. At every write of exactly 732 bytes (return value 732) to the dump path append pos; E[r] = (pos - 44)
  // 4. Dream reads the wav in 2560-byte reads = 640 sample pairs (13.33 ms), so E has a 640-sample-pair quantum.
  Why this wording: the real log of the jl1edu 22:00:59 cell opens the wav 4 times; each open reads the 44-byte header,
  then does lseek(WAV, 230400000, SEEK_CUR) = 230400044 (an end-of-file probe) and lseek(WAV, 44, SEEK_SET) = 44 before
  the next open. A parser that let lseek raise pos gives E = 57600000 (end of file) for every record, a silent wrong
  arrival model that C5 (monotone, E <= sample_pairs, msc identity) alone would not catch (fixture strace_probe.json
  holds the real pattern, T2 uses it; the added C5 sanity conditions below catch it).
- E is non-decreasing and E[r] <= sample_pairs; E has more than one distinct value (when it has at least 2 records) and
  E[0] is below 10 percent of sample_pairs (a cell whose lock is acquired later than that falls to tier A3, which is
  conservative; the five Dec-4 cells have 0.2 to 5.4 percent).
FEASIBILITY CHECK ON DEVELOPMENT DATA (timing pass), five Dec-4 cells, 1200 s cells decoded in about 14 s (plain) and 15 to
22 s (under strace, nice 10, machine load dependent); msc.bin of the strace run is byte-identical to the cold pass on all
five cells (sha256 equal); the parse takes 0.2 s; E regenerated with the rule above from fresh strace runs equals the E
of the earlier prototype runs on all five cells (np array equal) and is identical across two separate runs. Spacing of E
between consecutive records in the jl1edu 22:00:59 cell is 17920 (1996 times), 21760 (996) or 23040 (1) sample pairs
(0.373, 0.453, 0.480 s; the other cells add 19200 and 20480, and the cell edo 21:47:52 one 253440 pair pause), mean 0.4 s:
records are emitted in bursts of the 640-pair read quantum, not at a steady 0.4 s, which is why E must be measured
instead of modelled. Fixture timing_E.csv: per cell the record count, first and last E, sha256 of E (int64 little-endian), spacing histogram.
Prefix-run check (independent of strace): Dream run on a prefix of the wav that ends at E[r] - 640 pairs yields r
records, at E[r] yields r+1 (record 100 of the jl1edu 22:00:59 cell: E = 2039040; 100 records at 2038400, 101 at
2039040; the 2037760 prefix also gives 100). This is the spot check of C5 and the fallback if strace is unavailable
(the fallback is "prefix-check only", not a full E: without strace the cell uses tier A3).

2.3 Arrival of a unit (tier A1/A2). t_a(u) = M_cell(E[rec(u)]) in integer ns, on the cell's own receiver clock, with
rec(u) of 2.1. The sample whose consumption completes the record is the earliest moment the unit exists at the receiver,
which is what a live receiver sees up to the processing time of the live decoder and the live transport finalisation
(neither is measured offline; 2.8 and check C2 report their effect as a sensitivity, it is not hidden in a constant).

2.4 Counter-clock model, calibration from data only. Under the counter clock a unit (c, p) is on air at
T(c) + 400*p ms (frame start). Define the unit's offset in integer ns K_ns(u) = t_a(u) - (T(c) + 400 p) * 10^6 where
t_a(u) is the E-based arrival of 2.3 (before any outlier decision). Let U_E(cell) = the units of the cell with an
E-based arrival: the cell has a valid E (timing pass void-free, C5 conditions of 2.2 met), a usable clock map (K1 or K2),
rec(u) exists and rec(u) < len(E). Per cell Kd_cell = the LOWER MEDIAN of K_ns(u) over ALL units of U_E(cell) (sorted
ascending, element (n - 1) // 2; integer ns), with NO outlier filter, and only if n >= KD_MIN_UNITS = 20. The outlier flag
of 2.5 is then evaluated against this Kd (a median is robust to up to 49 percent outliers; C4 reports the outlier count,
and the same set and the same minimum are used by C1). The model arrival for any unit of the cell:
t_m(u) = (T(c) + 400 p) * 10^6 + Kd_cell ns.
Fallback order for a cell with fewer than 20 units in U_E (including a cell with no units, 1.3): (a) lower median of the
Kd of the other cells of the same site and frequency in the block that have their own Kd; (b) lower median over all
cells of the block with their own Kd; (c) KD_PRIOR_S = 3.72 s with the flag `kd_prior` (this constant is development
data from Dec-4 and is never updated). Nothing is fitted to the registered night except these medians, and a median over
placed units is the only data-driven quantity; no free parameter is tuned against any coverage number.
FEASIBILITY CHECK ON DEVELOPMENT DATA (Kd, five Dec-4 cells, 6140 kHz, both sites; fixture kd_cells.csv, units = rows of
data_units.npz): per-cell median Kd = 3.690939, 3.718186, 3.684772, 3.730353, 3.738234 s; per-cell mean K = 3.6936,
3.7212, 3.6905, 3.7346, 3.7414 s (cell std 0.022 s, per cell min/max within about +-0.05 s of the mean; 1.4826 x MAD about
0.039 s); mean of cell means 3.7162, std 0.0208, range 3.6905..3.7414. KD_PRIOR_S = 3.72 is the rounded mean. Within a cell
the units sit on the line t_m = T(c) + 0.4 p + Kd to a std of 0.022 s: the counter clock explains arrival to a few tens
of milliseconds. The cell edo 21:47:52 has a 5.3 s emission pause at record 14 (during acquisition, before its first unit
at record 210; its first record is at 10.3 s and a straight-line fit of E against record index has a slope 123.6 ppm off
nominal) and still has std 0.022 s, because K is computed per unit from its own E; the linear fit of E versus record
index is NOT used anywhere.

2.5 Tier decision per unit (the "arrival tier" is recorded per unit and summarised per cell):
| tier | condition | t_a(u) |
|---|---|---|
| A1 | cell has valid E and K1 map, E-based arrival within OUTLIER_S of t_m | M_K1(E[rec]) |
| A2 | cell has valid E and K2 map (no csv), within OUTLIER_S of t_m | M_K2(E[rec]) |
| A3 | no valid E, or no usable map, or the E-based arrival is an outlier (abs(t_a - t_m) > 0.25 s, integer ns, strictly greater), or rec(u) missing, or rec(u) >= len(E) | t_m(u) |
A unit is never left unplaced: A3 needs only the counter and a Kd, and Kd always exists (fallback c). Under K1 every
sample is placeable (1.5: the segments tile the wav). The counter is CRC-protected data, the outlier test exists because a
wrong clock map or a wrong record index is more likely than a wrong counter; an outlier is re-placed on the model and
counted (`n_outlier` per cell; C1 and C4 look at it). If a unit's counter is itself implausible (its model time
(T(c) + 400 p) * 10^6 + Kd_cell lies more than 120 s outside the hull of the cell's span, from the start of the first
segment to the end of the last) it is `implausible`: excluded from the store, counted, and listed in report.json (never
seen on Dec-4).

2.6 Uncertainty (the numbers the model carries, stated, not used as free parameters; the measured entries are a feasibility
check on development data, Dec-4 and Dec-5 scout cells):
| source | size | enters |
|---|---|---|
| E quantum | +0 / -13.3 ms (record written at the end of a 640-pair read) | A1/A2 |
| K1/K2 map | below 30 us (K2 vs csv on scout cells) | A1/A2 |
| live vs offline decoder processing and live transport finalisation | not measured offline (finalisation lookahead of the live prototype: up to 1.2 s, live-map README S3) | not in any arrival; its effect on D is the sensitivity table of 2.8 and C2 |
| counter-clock model (A3), own-cell Kd | +-0.03 s (std of K within a cell 0.022 s) | A3 |
| A3 with Kd borrowed from another cell | +-0.05 s (std of cell means 0.021 s, range 3.690..3.741) | A3 |
| A3 with KD_PRIOR_S | +-0.07 s on the five development cells | A3 |
| inter-site clock offset | 28 ms on Dec-4 (mean arrA - arrB -0.0275 s, std 0.0001 s over 204 shared units) | admission, first-arriving |
All entries are far below the 4 s admission window; section 2.8 shows how much slack that is.

2.7 What happens to a unit that cannot be placed. By 2.5 none is left unplaced; the failure cases and their effect:
(1) timing pass void (hash mismatch, strace missing, parse error, failed C5 sanity conditions of 2.2): the whole cell uses
tier A3 with Kd from siblings or the prior; the cell is listed under `arrival_tier_counts` and C5 reports it. (2) K1 and K2
both unusable: same. (3) a cell with no valid wav (V1 failure): its units do not exist; its time is S7 (unrecorded)
unless the other site covers it. (4) implausible counters: dropped and counted. (5) a no_lock or cold_pass_failed cell
(1.3) has no units at all: nothing to place, its time is S6. The consequence of a lower tier is a larger arrival error of
at most a few tenths of a second (2.6) against a 4 s window; section 2.8 quantifies that no group changes status for
errors below 4.25 s on the Dec-4 pair. The driver additionally reports, per block and frequency, the fraction of units
placed by A3 and the in-time status flips if all E-placed units are replaced by their A3 values (check C13 of section
7, output field a3_flips of report.json), so the choice of tier is never an unreported step.

2.8 Dec-4 sensitivity (FEASIBILITY CHECK ON DEVELOPMENT DATA; fixtures sensitivity_delta.csv and
sensitivity_D_lambda.csv). Pair: jl1edu 22:00:59 and edo 22:07:57 (6140 kHz; the cells overlap for 781 s), the 623
counters 44406436..44407058 of the overlap, of which 279 are complete (all three phases held by at least one receiver; jl1edu
alone 132, edo alone 185). Shifting all arrivals of the edo receiver by delta seconds before admission (cutoff t_ref + 4 s):
| delta (s) | <= -5 | -4.5 | -4.25 ... +4.25 | +4.5 | >= +5 |
|---|---|---|---|---|---|
| groups complete in time (of 279) | 272 | 273 | 279 | 278 | 276 |
So the in-time set is flat for |delta| <= 4.25 s and changes by at most 7 of 279 groups beyond (full grid in the fixture);
with the admission cutoff at t_ref + D the set does not depend on the arrival model unless one receiver lags the other by
more than about 4.25 s. Sweeping (D, margin) over D in {3, 4, 5} s and margin in {0, 0.5, 1} s changes nothing (279 of 279
in time, 0 late, in all 9 cells of the sweep). Reason: a unit of phase p cannot arrive before T(c) + 0.4 p + Kd, so phases
0 and 1 are older than phase 2 by construction, and the second receiver's copy is within about 30 ms. In all 279 complete
groups t_complete equals t_ref (lag 0 ms): the last phase to arrive is phase 2 at the first-arriving receiver. D can only
bind through a receiver that is seconds late. The consequence for this analysis is stated plainly: on Dec-4-like data
"complete" and "complete in time" coincide, and the late layer (S3, S4) is expected to be empty; its logic is specified and
unit-tested (T4, T8) but has no real-data exercise (section 8.4). In the same pair the first-arriving receiver of phase 2
was jl1edu for 144 of 316 group-phase-2 events and edo for 172 (at delta = 0): both sites lead in turn, within 28 ms
(mean arrival jl1edu minus edo -0.0275 s, std 0.00015 s over 204 shared units).

2.9 Worked example (FEASIBILITY CHECK ON DEVELOPMENT DATA, jl1edu 22:00:59, receipt-linear map, no csv): counter c =
44406093, T(c) = 1795934381232 + 1200*6093 ms = 1796421692832 ms = 2026-12-04T22:01:32.832Z, window start
1796421600000 ms (22:00:00Z), tick - record offset 133218195, so records 84, 85, 86 hold phases 0, 1, 2.
E[84], E[85], E[86] = 1733120, 1751040, 1768960. Receipt: first (2880, 1796421660503163604), last (57599760,
1796422860437443745). M(s) = 1796421660503163604 + (s - 2880) * 1199934280141 // 57596880 (integer; slope 20833.3208 ns
per pair). Arrivals: phase 0 1796421696549808645 ns, phase 1 1796421696923141755 ns, phase 2 1796421697296474864 ns,
offsets from T(c) + 0.4 p of 3.717808645, 3.691141755, 3.664474864 s. (The three offsets differ by 26.7 ms because the
records are emitted in 640-pair bursts, section 2.2: that is the +-0.03 s of 2.4.) With the receiver alone: t_ref
= 1796421697296474864, cutoff = t_ref + 4000 ms = 1796421701296474864 (the literal deadline, 3.3), all three phases are
admitted (arrival <= cutoff), t_complete = t_ref (phase 2 is last). Fixture worked_examples.json holds these numbers.

## 3. Causal replay and keying semantics

3.1 Purpose and shape. The replay answers, for every group on air, one question: would the live receiver of protocol
section 0 (one group plus decode, 3 to 5 s playout buffer, here D = 4 s) have had an accepted key for it by the
deadline? It is a forward pass over time. It never looks at a future group, a late unit or a later decision, and its
accept rule is the frozen gate; only the unit arrival times and the context available to the solver differ from the
batch run (keyed_listen.py, solve_and_audit) that produced every earlier number.

3.2 Event model. Per frequency F of a block, sources = the cells of F (both sites). Each source contributes at most
one event per key (c, p): its FIRST copy, defined as the first row of that key in the file order of
rx/transport/data_units.npz (the GroupStore rule, scripts/group_store.py read_transport_units; this is a definition, not a
claim about record order). The driver asserts at run time that for every key with more than one row, rec(u) of the rows
is non-decreasing in file order (the first row is then also the earliest copy); a violation is listed in report.json
as copy_order_mismatch and the file-order copy is still used. All five Dec-4 transports have zero duplicate keys and rows
sorted by key and by record, so this rule is unexercised on development data (T5 exercises it synthetically). Later copies of
the key inside the source are ignored whatever their bytes (GroupStore rule, never a conflict). An event is (t_a, receiver, source, 716 bytes) with t_a from section 2. Receiver
order for ties: jl1edu before edo; then source (cell stem) lexicographic. Events of one key are ordered by
(t_a, receiver order, source).

3.3 Admission and merge (per group c). Let copies[p] be the events of (c, p).
- t_ref(c) = the earliest t_a of copies[2] (the phase-2 unit at the first-arriving receiver). If copies[2] is empty
  the group has no t_ref and can never be in time (statuses S5 to S7).
- first_rx(c) = the receiver of that earliest copy. cutoff(c) = t_ref(c) + D_MS = t_ref(c) + 4000 ms, the literal plan
  text ("within D of that moment", 0.1); no safety margin is subtracted [PENDING DECISION A1: owner] (recommended: literal D;
  the alternative of a fixed 0.5 s margin is cutoff = t_ref + 3500 ms; check C2 prints both).
- admitted[p] = the events of copies[p] with t_a <= cutoff(c) (integer comparison; equality admits).
- merged_in[p] by the GroupStore rule on the admitted events: no admitted event: absent; the admitted events from
  different sources are byte-identical: that unit; they differ: CONFLICT, the unit is dropped from the group and a
  conflict is counted (expected 0; C8). Conflicts are evaluated on ALL copies admitted by the cutoff, including a copy that
  arrives after t_complete(c) (the second receiver's copy arrives about 28 ms after the first on Dec-4): a conflict is a
  retrospective integrity rule, not something a live receiver could see in time; it can only remove a unit, and a group
  without conflict is unaffected by it.
- complete_in(c) iff merged_in[p] is present for p = 0, 1, 2. t_complete(c) = max over p of the earliest t_a among
  admitted[p]. The group's key may only use data that arrived by t_complete(c).
- merged_any[p] by the same rule on ALL events (admitted or later) gives complete_any(c) and the "held" set used by the
  taxonomy (4.2). The set of complete_any groups of a frequency equals GroupStore.from_transports(all cell transports)
  merged complete groups (T5 asserts the equality).
Mixed-receiver semantics: phases of one group may come from different receivers; the three units are merged
byte-exactly (all CRC-valid, conflict-free), then the key is solved ONCE per group from the merged bytes. No receiver
identity enters the solver. A phase's arrival is the minimum over receivers (so the second receiver can only
complete a group earlier, never later), the group completes when its last phase is available from any receiver,
and the deadline counts from the first-arriving phase-2 copy. A phase-2 held only by the slower receiver sets t_ref
to that receiver's arrival (the frozen definition, applied literally).

3.4 Forward pass. Groups with complete_in are processed in ascending (t_complete, c). For each group c:
1. context: prev_unit as in 3.5 (or None);
2. solve: `R2 = solve_group(tails_c, model, present=np.ones(3, bool), alternatives=6, prev_unit=prev_unit)` where tails_c
   is the 3 x 16 array of bytes 698..713 of the three merged units, `model` = TextModel.load(MODEL); never next_unit;
3. audit (isolated, 3.6) and acceptance (3.6);
4. record: counter, t_ref, t_complete, first_rx, prev_unit_used (bool), prov (R2['provenance']), margin_bytes0_11 =
   min(R2['column_margin'][:6]), margin_all8 = R2['margin'], choice, accepted, ks (16 bytes of the chosen candidate,
   or of candidate 0 if none passes), flags of the audited candidates.
The driver asserts causality on every group (`assert_causal`). "Used" means the bytes fed to the solver: the earliest
admitted copy of each of the three phases of c (their bytes are the merged_in bytes) must have t_a <= t_complete(c) (this
holds by definition of t_complete, the assertion guards the implementation), and the group c-1 whose pass-1 result gives
prev_unit must satisfy t_complete(c-1) + S1_MS <= t_complete(c). Copies read only for the conflict check of 3.3 are not
"used". A violation is a bug and aborts the run.

3.5 What goes into prev_unit (rule R_complete). The solver takes one optional hint: the last plaintext text unit of the
previous group, because the text stream continues across groups. Definitions: pass-1 of a group g =
`solve_group(tails_g, model, present=np.ones(3, bool), alternatives=6)` with NO context (no prev_unit, no next_unit,
never chained from g-1); prev_unit(g) for use by g+1 = `int(units_of(tails_g ^ R1_g['ks'])[2, NUNITS-1])` (the last
unit, index 7, of phase 2 under pass-1's best key; units_of and NUNITS from scripts/group_text_keys.py).
| state of c-1 when c completes | prev_unit for c |
|---|---|
| c-1 complete_in and t_complete(c-1) + S1_MS <= t_complete(c) | prev_unit(c-1) from its pass-1 - used whether or not c-1 was accepted |
| c-1 complete_in but t_complete(c-1) + S1_MS > t_complete(c) (c-1 not ready yet) | None |
| c-1 partial, absent, or complete only late (not complete_in) | None |
Why unkeyed c-1 still supplies a hint: the hint only steers the search; accepting c still needs c's own role-0 EVS
audit and margin, so a wrong hint cannot create an accept (it can only lower margin, i.e. lose one). Why partial c-1
supplies none: a partial group's pass-1 would run on fewer than three phases, a path the live receiver would have to
re-do when the missing phase arrives; excluding it keeps every context derived from a group that is itself a candidate.
Why no chaining: each group's result then depends only on its own tails and the previous group's tails, so one wrong
group cannot propagate along the carousel (protocol section 7: a wrong key costs one 1.2 s group).
Worked example (FEASIBILITY CHECK ON DEVELOPMENT DATA, jl1edu 22:00:59, receipt-linear map; every number below is in the
fixture worked_examples.json, regenerated by code with the parser and cutoff of this spec): c-1 = 44406391 and c = 44406392.
Arrivals (ns): c-1 phases 1796422054149594116, 1796422054522927225, 1796422054896260334 (t_ref = t_complete(c-1) =
...054896260334); c phases 1796422055349593396, 1796422055722926505, 1796422056096259614 (t_ref = t_complete(c) =
...056096259614, cutoff ...060096259614); offsets from T + 0.4 p of 3.7176, 3.6909, 3.6643 s for both. Ordering: t_complete(c) -
t_complete(c-1) = 1.19999928 s >= S1 = 0.15 s, so the hint is available. Pass-1 of c-1 gives ks = 34bfaa0c85376c16222d5247e8d92909
and prev_unit = 48372. Pass-2 of c: without the hint margin_bytes0_11 = 4.135 (all-eight margin 2.350), candidate 0
passes the EVS audit, but 4.135 < 5.0 so NOT accepted; with prev_unit = 48372 margin_bytes0_11 = 5.347 and the group
is accepted (all-eight margin still 2.350: the gate does not look at role-1 bytes). This is the one group of the 757
whose accept status the hint changes. The pair 44406093 / 44406094 of 2.9 shows the neutral case: margin 6.708 with and
without the hint, accepted either way.
FEASIBILITY CHECK ON DEVELOPMENT DATA (rule choice, five Dec-4 cells, 757 complete groups, fixture rule_variants_3_5.json,
every variant run with the isolated audit of 3.6 and float32 margins; the batch reference is each cell's
work/reflabel/keyed/<cell>/keys.npz, fixture batch_reference_5_3.json): accepted counts per rule (jl 22:00, edo 22:07, edo 21:47, jl 22:21, edo
22:28): none (no context) 224, 319, 78, 53, 18 = 692; R_complete 225, 319, 78, 53, 18 = 693; batch's own prev rule (c-1
with phase 2 present, pass-1 on its present mask) the same 693; chained 693; batch with next_unit too 225, 318, 78, 54,
18 = 693 = the reference. Context therefore changes at most one accept in 757; R_complete and the batch prev rule give
identical accept sets and the same mismatches against the batch keys, and differ only in margins (R_complete reproduces the batch
margin_bytes0_11 to 1e-3 in 703 of 757 groups, the batch prev rule in 727, full batch context in 757; no context in only 486).
These counts depend on no clock model and no cutoff: every complete group of a single cell is complete_in at the literal D, and
the only time test of the rules above is the 150 ms readiness test, met in all 757 groups.
In the 552-group Dec-4 dry run (3.10, pair of cells), 136 groups had no prev context under R_complete, all because
c-1 was absent or partial (none because it was not ready).

3.6 Audit and acceptance (isolated, history-free). The frozen batch harness calls the EVS decoder once for all
candidates of all groups, so decoder state carries across groups. In one Dec-4 group (edo, counter 44406886) that
history flips the audit (candidate 1 passes in the batch call, candidate 0 passes when the group is audited alone;
per-group and per-candidate calls agree; fixture audit_history_3_6.json: on the two largest Dec-4 cells, 590 complete groups, the
batch call and the per-group call give different flag vectors in that 1 group only, and the per-group and per-candidate calls give
identical flag vectors in all 590). The replay uses the history-free semantics protocol section 7 states
("per-group and history-free"): candidates are cands = [R2['ks']] + [bytes.fromhex(a['ks']) for a in R2['alternatives']]
(rank order, six candidates at most: solve_group(..., alternatives=6) returns the best key and five alternatives, so
choice is one of 0..5, or -1 when none passes); for j, k in enumerate(cands): f_j = role0_flags([(du3, k, np.ones(3,
bool))], TRACED)[0] (a call with ONE item, so no state is shared with any other group or candidate); the first j with
f_j == 0 is the choice; stop there (early exit). accepted = (choice >= 0) and (margin_bytes0_11 >= ACCEPT_MARGIN or
R2['provenance'] == 'idle'). If choice = -1: not accepted, ks = cands[0]. du3 = the 3 x 716 merged unit bytes. min_phases = 3
holds by construction. Margins are float32 exactly as solve_and_audit stores them (np.float32 of the solver's float64;
the 5.0 comparison is made on the float32 value; 3.10 reports whether the float64 comparison would change any accept on
the dry run). The all-eight-column margin is recorded for the drift log and for any later use of role-1 bytes
(protocol section 7: role-1 bytes 12 to 15 are accepted on neither the margin over bytes 0 to 11 nor the role-0
audit, so M1 reports their accuracy separately; this replay only carries them).
Wording of the audit claim [PENDING DECISION A5: Mythos]. Protocol section 7 calls the gate "per-group and history-free"
and bounds it by 0 errors in the 1,782 labelled of 2,272 accepted on sealed TEST (one-sided 95 percent bound about 0.17
percent). That measurement used the batch harness, whose audit call carries decoder state from one group to the next
(the 44406886 case above), so the history-carrying batch audit and the isolated audit of this replay are two different
procedures that agree on almost all development groups (3.10) but not on every one. Until Mythos rules, every output of
this analysis says "isolated per-candidate role-0 audit" and states that the 0.17 percent bound was measured on the
history-carrying batch audit and is transferred to the isolated audit as an assumption, not as a measurement.
Recommendation: accept the transfer for the live path (a live receiver necessarily runs isolated calls) and state it in
the M1 report in those words.
Ownership note (pointer only). The protocol section 7 bullet "Codec-gate audit" (exact TCX20/HQ termination checks on
role-0 frames of transform groups, run as an audit per group) is not implemented or scored here; it is owned by
examples/dec05/m1-capture/ROLE1-TRUTH-SPEC.md. This spec keeps only the acceptance gate of this section (margin plus the
role-0 EVS audit) and the counts of 4.2.

3.7 Solver latency and how it enters D. The deadline is t_ref + D; a key needs t_complete + (solver time) <= t_ref + D.
The replay does not measure the solver per group (that would make results depend on machine load) and subtracts no
latency budget: it admits units arriving up to t_ref + D_MS (literal D, 0.1; [PENDING DECISION A1: owner]), so "in time"
= "complete by the literal deadline". The solve time is a separate, measured quantity (below); the sensitivity table
LAMBDA_SENS_MS = {0, 500, 1000} ms of 2.8 prints what a fixed solver budget of that size would remove from S1 (cutoff
t_ref + D - LAMBDA), as an OUTPUT only. Whether a live receiver must have its key by t_ref + D - 0.5 s instead of
t_ref + D is the owner's question (pending decision A1): the literal reading is what the plan text and the owner's reply say, the 0.5 s
margin is a conservative alternative that the sensitivity table prices. FEASIBILITY CHECK ON DEVELOPMENT DATA: solve_group alone 0.0645 s per group
(12 groups, nice 10, one core); the whole keyed group in the dry run (pass-1 of c-1, pass-2 of c, isolated audit with
early exit) 0.10 to 0.12 s average (57 to 65 s per 552 groups, load dependent); on the live critical path only pass-2 plus audit counts
(pass-1 of c-1 is done 1.2 s earlier). The driver records the wall time of pass-2 plus audit per group in runtime.json
and C10 reports its p99 (INFO; a finding if above 500 ms); no measured value ever enters the cutoff (it would break
determinism). If p99 ever exceeded 500 ms the finding is reported, not patched.

3.8 First-arriving receiver and tie order are in 3.2 and 3.3. Per-site lead counts (groups where each site had the
earliest phase-2 copy) are written to the group table and summarised per window.

3.9 Late layer (S3, S4). A group that is complete_any but not complete_in missed D with at least one phase (a receiver
lagged by more than D = 4 s, or a phase never reached the first-arriving receiver in time). It is concealed live. For
reporting only, it is keyed offline by the same procedure on the merged_any units (context from c-1 if c-1 is
complete_any, no ordering test): accepted -> S3, else S4. S3/S4 numbers never enter N1, N2 or N3 (protocol section 0:
late keys are an optional delayed layer reported separately). FEASIBILITY CHECK ON DEVELOPMENT DATA: 0 late groups
in the Dec-4 pair (2.8).

3.10 Comparison with the batch keyed_listen run, Dec-4 (FEASIBILITY CHECK ON DEVELOPMENT DATA; regenerated by running the
reference prototype of this spec, fixture merged_pair_comparison_3_10.json). The replay differs from batch in four ways: no next_unit;
context only from complete_in c-1; isolated audit; time admission. Over the five Dec-4 cells, each replayed alone with the
literal cutoff (757 complete groups; the rule variants are in 3.5):
- accept-set differences vs the batch keys.npz: 2 of 757 (0.26 percent), one each way: counter 44406761 (edo 22:07:57)
  batch margin 4.19 -> rejected, replay margin 8.44 -> accepted; counter 44407214 (jl 22:21:05) batch margin 5.83 ->
  accepted, replay margin 4.27 -> rejected. Both batch margins lie within 1.0 of the 5.0 threshold; both persist with the
  batch's prev rule and vanish with next_unit added, so the missing next_unit moves the margin.
- keys among both-accepted groups (692): 689 identical in all 16 bytes, 691 identical in ks[0..10]; the exceptions are
  44406886 (ks[0..10], the audit-history artefact of 3.6: the replay's key is candidate 0 (choice 0), which is also what the
  per-group and per-candidate audit calls choose), 44406372 (ks[14] only) and 44407189 (ks[14], ks[15] only): role-1 bytes no gate checks.
- margin_bytes0_11 equal (to 1e-3) in 703 of 757 groups; the other 54 differ because the next hint is absent.
- merged pair (jl 22:00:59 + edo 22:07:57, GroupStore-merged, 552 complete groups, 136 of them without prev context, all
  because c-1 was absent or partial): replay accepts 506, batch on the merged transport accepts 506, the accept sets are
  identical, 503 keys identical in all 16 bytes, 505 in ks[0..10] (the exception is 44406886), 2 differ in role-1 bytes only
  (44406372, 44407189), 515 of 552 margins equal.
- float32 versus float64 margins: comparing the solver's float64 minimum margin with 5.0 instead of the float32 value stored
  by solve_and_audit changes no accept in the 757 single-cell groups nor in the 552 pair groups.
- candidates: the audited batch choice histogram over the 757 groups is choice 0: 746, 1: 1, 3: 4, 5: 3, none (-1): 3 (so the
  sixth candidate, choice 5, is used and a seventh does not exist: 6 candidates, 3.6); in the pair dry run choice 0: 548,
  3: 1, none: 3.
Conclusion carried into the registered analysis: the causal gate makes the batch decision on 755 of 757 groups on
this data; the two flips are margin-threshold effects, one in each direction. The registered run repeats this
comparison on its first block (C9) and reports it; it does not gate.

3.11 What the replay does not do: no carousel confirmation, no next-group context, no soft combining of bits
across receivers (only whole-unit merge), no re-keying of a group after its deadline, no use of any reference or
labelled data. Role-1 fill, solved roles 2/3, estimator and committer are policy actions applied by the scheduled
receiver to a keyed group; this spec scores which groups they are applied to, not their audio.

## 4. Group status taxonomy, word accounting, the three numbers

4.1 Windows. For a frequency, the rows of the scorer are the analysis windows of 1.4 (non-edge), the label classes,
the programmes and the totals; edge windows appear only in the per-window table.

4.2 Group status (one per counter on air, evaluated top to bottom, first match wins). held(c) = the phases with a
merged_any unit (conflict-dropped units are not held).
| id | name | predicate | live action |
|---|---|---|---|
| S1 | keyed_in_time | complete_in and accepted | keyed: role-0 exact, role-1 fill/hold per policy table |
| S2 | received_unkeyed | complete_in and not accepted | conceal (protocol section 1: received-unkeyed group) |
| S3 | late_keyed | all three held, not complete_in, offline accepted | concealed live; reported only |
| S4 | late_unkeyed | all three held, not complete_in, offline not accepted | conceal |
| S5 | partial | 1 or 2 phases held | conceal / PLC |
| S6 | missing_recorded | nothing held and covered(c) | EVS PLC |
| S7 | missing_unrecorded | nothing held and not covered(c) | EVS PLC |
Sub-count, not a status: S1_m8 = the S1 groups whose all-eight-column margin satisfies margin_all8 >= ACCEPT_MARGIN (5.0, the
frozen module constant) or whose provenance is idle. Protocol section 7 accepts role-1 bytes 12 to 15 on neither the
margin over bytes 0 to 11 nor the role-0 audit and "requires the full eight-column margin wherever role-1 bytes are used",
so S1_m8 is the count of keyed groups whose role-1 bytes may be used (role-1 fill, committer, role-1 pseudo-hidden truth).
S1 itself keeps its gate meaning (bytes 0 to 11). [PENDING DECISION A6: both] the threshold value 5.0 for the
eight-column margin (recommended: 5.0, the value ROLE1-TRUTH-SPEC already uses; the 506-group dry run has 495 of 506 at or
above it, 4.8). Names: the status ids S1..S7 are the only meaning of S-digit labels in this spec; the stratum
that ROLE1-TRUTH-SPEC called S5 (accepted and eight-column margin >= 5.0) is cited here as ROLE1:M8HI and is the set S1_m8
(accepted in-time keys with margin_all8 >= 5.0); its complement among accepted keys is ROLE1:M8LO (called S0 there).
covered(c) = there is a cell X of F whose clock-map span (one segment, 1.5) satisfies M_X(0) <= T(c) + Kd_X - COVER_LEAD_S
and T(c) + COVER_TAIL_S + Kd_X <= M_X(sample_pairs), times in unix seconds with T(c) in seconds and Kd_X the cell's
Kd (2.4). It separates reception loss (S6) from recorder gaps (guard times between cells, a dropped connection,
block edges: S7). The statuses partition the 250 counters of every window (T8 asserts it for random inputs). Diagnostics
not statuses: conflict-dropped units, implausible counters, groups completed only by the union of the two sites (not
complete at either alone), late conflicts (a unit that conflicts only with a copy beyond the cutoff).

4.3 Words. Group c has 60 words: word w = 20 p + j (phase p, j = 0..19 within the unit), role(w) = w mod 4 (so role =
j mod 4), mode byte at MODE_POSITIONS[j] of unit p (the clear mode byte of every role, scripts/group_key_audit.py). Class
by mode_mix.classify: ACELP 0x50-0x9F, HQ 0xF8-0xFB, TCX20 0xFC-0xFF, other = everything else (k = 0, 1, 2, 3). A unit that
is held exists for all 20 of its words, whatever the status of its group. Per window (summable across windows), class k:
| symbol | definition |
|---|---|
| Wrx[k] | words of class k in S1 and S2 groups |
| Wkeyed[k] | words of class k in S1 groups |
| R0[k] | role-0 words of class k in S1 groups (the exact words; 15 per S1 group) |
| R1[k] | role-1 words of class k in S1 groups (R1[ACELP] = the role-1 fill candidates by the bytes-0-11 gate alone) |
| R1_8[k] | role-1 words of class k in S1_m8 groups (R1_8[ACELP] = the role-1 fill candidates allowed by protocol section 7) |
| E3 | R1[TCX20]: role-1 TCX20 words in S1 groups = the words the TCX20 role-1 committer (protocol section 5, the only music committer) could commit under the bytes-0-11 gate alone |
| E3_8 | R1_8[TCX20]: the same words restricted to S1_m8 groups = the committer-eligible words under protocol section 7 (the denominator to quote wherever role-1 bytes are used) |
| Waf[k] | words of class k in S2 groups whose audit failed (choice = -1): the gate rejected on the role-0 audit |
| Wmf[k] | words of class k in S2 groups with choice >= 0 and margin_bytes0_11 < 5.0: the gate rejected on the margin |
| Wlate[k] | words of class k in S3 and S4 groups |
| Wpart[k] | words of class k in held units of S5 groups |
| Wany[k] | Wrx[k] + Wlate[k] + Wpart[k] = every word any receiver delivered |
Identities (T9): sum_k Wrx = 60 (S1+S2); sum_k Wkeyed = 60 S1; Wrx[k] = Wkeyed[k] + Waf[k] + Wmf[k]; sum_k R0 = 15 S1; sum_k R1 = 15 S1;
sum_k R1_8 = 15 S1_m8; R1_8[k] <= R1[k]; E3_8 <= E3; sum_k Wlate = 60
(S3+S4); sum_k Wpart = 20 x (units held in S5 groups); R0 = Wkeyed / 4 summed over classes (one word in four exact, the
protocol's honest label; the per-class split is not 1/4 because roles carry different families).

4.4 The three numbers (exact numerators and denominators; every ratio is written as an integer pair AND a decimal).
For a row = a set of windows (window, label class, programme, total) with n_w windows:
- N1 received | airtime = (S1 + S2) / (250 n_w). Group level, denominator = airtime groups, exact. Reported beside it
  (not replacing it): N1_rec = (S1 + S2) / (250 n_w - S7) (conditional on being inside a recorded span); N1_unit = held
  units / (750 n_w); N1_late = (S3 + S4) / (250 n_w); per site alone (no keying): groups complete in time at that site
  alone / (250 n_w), so the merge gain is visible (union minus the better site).
- N2 keyed | received = S1 / (S1 + S2). Group level. Word level per class k: Wkeyed[k] / Wrx[k] (exact, defined for
  every class that has received words).
- N3 committed | keyed = hidden-role commits / keyed. The committer ships OFF, so the numerator is 0 by construction and
  the number is reported as 0 / S1 and 0 / S1_m8 (group level: groups with at least one commit / S1, and / S1_m8, the
  keyed groups whose role-1 bytes are usable under protocol section 7) and 0 / E3 and 0 / E3_8 (word level: committed
  words / committer-eligible role-1 TCX20 words in S1 groups, and in S1_m8 groups); ACELP role-1 fill, solved roles 2/3 and any
  estimator are not commits. Beside N2 the output prints N2_m8 = S1_m8 / (S1 + S2) and S1_m8 / S1, so the share of
  received groups whose role-1 bytes are usable is visible next to the share that is keyed. If the committer is ever run as the by-product of plan section 4, only the numerator
  changes; the denominators are fixed here.
Honest label of the music rows [PENDING DECISION A4: Mythos]. A window is music only if at least MIN_WORDS = 2000 words (about
13 percent of the 15000 on air) were received, and a programme needs two consecutive such windows with the same label (plan
section 3, frozen). Badly received music therefore falls into too-few-words (or into speech when little of it is received) and
never enters a music row. N1 of a music row is thus received-given-airtime over music that was well enough received to be
recognised as music, not over all music on air; the same holds for N2 and N3 of those rows. The report prints, per frequency
and next to every music row, the window count, airtime groups and N1 (integer pair and decimal) of EVERY label class,
including too-few-words and speech, so any sentence about music quotes them (4.5). The honest wording of the headline
(for example "of the music windows recognisable as music") is Mythos's to fix; until then every music row carries the
caption "conditional on being recognised as music" in report.json (field label_caveat).
A ratio with denominator 0 is null (not 0). Informational intervals: Clopper-Pearson 95 percent on N1 and N2 as
binomial counts (scipy.stats.beta); they assume independent groups, which fades violate, and are labelled so.

4.5 Classes. Two kinds, never mixed in one table:
(a) Programme classes = the mode_mix window label (speech, music-TCX-heavy, music-HQ-heavy, music-mixed,
too-few-words), assigned from the clear mode bytes of ALL held units (any status, i.e. the merged_any units) by calling
mode_mix.windows() on the GroupStore-merged arrays (conflict-dropped units excluded) with a row generated for every
window of the block (a window with no units gets words 0 and the label too-few-words); programmes by
mode_mix.programmes() on those rows after the edge windows (1.4) have been removed from the list passed in (an edge
window is labelled in labels_<kHz>.json and shown in the per-window table, but it can neither start, extend nor end a programme;
removing it before the call is safe because programmes() joins windows by start_epoch, so no run bridges the gap). Rows per
frequency: each label class INCLUDING too-few-words, "music" (the three music labels together), each programme (with its
minutes, label and HQ share of transform words from mode_mix), and all non-edge windows; for every label class the window
count and N1 are printed next to the music row (4.4, A4). The last window of a block loses up to 4 of its 250 counters to
S7 (T(c) + Kd + 0.8 s must lie inside the recorded span, which ends at B1; 1.6 percent, fixture window_arithmetic.json), so
its N1 is biased low by at most 1.6 points; it is a non-edge window and is kept, the effect is stated here and in report.json.
labels.json is written before the replay runs (0.5). Programme count requirements (>= 3 programmes, >= 2 nights, one
TCX-heavy, one HQ-heavy, HQ share reported per programme and per frequency) are evaluated from labels.json and
reported, never from keying results.
(b) Word classes (ACELP, HQ, TCX20, other): N2_k and N3 exactly as in 4.4, per frequency, per label class and per
programme; with the accept-rate split of the drift output (5.1): Wkeyed[k] / Wrx[k] is the accept rate by word class, Waf[k] /
Wrx[k] the audit-fail share and Wmf[k] / Wrx[k] the margin-fail share.

4.6 The denominator problem and its fixed resolution. "Received given airtime" per word class would need the number of
class-k words on air, but the class of a word that was never received is unknown; a missing group has no mode bytes.
Fixed treatment: (1) the headline N1 is per programme class and per programme, where the class is a property of the
window (known from what was received around the gap) and the denominator is airtime groups, exact; (2) per word class
only N2_k and N3 are headline, both exact conditional on reception; (3) a per-word-class N1 is published ONLY as the
imputed N1_hat_k, labelled "imputed", = sum over windows of Wrx[k] / sum over windows of 15000 * s_k(w), with
s_k(w) = Wany[k](w) / sum_j Wany[j](w) (the class mix of everything delivered stands in for the class mix on air; 15000 =
250 x 60 words per window). Its assumption (reception independent of word class) has a check: b_k = s_k(words of S1 and
S2 groups) - s_k(held words of S5 groups), computed over the row; |b_k| > 0.05 marks N1_hat_k "unreliable" in the output
(C11). Nothing in the pass rules of the protocol depends on N1_hat; protocol condition 3 reads N1 by programme class,
N2_k, N3.

4.7 Toy example (T9 reproduces it; a mini-window of 10 counters, not a real window of 250). Statuses: g0, g1, g2, g3 =
S1; g4 = S2; g5 = S3 (complete but phase 2 later than cutoff); g6 = S5 (phases 0 and 2 held); g7 = S5 (phase 1 held);
g8 = S6; g9 = S7. g0 has margin_all8 < 5.0 (so it is in S1 but not in S1_m8); the audit of g4 failed (choice = -1).
Words: g0 50 ACELP + 10 HQ; g1 60 ACELP; g2 30 ACELP + 30 TCX20; g3 60 ACELP; g4 60 ACELP; g5 60 ACELP;
g6 40 ACELP; g7 20 ACELP. Role-0 words (15 per S1 group): g0 12 ACELP + 3 HQ; g1 15 ACELP; g2 8 ACELP + 7 TCX20; g3 15
ACELP. Role-1 words (15 per S1 group): g0 12 ACELP + 3 HQ; g1 15 ACELP; g2 9 ACELP + 6 TCX20; g3 15 ACELP.
- S1 = 4, S1_m8 = 3, S2 = 1, S3 = 1, S4 = 0, S5 = 2, S6 = 1, S7 = 1 (sum 10).
- N1 = (4 + 1) / 10 = 5/10; N1_rec = 5 / (10 - 1) = 5/9; N1_late = 1/10; N1_unit = held units / 30 where held units = 15 (g0-g4)
  + 3 (g5) + 2 (g6) + 1 (g7) = 21 -> 21/30.
- N2 = 4/5; N2_m8 = 3/5 and S1_m8 / S1 = 3/4; words: Wrx = [260, 10, 30, 0] (sum 300 = 60 x 5); Wkeyed = [200, 10, 30, 0]
  (sum 240); Waf = [60, 0, 0, 0]; Wmf = [0, 0, 0, 0] (Wrx = Wkeyed + Waf + Wmf per class); N2_ACELP = 200/260, N2_HQ = 10/10,
  N2_TCX20 = 30/30; accept rate by word class 200/260, 10/10, 30/30, audit-fail share 60/260 for ACELP.
- R0 = [50, 3, 7, 0] (sum 60 = 15 x 4); R1 = [51, 3, 6, 0] (sum 60 = 15 x 4); R1_8 = [39, 0, 6, 0] (sum 45 = 15 x 3, g0 dropped); E3 = 6;
  E3_8 = 6; N3 = 0/4 and 0/3 (group, over S1 and S1_m8), 0/6 and 0/6 (word, over E3 and E3_8).
- Wlate = [60, 0, 0, 0]; Wpart = [60, 0, 0, 0]; Wany = [380, 10, 30, 0] (sum 420); s = [0.9048, 0.0238, 0.0714, 0];
  imputed airtime words per class = 600 s_k = [542.86, 14.29, 42.86, 0]; N1_hat = [260/542.86 = 0.479, 10/14.29 =
  0.700, 30/42.86 = 0.700]; bias b_ACELP = 260/300 - 60/60 = -0.133 -> unreliable (the toy's partial groups are all ACELP).

4.8 Dec-4 dry run, expected table for T12 (FEASIBILITY CHECK ON DEVELOPMENT DATA; regenerated by running the reference
prototype of this spec, fixtures dryrun_table_4_8.csv, dryrun_words.json, dryrun_drift_reference.json; jl1edu 22:00:59 + edo 22:07:57,
6140 kHz, tier E with K2 receipt-linear map, no csv, literal cutoff t_ref + 4000 ms, own Kd per cell 3.690939 s and 3.718186 s;
arrival tier counts 920 and 1313 units, all A2; 552 complete groups keyed in 57 to 65 s). The status counts (506 / 46 / 0 / 0 /
266 / 530 / 152) are the same with a cutoff of t_ref + 3.5 s: every complete group of this pair completes at t_ref (lag 0 ms), so
no cutoff between t_ref and t_ref + 4 s changes the set (2.8). All six windows are labelled speech
(label rows over all held units: words 4960, 6360, 6880, 9000, 9900, 3480; transform shares 0.025, 0.039, 0.071, 0.000, 0.000,
0.000; HQ words 111, 171, 399, 2, 0, 0; TCX20 words 14, 79, 90, 1, 2, 0); there is no programme.
| window (UTC) | S1 | S1_m8 | S2 | S3 | S4 | S5 | S6 | S7 | N1 | N2 | N3 (group) |
|---|---|---|---|---|---|---|---|---|---|---|---|
| 22:00 | 65 | 64 | 6 | 0 | 0 | 26 | 105 | 48 | 71/250 | 65/71 | 0/65 |
| 22:05 | 72 | 69 | 13 | 0 | 0 | 45 | 120 | 0 | 85/250 | 72/85 | 0/72 |
| 22:10 | 75 | 74 | 7 | 0 | 0 | 71 | 97 | 0 | 82/250 | 75/82 | 0/75 |
| 22:15 | 112 | 110 | 9 | 0 | 0 | 62 | 67 | 0 | 121/250 | 112/121 | 0/112 |
| 22:20 | 131 | 128 | 10 | 0 | 0 | 47 | 62 | 0 | 141/250 | 131/141 | 0/131 |
| 22:25 | 51 | 50 | 1 | 0 | 0 | 15 | 79 | 104 | 52/250 | 51/52 | 0/51 |
| total | 506 | 495 | 46 | 0 | 0 | 266 | 530 | 152 | 552/1500 | 506/552 | 0/506 |
S1_m8 / S1 = 495/506 (11 keyed groups, 2.2 percent, have margin_all8 < 5.0). Words (all six windows; classes [ACELP, HQ, TCX20,
other]): Wrx = [32376, 622, 122, 0] (sum 33120 = 60 x 552); Wkeyed = [29691, 547, 122, 0] (sum 30360 = 60 x 506); Waf = [180, 0,
0, 0] (3 audit-failed groups); Wmf = [2505, 75, 0, 0] (43 margin-failed groups); R0 = [7423, 136, 31, 0] (sum 7590 = 15 x 506);
R1 = [7424, 134, 32, 0]; R1_8 = [7263, 130, 32, 0] (sum 7425 = 15 x 495); E3 = 32; E3_8 = 32; committed = 0. N2_ACELP =
29691/32376 = 0.9171, N2_HQ = 547/622 = 0.8794, N2_TCX20 = 122/122. Role-1 fill candidates: 7424 words by the gate, 7263 under
protocol section 7 (161 fewer, 2.2 percent). N1_unit = 2029/4500 = 0.451 (2029 merged units, 818 groups with data). Window 22:00 has 48
unrecorded groups (the jl cell starts 22:01:00, the edo cell 22:07:59) and window 22:25 has 104 (the edo cell ends 22:27:59, the
jl cell ended 22:21:00; covered(c) loses the groups whose arrival lies past the cell end less 0.8 s). No label class other than
speech occurs, so the by-label-class drift output of 5.1 has one class here.
The per-window word tables are in the fixtures. These are the numbers the stage-2 implementation must reproduce exactly; they are
not results about the registered night (speech, 6140 kHz, 30 minutes, two cells).

4.9 Aggregation across blocks (the M1 report; fixed here so no choice is made after the first block). The M1 conditions that
span blocks (at least 3 programmes, at least 2 nights, one TCX-heavy and one HQ-heavy programme, HQ share reported per programme
and per frequency; protocol section 6) are evaluated by a small final step, aggregate_blocks (stage 2), that reads the
coverage_<kHz>.json and drift_<kHz>.json of the blocks listed in a session manifest and nothing else:
1. Integer numerators and denominators are summed per frequency and per class (label class, word class, programme class);
   every ratio of the report is computed from the sums. A mean of per-block, per-window or per-night ratios is never used,
   and no ratio is averaged with another.
2. A session = the blocks whose manifest start_utc (B0) lies on the same UTC calendar date; a "night" in the at-least-2-nights
   condition is a distinct UTC date of B0. The owner confirms this definition [PENDING DECISION A2: owner] (recommended: as written;
   the alternative "one block = one session" differs only when two blocks start on one date). The session manifest lists the block
   ids and the sha256 of their manifests; aggregate_blocks refuses a block whose analysis output was produced against another spec
   sha256 than the one pinned in the session manifest.
3. No programme spans blocks: programmes are formed inside one block (the guard times between blocks are not recorded and
   mode_mix.programmes() sees one window list per block, 4.5); a block edge always ends a run. Programme counts add across blocks.
4. Drift flags are per block (and per drift window inside it, 5.4); across blocks the report lists the flag lines and
   adds only the integer counts of the drift output; no flag is recomputed on a pooled sample.
5. A frequency is aggregated over the blocks that list it; the report names every frequency present in any BLOCKDIR and
   prints, per frequency, the blocks included and the blocks where it is absent (1.6: no frequency subset is ever chosen,
   nothing is dropped silently).
6. Windows, blocks and sessions are summed in ascending order of (UTC date of B0, B0) so the output is deterministic.
7. The programme and night counts of the M1 conditions are evaluated from the labels_<kHz>.json files of the session
   (booleans on integer counts, 4.5, never from keying results); the N1/N2/N3 sums are printed as integer pairs and
   decimals, by programme class and word class, without a verdict: protocol condition 3 reads them and that reading is the
   owner's.

## 5. Gate drift log (reported, not gating)

5.1 What is logged. The protocol (section 7) asks that the registered capture "log accept rate and the margin
histogram" to confirm the frozen gate holds on a fresh day and format. The log is a by-product of the replay: for every
group that was complete_in (S1 and S2 together = the groups the gate was run on), per frequency:
- accept rate = accepted / complete_in;
- histogram of margin_bytes0_11 (the quantity the gate thresholds at 5.0) and of margin_all8 (all eight columns, the
  quantity protocol section 7 requires wherever role-1 bytes are used), 14 bins each;
- counts: complete_in, accepted, audit failures (choice = -1), margin failures (choice >= 0, margin < 5.0), idle
  provenance, groups with prev context, S1_m8 (4.2);
- the same counts by LABEL CLASS (speech, each music label, too-few-words; a window's groups all take the window's label) and by
  WORD CLASS (accept rate Wkeyed[k] / Wrx[k], audit-fail share Waf[k] / Wrx[k], margin-fail share Wmf[k] / Wrx[k], 4.3), so the
  behaviour of the gate on transform (HQ and TCX20) words is visible and not averaged into the speech-dominated hour. A word
  class is a property of a word, not of a group: one group contributes to several classes. Rows with fewer than N_MIN groups
  are printed, never flagged.
Base rows are the 300 s analysis windows (so any aggregate is an exact sum); flags are evaluated on DRIFT WINDOWS =
UTC clock hours [h*3600 s, (h+1)*3600 s) wholly inside the block span (a 6 h block aligned to hours has 6 per frequency;
partial hours are edge rows, shown, never flagged), and on the whole block per frequency.
Types and special values: the margins are the float32 values that solve_and_audit stores (np.float32 of the solver's float64);
the 5.0 test, the 20 test and the bin index are all made on that float32 value converted exactly to float64. For a group with
provenance idle the solver's margin is +inf: JSON and csv write null for it plus an idle flag (1), the histogram counts it in
bin 13 and share20 counts it as at or above 20 (stated here so no reader infers it); no infinity appears in a JSON or csv file (the npz
arrays of 6.2 keep the IEEE +inf that solve_and_audit stores, and the prov column of groups_<kHz>.csv marks the group).
The log measures behaviour of the gate, not correctness of keys: the registered capture has no key truth, and the wrong-accept bound
stays the sealed-TEST bound of protocol section 7 (0 errors in 1,782 labelled of 2,272 accepted, one-sided 95 percent
bound about 0.17 percent), which this log neither re-measures nor extends.

5.2 Fixed bins. Inner edges E = [1, 2, 3, 4, 5, 7.5, 10, 15, 20, 30, 40, 50, 60]; bin index = np.searchsorted(E, value,
side='right') in 0..13 (so a value exactly on an edge goes to the bin above it, bin 0 is everything below 1 including
negative values, bin 13 is >= 60). 5.0, the gate threshold, is an edge: bins 0-4 are the rejected margins, bins 5-13
the accepted ones (apart from audit failures).

5.3 DEV reference values (FEASIBILITY CHECK ON DEVELOPMENT DATA; fixed here as constants; not updated after the capture;
regenerated by running code, fixtures batch_reference_5_3.json and dryrun_drift_reference.json; the single-cell groups and the
pair do not depend on the cutoff or the clock model).
| quantity | batch reference, 5 Dec-4 cells, 757 complete groups | causal dry run, 552 complete_in groups (pair jl 22:00:59 + edo 22:07:57) |
|---|---|---|
| accept rate | 693/757 = 0.9155 | 506/552 = 0.9167 |
| hist margin_bytes0_11 | 28, 11, 8, 5, 12, 30, 30, 118, 107, 96, 46, 185, 79, 2 | 19, 8, 8, 2, 9, 24, 19, 88, 75, 69, 32, 137, 60, 2 |
| hist margin_all8 | 35, 17, 16, 6, 11, 44, 55, 177, 206, 123, 60, 7, 0, 0 | 21, 10, 12, 4, 10, 35, 39, 148, 140, 93, 34, 6, 0, 0 |
| share(margin_all8 >= 20) | 190/757 = 0.2510 | 133/552 = 0.2409 |
Per-cell accepted/complete (batch): 225/249, 318/341, 78/86, 54/59, 18/22 (the cell order of 3.5). Provenance of all 757
groups is 'text' (no idle). Batch audit failures 3 and margin failures 61 (dry run: 3 and 43). Registered-run constants: P_REF_ACCEPT = 0.90, P_REF_SHARE20 = 0.25 (the rounded DEV values),
REF_HIST5 = the causal dry-run margin_bytes0_11 histogram above (the procedure that will run), q_i = (REF_HIST5_i + 0.5) /
(552 + 7).

5.4 Flag rule (pre-registered; evaluated per drift window and per whole block, per frequency; n = complete_in groups
in the row; N_MIN = 100, below it the row is "insufficient" and nothing is evaluated):
- F1 accept rate: x = accepted. Two-sided exact binomial test of x ~ Bin(n, P_REF_ACCEPT) (scipy.stats.binomtest, method
  'exact'): flag if p < 0.001 AND 2 * abs(10 x - 9 n) >= n (the integer form of |x/n - 0.90| >= 0.05, no float
  comparison). The direction (low/high) is recorded. A row with n >= 100 and x = 0 always flags F1.
- F2 strong-margin share: x = #(margin_all8 >= 20); same test against 0.25 with the integer condition 5 * abs(4 x - n) >= n
  (|x/n - 0.25| >= 0.05).
- F3 margin shape: Pearson chi-square of the 14-bin margin_bytes0_11 histogram against n * q. Pooling is a fixed procedure on the
  expected counts e_i = n q_i: for i = 13 down to 1, if e_i < 5, bin i is merged into bin i - 1 (its expected and observed
  counts are added, bin i becomes empty); afterwards, if more than one non-empty bin remains and e_0 < 5, bin 0 is merged into the
  lowest non-empty bin above it (the lowest bin has no lower neighbour, so it merges upward); df = non-empty bins after pooling - 1;
  df = 0 gives no test; flag if scipy.stats.chi2.sf(statistic, df) < 0.001.
A flag is a line in report.json (window, frequency, statistic, p, direction). It changes no status, no number and no
window set; a flagged window is analysed like any other. Reading of a flag, written now: F1/F2 = the gate accepts
markedly more or fewer groups than on Dec-4 (propagation, model-text mismatch, a format change); F3 = the margin
distribution moved without the accept rate moving. None of them says a wrong key was accepted.
FEASIBILITY CHECK ON DEVELOPMENT DATA (false flags and power; fixture drift_flag_check.json, integer tests, the pooling
above, q from the dry-run histogram): applied to the two Dec-4 batch cells with n >= 100 the rule
flags nothing (edo 22:07: accept 318/341, p = 0.047; share 93/341, p = 0.35; F3 X2 = 5.13, df = 11, p = 0.92; jl 22:00:
225/249, p = 1.0; share 63/249, p = 0.94; F3 X2 = 2.88, df = 10, p = 0.98), nor the two dry-run windows with n >= 100
(22:15 112/121, p = 0.45, 0.60, F3 p = 0.56; 22:20 131/141, p = 0.32, 0.85, F3 p = 0.98) nor the pooled dry run (its F3 is
tautological: q comes from the same 552 groups). The four dry-run windows and the three other cells with n < 100 are
"insufficient" and untested. Power of F1 (analytic, exact binomial): with n = 100 it flags an
accept rate of 0.78 or lower, n = 300 0.837 or lower, n = 600 and n = 1500 0.85 or lower (the 0.05 floor is what binds
beyond n = 600). A rule that has not fired on any development data has not been shown to detect anything in practice.

5.5 Gate-health companions in the same file: share of complete_in groups whose accepted key came from candidate 0
versus an alternative (choice_hist has 7 entries: choice 0..5 and -1, since at most 6 candidates exist, 3.6), and the
fraction with prev context. They are descriptive.

## 6. Outputs, determinism, runtime, tests

6.1 Driver and modules (names are the plan for stage 2; the outputs below are the contract). Under
examples/dec05/m1-capture/: analyze_block.py (driver), clockmap.py (1.5), arrival.py (2), replay.py (3), coverage.py (4),
drift.py (5), canary.py (6.5), aggregate_blocks.py (4.9), tests/. Invocation:
`work/venv311/bin/python examples/dec05/m1-capture/analyze_block.py --manifest examples/dec05/m1-capture/blocks/<block_id>/manifest.json --block BLOCKDIR --out OUT [--jobs 2] [--keep-strace]`
and the same with `--dry-run-dec4` for 6.9. There is NO --span and NO --freqs option: the span, the cell list and the frequency list come from
the committed manifest of 1.6 and nothing else, and the report lists every frequency of the manifest. Only `nice -n 10`, at most 2
heavy processes.

6.2 Output tree (OUT/):
| file | content |
|---|---|
| block.json | copy of the manifest (1.6) and the commit id of the manifest, HEAD commit id, cell list (stem, site, kHz, wav/receipt/csv sha256, iq_pcm_sha256, V1-V4 results, cold-pass state of 1.3, tier K1/K2/K3), pins and canary result (6.5), spec sha256. Written before any decoding. |
| cells/<stem>/rx/, timing/ | cold pass and timing pass products (1.3); timing/timing.json |
| cells/<stem>/cell.json | Kd_cell and its source (own / sibling / block / prior), n units by arrival tier A1/A2/A3, n_outlier, n_multi_record, tick-minus-record offsets with unit counts, span ns, breaks |
| labels_<kHz>.json | per window the mode_mix row (start_epoch, words, acelp, hq, tcx20, other, transform_share, label), programmes, thresholds, edge flag |
| groups_<kHz>.csv | one row per counter on air (all 250 per window incl. edge windows) |
| keys_<kHz>.npz | rows ONLY for complete_in groups, ascending counter: counters (uint32), ks (N,16) uint8, accepted (bool), margin5 and margin8 (float32; +inf for idle provenance, as solve_and_audit stores them), choice (int16, 0..5 or -1), t_complete_ns (int64), prev_used (bool). Consumers pad: a transport counter with no row has accepted false and ks all zero (the consumer writes that padding, not the replay). |
| units_<kHz>.npz and units_<kHz>.json | one row per (counter, phase) that has at least one copy in any source of the frequency, ascending (counter, phase): counters (int64), phases (uint8), du (N,716) uint8 = the merged ADMITTED unit bytes after the cutoff and conflict rule of 3.3 (the bytes of merged_in; all zero for a row that is not held), held (bool: the unit is in merged_in, i.e. present in the admitted set), in_time (bool: at least one copy arrived at or before the cutoff of its group; a group with no phase-2 copy has no cutoff and its rows are in_time false). held implies in_time; the only in_time rows that are not held are units dropped by a conflict (expected 0), so held equals the admitted bit of groups_<kHz>.csv and in_time equals it whenever C8 reports no conflicts. About 38 MB per frequency for a 6 h night. The sidecar units_<kHz>.json (keys sorted, ASCII) lists the cell stems of the frequency and, for each, the sha256 of the wav, the receipt, the timing csv (or null), rx/transport/data_units.npz and rx/rf/msc.bin, the manifest commit id and the spec sha256: the sha256 of every input. |
| coverage_<kHz>.json | the rows of section 4 |
| drift_<kHz>.json | the rows and flags of section 5 |
| report.json | per frequency: valid (true unless a structural check of section 7 failed) and the list of reasons; summary, checks C1-C13, per-frequency totals, arrival tier counts, cold-pass states, copy_order_mismatch count (3.2), label caveat (4.4), the S7 effect on the last window (4.5), pins and canary result, numpy/scipy versions, sha256 of every output above (no timestamps, no host) |
| runtime.json | wall times, host info, per-group latency percentiles (the only non-deterministic output) |
groups_<kHz>.csv columns, in order: counter, window_ms (window start, ms), edge (0/1), status (S1..S7), held (0-7, bit p =
phase p), admitted (0-7, merged_in phases), copies (three integers a:b:c copies of phases 0/1/2), t_ref_ns, t_complete_ns
(empty when not complete_in), first_rx (jl1edu/edo/empty), prev_used (0/1), prov (text/idle/empty), margin5, margin8,
choice, accepted (0/1, in-time only), late_accepted (0/1/empty), covered (0/1), tiers (a string over the three phases, A1/A2/A3 or '-').
Floats use Python repr; integers are exact; no thousands separators; LF line ends; rows sorted by counter. A margin of an idle group
is written as an empty field and prov says idle (5.1).
coverage_<kHz>.json (keys sorted, indent 1, ASCII): top level {frequency_khz, span, windows: [row], label_classes: {label:
row}, music: row, programmes: [row + {start_utc, minutes, label, hq_share_of_transform}], total: row, spec_sha256}. A row is
{windows, airtime_groups, S: {S1..S7: int}, N1: {num, den, value, ci95}, N1_rec, N1_unit, N1_late, N1_site: {jl1edu:
{num, den}, edo: {num, den}}, N2: {num, den, value, ci95}, N3: {group: {num: 0, den: S1}, word: {num: 0, den: E3},
committer: "off"}, S1_m8: int, N3_m8: {group: {num: 0, den: S1_m8}, word: {num: 0, den: E3_8}}, N2_m8: {num, den}, words: {Wrx: [4], Wkeyed: [4],
R0: [4], R1: [4], R1_8: [4], E3: int, E3_8: int, Waf: [4], Wmf: [4], Wlate: [4], Wpart: [4], Wany: [4]}, label_caveat: str, N2_words:
[{class, num, den, value}], N1_hat: [{class, value, imputed: true, bias, reliable}]} with class order [ACELP, HQ, TCX20,
other]; value is null when den is 0. A window row additionally carries label, edge, start_utc and the in-time counts.
drift_<kHz>.json: {bins: E, ref: {...}, windows: [{start_utc, edge, label, n, accepted, rate, hist5: [14], hist8: [14], share20,
audit_fail, margin_fail, idle, prev_used, S1_m8, choice_hist: [7]}], drift_windows: [... + flags], block: {...},
label_classes: {label: {windows, n, accepted, audit_fail, margin_fail, Wrx: [4], Wkeyed: [4], Waf: [4], Wmf: [4]}}, flags: [{window,
rule, statistic, p, direction}]}; choice_hist has 7 entries: choice 0, 1, 2, 3, 4, 5 and -1 (last).

6.3 Determinism. (1) No random numbers anywhere. (2) PYTHONHASHSEED=0, OMP_NUM_THREADS=OPENBLAS_NUM_THREADS=MKL_NUM_THREADS=1.
(3) All iteration is over explicitly sorted keys (counter, then phase, then (t_a, receiver order, source)). (4) Floats
are written with repr and never re-derived from a rounded value; ratios are computed from the integer pair. (5) Per-cell
passes may run in parallel (--jobs 2) but each writes only its own directory and its result depends only on its wav;
the replay of one frequency is a single sequential process; frequencies may run as two processes. (6) Wall-clock
time, hostname and process ids appear only in runtime.json. T11 runs the driver twice and compares the sha256 of every
output except runtime.json. Same numpy (1.26.4) and scipy (1.13.1) and the pinned files are assumed; cross-machine
bit-identity is not claimed beyond that, but the cold pass of the Dec-4 jl1edu cell reproduced the stored
data_units.npz byte for byte (FEASIBILITY CHECK ON DEVELOPMENT DATA, 6.4).

6.4 Runtime and disk budget, 6 h x 4 channels = 72 cells of 1200 s (FEASIBILITY CHECK ON DEVELOPMENT DATA, extrapolated;
real-night loss rates are unknown). Measured on a Dec-4 1200 s cell, nice 10: cold pass (receive_drm_iq.py, default
options) 15.1 s wall, msc.bin and data_units.npz byte-identical to the stored reflabel run; timing pass 16.0 s (14.0 s
without strace); parse 0.2 s; PCM sha256 0.3 s (file cached); per-cell total about 32 s -> 72 cells = about 38 min in
one process, about 19 min with --jobs 2. Replay: about 0.10 to 0.12 s per keyed group (57 to 65 s per 552 groups, including
audits); a frequency has 18,000 groups on air in 6 h, of which up to 70 percent complete in an optimistic night (the Dec-4
pair had 37 percent of airtime complete in its two-site window) -> at most 12,600 groups x 0.11 s = 23 min per frequency;
two frequencies as two processes about 23 min, one process about 46 min. The batch comparison C9 (first block only) adds
about 125 s per 552 groups (measured on the merged pair) -> up to about 48 min per frequency. Scoring and drift: seconds.
Budget fixed: <= 90 min wall for the block with --jobs 2 plus C9 run separately; the canary of 6.5 adds about 35 s per block. The
budget is for an otherwise IDLE machine: the Dec-4 timings above were taken under a load average of 1.6 to 4 on four cores, and
each live pure-Python PCMv4 recorder stream costs 0.27 to 0.7 core, so four recorders take 1 to 3 of the 4 cores. The driver
therefore refuses to start while a recorder process (record_ubersdr_iq.py) is running unless --allow-recording-load is given, and
records the flag in report.json; whether to allow analysis during recording at all is the owner's decision [PENDING DECISION A7:
owner] (recommended: never, the block is analysed after the recorders stop). If the run passes 3 h wall it is stopped, the
overrun is reported, NOTHING is aggregated (no coverage_<kHz>.json, drift_<kHz>.json, units or keys file is published as a result;
partial per-cell products stay in OUT/cells/), and report.json carries partial = true for every frequency that had not finished its
replay, with the stage reached. A partial frequency is listed as not measured, exactly like valid = false. Disk: about 15 MB per cell of rx products + 3 MB msc.bin, strace.log (10.7 MB) deleted after
parsing -> about 1.3 GB for 72 cells. Memory not measured; the transports are tens of MB.

6.5 Pins and canary (fixture pins.json and canary.json; the driver recomputes the hard pins at start, runs the canary before every
block, and refuses on any mismatch unless the freeze commit changed the expected value). The scheme: HASHES for the files the
analysis itself imports or runs; a CANARY, i.e. a run of the real chain on a committed development cell that must reproduce known
output hashes, for everything the cold pass and the timing pass execute (the import closure of scripts/receive_drm_iq.py is more
than thirty scripts and the Dream binary; the canary exercises all of it end to end and replaces pinning each file).
Hard pins (sha256, verified 2026-12-05; mode_mix.py carries its new value after the comment-only header edit of 0.1, behaviour
identical, fixture mode_mix_identity.json):
| file | sha256 |
|---|---|
| scripts/group_text_keys.py | 104c501358cec749abf3ff2b2a585662363a4648915e9846360def97146e7b6e |
| scripts/group_key_audit.py | 595ec3b2c2965a975f1bb3e0a1ea10c1504ab3dd9dcdb22672aafd328918c2f6 |
| scripts/group_store.py | 43d2658100adfe4e7a715f9b4253d497ffea2796f53cf16fd9625aa6f8dade55 |
| scripts/keyed_listen.py | 6572edd3eabed863379211e28a82b24bf550a7f40e6efd6e665360a22e60d6a7 |
| models/kcbs-text-keys-v1.npz | a8bce147e6e51d7f3a2000868b2d01f0604cea92efeb19e109d4f4f1d28f8321 |
| examples/dec05/m1-capture/mode_mix.py | 74d2c14ec72fcea1abd5f0d52adccfdbd989a8c6b7535cddd91a103240d522f3 |
| work/evs_traced/EVS_dec_traced (the TRACED audit decoder) | 7d3027dbee47b36ac668b0adadbdf449086929be3055db3a0461df1b06f834ce |
INFO only (printed in block.json and report.json, never a refusal; full values in pins.json under info_only): scripts/receive_drm_iq.py,
scripts/record_ubersdr_iq.py, build/apply_kcbs_patch.py, the Dream binary build/dream-src/dream and work/evs_gcc_independent/EVS_dec
(rendering only, not used by this analysis). The Dream binary is a build product whose hash says little (a rebuilt binary can
behave identically, an identical hash can come with a changed patch); the canary decides. ACCEPT_MARGIN = 5.0 and NUNITS = 8 are
asserted from the imported module. Python work/venv311/bin/python, numpy 1.26.4, scipy 1.13.1 (asserted).
Canary (OUT/canary/, step 1 of 0.5, before every block; about 35 s): (1) the cold pass (receive_drm_iq.py, default options) and the
timing pass (2.2, the Dream command of 2.2 under strace) on the development cell
work/streams/probe-2000/iq/jl1edu-6140-20261204T220059Z.wav (sha256 0e4a4a38202422ab044e969f0a3bacc080b05d1fab858272b1f6b31ec697ee16,
a file that is not tracked: if it is missing the run is refused) must give rx/transport/data_units.npz with sha256
90d2bb97d12efb654bd2ee14b2d76eaf923e418fb97879f2061a350fbe14e1a9 and msc.bin with sha256
9b0e96a678ceb6cff833a16c79ef6e37f86ed49f81d5e9dff628a1fcfc6772cb (reproduced 2026-12-05 by this revision and by the reviewer); (2) the E
parse of that strace log satisfies the C5 conditions (2994 records, E nondecreasing, 2994 distinct values, E[0] = 119040, E[-1] =
57583360); (3) the AUDIT CANARY: the 12 complete groups listed in canary.json (indices round(linspace(0, n_complete - 1, 12)) over the
sorted complete counters of that transport; 44406093 ... 44407037), solved without context and audited in isolation as in 3.6,
must give exactly the stored choice, accepted, margin5, margin8 (Python repr of the float32 value) and ks. A mismatch of any of the
three stops the run before any registered decoding (6.10); the canary result is written into block.json. The canary covers the
imported solver, the EVS audit decoder, Dream and the cold pass behaviourally; the hard pins cover what a behavioural canary of
12 groups could miss in the code the replay itself imports.

6.6 Runtime failure modes written down (cell states are decided by artefacts on disk, never by an exit code; table in 1.3):
a cell that did not lock (wav valid, no msc.bin, or an empty one) -> `no_lock`: zero units, timing pass skipped, the cell counts as
recorded, so its groups are S6 unless another cell holds them; a cell whose msc.bin exists but whose transport is absent or does not
load, or whose cold pass was killed by the time limit -> `cold_pass_failed`: the same consequence, counted separately; msc.bin and
transport valid with exit code 1 -> the units are used and `cold_exit_nonzero` is printed; a cell whose wav is shorter than the
receipt says -> `truncated` (1.2); a failed strace pass -> tier A3 for that cell (2.2); none of these stops the block, and C5
equality of msc.bin hashes is "not applicable" for a cell without a timing pass or without an msc.bin. A pin mismatch, a
canary failure, a manifest refusal (6.10), a causality assertion, a conflict between the status partition and 250 counters per
window, or an output that cannot be written stops the run. The 3 h stop rule and its output are in 6.4.

6.7 What the driver never does: write inside BLOCKDIR; modify any pinned file; call the network; re-run a stage with
different parameters after seeing a number (re-runs are allowed only to reproduce, and the rerun must hash-match).

6.8 Test plan (synthetic unit tests, no network, no registered data; every test also runs in the stage-2 CI target
`work/venv311/bin/python -m pytest examples/dec05/m1-capture/tests`):
| id | what | pass |
|---|---|---|
| T1 | clock map on synthetic csv: linear level + 10 us noise; a 5 ms step at the middle; 6e11 ns x 2.9e7 samples (overflow regression); missing first rows | K1 error < 50 us on both sides of the step, the break found at the step, K2 on the unbroken file equals the float-slope map to 1 us, no int64 overflow |
| T2 | strace parser on synthetic lines AND on the real probe pattern of fixture strace_probe.json: four successive openat of the wav, each followed by header reads of 12, 4, 4, 2, 2, 4, 4, 2, 2, 4, 4 bytes (44 in all) interleaved with lseek(fd, 0, SEEK_CUR), then lseek(fd, 230400000, SEEK_CUR) = 230400044, two more lseek(fd, 0, SEEK_CUR), lseek(fd, 44, SEEK_SET) = 44, a 4-byte read, lseek(fd, 44, SEEK_SET) = 44, and only after the last open the decode reads; also a read/pread64/lseek mix, partial reads, 732-byte writes to the dump path, writes to other files, a negative-result read and an openat that fails | E equals the constructed truth (the position is the maximum end offset of read and pread64 after the LAST successful openat, lseek never raises it, a new openat resets it); non-732 writes ignored; the naive variant that lets lseek raise the position gives E = sample_pairs for every record and C5 rejects it |
| T3 | counter clock and windows: T(c) in integer ms for c = 44000000, 44406093; counters with T(c) mod 300000 = 432 and 299232; 250 per window; window of a counter equals the float rule | exact |
| T4 | admission boundary: arrival = cutoff admitted, cutoff + 1 ns late; phase-2 held by only the slower receiver; second receiver completing a group earlier | statuses as written in 3.3 |
| T5 | merge: first copy (first row in file order) wins inside a source and the copy-order assertion of 3.2 fires on a planted row order that disagrees with the record order; cross-source conflict drops the unit, evaluated on all copies admitted by the cutoff (a conflicting copy after t_complete still drops it); mixed-receiver phases; the complete_any set equals GroupStore.from_transports on random transports AFTER removing the units the replay marks implausible (2.7) from both sides | exact set equality modulo implausible units |
| T6 | context rule: c-1 absent / partial / complete_in-ready / complete_in-not-ready (S1_MS boundary) / complete but unkeyed | prev_unit is None / None / hint / None / hint; assert_causal fires on a planted violation |
| T7 | isolated audit with a stub role0_flags and six candidates: first f == 0 wins (choice 0..5 each tested), early exit (later candidates never called), none passes -> choice -1 and ks = cands[0] and the last choice_hist entry, a seventh candidate never exists (assert len(cands) <= 6), idle provenance bypasses the margin, the margin 5.0 exactly (float32) is accepted, 4.999999 is not | exact calls recorded; choice_hist has 7 entries |
| T8 | taxonomy: random synthetic groups and coverage spans | statuses partition 250 counters per window; S6/S7 follow covered(c); late groups S3/S4 only when complete_any and not complete_in |
| T9 | word accounting: the toy of 4.7 and random groups | every number of 4.7 to the digit; identities of 4.3 |
| T10 | drift: values on every bin edge (float32 values, +inf for idle gives bin 13 and share20 and writes null plus idle in JSON and csv); F1/F2 integer conditions on synthetic counts at the power points of 5.4 and exactly on the 0.05 boundary (x = 9n/10 +- n/20 with n divisible by 20); F3 pooling including a low first bin that must merge upward, and df = 0; insufficient rows; by-label-class and by-word-class tables sum to the totals | as 5.2 and 5.4 |
| T11 | determinism: the whole driver on a small synthetic block twice (and with --jobs 1 and 2) | identical sha256 of every output except runtime.json |
| T12 | end-to-end Dec-4 dry run (6.9) | exact equality with the fixtures cited in 4.8, 2.9, 3.5, 3.10 and 5.3 |
| T13 | programme parity: coverage rows computed with mode_mix.programmes() equal an independent call on the same rows; label of a window with no units | equal |
| T14 | fallbacks: remove the csv (K2), remove E (tier A3 with own-cell Kd), and tier A3 with KD_PRIOR_S on a Dec-4 cell | every group status and every accept equal across the three on the dry run (fixture a3_sensitivity.json: 0 status flips, 0 accept flips, largest shift of t_complete 27 ms with own Kd and 56 ms with KD_PRIOR_S; the in-time set is flat to 4.25 s, 2.8); arrival differences within 0.1 s |
| T15 | cold-pass states: a cell with no rx/transport directory and no msc.bin (no_lock), a cell with msc.bin of size not a multiple of 732 and no transport (cold_pass_failed), a cell with a valid transport and exit code 1 (ok plus cold_exit_nonzero); an absent transport in the C5 equality | the states of 1.3, C5 "not applicable", S6 for the groups of the span, no exception |
| T16 | manifest and refusals (6.10): missing manifest, uncommitted manifest, edited manifest, a wav not in the manifest, a manifest cell missing, a hash mismatch, a frequency in BLOCKDIR not in the manifest, canary mismatch, pin mismatch, recorder running | the driver exits before any decoding with the named refusal; the report lists every manifest frequency |
| T17 | units npz and keys npz: fields, dtypes, row sets, held/in_time/admitted consistency with groups_<kHz>.csv on random blocks; rows of keys only for complete_in groups | exact |
| T18 | aggregation (4.9): two synthetic blocks, one frequency absent from one of them, a programme at a block edge | sums of integers, ratios from sums, no programme spans blocks, the absent frequency listed |
| T19 | edge windows and the last window: edge windows labelled but not passed to programmes(), the 4-group S7 tail of the last window | as 4.5 |

6.9 End-to-end Dec-4 dry run (T12). Inputs: transports work/reflabel/keyed/jl1edu-6140-20261204T220059Z/rx and
work/reflabel/keyed/edo-6140-20261204T220757Z/rx (the cold pass reproduces them byte for byte, 6.4, so using them
saves 15 s per cell), receipts work/dec04-pack/iq-receipts/<cell>.wav.json, IQ wavs work/streams/probe-2000/iq/<cell>.wav
(for the timing pass; no timing csv exists for Dec-4, so K2 and tier A2), span [2026-12-04T22:00:00Z, 2026-12-04T22:30:00Z).
Expected (exact): the statuses, S1_m8 and words of 4.8 (fixtures dryrun_table_4_8.csv, dryrun_words.json); Kd_cell medians 3.691 and
3.718 s to 1 ms; the arrivals of 2.9 and 3.5 to the nanosecond (worked_examples.json); 506 accepted of 552 complete_in; 136 groups
without prev context; no late group; the accepted set equal to the merged batch run (506 = 506) with 1 key difference in ks[0..10]
and 2 in role-1 bytes only; the drift histograms of dryrun_drift_reference.json; and, replaying the five Dec-4 cells separately, the
693/693 accept totals with the 2 flips of 3.10 (merged_pair_comparison_3_10.json). The dry run is the acceptance bar for stage 2; it
is development data and enters no registered number.

6.10 Refusal rules (the driver stops before decoding anything, prints the rule id, and writes no registered number; each is a test in
T16). R1 the manifest of 1.6 is missing, untracked by git, differs from its committed version, or is malformed (keys, sort order, block_id not
equal to the START stamp, B0 not before B1, a cell whose stamp lies outside [B0, B1)); that B0 and B1 equal the START and END arguments
given to start_block.sh is the manifest author's duty, checked by review at its commit (the script keeps no record of them). R2 a
*.wav file in BLOCKDIR whose stem is not in the manifest, or a manifest cell without its wav, or a sha256 of the wav, receipt or timing
csv that differs from the manifest. R3 a frequency present in BLOCKDIR that is not in frequencies_khz of the manifest. R4 a hard pin of
6.5 differs from its value (unless the freeze commit changed it, in which case the pins of that commit apply). R5 the canary of 6.5 fails or
cannot run. R6 the sha256 of this spec file differs from the one recorded in the freeze commit. R7 a recorder process is running and
--allow-recording-load was not given (6.4). R8 numpy or scipy versions differ from 1.26.4 and 1.13.1. A refusal is not a number: the
block is simply not analysed until the cause is removed and the removal is committed.

## 7. What only the first registered block can check

Each check below is written now, with its threshold, because each depends on something the development data cannot show:
3205 kHz (never decoded from a Japanese site: the one scout at 18:00 UTC had no lock), real music, receiver clock
breaks, late units, multi-segment locks, the real loss rate. Results go into report.json as PASS, FAIL or INFO. Unless a
line says otherwise a FAIL is reported and changes no number. All are evaluated per frequency (and per cell where stated).
The Dec-4 and scout values quoted in brackets in the table are feasibility checks on development data, not expectations
the registered night is required to meet.
| id | exact check | threshold | consequence of FAIL (fixed now) |
|---|---|---|---|
| C1 counter clock holds (STRUCTURAL validity check) | for every cell with at least KD_MIN_UNITS = 20 units in U_E (the SAME unit set and the same minimum as the Kd of 2.4; a cell with fewer is "not applicable"): Kd_cell = lower median of K_ns(u); spread = 1.4826 x median absolute deviation of K_ns(u) about Kd_cell (computed from the integers) | spread <= SPREAD_MAX_S = 0.10 s (Dec-4: 0.039 to 0.040 s, std 0.022 s). INFO, never a FAIL: abs(Kd_cell - KD_PRIOR_S) > KD_BAND_S = 0.40 s is printed with the cell (Dec-4: Kd 3.685 to 3.738 s) | a cell that fails the spread clause makes that frequency's coverage and drift files carry valid = false (reason `c1_spread` with the cell stem) and its rows are not aggregated; consumers refuse it and list it as not measured. The offset test is deliberately not a validity test: Kd is measured per cell and every use of it is relative to the cell (2.4, 2.5, S6/S7), the windows stay on the counter clock, T_REF_MS is never re-estimated and a station-time offset different from Dec-4 (3205 kHz, for example) only moves the fallback Kd, from sibling or block medians as 2.4 says. Only a structural check can set valid = false: C1 (spread) is the only one; the internal assertions of 6.6 stop the run instead of producing a flagged result |
| C2 D is non-binding | late share = (S3 + S4) / (S1 + S2 + S3 + S4) | <= 0.01 | INFO: the driver prints, for D in {3, 4, 5} s and LAMBDA in LAMBDA_SENS_MS = {0, 0.5, 1} s (cutoff = t_ref + D - LAMBDA), the S1/S2/S3/S4 counts of nine runs of the admission step (output only, no consequence for any verdict), so the reader sees what D = 4 s and a solver budget cost; D itself is frozen and the status table of the report is the LAMBDA = 0, D = 4 s row |
| C3 inter-site lag | per pair of overlapping cells (same band, two sites): median over the shared units of t_a(jl1edu) - t_a(edo) | abs(median) <= 0.5 s (Dec-4: -0.0275 s); above 1.5 s is flagged because D can then bind | INFO |
| C4 record structure | units with more than one record in provenance; distinct tick-minus-record offsets per cell with their unit counts; number of arrival outliers | 0 multi-record units, 1 offset per cell, outliers <= 0.5 percent of units (Dec-4: 0, 1, 0) | INFO; with multi-record units the driver also reports the in-time flips of the largest-index variant (2.1) |
| C5 timing pass integrity | all cells that have a timing pass: sha256(timing/msc.bin) = sha256(rx/rf/msc.bin) (an absent file makes the equality "not applicable", never a failure, 1.3); E non-decreasing; len(E) = size(msc.bin) / 732; E has more than one distinct value and E[0] is below 10 percent of sample_pairs (rejects a parse in which the end-of-file probe seek raised the position, 2.2; Dec-4: E[0] = 119040 of 57600000); spot check on the first cell of each site (6140 kHz), records r = 100 and r = floor(n/2): Dream on the first E[r] - 640 pairs of the wav gives exactly r records and on the first E[r] pairs exactly r + 1 | all exact | a hash mismatch or a failed sanity condition voids E for that cell (tier A3); a failed spot check voids E for EVERY cell of the block (tier A3 block-wide) and is reported |
| C6 clock tiers agree | per cell with a valid csv: max over its units of abs(t_a(K1) - t_a(K2)); number of breaks; tier counts | <= 1 ms (scout cells: 30 us) | INFO; cells with breaks are listed and use K1 |
| C7 gate drift | the F1-F3 evaluation of 5.4 on the block's drift windows and the whole block; plus the pooled accept rate with a 99.9 percent Clopper-Pearson interval against 0.90 | report only | INFO; flags are listed; nothing is excluded |
| C8 conflicts and implausible counters | conflicting units dropped (GroupStore), late conflicts, implausible counters, copy_order_mismatch of 3.2 | 0 | INFO, listed by counter |
| C9 causal against batch | run the unmodified frozen solve_and_audit (keyed_listen.py path) on the frequency's GroupStore-merged transport, compare accept sets and keys with the replay; also the number of accepts that change if the float64 solver margin is compared with 5.0 instead of the stored float32 (3.6) | accept-set differences <= 1.0 percent of complete groups and ks[0..10] differences <= 0.5 percent of both-accepted (Dec-4: 0.26 and 0.14 percent); float32/float64 differences 0 (Dec-4: 0) | INFO, both sets of numbers are reported side by side |
| C10 latency and runtime | p50 and p99 over groups of wall seconds for pass-2 plus isolated audit (the solver latency); the distribution (p50, p99, max) of t_complete - t_ref in ms over complete_in groups (the completion lag); the number of S1 groups with t_complete inside the last 0.5 s and the last 1.0 s of their cutoff window (what a margin would remove); total wall | solver p99 <= 0.5 s; total <= 90 min with --jobs 2. The transport finalisation lookahead of the live receiver (0.4 to 1.2 s, live-map README) is a documented constant that this replay cannot measure; the LAMBDA rows of C2 price it | INFO; no measured latency enters the cutoff |
| C11 class-mix bias | b_k of 4.6 for every class with Wrx >= 500 words | abs(b_k) <= 0.05 | N1_hat_k is marked unreliable in the output, nothing else |
| C12 labels and selection | counts of windows by label, programmes found per label, recorded minutes; per frequency the window count and N1 of EVERY label class including too-few-words (4.4); checks the plan section 3 requirements that a block can meet (programme count, label families, HQ share per programme and frequency) | reported | INFO; aggregate_blocks (4.9) applies the programme and night counts over the blocks of the session manifest, never per block |
| C13 arrival-tier sensitivity | per frequency: the share of units placed by tier A3 (2.5), and the number of groups whose complete_in or complete_any membership differs when every unit's arrival is replaced by its counter-clock model value t_m (A3 with the cell's own Kd) and the admission and merge step of 3.3 is re-run (no solver is needed for this count); output field a3_flips of report.json | reported (Dec-4 pair: 0 flips, fixture a3_sensitivity.json; flat to 4.25 s, 2.8) | INFO; the choice of tier is thereby never an unreported step |
Order: C5, C1, C6, C4, C3 run first (they use no coverage number and need only the cold and timing passes; whether they may
be run on night 1 before the analysis pieces are committed is pending decision A3); C2, C7-C9, C11-C13 need the replay or the admission
step; C9 and C10 are run once per block. Only C1 (valid = false) and C5 (tier fall-back) change anything the report computes,
and both rules are above.

## 8. Decisions, open questions, feasibility results, what is unverified

8.1 Decisions fixed here (each is where it would otherwise be made after seeing data):
1. Arrival = E-based (strace of the same Dream: position = maximum end offset of read and pread64 after the LAST successful
   openat of the wav; unit record = max over its packets of the minimum record per packet; validated by msc identity, the C5
   sanity conditions and a prefix spot check) mapped by the clock map; fall back to the counter-clock model with a data-derived
   Kd (lower median over all E-based units of the cell; sibling cells, block, then 3.72 s); an E-based arrival more than 0.25 s
   from the model is re-placed on the model (2.5).
2. Clock map K1 (csv: nearest single packet, constant extrapolation, 1 ms time break, 4 s anchors, 2 s medians) over K2
   (receipt-linear) over K3; integer ns arithmetic.
3. Admission cutoff = t_ref + D_MS = t_ref + 4000 ms (the literal plan text, no latency margin; pending decision A1); t_ref =
   earliest phase-2 copy over all receivers; ties by receiver order jl1edu, edo. LAMBDA in {0, 0.5, 1} s appears only in an output table.
4. Merge = GroupStore rule applied to admitted copies; first copy = first row in file order (asserted against record order); one
   source per cell; conflicts evaluated on all admitted copies, dropped and counted.
5. Keying = pass-2 with prev_unit only from complete_in c-1 (pass-1, no chain, ready S1 = 150 ms earlier), no next_unit.
6. Audit = isolated per candidate, rank order, early exit, at most 6 candidates (choice 0..5 or -1); accept = frozen rule on float32
   margins; ks = chosen candidate. The wording of the history-free claim and the bound transfer are pending decision A5.
7. Statuses S1-S7 (no label renamed), covered(c) with 0.8 s margins, late layer reported only; sub-count S1_m8, rows R1_8, E3_8,
   Waf, Wmf for the role-1 use of protocol section 7 (threshold pending decision A6).
8. Windows = mode_mix 300 s on the counter clock, edge windows labelled but removed before programmes() and from aggregates,
   programmes by mode_mix.programmes() from clear mode bytes before the replay runs; per frequency, sites merged; every label class
   printed beside the music rows (A4).
9. The three numbers: N1 by programme class and programme over airtime groups (exact); N2 group and per word class; N3 = 0 over S1 and
   S1_m8 groups / E3 and E3_8 words with the committer off; per-word-class N1 only as labelled imputed N1_hat.
10. Drift: bins, DEV references, P_REF 0.90 / 0.25, alpha 0.001, floor 0.05 (integer tests), N_MIN 100, hourly drift windows,
    F1-F3 with a fixed pooling, by label class and word class.
11. Outputs (incl. units_<kHz>.npz), determinism, hard pins plus canary plus audit canary, runtime budget (idle machine), tests T1-T19
    and checks C1-C13 with thresholds; C1 is the only check that can set valid = false.
12. Inputs fixed before decoding: a committed block manifest (span, cell list with sha256, frequencies), no --span or --freqs option,
    refusal rules R1-R8 (6.10); cold-pass state decided by artefacts (1.3); cross-block aggregation by integer sums (4.9).

8.2 Open questions (owner / Mythos). Each is applied here with its recommendation; the ones that remain with the owner or Mythos are
repeated with their cost in the table of 8.5, which is the only list of pending items.
OQ1 Context rule for the solver (3.5). Recommend R_complete (hint only from complete_in previous groups). Alternative: the
batch's own rule (hint from any previous group whose phase 2 is held, pass-1 on its present mask), which reproduces the
batch margin in 727 instead of 703 of 757 groups with no accept change on Dec-4. Cost of switching: one rerun of the dry
run (about 1 min) and a shift of the margin histograms; no accept-set change expected. [A8]
OQ2 Isolated, history-free audit (3.6) versus the frozen batch harness (decoder history across groups): merged into A5.
OQ3 Headline denominator of N1: airtime (recommended, protocol wording "as a fraction of the time") versus recorded
airtime. Cost: none, both are printed (N1 and N1_rec); only the headline choice is at stake. Dec-4 pair: 552/1500 = 0.368
versus 552/1348 = 0.410. [A9]
OQ4 Meaning of "class" in the three numbers. Recommend window label class and programme for N1 (exact), word class for N2/N3,
and per-word-class N1 only as imputed N1_hat. If Mythos wants a measured per-word-class N1 it does not exist without
imputation (4.6); the alternative is to drop N1_hat. Cost: none in work; N1_hat adds a number that needs the C11 caveat. [A10]
OQ5 LAMBDA: closed. The cutoff is the literal t_ref + D; a fixed margin is pending decision A1, and the sensitivity table prices it.
OQ6 Late layer: reported as S3/S4 beside, outside N1-N3 (protocol section 0, frozen), versus folded into N2 as "keyed
late": the protocol text decides, no pending item. Cost of the alternative: none.
OQ7 Drift thresholds (5.4): alpha 0.001, effect floor 0.05, N_MIN 100, hourly windows, F3 reference = the causal dry run.
Recommend as written; they are not gates. Cost of being wrong: noise lines or a missed shift, no effect on any number. [A11]
OQ8 Early clock check on night 1 (C1, C3, C4, C5, C6 need only Dream's cold and timing passes and print clock statistics, no
label, key or coverage number). The plan (section 9) forbids decoding a registered block before the analysis pieces are
committed. Recommend NO early decoding: the rule stands as written. Cost: a clock problem found only at analysis time (a 3205 kHz
surprise, say) costs at most re-analysis of night 1 (recording is unaffected, analysis re-runs from the wavs in about 45 min);
the alternative (allow exactly these checks on night 1 once this spec is frozen) buys a clock answer before night 2 at the price of
a narrow reading of the rule. [A3]
OQ9 Edge windows excluded from aggregates (1.4). Alternative: include them with their in-span counters as denominator.
Recommend excluded; cost at most 2 of 72 windows per frequency (2.8 percent of airtime) missing from the aggregate rows
(they stay in the per-window table). [A12]
OQ10 If C1 fails on 3205 kHz: T_REF_MS is NEVER re-estimated and windows stay on the counter clock. Only the fallback Kd moves, from
sibling or block medians as 2.4 already says; the offset clause of C1 is INFO. A failed spread clause (valid = false) can be
resumed only by a numbered amendment, at that time. [A13]

8.3 Feasibility results (all FEASIBILITY CHECK ON DEVELOPMENT DATA). Every number is regenerated by running code and committed as a
small ASCII fixture in examples/dec05/m1-capture/results/spec-evidence/analysis/ (the fixtures); the prototypes that made them were
throwaway session scripts and are not part of the repository, so the fixtures are the evidence and stage 2 re-derives them from
this spec (T12). Index (fixture: what it holds, where used):
1. strace_probe.json, timing_E.csv: the real probe pattern of the Dream wav reads, E of the canary cell, the naive-parse failure; per
   cell the record count, first and last E, sha256 of E and the spacing histogram of the five Dec-4 cells (2.2, T2, C5).
2. kd_cells.csv: per-cell Kd, K statistics, record and tick offsets, E counts of the five Dec-4 cells (2.4).
3. sensitivity_delta.csv, sensitivity_D_lambda.csv: in-time sensitivity to an arrival shift and the D x LAMBDA grid (2.8); flat to 4.25 s.
4. rule_variants_3_5.json, merged_pair_comparison_3_10.json: the five context rules and the replay against the batch keys.npz and the merged batch (3.5, 3.10).
5. audit_history_3_6.json: batch decoder call against per-group and per-candidate calls on the two largest cells (3.6).
6. dryrun_table_4_8.csv, dryrun_words.json, dryrun_drift_reference.json: the 552-group dry run (4.8, 5.3).
7. batch_reference_5_3.json, drift_flag_check.json: the batch reference histograms and the F1-F3 evaluation with its power points (5.3, 5.4).
8. clock_scout.csv: the 22 scout csvs with at least 50 timestamped rows, K1 minus K2 (1.5).
9. worked_examples.json: the arrival example of 2.9 and the context examples of 3.5.
10. window_arithmetic.json: T(c) mod 300000 values, window counter ranges, the last-window S7 tail (0.2, 4.5).
11. canary.json, pins.json: canary hashes, audit canary values and the pin values (6.5).
12. mode_mix_identity.json: before/after output hashes of the comment-only edit of mode_mix.py (0.1).
13. a3_sensitivity.json: the status counts of the dry run under E-placed, all-A3 own-Kd and all-A3 prior-Kd arrivals (2.7, C13, T14).
14. MANIFEST.json: file list with sha256 and how each file is produced.
Other measurements quoted in the text: solver 0.0645 s per solve_group, replay 0.10 to 0.11 s per keyed group (57 to 65 s per 552 groups,
nice 10, load average 1 to 4); cold pass 15.2 s and timing pass 15.1 s per 1200 s cell (the canary run of this revision), msc.bin and
data_units.npz byte-identical to the stored reflabel run; the clock-csv statistics of the scout cells are in 1.5 and clock_scout.csv.

8.4 Unverified (said plainly, so nothing here is read as shown):
- There is no registered data. Every number above is development data (Dec-4 speech on 6140 kHz, 30 minutes, two
  cells; scout cells that did not lock).
- Arrival tier A1 (E-based arrival through a csv map) has never run end to end on real data: Dec-4 had no csv (tier A2 only),
  the Dec-5 scout cells had no lock (no E). Clock breaks have never been seen in any csv (12 of 12 clean); the break logic is
  tested synthetically only.
- 3205 kHz has no decoded data from either site; whether its counters follow the 6140 counter clock, and its Kd, are open (C1).
- The late layer (S3, S4) has never been exercised by data (0 late groups on Dec-4); multi-record units and multi-segment
  locks have not been seen (5 cells).
- The strace parse assumes Dream reads the wav sequentially in 2560-byte reads after its last open and that a record is written
  after the read that completes it; the live receiver's processing latency is not measured. C5's spot check tests the first
  assumption exactly on two records per site, not on every record. The probe pattern (four opens, end-of-file seek) has been seen
  on one real log (the canary cell) and on the four other timing cells; another Dream build could read differently, which the
  canary and the C5 sanity conditions are there to catch.
- Runtime for a full block is extrapolated from one cell and a 552-group replay; the real fraction of complete groups is unknown.
- Music: the Dec-4 windows are all speech (HQ 622 and TCX20 122 words in the dry run). The label classes, programme rows,
  N1_hat and its bias check, the TCX20 eligible count E3 and the drift references have never seen real music; the drift
  reference comes from speech-dominated 6140 kHz audio.
- The drift rule has not fired on any data; its power is analytic only.
- The recorded-span margins (0.8 s) and the 20-unit minimum for Kd come from the prototype and are not independently validated.
- The 136 of 552 groups without previous context depend on the loss rate; the share on a real night may differ.
- mode_mix.windows() produces no row for a window without units; the driver must generate them (specified, T13, not run).
- The canary rests on one untracked development wav and its audit canary on 12 groups of one cell: it catches a changed Dream,
  cold pass, solver or audit decoder with high probability, not with certainty; its expected hashes were reproduced once on this machine
  by this revision and by the reviewer.
- The float32 versus float64 equivalence of the gate (3.6) and the isolated-versus-batch agreement (3.10) are shown on Dec-4 speech
  only; the first-copy rule of 3.2 and the conflict rule of 3.3 are exercised by synthetic tests only (zero duplicates and zero
  conflicts on Dec-4).
- Literal D (pending decision A1) is optimistic by the key latency for a group that completes close to the cutoff; on Dec-4 no group does (completion
  lag 0 ms), the registered night may differ. The shipped receiver code (scripts/keyed_listen.py keyed_timeline,
  examples/dec04/scheduler/scheduler.py) does not implement the eight-column margin gate for role-1 use; making it conform is a
  stage-2 task of the orchestrator, and S1_m8 / R1_8 / E3_8 report what such a receiver could use.
- Sibling specs: LISTEN-SESSION-SPEC (line 107 pins the previous mode_mix.py hash and its section 12 constants carry LAMBDA = 0.5 s and
  D = 4 s; its R1 layout asks du (N,3,716), held (N,3), in_time (N,3), while 6.2 follows the orchestrator's contract with one row per
  (counter, phase)) and ROLE1-TRUTH-SPEC (stratum S5 renamed M8HI, S0 M8LO by the contract; the codec-gate audit of protocol section 7)
  were not edited here and still have to be made consistent by the orchestrator.
- The spec is a description; the stage-2 implementation does not exist, so no test above has been run against it.

8.5 Pending decisions (the only list; every item is applied above with the recommended option; a frozen spec has an empty table).
Ids A1-A13 here are pending decisions; the arrival tiers of 2.3 are always written tier A1, A2 or A3 or sit in a tier column.
| id | who | question | recommendation (applied) | cost of each option |
|---|---|---|---|---|
| A1 | owner | Admission cutoff: the literal t_ref + D (plan section 5 "within D of that moment") or t_ref + D - 0.5 s as a fixed margin for solver and transport finalisation | literal D (cutoff t_ref + 4000 ms); the sensitivity table of 2.8 and C2 prints 0, 0.5 and 1 s | literal: a group whose last phase arrives in the last 0.5 s counts as keyed in time although a live receiver (solver 0.07 to 0.11 s plus finalisation 0.4 to 1.2 s) might miss D; Dec-4 pair: 0 groups, completion lag 0 ms; unknown on the registered night. Margin: departs from the plan text, counts such groups late, lowers S1 by the C2 table value and needs the owner's amendment of the reading of plan section 5 |
| A2 | owner | Definition of a session and of cross-block aggregation (4.9): session = blocks whose B0 lies on one UTC date, night = distinct UTC date of B0 | as 4.9: integer sums per frequency and class, ratios from sums, no programme spans blocks | other definitions (one block = one session; a night = evening to morning across midnight) change the nights count and which blocks pool; cost is only the number of nights and the pooling, no per-block number changes |
| A3 | owner | May the clock checks C1, C3-C6 (cold and timing passes only, no label, key or coverage number) be run on night-1 cells before the analysis pieces are committed (plan section 9)? | no: the rule stands | no: a clock problem (3205 kHz) is found at analysis time, at most re-analysis of night 1 (about 45 min, recording unaffected). yes: a clock answer before night 2, at the price of a narrow reading of the rule |
| A4 | Mythos | Honest wording of the music rows: N1, N2, N3 of a music row are conditional on the windows being recognisable as music (at least 2000 words received, two same-label windows), 4.4 | caption "conditional on being recognised as music" in every music row, plus the window count and N1 of every label class (including too-few-words) beside it | any other headline wording changes no number; a headline without the caveat would overstate reception of music; all label-class rows are printed whichever wording is chosen |
| A5 | Mythos | Wording and bound transfer of the audit: the protocol calls the gate history-free; the 0.17 percent bound was measured with a history-carrying batch audit; this replay uses an isolated per-candidate audit (3.6) | outputs say isolated per-candidate role-0 audit and state the bound is transferred as an assumption; keep the isolated audit (what a live receiver runs) | isolated: on Dec-4 one group of 757 (44406886, accepted either way) chooses a different candidate than the batch call, the same one as the per-group and per-candidate calls; history-carrying: not reproducible live; re-measuring the bound on sealed TEST under the isolated audit costs a sealed-TEST run |
| A6 | both | Threshold of the eight-column margin that makes a keyed group usable for role-1 bytes (S1_m8, R1_8, E3_8): 5.0 = ACCEPT_MARGIN | 5.0, the value ROLE1-TRUTH-SPEC and the contract use | 5.0: 495 of 506 Dec-4 dry-run groups; a stricter value lowers S1_m8, R1_8 and E3_8 only, never S1, N1 or N2 |
| A7 | owner | Analysis while recorders run (6.4): allowed with --allow-recording-load or never | never (refusal R7) | never: the block is analysed after the recorders stop (wait of up to a few hours); allowed: 1 to 3 of 4 cores are taken by recorders, analysis slows and may starve a recorder stream |
| A8 | Mythos | Context rule of the solver: R_complete (hint only from complete_in previous groups) or the batch's own rule | R_complete (3.5) | switching: one dry-run rerun and a shift of margin histograms, no accept change expected on Dec-4 (693 either way; margins equal in 703 versus 727 of 757) |
| A9 | owner | Headline denominator of N1: airtime (250 per window) or recorded airtime | airtime; N1_rec printed beside it | none in work; Dec-4 pair 552/1500 = 0.368 versus 552/1348 = 0.410 |
| A10 | Mythos | Per-word-class N1: only as labelled imputed N1_hat_k with the bias check C11, or dropped | keep as imputed, labelled | dropping loses an imputed number; keeping needs the C11 caveat |
| A11 | owner | Drift flag constants (alpha 0.001, floor 0.05, N_MIN 100, hourly windows, reference = causal dry run); they are not gates | as 5.4 | wrong constants cost noise lines or a missed shift, no number changes |
| A12 | owner | Edge windows excluded from aggregates (1.4) or included with in-span counters | excluded; shown in the per-window table | at most 2 of 72 windows per frequency (2.8 percent of airtime) missing from aggregate rows |
| A13 | both | If C1 (spread) fails on a frequency such as 3205 kHz: the amendment that lets the analysis resume | none now (T_REF never re-estimated; only the fallback Kd moves); decide at that time | resuming without an amendment is impossible by design; an amendment adds a per-frequency constant after seeing data and must be numbered |
