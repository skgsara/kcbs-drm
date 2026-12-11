<!-- SPDX-License-Identifier: GPL-2.0-or-later -->
# KCBS-2 L1 format

Status: WIP (unreviewed).

This file specifies layer L1 of the KCBS-2 decoder: the bytes of the stream, how records of one or more sources are
turned into data units and groups, and the 60 words of a group. It is complete on its own: an implementer needs no
other file of this repository. The live behaviour of the library (pushing records one by one, finality, eviction) is
in [`KCBS-ABI.md`](KCBS-ABI.md). The test vectors are in [`../vectors/`](../vectors/).

KCBS-2 is the second programme of the Korean Central Broadcasting Station, broadcast in DRM (Digital Radio Mondiale)
on shortwave. Its audio is EVS (Enhanced Voice Services, a 3GPP codec) at 13.2 kbit/s, carried as a DRM data service
in packet mode.

## 1. Scope, terms and evidence labels

### 1.1 Scope

Specified here: the CRC; packets, records and data units; the dump container; detecting the KCBS-2 service; salvage of
the records of one source; pooling packets from several sources, with quarantine of conflicting copies and the check
of assembled units; groups; the report of a run; the unit-level merge option; the 60 words of a group and their
states; G.192 and MIME output of frames; the L1 counters.

Not specified here: the text records in the unit tail, keys and unmasking (layer L2, a later spec); EVS decoding
(layer L3); anything about demodulating DRM.

### 1.2 Terms

- Source: one ordered sequence of records from one receiver: a dump file, or one live input (see `KCBS-ABI.md`).
- Record: the 728 bytes of one 400 ms DRM logical frame of the KCBS-2 stream (section 2.3).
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
  expected outputs of the vectors.

All multi-byte integers are big-endian unless a section says otherwise. `x[a:b]` means bytes `a` to `b - 1` of `x`.

### 1.3 Evidence labels

Every rule carries one or more labels:

- [documented: where]: stated in a document of this repository or in a public standard, named in the label.
  `PROVENANCE.md` lists each with its version or hash.
- [observed behaviour: run]: known from runs of the oracle as a black box on inputs built for the purpose (runs B1 to
  B7), or from agent A's own reading of the bundled dumps (R1). Both are defined in `PROVENANCE.md`, section
  "Black-box runs"; a vector id (for example S05) names the vector that pins the rule.
- [design]: a choice made in this spec, not taken from the oracle or a document. Each design choice that the owner
  has not yet confirmed is listed in [`README.md`](README.md), section 5, "Open questions for the owner".

An implementer does not need to open any source named in a label. The labels say where a rule comes from; the rule
itself is stated in full here.

## 2. Constants, CRC, packets, records and units

### 2.1 CRC-16

The CRC of packets and units is CRC-16 with polynomial `0x1021` (x^16 + x^12 + x^5 + 1), initial value `0xFFFF`, no
bit reflection (most significant bit first), and a final XOR with `0xFFFF`. The CRC of the nine ASCII bytes `123456789`
is `0xD64E`. A stored CRC is two bytes, big-endian.
[documented: core/SPEC.md section 2.1; ETSI ES 201 980 V4.3.1 clause 6.6.1.0 and Annex D] [observed behaviour: R1]

### 2.2 Packet

A packet is 182 bytes: a header byte, a body of 179 bytes and a CRC of 2 bytes over the header and the body.

```
offset  size  field
0       1     header
1       179   body
180     2     crc   CRC-16 of bytes 0..179
```

The header bits, most significant first, are: first flag (bit 7), last flag (bit 6), packet id (bits 5-4), padding
flag (bit 3), continuity index (bits 2-0).
[documented: ETSI ES 201 980 V4.3.1 clause 6.6.1.1; bit positions from its clause 3.4]

The four packets of a KCBS-2 record have the expected headers `0x80`, `0x01`, `0x02` and `0x43`, in positions 0
to 3: packet id 0, no padding, continuity index 0 to 3, the first flag on packet 0 and the last flag on packet 3.
[documented: core/SPEC.md section 2.2; examples/nov28/standard-service-audit/README.md, section "Packet boundaries"]
[observed behaviour: R1 (every one of the 16,660 good packets of the six bundled dumps has the expected header)]

L1 uses the header byte only to compare it with the expected header (section 5.1). It does not use the continuity
index or the flags for anything else. [design]

### 2.3 Record

A record is 728 bytes: packets 0 to 3 at offsets 0, 182, 364 and 546. Each record is one 400 ms logical frame of DRM
stream 0. [documented: core/SPEC.md section 2.3; examples/nov28/standard-service-audit/receipt.json (SDC type 0,
stream 0: 0 bytes in part A, 728 in part B); ETSI ES 201 980 V4.3.1 clause 4.4.2.2 (400 ms frames)]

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

The phase of a unit is `du[1] >> 4`. Only the values 0, 1 and 2 have a meaning; a unit with another phase value is
never assigned (section 5). [documented: core/SPEC.md section 2.4] [observed behaviour: B3 (S17), B4]

The counter is the unsigned 32-bit integer `du[664:668]` (big-endian) of a phase-0 unit. The same bytes in a phase-1 or
phase-2 unit have no meaning and are ignored. The counter steps by one per group, every 1.2 s, and wraps from
`0xFFFFFFFF` to `0`. [documented: core/SPEC.md section 2.4] [observed behaviour: B3 (S09)]

A group is the three units with phases 0, 1 and 2 of one counter. In the broadcast, the records of a group follow each
other in the order phase 0, 1, 2, and the phase-0 record of the next counter comes next. [documented: core/SPEC.md
section 2.4; examples/nov28/standard-service-audit/README.md] [observed behaviour: R1]

A source can repeat groups it has already delivered. Each of the six bundled dumps has one backward step of the
counter, of 66 to 243 counters, after which 54 to 81 earlier groups come again; every repeated phase-0 unit is
byte-identical to its first copy. Byte-identical copies are one copy (section 6.1), so repeats change nothing.
[observed behaviour: R1]

## 3. Dump container

A dump file is a sequence of records, each stored as a 4-byte length `n` (unsigned, little-endian) followed by `n`
bytes. Normally `n` is 728. [documented: core/SPEC.md section 2.5; dumps/README.md] [observed behaviour: R1, B2]

A reader takes the file from the start:

1. If no bytes are left, the file ends normally. An empty file is valid and holds no records.
   [observed behaviour: B3 (S02)]
2. If 1 to 3 bytes are left, the file ends in a truncated header.
3. Otherwise it reads `n`. If `n` is 0 or more than 1,048,576, the file has a bad record length. This check comes
   before the check of the bytes left, so a length of 1,048,577 followed by 10 bytes is a bad record length, also when
   truncated tails are allowed. [observed behaviour: B3 (S24, S25)]
4. If fewer than `n` bytes follow the length, the file ends in a truncated record.
   [observed behaviour: B3 (S26)]
5. Otherwise the `n` bytes are the next record. A record of any length from 1 to 1,048,576 is read; a record whose
   length is not 728 is unusable (section 5.2) and is counted in `records_read`. [observed behaviour: B3 (S10, S23)]

A bad record length is always an error: the run fails and gives no output. A truncated header or a truncated record is
an error unless the run allows truncated tails. When it does, the rest of that file is ignored, the records before it
are used, and the tail is listed in the report (section 7) with: the source index, the index of the record that would
have come next, its kind (`header` or `payload`), the declared length `n` (for `payload` only) and the number of bytes
present (after the length field, for `payload`). [observed behaviour: B3 (S26 to S29)]

The error names in the vectors are `bad_record_length`, `truncated_header` and `truncated_record`. [design]

## 4. Detecting the KCBS-2 service

### 4.1 What the DRM signalling declares

All passing FAC (fast access channel) and SDC (service description channel) blocks of five recordings from 2026-11-27
and 2026-11-28 declared the following. [documented: examples/nov28/standard-service-audit/receipt.json and README.md]

- FAC: one service, service identifier `0xA00002`, short id 0, a data service (audio/data flag 1) with service
  descriptor 0, both conditional-access flags 0, reconfiguration index 0; number-of-services code 1 (one data
  service). Channel parameters: spectrum occupancy 3 (10 kHz), MSC mode 3 (16-QAM), SDC mode 0, interleaver depth
  flag 1.
- SDC type 0 (multiplex description), raw entity `06 01 00 02 d8`: protection levels 0 (part A) and 1 (part B); one
  stream, stream 0, with 0 bytes in part A and 728 bytes in part B.
- SDC type 5 (application information), raw entity `08 50 c1 b3 00 00`: short id 0, stream id 0, packet mode, data
  unit indicator 1 (data units), packet id 0, enhancement flag 0, application domain 1, packet length 179, and two
  bytes of application data, both 0.
- SDC type 1 (label), short id 0: the UTF-8 label `조선중앙제2라지오방송`.

Application domain 1 is the DAB (Digital Audio Broadcasting) domain [documented: ETSI TS 101 968 V1.4.1 clause 4.3.1
Table 2, as cited in docs/upstream-onair-2026-12-11.md]. A receiver that reads a DAB user application type from the
application data gets `0x000`, which the DAB registry lists as "reserved for future definition" [documented:
docs/upstream-hosts-2026-12-05.md; ETSI TS 101 756 V2.5.1 clause 5.10 Table 16]. This is why stock receivers drop the
service as unsupported.

On air, a packet is the packet length plus 3 bytes: 179 + 3 = 182, and 728 / 182 = 4 packets per logical frame.
[documented: ETSI ES 201 980 V4.3.1 clauses 6.4.3.6 and 6.6.0]

### 4.2 The match rule

A host that parses the SDC calls the service KCBS-2 when, for one data service, all of these hold [design]:

1. its SDC type 5 entity has packet mode 1, data unit indicator 1 and packet length 179;
2. its application domain is 1;
3. its application data is at least two bytes long and its first two bytes are `00 00`;
4. the SDC type 0 description of its stream gives part A + part B = 728 bytes.

The service identifier (`0xA00002`) and the label are reported but are not part of the match, so that a change of
identifier does not stop decoding. The packet id is not part of the match either. Whether the service identifier
should be required is an open question for the owner. [design]

`kcbs_is_kcbs2()` in `kcbs.h` applies this rule (see `KCBS-ABI.md`). Its vectors are in `../vectors/detect/`.

### 4.3 Detection from the bytes alone

A dump has no signalling. A source is called KCBS-2 by its bytes once salvage (sections 5 and 6) gives at least one
unit whose unit CRC is right. Before that, the source is "unconfirmed". L1 does not use the bytes to reject a source;
a host decides what to do with an unconfirmed source. [design]

## 5. Salvage within one source

Salvage looks at each source on its own. It reads the records of the source in order and assigns some of them to
coordinates. A rule looks at a window of up to four consecutive records of one source: two records are
consecutive when no record of the source lies between them. A window never contains records of two sources.
[observed behaviour: B3 (S18), B4, B5]

For a dump, the records are consecutive in file order. For live input, `KCBS-ABI.md` says when two pushed records are
consecutive (a gap in the sequence numbers breaks every window). [design]

### 5.1 Facts about one record

For a record of 728 bytes:

- `ok[k]` is true when packet `k` is good (its CRC is right), for k = 0 to 3.
- `anomaly` is true when some good packet `k` has a header byte other than the expected header of position `k`.
  The header of a bad packet does not matter. [observed behaviour: B3 (S06), B4]
- `phase_known` is `ok[0]`, and then `phase = du[1] >> 4`, where `du` is the four bodies joined.
- `counter_known` is `ok[3]`, and then `counter = du[664:668]` (big-endian). It is used for phase-0 records only.
- `all_good` is `ok[0] and ok[1] and ok[2] and ok[3]`. When `all_good` holds, `unit_ok` is true when the unit CRC of
  `du` is right.

[documented: core/SPEC.md section 4.1] [observed behaviour: B3, B4, B5]

### 5.2 Usable, intact and rejected records

A record is unusable when any of these holds:

1. its length is not 728;
2. `anomaly`;
3. `all_good` and not `unit_ok`.

Every other record is usable. A usable record with `all_good` is intact.
[observed behaviour: B3 (S05, S06, S10, S20, S21), B4, B5]

An unusable record still counts as a record of the source: it breaks every window that contains it.
[observed behaviour: B3 (S10, S21)]

A 728-byte unusable record is rejected and counted under one reason: `unexpected_header` when `anomaly` holds,
otherwise `bad_unit_crc`. The header reason wins when both hold. A record of another length is not counted under either
reason. Each record counts once. [observed behaviour: B3 (S05, S06, S22, S23)]

### 5.3 Rule A: a phase-0 record on its own

A usable record with `phase_known`, phase 0 and `counter_known` is assigned to (counter, 0). Its packets 1 and 2 may be
bad. [documented: core/SPEC.md section 4.3] [observed behaviour: B3 (S03, S04), B4, B5]

### 5.4 Rule B: three intact records

Three consecutive intact records with phases 0, 1 and 2 are assigned to (c, 0), (c, 1) and (c, 2), where c is the
counter of the first. The counter c is a baseline group. Rule B looks at these three records only: what follows
them does not matter. [documented: core/SPEC.md section 4.4] [observed behaviour: B3 (S01, S20), B4, B5]

### 5.5 Rule C: records 0, 1, 2, 0

Four consecutive usable records r0, r1, r2, r3 with `phase_known` in all four, phases 0, 1, 2 and 0, `counter_known`
in r0 and r3, and `(counter(r3) - counter(r0)) mod 2^32 = 1`: r1 is assigned to (counter(r0), 1) and r2 to
(counter(r0), 2). Packets 1 to 3 of r1 and r2 may be bad; packet 0 is needed for the phase. The step from `0xFFFFFFFF`
to 0 is a difference of 1. Any other difference assigns nothing by this rule. r0 and r3 are assigned by rule A.
[documented: core/SPEC.md section 4.5] [observed behaviour: B3 (S07, S08, S09, S17, S21), B4, B5]

### 5.6 What an assignment does, and what assigns nothing

Assigning a record to (c, p) offers each of its good packets `k` to the pool at (c, p, k), with its 179-byte body.
A record can be assigned by more than one window; all of them give it the same coordinate (rules B and C both take the
counter of the phase-0 record just before a phase-1 record, and of the one two places before a phase-2 record).
Offering the same body again changes nothing. [observed behaviour: B4, B5]

`records_assigned` counts, per source, the records assigned at least once, and sums over the sources.
[observed behaviour: B2, B3]

Nothing is assigned to: a record whose packet 0 is bad; a phase-0 record whose packet 3 is bad; a phase-1 or phase-2
record that is not inside a rule-B or rule-C window; a record whose phase value is not 0, 1 or 2.
[observed behaviour: B3 (S04, S17), B4, B5]

## 6. The pool

### 6.1 Several sources: packet-level pooling

Each source is salvaged on its own (section 5). The good packets that all sources offer go into one pool, keyed by
(counter, phase, packet position). Packets from different records and different sources combine. Byte-identical copies
are one copy. [documented: core/SPEC.md section 6.1] [observed behaviour: B3 (S11, S12, S19), B6]

Packet-level pooling is the merge rule of these vectors. Whether it is the normative rule of ABI v1, or the unit-level
merge of section 8, is an open question for the owner. [design]

### 6.2 Assembly

A coordinate whose four packet positions all hold a body is assembled into a unit: the four bodies joined in position
order. [documented: core/SPEC.md section 5.1] [observed behaviour: B3 (S12)]

### 6.3 Quarantine

When two good bodies offered at the same (c, p, k) differ, the whole coordinate (c, p) is quarantined: it gives no
unit and no packet row, whatever else arrives, and it is listed in `conflicts`. A bad packet never conflicts with
anything, because bad packets are not offered. The result does not depend on the order of the sources or the records.
[documented: core/SPEC.md section 5.2] [observed behaviour: B3 (S13, S14, S15), B6]

### 6.4 Reassembly failure

A coordinate that is not quarantined, holds all four positions and whose assembled unit fails the unit CRC gives no unit
and no packet row. It is counted in `reassembly_failures`. This happens only when the packets came from different
records, since an intact record with a wrong unit CRC is unusable (section 5.2).
[documented: core/SPEC.md section 5.3] [observed behaviour: B3 (S16), B6]

### 6.5 Groups

- A complete group is a counter that has units for phases 0, 1 and 2.
- The baseline groups are the counters that rule B hit in at least one source, each counted once.
- An extra group is a complete group that is not a baseline group: pooling completed it.
- A missing baseline group is a baseline group that is not complete at the end, for example because a conflict
  quarantined one of its coordinates.

[documented: core/SPEC.md section 5.4] [observed behaviour: B3 (S01, S13, S19), B6]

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

[observed behaviour: B2, B3, B4, B5, B6] [design: the field names]

The order of units and rows is the numeric order of the counter. For a dump this is the order the vectors use. A live
host that sees the counter wrap orders groups as `KCBS-ABI.md` says. [design]

[`HARNESS.md`](HARNESS.md) gives the JSON form of these outputs and the digests that the vectors compare.

## 8. Unit-level merge (an option)

Unit-level merge combines finished unit sets, for example the units of several sources salvaged one by one, or units
that a host delivers without packets. [documented: scripts/merge_transports.py and scripts/group_store.py]

1. Units are keyed by (counter, phase).
2. Within one input, the first unit of a key wins.
3. When two or more inputs hold a key and their units differ, the key is dropped from the result and counted.
4. Identical units are one unit.
5. The result does not depend on the order of the inputs and is sorted by counter and phase.

The merge works on units only: partial packets are not combined, so it can give fewer units than packet-level pooling
of the same sources. [documented: core/SPEC.md section 6.1 (pooling gave 2,545 units and unit merge 2,540 on five
recordings of 2026-12-04)]

The vectors of this batch test packet-level pooling only. Vectors for unit-level merge are an open item. [design]

## 9. The 60 words of a group

A unit holds 20 words in 5 cycles of 4 positions. For cycle c (0 to 4) and position r (0 to 3), the 32 payload bytes
of the word are `du[b:b+32]` with

```
b = {7, 40, 73, 106}[r] + 131 * c
```

and its mode byte is `du[2 + c]` for r = 0 and `du[b - 1]` for r = 1, 2 and 3. A word is the 33 bytes mode byte
followed by payload. Word w of a group (w = 0 to 59) is cycle c and position r of the unit with phase p, where
`w = 20 p + 4 c + r`. The 20 words of a unit use exactly `du[2:662]`. [documented: core/SPEC.md section 7;
docs/glossary.md, entry "Word"]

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

An output stream has one frame per 20 ms slot, in time order: the 60 words of each group in word order, and the groups
in the order they are handed out. When the next group's counter is ahead of the last one's by d (as unsigned 32-bit
numbers, 1 < d < 2^31), the d - 1 missing groups give 60 bad frames each, so that time is kept, but only when d - 1 is
at most 64 (about 77 s). A larger jump forward, or a step backward, inserts nothing. [design]

A word is written as a good frame only when its state is exact. Every other word is written as a bad frame. With L1
alone no word is exact, so every frame is bad. Later specs may define other policies; this spec defines none. [design]

### 10.2 G.192

Each frame is a sequence of 16-bit words, little-endian:

- good frame: `0x6B21`, then the length `264`, then 264 words, one per bit of the 33 bytes in order, most significant
  bit of each byte first: `0x0081` for a 1 bit and `0x007F` for a 0 bit;
- bad frame: `0x6B20`, then the length `0`, and no bit words.

A good frame is 532 bytes and a bad frame 4 bytes. There is no file header.
[documented: the `write_g192` function of scripts/group_key_audit.py (all of this); ITU-T G.192 (03/96) Annex B.2
(the bit words `0x007F` and `0x0081`, `0x6B21` to `0x6B2F` as synchronisation words, `0x6B20` as the bad-frame
indicator)] G.192 itself does not fix the byte order of a file or the meaning of length 0; both come from the project's
writer.

### 10.3 MIME storage

The file starts with the 12 ASCII bytes `#!EVS_MC1.0` and a line feed (`23 21 45 56 53 5f 4d 43 31 2e 30 0a`), then the
channel count as an unsigned 32-bit big-endian integer, `00 00 00 01`. Then each frame, in order:

- good frame: the table-of-contents byte `0x04`, then the 33 bytes;
- bad frame: the table-of-contents byte `0x0E` alone.

[documented: 3GPP TS 26.445 V19.1.0 Annex A.2.6 (file header, one frame per frame-block, each frame starting with its
table-of-contents byte, lost frames stored as SPEECH_LOST), A.2.2.1.2 and Table A.4 (`0100` is 13.2 kbit/s, `1110` is
SPEECH_LOST)] [design: the header's line feed, the F bit 0 in stored frames, and SPEECH_LOST with no payload bytes;
TS 26.445 states none of the three outright]

The specification prints the header string with a line feed but gives an 11-byte hex value without it. This spec takes
the 12-byte string. Checking it against a decoder is an open question. [design]

## 11. L1 counters

These counters describe one run, or one live context since it was opened. `STATUS-JSON.md` reports them.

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

## 12. Limits

- The oracle is the only evidence for sections 5.1 to 5.6 and for the coordinate-wide quarantine of section 6.3.
  Black-box runs B4 and B5 cover every sequence of three records over 14 kinds of record and every sequence of four
  records over 9 kinds, and B6 covers 300 random cases of one to three sources.
- Phase values 3 to 15 are never assigned; nothing gives them a meaning.
- Aligning a source that has no phase-0 unit by trailer fragments or receive time is not part of these rules.
