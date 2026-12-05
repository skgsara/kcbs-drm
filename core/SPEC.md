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
  `tails (G,3,16) = du[698:714]`; E20).
* **Counters** (E12): `crc_good_data_units` = units; `salvaged_complete_groups` = complete groups;
  `original_complete_groups` = baseline groups (rule B hits, counted once per counter);
  `extra_groups` = complete groups that are not baseline groups; `missing_baseline_groups` = baseline counters
  that are not complete at the end (for example because a conflict removed a unit);
  `conflicting_data_units` = quarantined `[counter, phase]` pairs; `reassembly_crc_failures` (5.3).

## 6. Several sources

### 6.1 Packet-level pooling (the oracle's rule; the core's default) [documented, E13, E21]

Every file is salvaged independently (4.x) and all packets are offered to one pool (5.x). This also yields
units that no single file could assemble (E16: five Dec-4 receivers give 2545 units pooled against 2540 when
units are merged afterwards).

### 6.2 Unit-level merge (the rule of `scripts/merge_transports.py`) [documented, E22]

Inputs are finished transports (CRC-checked units). Units are keyed by `(counter, phase)`. Within one input
the first copy of a key wins. A key held by two or more inputs with differing bytes is dropped from the result
and counted; identical copies are one unit. The result does not depend on the order of the inputs and is
sorted by `(counter, phase)`. `kcbs_salvage --unit-merge` salvages each input separately (with its own pool,
so a conflict inside one input removes that coordinate from that input) and then merges the units this way.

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
16  u32 n_conflicts             quarantined coordinates
20  u32 n_files
24  u64 records                 records read
32  u64 records_assigned
40  u32 reassembly_failures
44  u32 baseline_groups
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
`du` uint8 `(N, 716)`), and optionally `packets.npz` and `groups.npz` with the layouts of 5.4, plus
`report.json`.

### 8.2 JSON report on stdout

Keys: `files`, `records`, `assigned_record_observations`, `original_complete_groups`,
`salvaged_complete_groups`, `extra_groups`, `missing_baseline_groups`, `crc_good_data_units`,
`conflicting_data_units`, `reassembly_crc_failures`, `truncated_tails_ignored`. The eight counters that the
oracle also reports are compared with it in the tests.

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
| E24 | Final C core (`kcbs_salvage`, not the scratch model) against the oracle, output arrays and the eight counters compared per batch: `core/exhaustive.py` over the E8/E9/E10 symbol sets, 8 232 + 19 683 + 43 923 = 71 838 sequences, 0 mismatching batches; deterministic fuzz corpus (`core/fuzzgen.py`, 1-3 files per case, 10 % truncated tails), seeds 10000..11999 through `test_core.py fuzz` and a second, independent run of seeds 1000..2999: 4 000 cases, 0 mismatches; coverage of the second run (2 000 cases): conflicts 492, reassembly failures 270, extra groups 157, missing-baseline groups 371, cases with units 1 948, truncated tails 207, multi-file 1 007, baseline groups 1 679. `make test` (39 tests, 1 skipped = `KCBS_EXHAUSTIVE=full`) and `make sanitize` (ASan + UBSan, same tests) pass. |

## 11. Limits and open points

* The oracle is the only evidence for 4.2-4.6 and the quarantine granularity of 5.2. If the oracle changes,
  the differential tests will say so.
* The pool grows without bound while a source runs. A live host should evict finished groups; the library
  does not do this yet (counters are not ordered across sources, so eviction needs a host policy).
* Behaviour for phases 3..15 is "never assigned"; nothing in the oracle gives them a meaning.
* Frame-clock or trailer-fragment alignment (README: 183 of 187 located) is *not* part of the oracle's rules
  and is not implemented here.
