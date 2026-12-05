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
  to the cutoff. 3.7 prints the latency measures and a sensitivity table for margins of 0, 0.5 and 1 s as output only,
  with no consequence for any verdict. [PENDING DECISION A1: owner] keep the literal D (recommended) or add a fixed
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
- Tier K3, none (no_receipt cell): span from the stamp; only A3.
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
- parsing (examples/dec05/m1-capture, stage 2 implements; the prototype is emit_positions.py, section 8.3 item 1): track the file
  offset of the wav (read advances it, pread64 sets it from its offset argument, lseek sets it); `pos` = the largest
  offset reached; at every write of exactly 732 bytes to the dump path append pos; E[r] = (pos - 44) // 4. Dream
  reads the wav in 2560-byte reads = 640 sample pairs (13.33 ms), so E has a 640-sample-pair quantum.
- E is non-decreasing and E[r] <= sample_pairs.
FEASIBILITY CHECK ON DEVELOPMENT DATA (timing pass), five Dec-4 cells, 1200 s cells decoded in 13.7-14.0 s (plain) and
16.0 s (under strace, nice 10); msc.bin of the strace run is byte-identical to the plain run (cmp); the parse takes
0.2 s; E parsed twice (two separate runs) is identical (np array equal). Spacing of E between consecutive records in the
jl1edu 22:00:59 cell is 17920, 21760 or 23040 sample pairs (0.373, 0.453, 0.480 s; the other cells add 19200 and 20480),
mean 0.4 s: records are emitted in bursts of the 640-pair
read quantum, not at a steady 0.4 s, which is why E must be measured instead of modelled.
Prefix-run check (independent of strace): Dream run on a prefix of the wav that ends at E[r] - 640 pairs yields r
records, at E[r] yields r+1 (record 100 of the jl1edu 22:00:59 cell: E = 2039040; 100 records at 2038400, 101 at
2039040; the 2037760 prefix also gives 100). This is the spot check of C5 and the fallback if strace is unavailable
(the fallback is "prefix-check only", not a full E: without strace the cell uses tier A3).

2.3 Arrival of a unit (tier A1/A2). t_a(u) = M_cell(E[rec(u)]) in integer ns, on the cell's own receiver clock. The
sample whose consumption completes the record is the earliest moment the unit exists at the receiver, which is what
a live receiver sees up to the processing time of the live decoder (not measured; absorbed by LAMBDA, 3.7).

2.4 Counter-clock model, calibration from data only. Under the counter clock a unit (c, p) is on air at
T(c) + 400*p ms (frame start). Define the unit's offset K(u) = t_a(u) - (T(c) + 0.4 p) in seconds. Per cell
Kd_cell = median of K(u) over the cell's units placed by tiers A1/A2 (needs at least 20 units; lower median for an even
count). The model arrival for any unit of the cell: t_m(u) = T(c) + 400 p ms + Kd_cell.
Fallback order for a cell with fewer than 20 E-placed units: (a) median Kd over the other cells of the same site and
frequency in the block that have their own Kd; (b) median over all cells of the block with their own Kd; (c)
KD_PRIOR_S = 3.72 s with the flag `kd_prior` (this constant is development data from Dec-4 and is never updated).
Nothing is fitted to the registered night except these medians, and a median over placed units is the only data-driven
quantity; no free parameter is tuned against any coverage number.
FEASIBILITY CHECK ON DEVELOPMENT DATA (Kd, five Dec-4 cells, 6140 kHz, both sites): per-cell mean K = 3.6940,
3.7211, 3.6898, 3.7347, 3.7412 s (cell std 0.022 s, per cell min/max within about +-0.05 s of the mean); mean of cell means
3.7162, std 0.0209, range 3.6898..3.7412. KD_PRIOR_S = 3.72 is the rounded mean. Within a cell the units sit on the line
t_m = T(c) + 0.4 p + Kd to a std of 0.022 s: the counter clock explains arrival to a few tens of milliseconds.
The cell edo 21:47:52 has a 5.3 s emission pause at record 14 (during acquisition, before its first unit at record
210; its first record is at 10.3 s and a straight-line fit of E against record index has a slope 123.6 ppm off
nominal) and still has std 0.022 s, because K is computed per unit from its own E; the linear fit of E versus
record index is NOT used anywhere.

2.5 Tier decision per unit (the "arrival tier" is recorded per unit and summarised per cell):
| tier | condition | t_a(u) |
|---|---|---|
| A1 | cell has valid E and K1 map, E-based arrival within OUTLIER_S of t_m | M_K1(E[rec]) |
| A2 | cell has valid E and K2 map (no csv), within OUTLIER_S of t_m | M_K2(E[rec]) |
| A3 | no valid E, or no usable map, or the E-based arrival is an outlier (abs(t_a - t_m) > 0.25 s), or rec(u) missing, or rec(u) >= len(E), or the sample falls in a break gap | t_m(u) |
A unit is never left unplaced: A3 needs only the counter and a Kd, and Kd always exists (fallback c). The counter is
CRC-protected data, the outlier test exists because a wrong clock map or a wrong record index is more likely than a
wrong counter; an outlier is re-placed on the model and counted (`n_outlier` per cell; C1 and C4 look at it). If a
unit's counter is itself implausible (its model time T(c) + Kd_cell lies more than 120 s outside the cell's span
[M(0), M(sample_pairs)]) it is `implausible`: excluded from the store, counted, and listed in report.json (never seen
on Dec-4).

2.6 Uncertainty (the numbers the model carries, stated, not used as free parameters; the measured entries are a feasibility
check on development data, Dec-4 and Dec-5 scout cells):
| source | size | enters |
|---|---|---|
| E quantum | +0 / -13.3 ms (record written at the end of a 640-pair read) | A1/A2 |
| K1/K2 map | below 30 us (K2 vs csv on scout cells) | A1/A2 |
| live vs offline decoder processing | not measured, tens of ms at most | covered by LAMBDA_MS |
| counter-clock model (A3), own-cell Kd | +-0.03 s (std of K within a cell 0.022 s) | A3 |
| A3 with Kd borrowed from another cell | +-0.05 s (std of cell means 0.021 s, range 3.690..3.741) | A3 |
| A3 with KD_PRIOR_S | +-0.07 s on the five development cells | A3 |
| inter-site clock offset | 28 ms on Dec-4 (mean arrA - arrB -0.0275 s, std 0.0001 s over 204 shared units) | admission, first-arriving |
All entries are far below the 3.5 s admission window; section 2.8 shows how much slack that is.

2.7 What happens to a unit that cannot be placed. By 2.5 none is left unplaced; the failure cases and their effect:
(1) timing pass void (hash mismatch, strace missing, parse error): the whole cell uses A3 with Kd from siblings or the
prior; the cell is listed under `arrival_tier_counts` and C5 reports it. (2) K1 and K2 both unusable: same. (3) a
cell with no valid wav (V1 failure): its units do not exist; its time is S7 (unrecorded) unless the other site covers it.
(4) implausible counters: dropped and counted. The consequence of a lower tier is a larger arrival error of at most a
few tenths of a second (2.6) against a 3.5 s window; section 2.8 quantifies that no group changes status for errors
below 3.75 s on the Dec-4 pair. The driver additionally reports, per block and frequency, the fraction of units
placed by A3 and the in-time status flips if all A1/A2 units are replaced by their A3 values (C6), so the choice of
tier is never an unreported step.

2.8 Dec-4 sensitivity (FEASIBILITY CHECK ON DEVELOPMENT DATA). Pair: jl1edu 22:00:59 and edo 22:07:57 (6140 kHz; the
cells overlap for 781 s), the 623 counters 44406436..44407058 of the overlap, of which 279 are complete (all three
phases held by at least one receiver). Shifting all arrivals of one receiver by delta seconds before admission:
| delta (s) | -8 | -4.5 | -4 | -3.75 | -3 ... +3.75 | +4 | +4.5 | +5..+8 |
|---|---|---|---|---|---|---|---|---|
| groups complete in time (of 279) | 272 | 272 | 273 | 279 | 279 | 278 | 276 | 276 |
So the in-time set is flat for |delta| <= 3.75 s and changes by at most 7 of 279 groups beyond; D = 4 s with
LAMBDA = 0.5 s is not a binding constraint unless one receiver lags the other by more than about 3.75 s. Sweeping
(D, LAMBDA) over D in {3, 4, 5} s and LAMBDA in {0.13, 0.5, 1, 2} s changes nothing (279 of 279 in time, 0 late, in
all 12 cells of the sweep). Reason: a unit of phase p cannot arrive before T(c) + 0.4 p + Kd, so phases 0 and 1 are
older than phase 2 by construction, and the second receiver's copy is within about 30 ms. D can only bind through a
receiver that is seconds late. The consequence for this analysis is stated plainly: on Dec-4-like data "complete"
and "complete in time" coincide, and the late layer (S3, S4) is expected to be empty; its logic is specified and
unit-tested (T4, T8) but has no real-data exercise (section 8.4).
In the same pair the first-arriving receiver of phase 2 was jl1edu for 144 of 316 group-phase-2 events and edo for 172
(first_is_A 144, first_is_B 172 at delta = 0): both sites lead in turn, within 28 ms.

2.9 Worked example (FEASIBILITY CHECK ON DEVELOPMENT DATA, jl1edu 22:00:59, receipt-linear map, no csv): counter c =
44406093, T(c) = 1795934381232 + 1200*6093 ms = 1796421692832 ms = 2026-12-04T22:01:32.832Z, window start
1796421600000 ms (22:00:00Z), tick - record offset 133218195, so records 84, 85, 86 hold phases 0, 1, 2.
E[84], E[85], E[86] = 1733120, 1751040, 1768960. Receipt: first (2880, 1796421660503163604), last (57599760,
1796422860437443745). M(s) = 1796421660503163604 + (s - 2880) * 1199934280141 // 57596880 (integer; slope 20833.3208 ns
per pair). Arrivals: phase 0 1796421696549808645 ns, phase 1 1796421696923141755 ns, phase 2 1796421697296474864 ns,
offsets from T(c) + 0.4 p of 3.717808645, 3.691141755, 3.664474864 s. (The three offsets differ by 26.7 ms because the
records are emitted in 640-pair bursts, section 2.2: that is the +-0.03 s of 2.4.) With the receiver alone: t_ref
= 1796421697296474864, cutoff = t_ref + 3500 ms = 1796421700796474864, all three phases are admitted (arrival <= cutoff),
t_complete = t_ref (phase 2 is last), deadline t_ref + 4000 ms = 1796421701296474864.

## 3. Causal replay and keying semantics

3.1 Purpose and shape. The replay answers, for every group on air, one question: would the live receiver of protocol
section 0 (one group plus decode, 3 to 5 s playout buffer, here D = 4 s) have had an accepted key for it by the
deadline? It is a forward pass over time. It never looks at a future group, a late unit or a later decision, and its
accept rule is the frozen gate; only the unit arrival times and the context available to the solver differ from the
batch run (keyed_listen.py, solve_and_audit) that produced every earlier number.

3.2 Event model. Per frequency F of a block, sources = the cells of F (both sites). Each source contributes at most
one event per key (c, p): its FIRST copy (smallest record index; the same copy `load_transport` picks, since the
npz is in record order; T5 asserts it). Later copies of the key inside the source are ignored whatever their bytes
(GroupStore rule, never a conflict). An event is (t_a, receiver, source, 716 bytes) with t_a from section 2. Receiver
order for ties: jl1edu before edo; then source (cell stem) lexicographic. Events of one key are ordered by
(t_a, receiver order, source).

3.3 Admission and merge (per group c). Let copies[p] be the events of (c, p).
- t_ref(c) = the earliest t_a of copies[2] (the phase-2 unit at the first-arriving receiver). If copies[2] is empty
  the group has no t_ref and can never be in time (statuses S5 to S7).
- first_rx(c) = the receiver of that earliest copy. cutoff(c) = t_ref(c) + D_MS - LAMBDA_MS = t_ref(c) + 3500 ms.
- admitted[p] = the events of copies[p] with t_a <= cutoff(c) (integer comparison; equality admits).
- merged_in[p] by the GroupStore rule on the admitted events: no admitted event: absent; the admitted events from
  different sources are byte-identical: that unit; they differ: CONFLICT, the unit is dropped from the group and a
  conflict is counted (expected 0; C8).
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
The driver asserts causality on every group (`assert_causal`): every event used in c has t_a <= t_complete(c), and
every event used in the pass-1 solve of c-1 has t_a <= t_complete(c) - S1_MS. A violation is a bug and aborts the run.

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
Worked example (FEASIBILITY CHECK ON DEVELOPMENT DATA, jl1edu 22:00:59, receipt-linear map): c-1 = 44406391 and c = 44406392.
Arrivals (ns): c-1 phases 1796422054149594116, 1796422054522927225, 1796422054896260334 (t_ref = t_complete(c-1) =
...054896260334); c phases 1796422055349593396, 1796422055722926505, 1796422056096259614 (t_ref = t_complete(c) =
...056096259614, cutoff ...059596259614); offsets from T + 0.4 p of 3.7176, 3.6909, 3.6643 s for both. Ordering: t_complete(c) -
t_complete(c-1) = 1.19999928 s >= S1 = 0.15 s, so the hint is available. Pass-1 of c-1 gives ks = 34bfaa0c85376c16222d5247e8d92909
and prev_unit = 48372. Pass-2 of c: without the hint margin_bytes0_11 = 4.135 (all-eight margin 2.350), candidate 0
passes the EVS audit, but 4.135 < 5.0 so NOT accepted; with prev_unit = 48372 margin_bytes0_11 = 5.347 and the group
is accepted (all-eight margin still 2.350: the gate does not look at role-1 bytes). This is the one group of the 757
whose accept status the hint changes. The pair 44406093 / 44406094 of 2.9 shows the neutral case: margin 6.708 with and
without the hint, accepted either way.
FEASIBILITY CHECK ON DEVELOPMENT DATA (rule choice, five Dec-4 cells, 757 complete groups; the batch reference is each
cell's work/reflabel/keyed/<cell>/keys.npz): accepted counts per rule (jl 22:00, edo 22:07, edo 21:47, jl 22:21, edo
22:28): none (no context) 224, 319, 78, 53, 18 = 692; R_complete 225, 319, 78, 53, 18 = 693; batch's own prev rule (c-1
with phase 2 present, pass-1 on its present mask) the same 693; chained 693; batch with next_unit too 225, 318, 78, 54,
18 = 693 = the reference. Context therefore changes at most one accept in 757; R_complete and the batch prev rule give
identical accept sets and the same mismatches against the batch keys, and differ only in margins (R_complete reproduces the batch
margin_bytes0_11 in 703 of 757 groups, the batch prev rule in 727, full batch context in 757).
In the 552-group Dec-4 dry run (3.10, pair of cells), 136 groups had no prev context under R_complete, all because
c-1 was absent or partial (none because it was not ready).

3.6 Audit and acceptance (isolated, history-free). The frozen batch harness calls the EVS decoder once for all
candidates of all groups, so decoder state carries across groups. In one Dec-4 group (edo, counter 44406886) that
history flips the audit (candidate 1 passes in the batch call, candidate 0 passes when the group is audited alone;
per-group and per-candidate calls agree). The replay uses the history-free semantics protocol section 7 states
("per-group and history-free"): candidates are cands = [R2['ks']] + [bytes.fromhex(a['ks']) for a in R2['alternatives']]
(rank order, up to 7); for j, k in enumerate(cands): f_j = role0_flags([(du3, k, np.ones(3, bool))], TRACED)[0]
(a call with ONE item, so no state is shared with any other group or candidate); the first j with f_j == 0 is the
choice; stop there (early exit). accepted = (choice >= 0) and (margin_bytes0_11 >= ACCEPT_MARGIN or R2['provenance'] ==
'idle'). If choice = -1: not accepted, ks = cands[0]. du3 = the 3 x 716 merged unit bytes. min_phases = 3 holds by
construction. The all-eight-column margin is recorded for the drift log and for any later use of role-1 bytes
(protocol section 7: role-1 bytes 12 to 15 are accepted on neither the margin over bytes 0 to 11 nor the role-0
audit, so M1 reports their accuracy separately; this replay only carries them).

3.7 Solver latency and how it enters D. The deadline is t_ref + D; a key needs t_complete + (solver time) <= t_ref + D.
The replay does not measure the solver per group (that would make results depend on machine load); it fixes the
budget LAMBDA_MS = 500 and admits units arriving up to t_ref + 3500 ms, so "in time" = "complete by cutoff". The
budget must dominate the real latency (the 0.13 s used as the smallest LAMBDA in the sweep of 2.8 is the per-group solve
time carried over from the live-map work; the measurements here are lower, so 0.13 s is a conservative stand-in and
500 ms is about four times it). FEASIBILITY CHECK ON DEVELOPMENT DATA: solve_group alone 0.0645 s per group
(12 groups, nice 10, one core); the whole keyed group in the dry run (pass-1 of c-1, pass-2 of c, isolated audit with
early exit) 0.10 to 0.11 s average (57 to 63 s per 552 groups); on the live critical path only pass-2 plus audit counts
(pass-1 of c-1 is done 1.2 s earlier). The driver records the wall time of pass-2 plus audit per group in runtime.json
and C10 reports its p99; LAMBDA stays 500 ms either way (a measured value would break determinism). If p99 ever exceeded
500 ms the finding is reported, not patched.

3.8 First-arriving receiver and tie order are in 3.2 and 3.3. Per-site lead counts (groups where each site had the
earliest phase-2 copy) are written to the group table and summarised per window.

3.9 Late layer (S3, S4). A group that is complete_any but not complete_in missed D with at least one phase (a receiver
lagged by more than 3.5 s, or a phase never reached the first-arriving receiver in time). It is concealed live. For
reporting only, it is keyed offline by the same procedure on the merged_any units (context from c-1 if c-1 is
complete_any, no ordering test): accepted -> S3, else S4. S3/S4 numbers never enter N1, N2 or N3 (protocol section 0:
late keys are an optional delayed layer reported separately). FEASIBILITY CHECK ON DEVELOPMENT DATA: 0 late groups
in the Dec-4 pair (2.8).

3.10 Comparison with the batch keyed_listen run, Dec-4 (FEASIBILITY CHECK ON DEVELOPMENT DATA). The replay differs
from batch in four ways: no next_unit; context only from complete_in c-1; isolated audit; time admission. Over the five
Dec-4 cells (757 complete groups; the rule variants are in 3.5):
- accept-set differences vs the batch keys.npz: 2 of 757 (0.26 percent), one each way: counter 44406761 (edo 22:07:57)
  batch margin 4.19 -> rejected, replay accepted; counter 44407214 (jl 22:21:05) batch margin 5.83 -> accepted, replay
  rejected. Both lie within 1.0 of the 5.0 threshold; both persist with the batch's prev rule and vanish with next_unit added, so
  the missing next_unit moves the margin.
- keys among both-accepted groups (692): 689 identical in all 16 bytes, 691 identical in ks[0..10]; the exceptions are
  44406886 (ks[0..10], the audit-history artefact of 3.6: the replay's key is candidate 0, which is also what the
  per-group and per-candidate audit calls choose), 44406372 (ks[14] only) and 44407189 (ks[14], ks[15] only): role-1 bytes no gate checks.
- margin_bytes0_11 equal (to 1e-3) in 703 of 757 groups; the other 54 differ because the next hint is absent.
- merged pair (jl 22:00:59 + edo 22:07:57, GroupStore-merged, 552 complete groups): replay accepts 506, batch on the
  merged transport accepts 506, the accept sets are identical, 1 key differs in ks[0..10] (44406886), 2 in role-1 bytes
  only (44406372, 44407189), 515 of 552 margins equal.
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
| R1[k] | role-1 words of class k in S1 groups (R1[ACELP] = the role-1 fill candidates) |
| E3 | R1[TCX20]: role-1 TCX20 words in S1 groups = the words the TCX20 role-1 committer (protocol section 5, the only music committer) could commit |
| Wlate[k] | words of class k in S3 and S4 groups |
| Wpart[k] | words of class k in held units of S5 groups |
| Wany[k] | Wrx[k] + Wlate[k] + Wpart[k] = every word any receiver delivered |
Identities (T9): sum_k Wrx = 60 (S1+S2); sum_k Wkeyed = 60 S1; sum_k R0 = 15 S1; sum_k R1 = 15 S1; sum_k Wlate = 60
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
  the number is reported as 0 / S1 (group level: groups with at least one commit / S1) and 0 / E3 (word level:
  committed words / committer-eligible role-1 TCX20 words in S1 groups); ACELP role-1 fill, solved roles 2/3 and any
  estimator are not commits. If the committer is ever run as the by-product of plan section 4, only the numerator
  changes; the denominators are fixed here.
A ratio with denominator 0 is null (not 0). Informational intervals: Clopper-Pearson 95 percent on N1 and N2 as
binomial counts (scipy.stats.beta); they assume independent groups, which fades violate, and are labelled so.

4.5 Classes. Two kinds, never mixed in one table:
(a) Programme classes = the mode_mix window label (speech, music-TCX-heavy, music-HQ-heavy, music-mixed,
too-few-words), assigned from the clear mode bytes of ALL held units (any status, i.e. the merged_any units) by calling
mode_mix.windows() on the GroupStore-merged arrays (conflict-dropped units excluded) with a row generated for every
window of the block (a window with no units gets words 0 and the label too-few-words); programmes by
mode_mix.programmes() on those rows. Rows per frequency: each label class, "music" (the three music labels together),
each programme (with its minutes, label and HQ share of transform words from mode_mix), and all non-edge windows.
labels.json is written before the replay runs (0.5). Programme count requirements (>= 3 programmes, >= 2 nights, one
TCX-heavy, one HQ-heavy, HQ share reported per programme and per frequency) are evaluated from labels.json and
reported, never from keying results.
(b) Word classes (ACELP, HQ, TCX20, other): N2_k and N3 exactly as in 4.4, per frequency, per label class and per
programme.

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
g8 = S6; g9 = S7. Words: g0 50 ACELP + 10 HQ; g1 60 ACELP; g2 30 ACELP + 30 TCX20; g3 60 ACELP; g4 60 ACELP; g5 60 ACELP;
g6 40 ACELP; g7 20 ACELP. Role-0 words (15 per S1 group): g0 12 ACELP + 3 HQ; g1 15 ACELP; g2 8 ACELP + 7 TCX20; g3 15
ACELP. Role-1 words (15 per S1 group): g0 12 ACELP + 3 HQ; g1 15 ACELP; g2 9 ACELP + 6 TCX20; g3 15 ACELP.
- S1 = 4, S2 = 1, S3 = 1, S4 = 0, S5 = 2, S6 = 1, S7 = 1 (sum 10).
- N1 = (4 + 1) / 10 = 5/10; N1_rec = 5 / (10 - 1) = 5/9; N1_late = 1/10; N1_unit = held units / 30 where held units = 15 (g0-g4)
  + 3 (g5) + 2 (g6) + 1 (g7) = 21 -> 21/30.
- N2 = 4/5; words: Wrx = [260, 10, 30, 0] (sum 300 = 60 x 5); Wkeyed = [200, 10, 30, 0] (sum 240); N2_ACELP = 200/260, N2_HQ = 10/10,
  N2_TCX20 = 30/30.
- R0 = [50, 3, 7, 0] (sum 60 = 15 x 4); R1 = [51, 3, 6, 0] (sum 60 = 15 x 4); E3 = 6; N3 = 0/4 (group), 0/6 (word).
- Wlate = [60, 0, 0, 0]; Wpart = [60, 0, 0, 0]; Wany = [380, 10, 30, 0] (sum 420); s = [0.9048, 0.0238, 0.0714, 0];
  imputed airtime words per class = 600 s_k = [542.86, 14.29, 42.86, 0]; N1_hat = [260/542.86 = 0.479, 10/14.29 =
  0.700, 30/42.86 = 0.700]; bias b_ACELP = 260/300 - 60/60 = -0.133 -> unreliable (the toy's partial groups are all ACELP).

4.8 Dec-4 dry run, expected table for T12 (FEASIBILITY CHECK ON DEVELOPMENT DATA; prototype: jl1edu 22:00:59 + edo
22:07:57, 6140 kHz, tier E with K2 receipt-linear map, no csv; arrival tier counts A2 only; 552 complete groups keyed in
57 to 63 s). All six windows are labelled speech (transform shares 0.025, 0.039, 0.071, 0.000, 0.000, 0.000; HQ words per window
100, 160, 361, 1, 0, 0); there is no programme.
| window (UTC) | S1 | S2 | S3 | S4 | S5 | S6 | S7 | N1 | N2 | N3 (group) |
|---|---|---|---|---|---|---|---|---|---|---|
| 22:00 | 65 | 6 | 0 | 0 | 26 | 105 | 48 | 71/250 | 65/71 | 0/65 |
| 22:05 | 72 | 13 | 0 | 0 | 45 | 120 | 0 | 85/250 | 72/85 | 0/72 |
| 22:10 | 75 | 7 | 0 | 0 | 71 | 97 | 0 | 82/250 | 75/82 | 0/75 |
| 22:15 | 112 | 9 | 0 | 0 | 62 | 67 | 0 | 121/250 | 112/121 | 0/112 |
| 22:20 | 131 | 10 | 0 | 0 | 47 | 62 | 0 | 141/250 | 131/141 | 0/131 |
| 22:25 | 51 | 1 | 0 | 0 | 15 | 79 | 104 | 52/250 | 51/52 | 0/51 |
| total | 506 | 46 | 0 | 0 | 266 | 530 | 152 | 552/1500 | 506/552 | 0/506 |
Words (all six windows; classes [ACELP, HQ, TCX20, other]): Wrx = [32376, 622, 122, 0] (sum 33120 = 60 x 552); Wkeyed =
[29691, 547, 122, 0] (sum 30360 = 60 x 506); R0 = [7423, 136, 31, 0] (sum 7590 = 15 x 506); R1 = [7424, 134, 32, 0]; E3 = 32;
committed = 0. N2_ACELP = 29691/32376 = 0.9171, N2_HQ = 547/622 = 0.8794, N2_TCX20 = 122/122. N1_unit = 2029/4500 = 0.451
(2029 merged units, 818 groups with data). Window 22:00 has 48 unrecorded groups (the jl cell starts 22:01:00, the edo cell 22:07:59) and window 22:25 has 104
(the edo cell ends 22:27:59, the jl cell ended 22:21:00; covered(c) loses the groups whose arrival lies past the
cell end less 0.8 s).
The per-window word tables are in section 6 of EVIDENCE.txt (session scratch, 8.3). These are the numbers the stage-2 implementation must
reproduce exactly; they are not results about the registered night (speech, 6140 kHz, 30 minutes, two cells).

## 5. Gate drift log (reported, not gating)

5.1 What is logged. The protocol (section 7) asks that the registered capture "log accept rate and the margin
histogram" to confirm the frozen gate holds on a fresh day and format. The log is a by-product of the replay: for every
group that was complete_in (S1 and S2 together = the groups the gate was run on), per frequency:
- accept rate = accepted / complete_in;
- histogram of margin_bytes0_11 (the quantity the gate thresholds at 5.0) and of margin_all8 (all eight columns, the
  quantity protocol section 7 requires wherever role-1 bytes are used), 14 bins each;
- counts: complete_in, accepted, audit failures (choice = -1), margin failures (choice >= 0, margin < 5.0), idle
  provenance, groups with prev context.
Base rows are the 300 s analysis windows (so any aggregate is an exact sum); flags are evaluated on DRIFT WINDOWS =
UTC clock hours [h*3600 s, (h+1)*3600 s) wholly inside the block span (a 6 h block aligned to hours has 6 per frequency;
partial hours are edge rows, shown, never flagged), and on the whole block per frequency.
The log measures behaviour of the gate, not correctness of keys: the registered capture has no key truth, and the wrong-accept bound
stays the sealed-TEST bound of protocol section 7 (0 errors in 1,782 labelled of 2,272 accepted, one-sided 95 percent
bound about 0.17 percent), which this log neither re-measures nor extends.

5.2 Fixed bins. Inner edges E = [1, 2, 3, 4, 5, 7.5, 10, 15, 20, 30, 40, 50, 60]; bin index = np.searchsorted(E, value,
side='right') in 0..13 (so a value exactly on an edge goes to the bin above it, bin 0 is everything below 1 including
negative values, bin 13 is >= 60). 5.0, the gate threshold, is an edge: bins 0-4 are the rejected margins, bins 5-13
the accepted ones (apart from audit failures).

5.3 DEV reference values (FEASIBILITY CHECK ON DEVELOPMENT DATA; fixed here as constants; not updated after the capture).
| quantity | batch reference, 5 Dec-4 cells, 757 complete groups | causal dry run, 552 complete_in groups (pair jl 22:00:59 + edo 22:07:57) |
|---|---|---|
| accept rate | 693/757 = 0.9155 | 506/552 = 0.9167 |
| hist margin_bytes0_11 | 28, 11, 8, 5, 12, 30, 30, 118, 107, 96, 46, 185, 79, 2 | 19, 8, 8, 2, 9, 24, 19, 88, 75, 69, 32, 137, 60, 2 |
| hist margin_all8 | 35, 17, 16, 6, 11, 44, 55, 177, 206, 123, 60, 7, 0, 0 | 21, 10, 12, 4, 10, 35, 39, 148, 140, 93, 34, 6, 0, 0 |
| share(margin_all8 >= 20) | 190/757 = 0.2510 | 133/552 = 0.2409 |
Per-cell accepted/complete (batch): 225/249, 318/341, 78/86, 54/59, 18/22 (the cell order of 3.5). Provenance of all 757
groups is 'text' (no idle). Registered-run constants: P_REF_ACCEPT = 0.90, P_REF_SHARE20 = 0.25 (the rounded DEV values),
REF_HIST5 = the causal dry-run margin_bytes0_11 histogram above (the procedure that will run), q_i = (REF_HIST5_i + 0.5) /
(552 + 7).

5.4 Flag rule (pre-registered; evaluated per drift window and per whole block, per frequency; n = complete_in groups
in the row; N_MIN = 100, below it the row is "insufficient" and nothing is evaluated):
- F1 accept rate: x = accepted. Two-sided exact binomial test of x ~ Bin(n, P_REF_ACCEPT) (scipy.stats.binomtest, method
  'exact'): flag if p < 0.001 AND |x/n - 0.90| >= 0.05. The direction (low/high) is recorded. A row with n >= 100 and
  x = 0 always flags F1.
- F2 strong-margin share: x = #(margin_all8 >= 20); same test against 0.25, same two conditions.
- F3 margin shape: Pearson chi-square of the 14-bin margin_bytes0_11 histogram against n * q; bins are pooled from the
  top, a bin with expected count < 5 merging into its lower neighbour, until all expected counts are >= 5 (or one bin is
  left); df = bins after pooling - 1; flag if the survival function of chi2 (scipy.stats.chi2.sf) is < 0.001.
A flag is a line in report.json (window, frequency, statistic, p, direction). It changes no status, no number and no
window set; a flagged window is analysed like any other. Reading of a flag, written now: F1/F2 = the gate accepts
markedly more or fewer groups than on Dec-4 (propagation, model-text mismatch, a format change); F3 = the margin
distribution moved without the accept rate moving. None of them says a wrong key was accepted.
FEASIBILITY CHECK ON DEVELOPMENT DATA (false flags and power): applied to the two Dec-4 batch cells with n >= 100 the rule
flags nothing (edo 22:07: accept 318/341, p = 0.047; share 93/341, p = 0.35; F3 X2 = 5.13, df = 11, p = 0.93; jl 22:00:
225/249, p = 1.0; share 63/249, p = 0.94; F3 X2 = 2.88, df = 10, p = 0.98), nor the two dry-run windows with n >= 100
(22:15 112/121, 22:20 131/141) nor the pooled dry run. Power of F1 (analytic, exact binomial): with n = 100 it flags an
accept rate of 0.78 or lower, n = 300 0.837 or lower, n = 600 and n = 1500 0.85 or lower (the 0.05 floor is what binds
beyond n = 600). A rule that has not fired on any development data has not been shown to detect anything in practice.

5.5 Gate-health companions in the same file: share of complete_in groups whose accepted key came from candidate 0
versus an alternative (choice histogram 0..6, -1), and the fraction with prev context. They are descriptive.

## 6. Outputs, determinism, runtime, tests

6.1 Driver and modules (names are the plan for stage 2; the outputs below are the contract). Under
examples/dec05/m1-capture/: analyze_block.py (driver), clockmap.py (1.5), arrival.py (2), replay.py (3), coverage.py (4),
drift.py (5), tests/. Invocation:
`work/venv311/bin/python examples/dec05/m1-capture/analyze_block.py --block BLOCKDIR --out OUT --span B0 B1 [--freqs 6140,3205] [--jobs 2]`
(B0, B1 as YYYY-MM-DDTHH:MM:SSZ), and the same with `--dry-run-dec4` for 6.9. Only `nice -n 10`, at most 2 heavy processes.

6.2 Output tree (OUT/):
| file | content |
|---|---|
| block.json | span, cell list (stem, site, kHz, receipt sha256, iq_pcm_sha256, csv sha256, V1-V4 results, tier K1/K2/K3), pins (6.5), spec sha256. Written before any decoding. |
| cells/<stem>/rx/, timing/ | cold pass and timing pass products (1.3); timing/timing.json |
| cells/<stem>/cell.json | Kd_cell and its source (own / sibling / block / prior), n units by arrival tier A1/A2/A3, n_outlier, n_multi_record, tick-minus-record offsets with unit counts, span ns, breaks |
| labels_<kHz>.json | per window the mode_mix row (start_epoch, words, acelp, hq, tcx20, other, transform_share, label), programmes, thresholds, edge flag |
| groups_<kHz>.csv | one row per counter on air (all 250 per window incl. edge windows) |
| keys_<kHz>.npz | counters, ks (N,16), accepted, margin5, margin8, choice, t_complete_ns, prev_used |
| coverage_<kHz>.json | the rows of section 4 |
| drift_<kHz>.json | the rows and flags of section 5 |
| report.json | summary, checks C1-C12, per-frequency totals, arrival tier counts, pins, numpy/scipy versions, sha256 of every output above (no timestamps, no host) |
| runtime.json | wall times, host info, per-group latency percentiles (the only non-deterministic output) |
groups_<kHz>.csv columns, in order: counter, window_ms (window start, ms), edge (0/1), status (S1..S7), held (0-7, bit p =
phase p), admitted (0-7, merged_in phases), copies (three integers a:b:c copies of phases 0/1/2), t_ref_ns, t_complete_ns
(empty when not complete_in), first_rx (jl1edu/edo/empty), prev_used (0/1), prov (text/idle/empty), margin5, margin8,
choice, accepted (0/1, in-time only), late_accepted (0/1/empty), covered (0/1), tiers (a string over the three phases, A1/A2/A3 or '-').
Floats use Python repr; integers are exact; no thousands separators; LF line ends; rows sorted by counter.
coverage_<kHz>.json (keys sorted, indent 1, ASCII): top level {frequency_khz, span, windows: [row], label_classes: {label:
row}, music: row, programmes: [row + {start_utc, minutes, label, hq_share_of_transform}], total: row, spec_sha256}. A row is
{windows, airtime_groups, S: {S1..S7: int}, N1: {num, den, value, ci95}, N1_rec, N1_unit, N1_late, N1_site: {jl1edu:
{num, den}, edo: {num, den}}, N2: {num, den, value, ci95}, N3: {group: {num: 0, den: S1}, word: {num: 0, den: E3},
committer: "off"}, words: {Wrx: [4], Wkeyed: [4], R0: [4], R1: [4], E3: int, Wlate: [4], Wpart: [4], Wany: [4]}, N2_words:
[{class, num, den, value}], N1_hat: [{class, value, imputed: true, bias, reliable}]} with class order [ACELP, HQ, TCX20,
other]; value is null when den is 0. A window row additionally carries label, edge, start_utc and the in-time counts.
drift_<kHz>.json: {bins: E, ref: {...}, windows: [{start_utc, edge, n, accepted, rate, hist5: [14], hist8: [14], share20,
audit_fail, margin_fail, idle, prev_used, choice_hist: [8]}], drift_windows: [... + flags], block: {...}, flags: [{window,
rule, statistic, p, direction}]}.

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
one process, about 19 min with --jobs 2. Replay: about 0.10 to 0.11 s per keyed group (57 to 63 s per 552 groups, including
audits); a frequency has 18,000 groups on air in 6 h, of which up to 70 percent complete in an optimistic night (the Dec-4
pair had 37 percent of airtime complete in its two-site window) -> at most 12,600 groups x 0.11 s = 23 min per frequency;
two frequencies as two processes about 23 min, one process about 46 min. The batch comparison C9 (first block only) adds
about 125 s per 552 groups (measured on the merged pair) -> up to about 48 min per frequency. Scoring and drift: seconds.
Budget fixed: <= 90 min wall for the block with --jobs 2 plus C9 run separately; if the run passes 3 h wall it is stopped and
the overrun reported. Disk: about 15 MB per cell of rx products + 3 MB msc.bin, strace.log (10.7 MB) deleted after
parsing -> about 1.3 GB for 72 cells. Memory not measured; the transports are tens of MB.

6.5 Pins (sha256, verified 2026-12-05 on the working tree at HEAD f30b491; the driver recomputes them at start and
refuses to run on a mismatch unless the freeze commit changed them):
| file | sha256 |
|---|---|
| scripts/group_text_keys.py | 104c501358cec749abf3ff2b2a585662363a4648915e9846360def97146e7b6e |
| scripts/group_key_audit.py | 595ec3b2c2965a975f1bb3e0a1ea10c1504ab3dd9dcdb22672aafd328918c2f6 |
| scripts/group_store.py | 43d2658100adfe4e7a715f9b4253d497ffea2796f53cf16fd9625aa6f8dade55 |
| scripts/keyed_listen.py | 6572edd3eabed863379211e28a82b24bf550a7f40e6efd6e665360a22e60d6a7 |
| scripts/receive_drm_iq.py | e810ccc1a4f8261e4454611f997d8cb63dc338887841c8cca0f88c649d7301f0 |
| scripts/record_ubersdr_iq.py | fb2c2a542b6be2de5bd3fa054202a7ab394ef58220a0828d4230462903f9091d |
| models/kcbs-text-keys-v1.npz | a8bce147e6e51d7f3a2000868b2d01f0604cea92efeb19e109d4f4f1d28f8321 |
| examples/dec05/m1-capture/mode_mix.py | 40c17714d6cf492e9ce2204812c6d1de4800692524570cb8e745c19e5adf83a3 |
| build/dream-src/dream | 48a9ab710c30291c214a93d5efc33c8d80e43e58396da3deac6549f2d37ce631 |
| build/apply_kcbs_patch.py | 2870790c4a6ec122a480c290c6e381c734f71ac480d76ab2335f128a94a8bdd9 |
| work/evs_traced/EVS_dec_traced (the TRACED audit decoder) | 7d3027dbee47b36ac668b0adadbdf449086929be3055db3a0461df1b06f834ce |
| work/evs_gcc_independent/EVS_dec (rendering only, not used by this analysis) | 3e81f98289a5083dbacb93ffb23524519974d5a68083f31d0d823c05ede60872 |
ACCEPT_MARGIN = 5.0 and NUNITS = 8 are asserted from the imported module. Python work/venv311/bin/python, numpy 1.26.4,
scipy 1.13.1. The binaries (Dream, EVS) are build products; their hashes are pinned because a rebuilt Dream with a
different read pattern would change E (the C5 spot check would catch it).

6.6 Runtime failure modes written down: a cell whose cold pass fails -> cell reported `no_transport`, its time is S7 unless
the other site covers it; a cell whose wav is shorter than the receipt says -> `truncated` (1.2); a failed strace pass ->
tier A3 for that cell; none of these stops the block. A pin mismatch, a causality assertion, a conflict between
the status partition and 250 counters per window, or an output that cannot be written stops the run.

6.7 What the driver never does: write inside BLOCKDIR; modify any pinned file; call the network; re-run a stage with
different parameters after seeing a number (re-runs are allowed only to reproduce, and the rerun must hash-match).

6.8 Test plan (synthetic unit tests, no network, no registered data; every test also runs in the stage-2 CI target
`work/venv311/bin/python -m pytest examples/dec05/m1-capture/tests`):
| id | what | pass |
|---|---|---|
| T1 | clock map on synthetic csv: linear level + 10 us noise; a 5 ms step at the middle; 6e11 ns x 2.9e7 samples (overflow regression); missing first rows | K1 error < 50 us on both sides of the step, the break found at the step, K2 on the unbroken file equals the float-slope map to 1 us, no int64 overflow |
| T2 | strace parser on synthetic lines: read/pread64/lseek mix, partial reads, 732-byte writes to the dump path, writes to other files | E equals the constructed truth; non-732 writes ignored |
| T3 | counter clock and windows: T(c) in integer ms for c = 44000000, 44406093; counters with T(c) mod 300000 = 432 and 299232; 250 per window; window of a counter equals the float rule | exact |
| T4 | admission boundary: arrival = cutoff admitted, cutoff + 1 ns late; phase-2 held by only the slower receiver; second receiver completing a group earlier | statuses as written in 3.3 |
| T5 | merge: first copy wins inside a source; cross-source conflict drops the unit; mixed-receiver phases; complete_any set equals GroupStore.from_transports on random transports | exact set equality |
| T6 | context rule: c-1 absent / partial / complete_in-ready / complete_in-not-ready (S1_MS boundary) / complete but unkeyed | prev_unit is None / None / hint / None / hint; assert_causal fires on a planted violation |
| T7 | isolated audit with a stub role0_flags: first f == 0 wins, early exit (later candidates never called), none passes -> choice -1 and ks = cands[0], idle provenance bypasses the margin | exact calls recorded |
| T8 | taxonomy: random synthetic groups and coverage spans | statuses partition 250 counters per window; S6/S7 follow covered(c); late groups S3/S4 only when complete_any and not complete_in |
| T9 | word accounting: the toy of 4.7 and random groups | every number of 4.7 to the digit; identities of 4.3 |
| T10 | drift: values on every bin edge; F1/F2 on synthetic counts at the power points of 5.4; F3 pooling; insufficient rows | as 5.2 and 5.4 |
| T11 | determinism: the whole driver on a small synthetic block twice (and with --jobs 1 and 2) | identical sha256 of every output except runtime.json |
| T12 | end-to-end Dec-4 dry run (6.9) | exact equality with 4.8, 2.9 and the numbers in 3.10 |
| T13 | programme parity: coverage rows computed with mode_mix.programmes() equal an independent call on the same rows; label of a window with no units | equal |
| T14 | fallbacks: remove the csv (K2), remove E (A3 with own-cell Kd), and A3 with KD_PRIOR_S on a Dec-4 cell | every group status equal across the three on the dry run (the in-time set is flat to 3.75 s, 2.8); arrival differences within 0.1 s |

6.9 End-to-end Dec-4 dry run (T12). Inputs: transports work/reflabel/keyed/jl1edu-6140-20261204T220059Z/rx and
work/reflabel/keyed/edo-6140-20261204T220757Z/rx (the cold pass reproduces them byte for byte, 6.4, so using them
saves 15 s per cell), receipts work/dec04-pack/iq-receipts/<cell>.wav.json, IQ wavs work/streams/probe-2000/iq/<cell>.wav
(for the timing pass; no timing csv exists for Dec-4, so K2 and tier A2), span [2026-12-04T22:00:00Z, 2026-12-04T22:30:00Z).
Expected (exact): the statuses and words of 4.8; Kd_cell medians 3.691 and 3.718 s to 1 ms; the arrivals of 2.9 to
the nanosecond; 506 accepted of 552 complete_in; 136 groups without prev context; no late group; the accepted
set equal to the merged batch run (506 = 506) with 1 key difference in ks[0..10] and 2 in role-1 bytes only; and, replaying
the five Dec-4 cells separately, the 693/693 accept totals with the 2 flips of 3.10. The dry run is the acceptance bar
for stage 2; it is development data and enters no registered number.

## 7. What only the first registered block can check

Each check below is written now, with its threshold, because each depends on something the development data cannot show:
3205 kHz (never decoded from a Japanese site: the one scout at 18:00 UTC had no lock), real music, receiver clock
breaks, late units, multi-segment locks, the real loss rate. Results go into report.json as PASS, FAIL or INFO. Unless a
line says otherwise a FAIL is reported and changes no number. All are evaluated per frequency (and per cell where stated).
The Dec-4 and scout values quoted in brackets in the table are feasibility checks on development data, not expectations
the registered night is required to meet.
| id | exact check | threshold | consequence of FAIL (fixed now) |
|---|---|---|---|
| C1 counter clock holds | for every cell with >= 50 E-placed units: Kd_cell = median of K(u); spread = 1.4826 x median absolute deviation of K(u) about Kd_cell | abs(Kd_cell - 3.72) <= 0.40 s and spread <= 0.10 s (Dec-4: 3.690 to 3.741 s, 0.022 s) | that frequency's coverage and drift files carry valid = false and its rows are not aggregated; the report states the offending cells; resuming needs a numbered amendment (a station-time constant for 3205, for example); no silent change of T_REF |
| C2 D is non-binding | late share = (S3 + S4) / (S1 + S2 + S3 + S4) | <= 0.01 | INFO: the driver prints, for D in {3, 4, 5} s with LAMBDA = 0.5 s, the S1/S2/S3/S4 counts, so the reader sees what D = 4 s costs; D itself is frozen |
| C3 inter-site lag | per pair of overlapping cells (same band, two sites): median over the shared units of t_a(jl1edu) - t_a(edo) | abs(median) <= 0.5 s (Dec-4: -0.0275 s); above 1.5 s is flagged because D can then bind | INFO |
| C4 record structure | units with more than one record in provenance; distinct tick-minus-record offsets per cell with their unit counts; number of arrival outliers | 0 multi-record units, 1 offset per cell, outliers <= 0.5 percent of units (Dec-4: 0, 1, 0) | INFO; with multi-record units the driver also reports the in-time flips of the largest-index variant (2.1) |
| C5 timing pass integrity | all cells: sha256(timing/msc.bin) = sha256(rx/rf/msc.bin); E non-decreasing; len(E) = size(msc.bin) / 732; spot check on the first cell of each site (6140 kHz), records r = 100 and r = floor(n/2): Dream on the first E[r] - 640 pairs of the wav gives exactly r records and on the first E[r] pairs exactly r + 1 | all exact | a hash mismatch voids E for that cell (A3); a failed spot check voids E for EVERY cell of the block (A3 block-wide) and is reported |
| C6 clock tiers agree | per cell with a valid csv: max over its units of abs(t_a(K1) - t_a(K2)); number of breaks; tier counts | <= 1 ms (scout cells: 30 us) | INFO; cells with breaks are listed and use K1 |
| C7 gate drift | the F1-F3 evaluation of 5.4 on the block's drift windows and the whole block; plus the pooled accept rate with a 99.9 percent Clopper-Pearson interval against 0.90 | report only | INFO; flags are listed; nothing is excluded |
| C8 conflicts and implausible counters | conflicting units dropped (GroupStore), late conflicts, implausible counters | 0 | INFO, listed by counter |
| C9 causal against batch | run the unmodified frozen solve_and_audit (keyed_listen.py path) on the frequency's GroupStore-merged transport, compare accept sets and keys with the replay | accept-set differences <= 1.0 percent of complete groups and ks[0..10] differences <= 0.5 percent of both-accepted (Dec-4: 0.26 and 0.14 percent) | INFO, both sets of numbers are reported side by side |
| C10 latency and runtime | p99 over groups of wall seconds for pass-2 plus isolated audit; total wall | p99 <= 0.5 s (= LAMBDA); total <= 90 min with --jobs 2 | INFO; LAMBDA is not changed |
| C11 class-mix bias | b_k of 4.6 for every class with Wrx >= 500 words | abs(b_k) <= 0.05 | N1_hat_k is marked unreliable in the output, nothing else |
| C12 labels and selection | counts of windows by label, programmes found per label, recorded minutes; checks the plan section 3 requirements that a block can meet (programme count, label families, HQ share per programme and frequency) | reported | INFO; the final M1 evaluation applies the requirements over all blocks, never per block |
Order: C5, C1, C6, C4, C3 run first (they use no coverage number and need only the cold and timing passes, so they
could be run the same night, see open question OQ8); C2, C7-C9, C11, C12 need the replay; C9 and C10 are run once per block.
Only C1 (valid = false) and C5 (tier fall-back) change anything the report computes, and both rules are above.

## 8. Decisions, open questions, feasibility results, what is unverified

8.1 Decisions fixed here (each is where it would otherwise be made after seeing data):
1. Arrival = E-based (strace of the same Dream, validated by msc identity and a prefix spot check) mapped by the clock
   map; fall back to the counter-clock model with a data-derived Kd (own cell, sibling cells, block, then 3.72 s); an
   E-based arrival more than 0.25 s from the model is re-placed on the model (2.5).
2. Clock map K1 (csv, 1 ms break, 4 s anchors, 2 s medians) over K2 (receipt-linear) over K3; integer ns arithmetic.
3. Admission cutoff = t_ref + 3500 ms (D 4000, LAMBDA 500); t_ref = earliest phase-2 copy over all receivers; ties by
   receiver order jl1edu, edo.
4. Merge = GroupStore rule applied to admitted copies; one source per cell; conflicts dropped and counted.
5. Keying = pass-2 with prev_unit only from complete_in c-1 (pass-1, no chain, ready S1 = 150 ms earlier), no next_unit.
6. Audit = isolated per candidate, rank order, early exit; accept = frozen rule; ks = chosen candidate.
7. Statuses S1-S7, covered(c) with 0.8 s margins, late layer reported only.
8. Windows = mode_mix 300 s, edge windows excluded from aggregates, programmes by mode_mix.programmes() from clear
   mode bytes before the replay runs; per frequency, sites merged.
9. The three numbers: N1 by programme class and programme over airtime groups (exact); N2 group and per word class;
   N3 = 0 over S1 groups / E3 words with the committer off; per-word-class N1 only as labelled imputed N1_hat.
10. Drift: bins, DEV references, P_REF 0.90 / 0.25, alpha 0.001, floor 0.05, N_MIN 100, hourly drift windows, F1-F3.
11. Outputs, determinism, pins, runtime budget, tests T1-T14 and checks C1-C12 with thresholds.

8.2 Open questions (owner / Mythos), each with recommendation and cost:
OQ1 Context rule for the solver (3.5). Recommend R_complete (hint only from complete_in previous groups). Alternative: the
batch's own rule (hint from any previous group whose phase 2 is held, pass-1 on its present mask), which reproduces the
batch margin in 727 instead of 703 of 757 groups with no accept change on Dec-4. Cost of switching: one rerun of the dry
run (about 1 min) and a shift of the margin histograms; no accept-set change expected.
OQ2 Isolated, history-free audit (3.6) versus the frozen batch harness (decoder history across groups). Recommend isolated: it is what
protocol section 7 states (history-free). Cost: 1 of 757 Dec-4 groups differs from every earlier batch number; C9
reports both on the first block. Mythos or the owner may want to confirm that the batch history effect is a harness
artefact and not intended.
OQ3 Headline denominator of N1: airtime (recommended, protocol wording "as a fraction of the time") versus recorded
airtime. Cost: none, both are printed (N1 and N1_rec); only the headline choice is at stake. Dec-4 pair: 552/1500 = 0.368
versus 552/1348 = 0.410.
OQ4 Meaning of "class" in the three numbers. Recommend window label class and programme for N1 (exact), word class for N2/N3,
and per-word-class N1 only as imputed N1_hat. If Mythos wants a measured per-word-class N1 it does not exist without
imputation (4.6); the alternative is to drop N1_hat. Cost: none in work; N1_hat adds a number that needs the C11 caveat.
OQ5 LAMBDA = 500 ms fixed versus measured latency per group. Recommend fixed (determinism). Cost: a group completing
between t_ref + 3.5 s and t_ref + 4 s counts as late although the solver may have finished in time (none on Dec-4:
all 279 complete groups of the overlap completed within 1.0 s of t_ref, 2.8).
OQ6 Late layer: reported as S3/S4 beside, outside N1-N3 (recommend, protocol section 0), versus folded into N2 as "keyed
late". Cost: none.
OQ7 Drift thresholds (5.4): alpha 0.001, effect floor 0.05, N_MIN 100, hourly windows, F3 reference = the causal dry run.
Recommend as written; they are not gates. Cost of being wrong: noise lines or a missed shift, no effect on any number.
OQ8 Early clock check. The plan (section 9) forbids decoding a registered block before the analysis pieces are
committed. C1, C3, C4, C5, C6 need only Dream's cold and timing passes and print clock statistics, no label, key or
coverage number. Recommend the owner allow exactly these checks on night 1 cells once this spec is frozen, so a 3205 kHz
clock surprise is known before night 2. Cost: a narrow reading of the "no decoding before the pieces are committed"
rule; if refused, a problem found only at analysis time costs at most re-analysis of night 1 (recording is unaffected,
analysis re-runs from the wavs in about 45 min).
OQ9 Edge windows excluded from aggregates (1.4). Alternative: include them with their in-span counters as denominator.
Recommend excluded; cost at most 2 of 72 windows per frequency (2.8 percent of airtime) missing from the aggregate rows
(they stay in the per-window table).
OQ10 If C1 fails on 3205 kHz (a different station-time offset), the amendment form: a per-frequency T_REF constant
estimated from the first block's own Kd medians. Needs an owner/Mythos decision at that time; this spec only stops the
silent path.

8.3 Feasibility results (all FEASIBILITY CHECK ON DEVELOPMENT DATA; prototypes are throwaway scripts in the session
scratch directory /tmp/claude-0/s/620788846405/scratchpad/analysis-spec/proto/; commands and output excerpts are in
EVIDENCE.txt next to them; stage 2 re-derives them from this spec):
1. Timing pass: timing_pass.sh + emit_positions.py; 5 Dec-4 cells; strace msc.bin identical to the cold pass; E identical
   across two separate runs; 16.0 s per 1200 s cell (14.0 s plain); parse 0.2 s; prefix check exact at record 100.
2. Kd per cell: kd_analysis.py (2.4); mean 3.7162 s, cell std 0.0209 s, range 3.690..3.741 s; within-cell std 0.022 s.
3. In-time sensitivity: intime_sweep.py (2.8): flat to |delta| = 3.75 s; D x LAMBDA sweep unchanged; sites 28 ms apart.
4. Causal variants vs batch: causal_keys.py (3.5, 3.10): 757 groups, 2 accept flips (0.26 percent), 1 audit-history key,
   2 role-1-only key differences; margins equal in 703 (R_complete), 727 (batch prev rule), 757 (full batch context).
5. Audit isolation: audit_history.py (3.6): on the two largest cells (590 complete groups) the batch decoder call and the
   per-group call differ in 1 group; per-group and per-candidate calls always agree; over all five cells the only
   ks[0..10] difference between replay and batch is that group.
6. Dry-run replay: replay_proto.py / replay_proto2.py (4.8): 552 complete groups keyed in 57 to 63 s; table of 4.8;
   merged batch comparison (batch_merged.py): 506 = 506, identical accept sets.
7. Clock csv shape: csv_check.py (1.5): 12 scout csvs, steps <= 30 us, no break, linear map within 30 us of the csv.
8. Solver latency: time_solve.py: 0.0645 s per solve_group; replay average 0.10 to 0.11 s per keyed group.
9. Cold pass: 15.1 s per cell, byte-identical outputs (6.4).
10. Drift rule: drift_rule.py (5.4): no false flag on 2 batch cells with n >= 100, 2 dry-run windows and the pooled dry
    run; analytic power points.
11. Window arithmetic: 250 distinct T(c) mod 300 s values from 432 ms to 299232 ms; for every dry-run window the integer-ms
    window of each of its 250 counters equals the window start mode_mix assigned with float arithmetic (asserted in
    replay_proto.py).
12. Pins: sha256 of the files in 6.5, working tree at HEAD f30b491.

8.4 Unverified (said plainly, so nothing here is read as shown):
- There is no registered data. Every number above is development data (Dec-4 speech on 6140 kHz, 30 minutes, two
  cells; scout cells that did not lock).
- Arrival tier A1 (E-based arrival through a csv map) has never run end to end on real data: Dec-4 had no csv (tier A2 only),
  the Dec-5 scout cells had no lock (no E). Clock breaks have never been seen in any csv (12 of 12 clean); the break logic is
  tested synthetically only.
- 3205 kHz has no decoded data from either site; whether its counters follow the 6140 counter clock, and its Kd, are open (C1).
- The late layer (S3, S4) has never been exercised by data (0 late groups on Dec-4); multi-record units and multi-segment
  locks have not been seen (5 cells).
- The strace parse assumes Dream reads the wav sequentially in 2560-byte reads and that a record is written after the
  read that completes it; the live receiver's processing latency is not measured. C5's spot check tests the first assumption
  exactly on two records per site, not on every record.
- Runtime for a full block is extrapolated from one cell and a 552-group replay; the real fraction of complete groups is unknown.
- Music: the Dec-4 windows are all speech (HQ 622 and TCX20 122 words in the dry run). The label classes, programme rows,
  N1_hat and its bias check, the TCX20 eligible count E3 and the drift references have never seen real music; the drift
  reference comes from speech-dominated 6140 kHz audio.
- The drift rule has not fired on any data; its power is analytic only.
- The recorded-span margins (0.8 s) and the 20-unit minimum for Kd come from the prototype and are not independently validated.
- The 136 of 552 groups without previous context depend on the loss rate; the share on a real night may differ.
- mode_mix.windows() produces no row for a window without units; the driver must generate them (specified, T13, not run).
- The spec is a description; the stage-2 implementation does not exist, so no test above has been run against it.
