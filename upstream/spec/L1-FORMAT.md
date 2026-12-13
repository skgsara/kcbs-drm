<!-- SPDX-License-Identifier: GPL-2.0-or-later -->
# KCBS-2 L1 format

Status: reviewed and confirmed by the owner on 2026-12-13; accepted by the independent verifiers (rounds 29 and 30).

This file specifies layer L1 of the KCBS-2 decoder: the bytes of the stream, how records of one or more sources are
turned into data units and groups, and the 60 words of a group. It is complete on its own: an implementer needs no other
file of this repository. The live behaviour of the library (pushing records one by one, finality, eviction) is in
[`KCBS-ABI.md`](KCBS-ABI.md), the application binary interface (ABI) of the library. The test vectors are in
[`../vectors/`](../vectors/).

KCBS-2 is the DRM (Digital Radio Mondiale) shortwave service of North Korea's Korean Central Broadcasting Station
(KCBS). Its audio is EVS (Enhanced Voice Services, a codec of the 3rd Generation Partnership Project, 3GPP)
at 13.2 kbit/s, carried as a DRM data service in packet mode.

## 1. Scope, terms and evidence labels

### 1.1 Scope

Specified here: the cyclic redundancy check (CRC); packets, records and data units; the dump container; detecting the
KCBS-2 service; salvage of the records of one source; pooling packets from several sources, with quarantine of
conflicting copies and the check of assembled units; groups; the report of a run; the unit-level merge option;
the 60 words of a group and their states; output of frames in the G.192 format and in MIME
(Multipurpose Internet Mail Extensions) storage; the L1 counters.

Not specified here: the text records in the unit tail, keys and unmasking (layer L2, a later spec); EVS decoding
(layer L3); anything about demodulating DRM.

### 1.2 Terms

- Source: one ordered sequence of records from one receiver: a dump file, or one live input (see `KCBS-ABI.md`).
- Record: one entry of a source's container (section 3). A normal record is the 728 bytes of one 400 ms DRM logical
  frame of the KCBS-2 stream (section 2.3); a record of another length is unusable (section 5.2).
- Packet: 182 bytes of a record (section 2.2). A packet is good when its CRC is right and bad otherwise.
- Data unit (unit): 716 bytes, the four packet bodies of one record joined (section 2.4).
- Phase and counter: the place of a unit in its group (0, 1 or 2) and the 32-bit number of the group
  (section 2.5).
- Group: three units with phases 0, 1 and 2 and one counter. A group lasts 1.2 s.
- Coordinate: a pair (counter, phase). Salvage assigns records to coordinates.
- Pool: the set of good packets offered so far, keyed by (counter, phase, packet position).
- Word: 33 bytes of a unit that hold one EVS frame (section 9). A group has 60 words.
- The oracle: the tool of this project that defines the L1 rules by its behaviour, run only as a black box
  (`upstream/spec/PROVENANCE.md`). Its outputs, converted to the neutral form of [`HARNESS.md`](HARNESS.md), are the
  expected outputs of the salvage vectors (`../vectors/l1/`, `../vectors/l1/sets/` and `../vectors/recorded/`). The
  other vectors come from the spec text alone.

All multi-byte integers are big-endian unless a section says otherwise. `x[a:b]` means bytes `a` to `b - 1` of `x`.

### 1.3 Evidence labels

Every rule carries one or more labels:

- [documented: where]: stated in a document of this repository or in a public standard, named in the label.
  `PROVENANCE.md` lists each with its version or hash.
- [documented beyond permission: where]: taken from a public source that the owner's permission for outside reading
  did not cover. [`README.md`](README.md) section 5.1, item 14, asks the owner about these sources.
- [observed behaviour: run]: known from runs of the oracle as a black box (runs B1 to B8: B2 on a bundled dump, the
  others on inputs built for the purpose), from B9, which runs agent A's own model on set `pool` and compares it with
  the oracle's results of B8, or from agent A's own reading of the bundled dumps (R1). Runs B1 to B9 and R1 are defined
  in `PROVENANCE.md`, section "Black-box runs"; a vector id (for example S05) names the vector that pins the rule.
- [design]: a choice made in this spec, not taken from the oracle or a document. No design rule is confirmed by the
  owner yet. [`README.md`](README.md) section 5, "Open questions for the owner", lists the choices that have real
  alternatives (5.1) and gives every other design rule by topic (5.3).

An implementer does not need to open any source named in a label. The labels say where a rule comes from; the rule
itself is stated in full here.

## 2. Constants, CRC, packets, records and units

### 2.1 CRC-16

The CRC of packets and units is CRC-16 with polynomial `0x1021` (x^16 + x^12 + x^5 + 1), initial value `0xFFFF`, no bit
reflection (most significant bit first), and a final exclusive or (XOR) with `0xFFFF`. The CRC of the nine ASCII
(American Standard Code for Information Interchange) bytes `123456789` is `0xD64E`. A stored CRC is two bytes,
big-endian. [documented: core/SPEC.md section 2.1; ETSI (European Telecommunications Standards Institute) ES
(ETSI Standard) 201 980 V4.3.1 clause 6.6.1.0 and Annex D] [observed behaviour: R1]

### 2.2 Packet

A packet is 182 bytes: a header byte, a body of 179 bytes and a CRC of 2 bytes over the header and the body.

```
offset  size  field
0       1     header
1       179   body
180     2     crc   CRC-16 of bytes 0..179
```

[documented: ETSI ES 201 980 V4.3.1 clause 6.6.1.0 (a header of 8 bits, a data field, a CRC of 16 bits over both);
core/SPEC.md section 2.2 (a body of 179 bytes)]

The header bits, most significant first, are: first flag (bit 7), last flag (bit 6), packet id (bits 5-4), padding
flag (bit 3), continuity index (bits 2-0).
[documented: ETSI ES 201 980 V4.3.1 clause 6.6.1.1; bit positions from its clause 3.4]

The four packets of a KCBS-2 record have the expected headers `0x80`, `0x01`, `0x02` and `0x43`, in positions 0 to 3:
packet id 0, no padding, continuity index 0 to 3, the first flag on packet 0 and the last flag on packet 3.
[documented: core/SPEC.md section 2.2; examples/nov28/standard-service-audit/README.md, section "Packet boundaries"]
[observed behaviour: R1 (every one of the 16,660 good packets of the six bundled dumps has the expected header)]

L1 uses the header byte only to compare it with the expected header (section 5.1). It does not use the continuity
index or the flags for anything else. [design]

### 2.3 Record

A normal record is 728 bytes: packets 0 to 3 at offsets 0, 182, 364 and 546. Each record is one 400 ms logical frame of
DRM stream 0; logical frames are 400 ms long in robustness modes A to D. [documented: core/SPEC.md section 2.3;
examples/nov28/standard-service-audit/receipt.json (service description channel (SDC) type 0, stream 0: 0 bytes in part
A, 728 in part B); ETSI ES 201 980 V4.3.1 clause 6.2.2 (logical frames of 400 ms in robustness modes A to D)]

### 2.4 Data unit

A data unit is 716 bytes, the bodies of packets 0, 1, 2 and 3 of one record joined: body `k` is `du[179k:179k+179]`.
`du[714:716]` holds the unit CRC, CRC-16 of `du[0:714]`.
[documented: core/SPEC.md section 2.4] [observed behaviour: R1 (all 4,099 records of the six dumps whose four packets
are good have a right unit CRC)]

The unit layout that L1 uses:

| Bytes | Meaning |
|---|---|
| `du[1] >> 4` | phase (section 2.5) |
| `du[2:662]` | the 20 words of the unit (section 9) |
| `du[664:668]` | the group counter, in a phase-0 unit only (section 2.5) |
| `du[698:714]` | the text tail: L1 copies it and does not interpret it |
| `du[714:716]` | the unit CRC |

The other bytes are opaque to L1. Body 3 holds `du[537:716]`, so the counter and the unit CRC lie in packet 3.
[documented: core/SPEC.md sections 2.4 and 7]

### 2.5 Phase, counter and group

The phase of a unit is `du[1] >> 4`. It has a meaning for 0, 1 and 2 only; a unit with a phase of 3 to 15 never receives
a coordinate (section 5). [documented: core/SPEC.md section 2.4] [observed behaviour: B3 (S17), B4]

The counter is the unsigned 32-bit integer `du[664:668]` (big-endian) of a phase-0 unit. The same bytes in
a phase-1 or phase-2 unit have no meaning and are ignored. The counter steps by one per group, every 1.2 s, and wraps
from `0xFFFFFFFF` to `0`. [documented: core/SPEC.md section 2.4] [observed behaviour: B3 (S09)]

A group is the three units with phases 0, 1 and 2 of one counter. In the broadcast, the records of a group follow each
other in the order phase 0, 1, 2, and the phase-0 record of the next counter comes next. [documented: core/SPEC.md
section 2.4; examples/nov28/standard-service-audit/README.md] [observed behaviour: R1]

A source can repeat groups it has already delivered. Each of the six bundled dumps has one backward step of the counter,
of 66 to 243 counters, after which 54 to 81 earlier groups come again. Counted from the phase-0 record at which the
counter steps back, 1,224 records come again: 1,214 are byte-identical to their first copy, and 10 differ only in
packets that are bad in one copy or both (7 in the dump of recorded vector R03 and 3 in that of R05). No packet that is
good in both copies differs. In five dumps the two records just before that phase-0 record already repeat earlier
records: the phase-1 and phase-2 records of the counter before the one that the counter steps back to, with every packet
that is good in both copies equal. An equal body is kept once (section 6.1), but a repeat still adds what the first copy
did not give: a good packet that was bad in the first copy, or a record that a window now assigns because a record next
to it is better. In the dump of R05 the repeat adds 3 units and 2 complete groups (674 units with it, 671 without); in
the other five dumps it adds nothing. In each dump the counter steps back to a counter 3 to 5 after the first counter
read from a phase-0 record of the dump. Each repeated record comes the same number of records after its first copy
throughout the dump: 212 to 745 records, 70.7 to 248.3 groups, in the six dumps. Each dump ends inside its repeat: its
last counter read from a phase-0 record is 13 to 164 counters short of the counter it stepped back from. So the source
delivers the start of its recording again. [observed behaviour: R1]

## 3. Dump container

A dump file holds records one after another, each stored as a 4-byte length `n` (unsigned, little-endian) followed
by `n` bytes. Normally `n` is 728. [documented: core/SPEC.md section 2.5; dumps/README.md] [observed behaviour: R1, B2]

A reader takes the file from the start:

1. If no bytes are left, the file ends normally. An empty file is valid and holds no records.
   [observed behaviour: B3 (S02)]
2. If 1 to 3 bytes are left, the file ends in a truncated header. [observed behaviour: B3 (S28, S29)]
3. Otherwise it reads `n`. If `n` is 0 or more than 1,048,576, the file has a bad record length. This check comes
   before the check of the bytes left, so a length of 1,048,577 followed by 10 bytes is a bad record length, also when
   truncated tails are allowed. [observed behaviour: B3 (S24, S25)]
4. If fewer than `n` bytes follow the length, the file ends in a truncated record.
   [observed behaviour: B3 (S26)]
5. Otherwise the `n` bytes are the next record. A record of any length from 1 to 1,048,576 is read; a record of another
   length than 728 is unusable (section 5.2) and is counted in `records_read`. [observed behaviour: B3 (S10, S23)]

A bad record length is always an error: the run fails and gives no output. A truncated header or a truncated record is
an error unless the run allows truncated tails. When it does, the rest of that file is ignored, the records before it
are used, and the tail is listed in the report (section 7) with: the source index, the index of the record that would
have come next, its kind (`header` or `payload`), the declared length `n` (for `payload` only) and the number of bytes
present (after the length field, for `payload`). [observed behaviour: B3 (S26 to S29)]

Sources are read one after another, in the order given. The first container error met in that order ends the run,
and its code is the result. An allowed truncated tail is not an error, so reading goes on with the next source, and the
tail's `source` in the report is the index of its source in that order.
[observed behaviour: B8 (S30, S31, S32, S33)]

The error names in the vectors are `bad_record_length`, `truncated_header` and `truncated_record`. [design]

## 4. Detecting the KCBS-2 service

### 4.1 What the DRM signalling declares

All passing FAC (fast access channel) and SDC (service description channel) blocks of five recordings
from 2026-11-27 and 2026-11-28 declared the following. [documented: examples/nov28/standard-service-audit/receipt.json
and README.md]

- FAC: one service, service identifier `0xA00002`, short id 0, a data service (audio/data flag 1) with service
  descriptor 0, both conditional-access flags 0, reconfiguration index 0; number-of-services code 1 (one data service).
  Channel parameters: spectrum occupancy 3 (10 kHz), MSC (main service channel) mode 3 (16-QAM, quadrature amplitude
  modulation with 16 points), SDC mode 0, interleaver depth flag 1.
- SDC type 0 (multiplex description), raw entity `06 01 00 02 d8`: protection levels 0 (part A) and 1 (part B); one
  stream, stream 0, with 0 bytes in part A and 728 bytes in part B.
- SDC type 5 (application information), raw entity `08 50 c1 b3 00 00`: short id 0, stream id 0, packet mode, data
  unit indicator 1 (data units), packet id 0, enhancement flag 0, application domain 1, packet length 179, and two
  bytes of application data, both 0.
- SDC type 1 (label), short id 0: the UTF-8 (8-bit Unicode Transformation Format) label `조선중앙제2라지오방송`.

Application domain 1 is the DAB (Digital Audio Broadcasting) domain [documented: docs/upstream-onair-2026-12-11.md]
[documented beyond permission: ETSI TS (technical specification) 101 968 V1.4.1 clause 4.3.1 Table 2]. A receiver that
reads a DAB user application type from the application data gets `0x000`, which the DAB registry lists as "reserved for
future definition" [documented: docs/upstream-hosts-2026-12-05.md] [documented beyond permission: ETSI TS 101 756 V2.5.1
clause 5.10 Table 16]. This is why stock receivers drop the service as unsupported.

On air, a packet is the packet length plus 3 bytes: 179 + 3 = 182, and 728 / 182 = 4 packets per logical frame.
[documented: ETSI ES 201 980 V4.3.1 clauses 6.4.3.6 and 6.6.0]

### 4.2 The match rule

A host that parses the SDC calls the service KCBS-2 when, for one data service, all of these hold [design]:

1. its SDC type 5 entity has packet mode 1, data unit indicator 1 and packet length 179;
2. its packet id is 0;
3. its application domain is 1;
4. its application data is at least two bytes long and its first two bytes are `00 00`;
5. the SDC type 0 description of its stream gives part A + part B = 728 bytes.

The service identifier (`0xA00002`) and the label are reported but are not part of the match, so that a change of
identifier does not stop decoding. The packet id is part of the match because L1 takes only the expected headers of
packet id 0 (section 2.2): a service with another packet id would give no unit. Whether the service identifier should
be required, and whether L1 should take other packet ids, are open questions for the owner. [design]

`kcbs_is_kcbs2()` in `kcbs.h` applies this rule (see `KCBS-ABI.md`). Its vectors are in `../vectors/detect/`.

### 4.3 Detection from the bytes alone

A dump has no signalling. A source is called KCBS-2 by its bytes once salvage (sections 5 and 6) gives at least one
unit whose unit CRC is right. Before that, the source is "unconfirmed". L1 does not use the bytes to reject a source;
a host decides what to do with an unconfirmed source. [design]

## 5. Salvage within one source

Salvage takes each source by itself, in the order of its records. Each rule looks at a window, a run of one to four
consecutive records of one source, and may give some of its records a coordinate. Records of a source are consecutive
when no other record of that source comes between them, so a window never holds records of two sources.
[observed behaviour: B3 (S18), B4, B5, B8 (S33)]

The records of a dump are consecutive in file order. For live input, `KCBS-ABI.md` section 3.2 says when two pushed
records are consecutive: a gap in the sequence numbers ends every window. [design]

### 5.1 What salvage reads from a record

Salvage reads these facts from a record of 728 bytes; `du` is its four bodies joined (section 2.4).

| Fact | Holds when | Then |
|---|---|---|
| `ok[k]`, k = 0 to 3 | packet k has a right CRC | |
| `anomaly` | at least one packet k with `ok[k]` carries a header byte other than the expected header of position k; the header bytes of bad packets are not looked at | |
| `phase_known` | `ok[0]` | `phase = du[1] >> 4` |
| `counter_known` | `ok[3]` | `counter = du[664:668]`, big-endian, looked at for phase 0 only |
| `all_good` | `ok[0]`, `ok[1]`, `ok[2]` and `ok[3]` | |
| `unit_ok` | `all_good`, and the unit CRC of `du` is right | |

[documented: core/SPEC.md section 4.1] [observed behaviour: B3 (S06), B4, B5]

### 5.2 Classes of record

Every record has exactly one class. The rows are tried from the top; the first row whose test holds gives the class.

| Class | Test | Usable | Counted in |
|---|---|---|---|
| odd length | its length is not 728 | no | `records_read` only |
| unexpected header | `anomaly` | no | `rejected.unexpected_header` |
| bad unit CRC | `all_good` and not `unit_ok` | no | `rejected.bad_unit_crc` |
| intact | `all_good` | yes | |
| damaged | every other record: no anomaly and at least one bad packet | yes | |

So a record with both an anomaly and a wrong unit CRC is counted under `unexpected_header`, and no record is counted
twice. [observed behaviour: B3 (S05, S06, S10, S20, S21, S22, S23), B4, B5]

An unusable record still holds its place in the source, so the records on its two sides are not consecutive and no
window of rule B or C reaches across it. [observed behaviour: B3 (S10, S21)]

### 5.3 Rule A

| Window | Test | Coordinates given |
|---|---|---|
| one usable record r | `phase_known` with phase 0, and `counter_known` | r to (counter(r), 0) |

Packets 1 and 2 of r are not looked at. [documented: core/SPEC.md section 4.3]
[observed behaviour: B3 (S03, S04), B4, B5]

### 5.4 Rule B

| Window | Test | Coordinates given |
|---|---|---|
| three consecutive records r0, r1, r2 | all three intact, with phases 0, 1 and 2 in this order | r0 to (c, 0), r1 to (c, 1), r2 to (c, 2), where c = counter(r0) |

Every counter that rule B gives in any source is a baseline group (section 6.5). The record after r2 plays no part.
[documented: core/SPEC.md section 4.4] [observed behaviour: B3 (S01, S20), B4, B5]

### 5.5 Rule C

| Window | Test | Coordinates given |
|---|---|---|
| four consecutive usable records r0, r1, r2, r3 | `phase_known` in all four, with phases 0, 1, 2 and 0; `counter_known` in r0 and r3; `(counter(r3) - counter(r0)) mod 2^32` equals 1 | r1 to (counter(r0), 1), r2 to (counter(r0), 2) |

In r1 and r2 only packet 0 has to be good, since it holds the phase. The difference is taken modulo 2^32, so counter 0
after `0xFFFFFFFF` passes the test; any other difference fails it. Rule A gives r0 and r3 their coordinates.
[documented: core/SPEC.md section 4.5] [observed behaviour: B3 (S07, S08, S09, S17, S21), B4, B5]

### 5.6 Offering packets

When a rule gives record r the coordinate (c, p), every good packet k of r is offered, with its 179-byte body, to the
pool at (c, p, k). By the tests of sections 5.3 to 5.5, at most two windows can give one record a coordinate:
rules A and B for a phase-0 record, and rules B and C for a phase-1 or phase-2 record. They always give the same one:
rules A and B both take the counter of the phase-0 record itself, and rules B and C the counter of the phase-0 record
that stands one place before a phase-1 record, or two places before a phase-2 record. Offering a body that the pool
already holds at that place changes nothing. [observed behaviour: B4, B5]

`records_assigned` is the number of records of a source that received a coordinate from at least one window, summed
over the sources. [observed behaviour: B2, B3]

From the tests above it follows that no coordinate goes to: a record whose packet 0 is bad (its phase is unknown); a
record of phase 0 with a bad packet 3 (its counter is unknown); a phase-1 or phase-2 record that no accepted window of
rule B or C covers; a record whose phase is 3 to 15. [observed behaviour: B3 (S04, S17), B4, B5]

## 6. The pool

### 6.1 Several sources: packet-level pooling

The pool collects the good packets that the salvage of every source offers (section 5), keyed by
(counter, phase, packet position). Packets of different records, and of different sources, fill the places of one
coordinate together. A body that arrives again, equal byte for byte, is kept once. [documented: core/SPEC.md
section 6.1] [observed behaviour: B3 (S11, S12, S19), B6, B8 (set pool)]

Packet-level pooling is the merge rule of these vectors. Whether it is the normative rule of ABI v1, or the unit-level
merge of section 8, is an open question for the owner. [design]

### 6.2 Assembly

A coordinate with a body at each of the four packet positions is joined into a unit, the bodies in position order.
[documented: core/SPEC.md section 5.1] [observed behaviour: B3 (S12)]

### 6.3 Quarantine

Two good bodies offered at the same (c, p, k) that are not equal byte for byte put coordinate (c, p) in quarantine. A
coordinate in quarantine stays there for the rest of the run: it gives neither a unit nor a packet row, and its pair
[c, p] is listed in `conflicts`. Bad packets are never offered, so they cannot cause a quarantine. Whether a coordinate
is in quarantine depends only on the set of bodies offered, so the order of the sources and of their records does not
change the result. [documented: core/SPEC.md section 5.2] [observed behaviour: B3 (S13, S14, S15), B6, B8 (set pool)]

### 6.4 Reassembly failure

A coordinate that is not in quarantine and has a body at all four positions, but whose joined unit has a wrong unit
CRC, gives neither a unit nor a packet row and adds 1 to `reassembly_failures`. Its bodies always come from two or more
records: one record whose four packets are good but whose unit CRC is wrong is unusable (section 5.2) and offers
nothing. [documented: core/SPEC.md section 5.3] [observed behaviour: B3 (S16), B6, B8 (set pool)]

### 6.5 Groups

| Term | Counters it covers |
|---|---|
| complete group | a unit exists for each of phases 0, 1 and 2 |
| baseline group | rule B gave the counter in at least one source; each counter is counted once |
| extra group | a complete group that is not a baseline group |
| missing baseline group | a baseline group that is not complete at the end of the run, for example because one of its coordinates is in quarantine |

[documented: core/SPEC.md section 5.4] [observed behaviour: B3 (S01, S13, S19), B6, B8 (set pool)]

## 7. Outputs of a run and the report

A run over a set of sources gives:

- Units: every assembled unit whose unit CRC is right, with its coordinate, sorted by counter and then phase, as
  unsigned numbers.
- Packet rows: one row per coordinate that is not quarantined, has at least one good packet and did not fail
  reassembly. A row has the coordinate, a 4-bit mask `ok` (bit k set when position k holds a body) and the bodies
  present. A unit's coordinate has a row with `ok = 15`. Rows are sorted like units.
- The report, with these fields:

| Field | Meaning |
|---|---|
| `files` | the number of sources |
| `records_read` | records read from all sources (section 3), whatever their length |
| `records_assigned` | section 5.6 |
| `units` | the number of units |
| `packet_rows` | the number of packet rows |
| `complete_groups` | section 6.5 |
| `baseline_groups` | section 6.5 |
| `extra_groups` | section 6.5 |
| `missing_baseline` | the missing baseline counters, sorted |
| `conflicts` | the quarantined coordinates as [counter, phase] pairs, sorted |
| `reassembly_failures` | section 6.4 |
| `rejected` | `{"bad_unit_crc": n, "unexpected_header": m}`, section 5.2 |
| `truncated_tails` | the ignored tails of section 3, in source order |

[observed behaviour: B2, B3, B4, B5, B6, B8] [design: the field names]

The oracle's own output has no count of records read and no words digest. In the vectors, `records_read` is counted
from the input files by the rules of section 3, and the words digest (`HARNESS.md` section 3) is computed from the
units; both are done by the vector converter, not by the oracle. [design]

The order of units and rows is the numeric order of the counter. For a dump this is the order the vectors use. A live
host that sees the counter wrap orders groups as `KCBS-ABI.md` says. [design]

[`HARNESS.md`](HARNESS.md) gives the JSON (JavaScript Object Notation) form of these outputs and the digests that the
vectors compare.

## 8. Unit-level merge (an option)

Unit-level merge joins finished sets of units, each held by coordinate: for example the units of several sources
salvaged one at a time, or units that a host hands over without packets. [documented: scripts/merge_transports.py,
scripts/group_store.py and core/SPEC.md section 6.2]

| A coordinate is held by | The merged set holds |
|---|---|
| one input | that input's unit; when the input holds more than one unit for it, the first |
| two or more inputs whose units are all equal byte for byte | that unit |
| two or more inputs whose units are not all equal | nothing: the coordinate is left out |

The merged set is sorted by counter, then phase, and is the same whatever the order in which the inputs are given.
[design]

The merge sees whole units only. It cannot combine the partial packets of different sources, so it can give fewer units
than packet-level pooling of the same sources. [documented: core/SPEC.md section 6.1 (on five recordings
of 2026-12-04, pooling gave 2,545 units and unit merge 2,540)]

ABI v1 defines no report fields, counters or vectors for unit-level merge; they wait for the owner's decision on the
merge rule ([`README.md`](README.md) section 5.1, item 1). [design]

## 9. The 60 words of a group

A unit holds 20 words in 5 cycles of 4 positions. For cycle c (0 to 4) and position r (0 to 3), the 32 payload bytes
of the word are `du[b:b+32]`, where

```
b = 131 * c + {7, 40, 73, 106}[r]
```

For r = 0 the mode byte of the word is `du[2 + c]`; for r = 1, 2 and 3 it is `du[b - 1]`, the byte just before the
payload. A word is the 33 bytes mode byte followed by payload. Word w of a group (w = 0 to 59) is cycle c and position r
of the unit with phase p, where `w = 20 p + 4 c + r`. The 20 words of a unit use exactly `du[2:662]`. [documented:
core/SPEC.md section 7; docs/glossary.md, entry "Word"]

A word is one EVS frame at 13.2 kbit/s: 264 bits, 33 bytes, 20 ms. A group of 60 words is 1.2 s.
[documented: 3GPP TS 26.445 V19.1.0 Annex A.2.1 Table A.1 (264 bits at 13.2 kbit/s), clause 4.1 (20 ms frames)]

The mode byte is sent in clear. Payload bytes 0, 3, 6, ..., 30 are sent masked; unmasking is layer L2. L1 hands out
the words as they were sent. [documented: docs/glossary.md, entries "Mode byte and mode classes" and "Mask"]

### 9.1 Word states

L1 gives each word a state and a 33-bit known mask (bit 0 for the mode byte, bit i for payload byte i - 1). Byte i of a
word is known when the packet that holds it is present: the byte at unit offset `o` lies in packet `o // 179`.

| State | Value | When |
|---|---|---|
| lost | 0 | no byte of the word is known |
| exact | 1 | all bytes known and the payload unmasked by an accepted key; never given by L1 |
| masked-unknown | 2 | all 33 bytes known, payload still masked |
| partial | 3 | some bytes known, not all |
| estimated | 4 | reserved for a later stage; never given by L1 |

For a coordinate with a unit, all 20 words are masked-unknown. For a coordinate with a packet row and no unit, each
word is masked-unknown, partial or lost by its known mask. For a coordinate with neither, all 20 words are lost. A
byte that is not known is 0 in the word that L1 hands out. [design: the value 0]
[documented: docs/upstream-hosts-2026-12-05.md, section "Interface sketch" (states 0 to 3)] [design: value 4 and the
rule for packet rows]

## 10. G.192 and MIME output

### 10.1 Which frames are good

An output stream holds one frame per word: the 60 words of each group in word order, and the groups in the order they
are handed out. Short gaps are filled so that time is kept. Each group is compared with the group written just before
it, also when that one was a step backward: when its counter is ahead of that group's by d (as unsigned 32-bit
numbers, 1 < d < 2^31), the d - 1 missing groups give 60 bad frames each, but only when d - 1 is at most 64
(about 77 s). A larger jump forward, or a step backward, inserts nothing. A group with the same counter as the one
before it (d = 0) inserts nothing, and its frames are written like any other group's. A group handed out a second time
(`KCBS-ABI.md` section 4) is compared in the same way, so when it follows its first copy directly, d is 0. The first
group of a stream has nothing inserted before it. A writer can also be told that a new count starts (a new epoch,
`KCBS-ABI.md` section 4.4), as `kcbsd` is at each `KCBS_EV_EPOCH` event (`KCBSD-CLI.md` section 4.1); it then inserts
nothing before the next group. [design]

A word is written as a good frame only when its state is exact. Every other word is written as a bad frame. With L1
alone no word is exact, so every frame is bad. Later specs may define other policies; this spec defines none. [design]

### 10.2 G.192

Each frame is a sequence of 16-bit words, little-endian:

- good frame: `0x6B21`, then the length `264`, then 264 words, one per bit of the 33 bytes in order, most significant
  bit of each byte first: `0x0081` for a 1 bit and `0x007F` for a 0 bit;
- bad frame: `0x6B20`, then the length `0`, and no bit words.

A good frame is 532 bytes and a bad frame 4 bytes. There is no file header. [documented: the `write_g192` function of
scripts/group_key_audit.py (all of this); ITU-T (the standardization sector of the International Telecommunication
Union) G.192 (03/96) Annex B.2 (the bit words `0x007F` and `0x0081`, `0x6B21` to `0x6B2F` as synchronisation
words, `0x6B20` as the bad-frame indicator)] G.192 itself does not fix the byte order of a file or the meaning of
length 0; both come from the project's writer.

### 10.3 MIME storage

The file starts with the 11 ASCII bytes `#!EVS_MC1.0` and a line feed, 12 bytes in
all (`23 21 45 56 53 5f 4d 43 31 2e 30 0a`), then the channel count as an unsigned 32-bit big-endian
integer, `00 00 00 01`. Then each frame, in order:

- good frame: the table-of-contents byte `0x04`, then the 33 bytes;
- bad frame: the table-of-contents byte `0x0E` alone.

[documented: 3GPP TS 26.445 V19.1.0 Annex A.2.6 (file header, one frame per frame-block, each frame starting with its
table-of-contents byte, lost frames stored as SPEECH_LOST), A.2.2.1.2 and Table A.4 (`0100` is 13.2 kbit/s, `1110` is
SPEECH_LOST)] [design: the header's line feed, the F bit 0 in stored frames, and SPEECH_LOST with no payload bytes;
TS 26.445 states none of the three outright]

The specification prints the header string with a line feed but gives an 11-byte hex value without it. This spec takes
the 12-byte string. Checking it against a decoder is an open question. [design]

## 11. L1 counters

These counters describe one run, or one live context since it was opened. `STATUS-JSON.md` reports them. The
counters `conflicts` and `missing_baseline` are the lengths of the report lists of the same names (section 7).

| Counter | Meaning |
|---|---|
| `records_read` | section 7 |
| `records_assigned` | section 5.6 |
| `rejected_bad_unit_crc`, `rejected_unexpected_header` | section 5.2 |
| `records_odd_length` | records whose length is not 728 [design] |
| `packets_good`, `packets_bad` | packets of 728-byte records by their CRC [design] |
| `units` | units assembled with a right CRC |
| `packet_rows` | section 7 |
| `conflicts` | quarantined coordinates |
| `reassembly_failures` | section 6.4 |
| `complete_groups`, `baseline_groups`, `extra_groups`, `missing_baseline` | section 6.5 |
| `words_lost`, `words_masked_unknown`, `words_partial` | word states over the groups handed out (section 9.1) [design] |

The groups handed out are the counters at which the pool holds at least one body, quarantined or not: in a live
context, the held groups once they are final (`KCBS-ABI.md` section 4). A coordinate of such a group with no unit and
no packet row gives 20 lost words. [design]

## 12. Limits

- The oracle is the only evidence for sections 5.1 to 5.6 and for the coordinate-wide quarantine of section 6.3.
  Black-box runs B4 and B5 cover every sequence of three records over 14 kinds of record and every sequence of four
  records over 9 kinds; B6 covers 300 random cases of one to three sources, and B8 covers 300 random cases of two to
  four sources that receive the same groups (set `pool`), which B9 confirms with agent A's own model.
- Phase values 3 to 15 are never assigned; nothing gives them a meaning.
- Aligning a source that has no phase-0 unit by trailer fragments or receive time is not part of these rules.
