<!-- SPDX-License-Identifier: GPL-3.0-only -->
# KCBS-2 L1 core: behavioural specification

*Clean-room, derived from the black-box evidence listed in section 10 and from the public documents named in
`PROVENANCE.md`. Written in the implementer's own words. Nothing in this file or in `core/` was copied or
paraphrased from the source of any in-tree salvage or assembly script.*

**How to read the evidence labels.** Rules marked **[documented]** are stated in the repository's public
prose (README, `docs/upstream-hosts-2026-12-05.md`, the `--help` text of `scripts/salvage_msc_packets.py`).
Rules marked **[observed behaviour]** are known *only* because the original tool, run as a black box,
produced that output on an input constructed for the purpose. Every rule carries an evidence number (E1,
E2, ...) pointing into section 10, which gives the oracle command, the input construction or hash, and the
observation. "The oracle" means `python3 scripts/salvage_msc_packets.py FILES --transport-only
--save-packets --out DIR`, whose command line is public, and "the core" means this implementation.

## 1. Scope

What is specified: reading length-prefixed MSC dumps; CRC and validity of packets, records and data units;
assigning each record of one source to a (counter, phase) coordinate; pooling CRC-good packets by
(counter, phase, packet); detecting conflicting copies; assembling and checking data units; merging sources;
group completeness; extracting the 60 EVS words of a group; the binary transport the CLI writes.

What is not: text-record grammar, carousel key recovery, EVS rendering, G.192 writing. The core never looks
at the text tail `du[698:714]` except to copy it into `groups.npz` (the oracle does the same).

## 2. Formats and constants

### 2.1 CRC-16 [documented, E1]

Polynomial `0x1021`, initial value `0xFFFF`, most significant bit first (no reflection), final XOR `0xFFFF`.
Check value: CRC of the ASCII string `123456789` is `0xD64E`. CRC values are stored big-endian.

### 2.2 Packet [documented, E1]

182 octets: `header` (1), `body` (179), `crc` (2, big-endian). The CRC covers octets 0..179 (header and
body). A packet is **good** if the stored CRC equals the computed one. Position `k` (0..3) in a record has
the **expected header** `{0x80, 0x01, 0x02, 0x43}[k]`.

### 2.3 MSC record [documented]

Four packets, 728 octets: packet `k` occupies octets `182k .. 182k+181`.

### 2.4 Data unit (DU) [documented, E1]

716 octets: the four packet bodies concatenated (`du[179k .. 179k+178]` is body `k`). `du[714:716]` holds the
DU CRC (big-endian) over `du[0:714]`. `phase = du[1] >> 4` (packet 0, body octet 1). In a phase-0 unit
`du[664:668]` is the big-endian group counter; it lies in packet 3 at body octets 127..130. The counter bytes
of phase 1 and 2 units carry no meaning and are ignored (E14). Three units with phases 0, 1, 2 and one
counter make a **group** (1.2 s).

### 2.5 Dump container [documented, E2]

A dump file is a sequence of records, each a little-endian u32 length `n` followed by `n` octets. Normally
`n = 728`. Other lengths are legal at container level (see 3).

## 3. Container reader [observed behaviour, E2, E3]

* `n = 0` or `n > 1 048 576`: error ("bad record length"), the whole run fails and nothing is output. The
  bound was found by bisection: 1 048 576 is accepted, 1 048 577 is refused. This check precedes the
  availability check, so a huge declared length with a short remainder reports "bad record length", with or
  without the truncation switch.
* Fewer than four octets left where a length is expected, or fewer than `n` octets after a valid length:
  error ("truncated record header" / "truncated record") unless the truncation switch is given. With the
  switch the rest of that file is ignored and listed (`kind` header or payload, record index, declared
  length for payload, octets present).
* A record whose length is not 728 is accepted and is **unusable** (4.2): it breaks every run that spans it
  (E7). A 1 MiB record is therefore harmless.
* An empty file is valid and contributes nothing (E2).
* An input that is not a regular file is an error: `PATH is not a regular file`, exit status 1, nothing is
  output. The oracle fails on a directory (`IsADirectoryError`, exit 1, E26) and so does the core. The oracle
  reads a device such as `/dev/null` as an empty file (E26); the core is deliberately stricter and refuses every
  non-regular input (directory, FIFO, device) before opening it, so a FIFO cannot block the run. A symbolic
  link to a regular file is followed. A read error part-way through a file is an error too (`read error in PATH`).
* Every error of this section ends the run with exit status 1 (section 8.3); no report is printed and no output
  file is left behind.
* Each input file is one **source**: runs never span two files (E15). Files are processed independently and
  their packets pooled (6.1).

## 4. Per-source assignment

A source is an ordered record sequence. Assignment depends only on a window of at most four consecutive
records; there is no other state (E8, E9: exhaustive sequences up to length 4 and long real streams agree
with a window model, E10).

### 4.1 Facts about one record

For a record of 728 octets:

* `ok[k]`: packet `k` is good.
* `hdr_anomaly`: some good packet `k` has a header other than the expected one. The header of a packet that
  fails its CRC is irrelevant (E5).
* `phase_known = ok[0]`; `phase = du[1] >> 4`. Only the values 0, 1, 2 take part in any rule; a good packet 0
  with another nibble (3, 4, 15 tested) simply never matches a rule (E6).
* `counter_known = ok[3]`; `counter = BE32(du[664:668])`, meaningful for phase 0 only.
* `all_good = ok[0] and ok[1] and ok[2] and ok[3]`; then `du_ok` is the DU CRC of the concatenated bodies.

### 4.2 Usable records [observed behaviour, E4, E5, E7]

A record is **unusable** if any of:

1. its length is not 728;
2. `hdr_anomaly`;
3. `all_good` but the DU CRC fails (an "intact record with a bad data-unit CRC").

Every other record is **usable**. A record is **intact** if it is usable and `all_good`.

*Reasons* [observed behaviour, E29]. The oracle counts rejected records by reason in its report (8.2): a
728-octet record with `hdr_anomaly` is `unexpected_packet_header` (also when its data-unit CRC is wrong as well:
the header reason takes precedence), and an `all_good` record whose DU CRC fails is `complete_du_crc`. A record
of another length breaks runs like any unusable record but is not counted under either reason. Each record counts
once, whether or not it lies in a window. The core counts them the same way.
Unusable records are ordinary members of the stream that never satisfy a rule, so they break every window
containing them. A record with a failing DU CRC is also never pooled by rule A (standalone).

### 4.3 Rule A: standalone phase 0 [documented, observed behaviour, E4, E11]

A usable record with `phase_known`, `phase == 0` and `counter_known` is assigned to `(counter, 0)`. The two
middle packets need not be good.

### 4.4 Rule B: intact 0/1/2 run [documented, E8]

Three consecutive intact records with phases 0, 1, 2 are assigned to `(c, 0)`, `(c, 1)`, `(c, 2)` where `c` is
the counter of the first. The coordinate `(c, 0)` is also remembered as a **baseline group**
(the oracle reports it as `original_complete_groups`; E12).

### 4.5 Rule C: 0/1/2/0 run [documented, observed behaviour, E8, E9]

Four consecutive usable records `r0..r3` with `phase_known` in all four, phases 0, 1, 2, 0, with
`counter_known` in `r0` and `r3` and `(counter(r3) - counter(r0)) mod 2^32 == 1`: assign `r1 -> (counter(r0), 1)`
and `r2 -> (counter(r0), 2)`. The records `r1`, `r2` may have any of their packets 1..3 bad; packet 0 is
needed to read the phase. The wrap from `0xFFFFFFFF` to `0` counts as +1 (E9a). A difference of 0, 2, 3, -1 or
-2 gives no assignment (E9). The end records are assigned by rule A.

### 4.6 What assigns nothing [observed behaviour, E4..E11]

A record whose packet 0 is bad; a phase-0 record whose packet 3 is bad; a phase-1 or phase-2 record that is
not inside a rule B or rule C window; a window whose records are not consecutive in the file (a missing or
unusable record in between); anything involving records of two different files.

### 4.7 Pooling [documented, E13]

"Assigning" a record to `(c, p)` offers every **good** packet `k` of it to the pool at `(c, p, k)` with its
179 body octets. A record may be assigned by several windows; its packets are offered once per distinct
coordinate and an identical re-offer changes nothing. `records_assigned` counts the records that were
assigned at least once (the oracle's `assigned_record_observations`, summed over files; E12).

## 5. Pool semantics

### 5.1 Assembly [documented, E13, E16]

The pool holds, per coordinate, at most one body per packet position. A coordinate with all four positions
filled is assembled into a 716-octet unit. Packets from different observations (different records, different
files) combine freely when they agree wherever they overlap (complementary packets complete a unit).

### 5.2 Conflicts [documented, observed behaviour, E17, E18]

If two **good** copies of the same `(c, p, k)` differ, the **whole coordinate** `(c, p)` is quarantined: no unit
and no packet row is produced for it, whatever else arrives, and it is listed as a conflict. Copies that are
byte-identical are one copy. A damaged packet never conflicts with anything. The decision is order
independent (a set property).

### 5.3 Reassembly failure [documented, observed behaviour, E19]

A non-quarantined coordinate with four pooled packets whose assembled unit fails the DU CRC produces no unit
and no packet row; it is counted as a reassembly failure. (This can only happen when the packets came from
different observations; an intact single record has already been checked by 4.2.)

### 5.4 Outputs

* **Units**: assembled, DU CRC good. Sorted by `(counter, phase)`.
* **Packet rows**: every non-quarantined coordinate with at least one good packet, except a four-packet
  coordinate that failed reassembly. Packets that were never received are zero. Sorted by `(counter, phase)`.
  The oracle's `packets.npz` uses `tick = 3 * counter + phase` as an int64 and a `packet_ok` mask (E20).
* **Complete groups**: counters that have units in all three phases (`groups.npz`: `counters`, `du (G,3,716)`,
  `tails (G,3,16) = du[698:714]`; E20). Under `--transport-only` the oracle writes four more members into the
  same file, in this order after `tails` (E25): `candidate_ks` uint8 `(G,16)`, `candidate_mask` bool `(G,16)`,
  `fill_offset` int16 `(G,)`, `verified` bool `(G,16)`. They are placeholders there: `candidate_ks` all zero,
  `candidate_mask` all false, `fill_offset` all `-1`, `verified` all false (observed on every oracle run of E30;
  for an empty run the shapes are `(0,16)`, `(0,16)`, `(0,)`, `(0,16)`). The core does not search for text keys
  and has nothing to put there, so `core/transport_to_npz.py` writes exactly these placeholders: its
  `groups.npz` equals the oracle's byte for byte (the zip members carry the fixed date 1980-01-01, so whole files
  are comparable; E25, E30). A consumer that expects the members does not need the oracle's text stage to get them.
* **Counters** (E12): `crc_good_data_units` = units; `salvaged_complete_groups` = complete groups;
  `original_complete_groups` = baseline groups (rule B hits, counted once per counter);
  `extra_groups` = complete groups that are not baseline groups; `missing_baseline_groups` = baseline counters
  that are not complete at the end (for example because a conflict removed a unit);
  `conflicting_data_units` = quarantined `[counter, phase]` pairs; `reassembly_crc_failures` (5.3).
  These definitions are those of the default pooled mode. Section 6.2 gives, key by key, what every counter
  means in `--unit-merge` mode.

## 6. Several sources

### 6.1 Packet-level pooling (the oracle's rule; the core's default) [documented, E13, E21]

Every file is salvaged independently (4.x) and all packets are offered to one pool (5.x). This also yields
units that no single file could assemble (E16: five Dec-4 receivers give 2545 units pooled against 2540 when
units are merged afterwards).

### 6.2 Unit-level merge (the rule of `scripts/merge_transports.py`) [documented, E22; reporting E28]

Inputs are finished transports (CRC-checked units). Units are keyed by `(counter, phase)`. Within one input
the first copy of a key wins. A key held by two or more inputs with differing bytes is **dropped** from the result
and counted; identical copies are one unit. The result does not depend on the order of the inputs and is
sorted by `(counter, phase)`. `kcbs_salvage --unit-merge` salvages each input separately (with its own pool,
so a conflict inside one input removes that coordinate from that input) and then merges the units this way.

**What the report says in this mode.** "Input salvage" means the pooled-mode salvage (4.x, 5.x) of one input
file on its own; "the result" is the merged unit set. Every number below is a function of the result and of the
input salvages and does not depend on the order of the inputs. The KCT1 field (8.1) and the JSON key (8.2) carry
the same value.

| JSON key (KCT1 field) | meaning with `--unit-merge` |
|---|---|
| `files` | number of inputs (as in pooled mode) |
| `records` | records read, summed over the inputs (as in pooled mode) |
| `assigned_record_observations` | the sum over the inputs of the records each input's own salvage assigned (as in pooled mode, where the oracle also sums per file) |
| `crc_good_data_units` (`n_units`) | units in the result |
| `salvaged_complete_groups` (`complete_groups`) | counters that have units of all three phases in the result |
| `original_complete_groups` (`baseline_groups`) | the number of distinct counters hit by rule B (4.4) in at least one input's own salvage, whether or not any unit of the group survives. It is the same number pooled mode reports for the same inputs (E28), so the two modes are comparable |
| `extra_groups` (`extra_groups`) | complete groups of the result whose counter is not a baseline counter |
| `missing_baseline_groups` (`baseline_missing` and the counter list at the end) | the baseline counters that are not complete groups of the result, sorted |
| `conflicting_data_units` (`n_conflicts` and the conflict entries) | **the coordinates the merge dropped**: held by two or more inputs with differing bytes, sorted by `(counter, phase)`, with no unit and no packet row in the result. A coordinate that one input alone quarantined (5.2) is not in this list but in `input_quarantined_data_units`. The count is also printed on stderr: `kcbs_salvage: --unit-merge dropped N conflicting coordinates`, N the length of this list |
| `reassembly_crc_failures` (`reassembly_failures`) | the sum over the inputs of the 5.3 failures of each input's own salvage; the merged units are CRC-checked, so the merge adds none. A coordinate that fails in two inputs counts twice |
| `truncated_tails_ignored` | as in pooled mode |
| `rejected_record_observations` (JSON only, only if non-empty) | the reasons of 4.2 summed over the records of all inputs, as in pooled mode |
| `unit_merge` (JSON only) | `true`; the key does not exist in pooled mode |
| `input_quarantined_data_units` (JSON only) | the sorted, de-duplicated coordinates that some input's own salvage quarantined (5.2). Each is absent from that input only: another input may still hold a unit for it and then the coordinate is in the result. The KCT1 file does not carry this list. The key does not exist in pooled mode |

In this mode the packet rows (`n_rows`, `packets.npz`) are exactly one per unit with all four packets present:
the merge works on finished units, so partial coordinates are not carried. With a single input the merge
changes nothing: every counter, unit and packet row equals the pooled-mode result, except that
`conflicting_data_units` is empty and the coordinates the input quarantined are listed in
`input_quarantined_data_units` instead (E28). A consumer that gates on "was any coordinate withheld because
copies disagreed" must therefore read `conflicting_data_units` (and, for conflicts inside one input,
`input_quarantined_data_units`); before this was specified the KCT1 header and the JSON carried 0 and an empty
list in this mode and only stderr said anything.

## 7. Groups and the 60 words [documented, E23]

A group is complete when units exist for phases 0, 1, 2 of one counter. Its 60 words are ordered
phase-major, then cycle `c = 0..4`, then position `r = 0..3`: word index `20*phase + 4*c + r`. For a unit `du`:

* payload of word `(c, r)`: `du[b .. b+31]` with `b = {7, 40, 73, 106}[r] + 131 c`;
* mode octet: `du[2 + c]` for `r = 0`, and `du[b - 1]` (the octet in front of the payload) for `r = 1, 2, 3`.

A word is the 33 octets `mode, payload[32]`. The payloads are the transmitted (masked) octets; nothing is
unmasked here. The last payload ends at `du[662]`, where the opaque trailer starts.

## 8. Output formats

### 8.1 KCT1 binary transport (what `kcbs_salvage -o` writes; all integers little-endian)

```
 0  "KCT1"                      magic
 4  u16 version = 1
 6  u16 header_len = 64
 8  u32 n_units
12  u32 n_rows                  packet rows (5.4)
16  u32 n_conflicts             coordinates withheld because copies disagreed: the quarantined ones
                                (pooled mode, 5.2) or the ones the merge dropped (--unit-merge, 6.2)
20  u32 n_files
24  u64 records                 records read
32  u64 records_assigned
40  u32 reassembly_failures
44  u32 baseline_groups        5.4 (pooled) or 6.2 (--unit-merge)
48  u32 complete_groups
52  u32 extra_groups
56  u32 baseline_missing        number of counters listed at the end
60  u32 reserved = 0
64  n_units rows of 724 octets: u32 counter, u8 phase, u8 0, u16 0, du[716]
    n_rows  rows of 724 octets: u32 counter, u8 phase, u8 ok_mask (bit k: packet k present), u16 0, 4 x body[179]
    n_conflicts entries of 8:   u32 counter, u8 phase, 3 x 0
    baseline_missing entries:   u32 counter
```

`core/transport_to_npz.py` converts it to `data_units.npz` (`counters` uint32 `(N,)`, `phases` uint8 `(N,)`,
`du` uint8 `(N, 716)`), and optionally `packets.npz` and `groups.npz` with the layouts of 5.4 (`groups.npz`
including the four placeholder members the oracle writes, E25), plus `report.json` (8.2). Its archives are
byte-identical to the oracle's `data_units.npz`, `packets.npz` and `groups.npz` for the same input.

### 8.2 JSON reports

**stdout of `kcbs_salvage`.** Pooled mode (the default) prints, in this order: `files`, `records`,
`assigned_record_observations`, `original_complete_groups`, `salvaged_complete_groups`, `extra_groups`,
`missing_baseline_groups`, `crc_good_data_units`, `conflicting_data_units`, `reassembly_crc_failures`,
`truncated_tails_ignored`. The eight counters that the oracle also reports are compared with it in the tests.
`truncated_tails_ignored` is a list of objects `{file, record, kind, declared, bytes}` (`kind` is `header` or
`payload`; `declared` only for `payload`; section 3). After it comes, **only if at least one record was
rejected**, `rejected_record_observations`: an object `{"complete_du_crc": N, "unexpected_packet_header": M}`
that lists the reasons of 4.2 that occurred, with the number of records, summed over all inputs (the oracle writes
the same object, in order of first occurrence; the core uses a fixed order, which makes no difference to a JSON
reader). `--unit-merge` prints the same keys, with the meanings of 6.2, followed by `unit_merge` and
`input_quarantined_data_units`; the pooled-mode output of an input with no rejected record does not change.

**`report.json` of `core/transport_to_npz.py`, and the oracle's.** Under `--transport-only` the oracle's
`report.json` holds, in this order (E25): `files`, `assigned_record_observations`, `original_complete_groups`,
`salvaged_complete_groups`, `extra_groups`, `missing_baseline_groups`, `crc_good_data_units`,
`conflicting_data_units`, `reassembly_crc_failures`, `candidate_key_groups` (0), `verified_text_key_groups` (0),
`note` (the string `Packet/DU CRCs verify container integrity, not text or codec keys.`), then, only if at least
one record was rejected, `rejected_record_observations` (4.2, E29), then, only if a truncated tail was ignored,
`truncated_tails_ignored`, and last `text_candidates_evaluated` (false). It has no `records` key. The four
constants are placeholders of the text stage the core does not have. `transport_to_npz.py` writes the same keys in
the same order with the same values (`files` is the number of inputs; this key was called `n_files` in the
converter's earlier report) except the two conditional ones, `rejected_record_observations` and
`truncated_tails_ignored`, which it omits because the KCT1 file does not carry them (`kcbs_salvage` prints both
on stdout), and appends the core's own key `records`.

### 8.3 Command line and exit status of `kcbs_salvage`

    kcbs_salvage [--allow-truncated-tail] [--unit-merge] [--force] -o OUT.kct IN.msc.bin [IN.msc.bin ...]

Options may stand before or after the inputs. An argument that starts with `-` (and is more than that one
character) is an option; `-o` takes the next argument whatever it looks like. There is no `--help`, no `--`
and no standard input.

| status | meaning |
|---|---|
| 0 | success: `OUT` written, the report on stdout (with `--unit-merge` also one line on stderr, 6.2) |
| 1 | I/O or format error: one line `kcbs_salvage: ...` on stderr, nothing on stdout, no `OUT` left behind (a failed write removes the partial file). Causes: an input that cannot be opened or read, is not a regular file or is also the output (section 3); a bad or truncated record without `--allow-truncated-tail` (3); `OUT` exists without `--force`, is not a regular file, or cannot be created or written; out of memory |
| 2 | usage error: the reason and the usage line on stderr, nothing read or written. Causes: an unknown option (including `-h`), `-o` without a name, **`-o` given more than once** (even with the same name), no `-o`, no input |

The checks run in this order: usage (2), whether `OUT` exists (1), the inputs in the order given (1), the write
of `OUT` (1). The oracle's own classes (E27): argparse usage errors exit 2; every other failure it showed (bad
record length, truncation, missing input, directory input, existing `--out`) exits 1 with a Python traceback;
success is 0.

**Overwrite rule** [decision for the core; the oracle has no switch]. `OUT` is a file and must not exist: any
existing path (file, directory, device, symbolic link to one of those) is refused before any input is read, and
`OUT` is created exclusively (`O_EXCL`), so two runs cannot both succeed; a dangling symbolic link is caught
there. `--force` allows replacing an existing **regular** file; with `--force` a directory, device or FIFO is
still refused. `OUT` must not be one of the inputs (same device and inode, so symbolic and hard links count),
`--force` or not, so a recording cannot be overwritten by its own transport. The oracle's analogue is that
`--out` is a directory which must not exist (`FileExistsError`, exit 1, for a directory or a file alike); a
repeated `--out` is accepted there and the last one wins (E27), while the core rejects a repeated `-o`.

## 9. Streaming implementation [design, not a behaviour of the oracle]

All rules look at most three records back from the newest one, so a source needs only a ring of the last four
records: on each new record evaluate rule A for it, rule B for the last three and rule C for the last four,
and offer the packets of any record the windows assign. The result equals the whole-file result because
assignment is a set union and quarantine is a set property. A group is final once its coordinates can no
longer be touched by a window, i.e. after three more records of that source.

## 10. Evidence log

All oracle runs: `cd /home/user/kcbs-drm && python3 scripts/salvage_msc_packets.py INPUT... --transport-only
--save-packets --out DIR` (DIR must not exist). "Prov" means the oracle's `provenance.json`
(`counter,phase,packet -> [[file, record index], ...]`), which names the record that supplied each pooled
packet and so shows the assignment of every record. Hand-built inputs are reproduced by `core/test_core.py`
(vectors V01..V19) and `core/exhaustive.py`; the random corpus by `core/fuzzgen.py` (seeds in the test).

| # | Evidence |
|---|---|
| E1 | `dumps/hl5ntr.ddns.net_2026-03-16T19_49_43Z_3205.000__c000.msc.bin` (sha256 `e3b85c6538c9aaf9...`): every record has headers 80 01 02 43; all four packet CRCs verify with poly 1021 / init FFFF / xorout FFFF; the DU CRC verifies over `du[0:714]`; `du[1]>>4` cycles 1,2,0,1,2,0; the first phase-0 record (index 2) holds counter 25463783 at `du[664:668]` and the oracle assigns it to counter 25463783 (Prov `25463783,0,0 -> [file, 2]`). |
| E2 | Empty file: exit 0, 0 units, empty `data_units.npz` shapes `(0,) (0,) (0,716)`. Zero-length record: exit 1 `bad record length 0`. |
| E3 | Length field N followed by 10 octets: N=10000 and 1 048 576 give `truncated record` (exit 1; with `--allow-truncated-tail` exit 0 and `truncated_tails_ignored: [{kind: payload, declared: N, bytes: 10}]`); N=16 777 216, 2^31, 2^32-1 give `bad record length`, also with the switch. Bisection with `probe(L)` over [2^20, 2^24]: largest accepted 1 048 576, smallest refused 1 048 577. A 2-octet tail gives `truncated record header` (switch: `kind: header, bytes: 2`). Records of 1, 100, 364, 727, 729, 730, 1456 octets are accepted. |
| E4 | One phase-0 record built with all packets good and the DU CRC wrong: no assignment, no packets. The same record with a good DU CRC: assigned. Packets-good masks 1001 assigned; 1000, 0001, 0111-type records with packet 0 or packet 3 bad: not assigned (V02..V04, EX). |
| E5 | Standalone phase-0 record with a good packet carrying header 0x55 at position 0, 1, 2 or 3: nothing assigned or pooled. With the packet damaged (CRC bad) and a wrong header: assigned normally. Symbols H0..H3, Hp, Hq in EX. |
| E6 | Phase nibble 3, 4, 15 in a standalone record and in the middle of a 0/x/2/0 run: not assigned (only the end records, by rule A). |
| E7 | Sequence `0, [odd record], 1, 2` with odd lengths 1, 727, 729, 1456: only `0` assigned (the run is broken); `0, 1, 2` without the odd record: all three. |
| E8 | EX1: all 3-record sequences over masks {1111,1001,1000,0001,1011,1101,0000,0111} at the 3 group offsets (1536 sequences, one oracle call per 250 files with disjoint counters): record assignments, units and packet rows equal a window model of 4.2-4.5. |
| E9 | EX2: all 4-record sequences over the 8 masks plus "record missing" (3 x 9^4 = 19 683): equal the model, 0 mismatches. (a) counter delta test: `0(1001),1(1000),2(1000),0'(1001)` with `c' - c` in {1,0,2,3,-1,-2}: phases 1 and 2 assigned only for +1; wrap `0xFFFFFFFF -> 0` and `0xFFFFFFFE -> 0xFFFFFFFF` assigned. |
| E10 | EX3/EX4 with anomaly symbols (D, H1, Hp, Hq, N3, N3p, O, missing): all 3-record sequences over 14 symbols (8 232) and all 4-record sequences over 11 symbols (43 923): 0 mismatches of record assignment, units and packet rows against the model. Long streams: the five Dec-4 dumps and six bundled dumps (E21) and the fuzz corpus (11): windows slide and overlap exactly as modelled. |
| E11 | Intact phase-0 record with a bad DU CRC and neighbours: it is not assigned and a 0/1/2/0 run through it is broken, but a 0/1/2 run whose *fourth* record is the bad one still assigns the first three (rule B does not look at it). |
| E12 | Counters: `assigned_record_observations` equals the number of records named in Prov; `original_complete_groups` is the number of rule-B hits (e.g. 1 for V01-style input even when 2 files hold it; 0 when only partial records exist); `missing_baseline_groups: [970]` and `conflicting_data_units: [[970,0],[970,1],[970,2]]` for two files observing counter 970 with different contents (V13). Equality of all eight reported counters with the core is checked on every real dump and fuzz case. |
| E13 | Two files with the same intact group: 6 records assigned, 3 units (identical copies are one copy). Complementary packets: file A packets {0,2,3} and file B {0,1,3} of one coordinate: assembled unit present (V15). |
| E14 | Phase-1 and phase-2 units with `du[664:668] = de ad be ef`: assigned exactly as if the field were random (V17). |
| E15 | Run `0(1001) 1(1000)` in file A, `2(1000) 0'(1001)` in file B: phases 1 and 2 not assigned; the same four records in one file: assigned. |
| E16 | Five Dec-4 dumps (`work/soft/*/msc.bin`, sha256 prefixes `e71305da`, `4a700c69`, `fd646cc9`, `9b0e96a6`, `284e16e1`) in one oracle call: 2545 units, 678 complete groups, 674 baseline, 4 extra groups; per-file unit lists merged by `merge_transports.py` (original committed version) give 2540 units: packet-level pooling adds 5. |
| E17 | Two files, same coordinate, one good packet differing (a phase-1 packet 2 in a 0/1/2/0 window): `conflicting_data_units: [[c,1]]`, no unit and no packet row for `(c,1)` while `(c,0)` and `(c,2)` are intact (V14). The same with differing packet 0 of phase 2: `[[c,2]]`. |
| E18 | Two complete groups with different content on the same counter: all three coordinates quarantined, no output rows; the oracle still counts all six records as assigned. |
| E19 | File A: phase-0 packets {0,1,3} of unit X; file B: packets {0,2,3} of a unit Y that equals X except in packets 1 and 2 (stale CRC bytes, identical packets 0 and 3): no conflict, assembled unit fails its CRC: `reassembly_crc_failures: 1`, no unit, no packet row (V16). |
| E20 | `data_units.npz`: counters uint32, phases uint8, du uint8 (N,716), sorted by (counter, phase). `packets.npz`: ticks int64 = 3c+p, packets uint8 (M,4,179), packet_ok bool (M,4), sorted by tick, missing packets zero (partial row example: tick 76391425 with `packet_ok [T,F,T,T]`, packet 1 all zero). `groups.npz`: counters sorted, `du` equals the data units, `tails == du[:,:,698:714]`. Empty run: all arrays zero length with the same dtypes. |
| E21 | Real data, oracle vs core, identical `data_units`, `packets`, `groups` and the eight counters: the six `dumps/*.msc.bin` (sha256 prefixes `e3b85c65`, `425c1366`, `f25a3e9f`, `241d63a6`, `1abe947a`, `73add720`; units 210, 267, 726, 732, 674, 241; rows 211, 268, 731, 735, 690, 241; the six together: 2646 units, 865 groups); the five Dec-4 dumps (431, 1313, 85, 920, 226 units); all eleven in one call (5191 units, 1543 complete groups). |
| E22 | `--unit-merge` against the original committed `scripts/merge_transports.py` (git `4792bc40`) on the oracle's per-file transports: the five Dec-4 dumps (2540 units, 676 complete groups), jl1edu 220059Z with edo 220757Z (2029 units, 552 complete groups, 0 conflicts: the overlap-window numbers quoted in `examples/dec05/live-map/README.md`), the six bundled dumps (2646), and bundled plus Dec-4 (5186): all identical. |
| E23 | Word layout checked against `scripts/group_key_audit.group_words` on random units (60 words, 33 octets each, identical), and by index-pattern units in `test_core_c.c`. |
| E24 | (State before the revision of E25..E30; E30 is the re-run.) Final C core (`kcbs_salvage`, not the scratch model) against the oracle, output arrays and the eight counters compared per batch: `core/exhaustive.py` over the E8/E9/E10 symbol sets, 8 232 + 19 683 + 43 923 = 71 838 sequences, 0 mismatching batches; deterministic fuzz corpus (`core/fuzzgen.py`, 1-3 files per case, 10 % truncated tails), seeds 10000..11999 through `test_core.py fuzz` and a second, independent run of seeds 1000..2999: 4 000 cases, 0 mismatches; coverage of the second run (2 000 cases): conflicts 492, reassembly failures 270, extra groups 157, missing-baseline groups 371, cases with units 1 948, truncated tails 207, multi-file 1 007, baseline groups 1 679. `make test` (39 tests, 1 skipped = `KCBS_EXHAUSTIVE=full`) and `make sanitize` (ASan + UBSan, same tests) pass. |
| E25 | The oracle's extra output under `--transport-only`, read with `np.load` / `json.load` from the files it wrote (`dumps/hl5ntr.ddns.net_2026-03-16T19_49_43Z_3205.000__c000.msc.bin`, 69 complete groups): `groups.npz` members in this order `counters` u4 `(69,)`, `du` u1 `(69,3,716)`, `tails` u1 `(69,3,16)`, `candidate_ks` u1 `(69,16)` all 0, `candidate_mask` bool `(69,16)` all false, `fill_offset` i2 `(69,)` all -1, `verified` bool `(69,16)` all false. Empty input: the same seven members with shapes `(0,)`, `(0,3,716)`, `(0,3,16)`, `(0,16)`, `(0,16)`, `(0,)`, `(0,16)`. `data_units.npz` and `packets.npz` have only the members of E20. `report.json` (indent 2, no trailing newline): keys in the order of 8.2; `candidate_key_groups` 0, `verified_text_key_groups` 0, `note` `Packet/DU CRCs verify container integrity, not text or codec keys.`, `text_candidates_evaluated` false; with `--allow-truncated-tail` on a file ending in a 10-octet payload tail `truncated_tails_ignored` appears between `note` and `text_candidates_evaluated`, and is absent when no tail was ignored (also with the switch). All zip members carry the date 1980-01-01, so whole files can be compared: for that dump `cmp` of the oracle's `data_units.npz`, `packets.npz`, `groups.npz` against the ones `kcbs_salvage` + `transport_to_npz.py --packets --groups` write: identical, under `python3` (NumPy 2.5.3) and under `work/venv311/bin/python` (NumPy 1.26.4). |
| E26 | Input kinds. `salvage_msc_packets.py DIR --transport-only --out OUT`: exit 1, `IsADirectoryError`, OUT not created; `FILE DIR` the same. `/dev/null` as input: exit 0 and an empty result (as E2). |
| E27 | Oracle command-line behaviour. `--out` naming an existing directory: exit 1, `FileExistsError`; naming an existing regular file: exit 1, `FileExistsError`; `--out A --out B`: B is created, A is not (last wins); no arguments, or a missing `--out`: argparse usage error, exit 2; the same input file twice is accepted. Together with E2, E3, E26: every runtime failure seen is exit 1. |
| E28 | `--unit-merge` report. `core/test_core.py` class `MergeReport`: a hand vector (inputs a, b, c; V-series style) whose expected JSON, KCT1 header and conflict list are written out; the sorted-conflicts vector (three inputs, two coordinates); a single-input equivalence over fuzz seeds 1..60 (every counter and array equal to pooled mode, pooled quarantine moved to `input_quarantined_data_units`); and the counters of 6.2 derived from first principles (a Python merge reference plus a Python rule-B reference written from 4.4) for the fuzz inputs, in two forms: per-input salvages from the core's own pooled runs, seeds 500..799 (142 multi-file cases, 22 of them with dropped coordinates, 41 coordinates dropped in all, 19 with an input-internal quarantine), and per-input salvages taken from the oracle, seeds 500..539 (19 multi-file cases, 4 with dropped coordinates), where the oracle's pooled `original_complete_groups` must equal the number of distinct rule-B counters (it does in every case). Before the change the KCT1 `n_conflicts` and the JSON list were 0 and `[]` whenever the merge dropped something. |
| E29 | `rejected_record_observations` of the oracle's `report.json`, found when whole `report.json` files were compared. Hand-built records through the oracle: all four packets good, DU CRC wrong: `{"complete_du_crc": 1}`; one good packet with header 0x55 at position 0, 1, 2 or 3, or packets 0 and 3 good with packet 3's header wrong: `{"unexpected_packet_header": 1}`; wrong header and wrong DU CRC in one record: `unexpected_packet_header` (precedence); three such records: 3; two files: summed; records of 1, 100, 727, 729, 1456 octets and 1 MiB, masks 1111/1001/1000/0001/0000, phase nibble 3, a damaged packet with a wrong header (CRC bad): not counted, key absent. Several reasons: object order is that of first occurrence (D then H: `complete_du_crc` first; H then D: `unexpected_packet_header` first). Position among the keys: after `note`, before `truncated_tails_ignored`. |
| E30 | Final runs after the revision of E25..E29 (the C core and `transport_to_npz.py` as committed; the comparison `test_core.compare` checks the arrays, their dtypes and member order, the eight counters, `rejected_record_observations`, the whole bytes of the three `.npz` files and `report.json`). `make clean && make test`: `test_core_c` 5 071 checks, 0 failures; `test_core.py` 55 tests, OK, 1 skipped (`KCBS_EXHAUSTIVE=full`). `make sanitize` (ASan + UBSan): the same C result and 55 tests OK. Real dumps through the oracle and the core, with and without `--allow-truncated-tail`, under `python3` (NumPy 2.5.3) and under `work/venv311/bin/python` (NumPy 1.26.4): the six `dumps/*.msc.bin` singly and together, the five `work/soft/*/msc.bin` singly and together, all eleven together: 28 runs per interpreter, 0 mismatches, counts as in E21. `core/exhaustive.py 3` over the 14-symbol set, 8 232 sequences, 0 mismatching batches; `KCBS_EXHAUSTIVE=full` `DifferentialExhaustive` (3 tests, all-mask and 11-symbol four-record sets included) OK in 271 s. Fuzz seeds 20000..21499 (1 500 cases, new, not used for E24 or E28): 0 mismatches. Mutation checks: the pre-revision `kcbs_salvage` fails the 12 new `Container`, `Cli` and `MergeReport` tests (it passes the two that pin unchanged behaviour); a `kcbs_merge_finish` without the unconditional index rebuild fails the strengthened merge test in `test_core_c.c`. |

## 11. Limits and open points

* The oracle is the only evidence for 4.2-4.6 and the quarantine granularity of 5.2. If the oracle changes,
  the differential tests will say so.
* The pool grows without bound while a source runs. A live host should evict finished groups; the library
  does not do this yet (counters are not ordered across sources, so eviction needs a host policy).
* Behaviour for phases 3..15 is "never assigned"; nothing in the oracle gives them a meaning.
* Frame-clock or trailer-fragment alignment (README: 183 of 187 located) is *not* part of the oracle's rules
  and is not implemented here.
* `--unit-merge` works on finished units: partial packets are not merged, and the list of coordinates that one
  input alone quarantined (`input_quarantined_data_units`) is JSON only, not in KCT1 (6.2).
* KCT1 does not carry `rejected_record_observations` or `truncated_tails_ignored`; `kcbs_salvage` prints both on
  stdout, and the converter's `report.json` omits them (8.2). A KCT1 file alone therefore cannot tell how many
  records were rejected.
