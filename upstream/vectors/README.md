<!-- SPDX-License-Identifier: GPL-2.0-or-later -->
# Test vectors for libkcbs-core, kcbsd and KCBX

Status: layer-L1 vectors reviewed and confirmed by the owner on 2026-12-13 (rounds 29 and 30); layer-L2 vectors
(`text/`, `l2/`, and KCBX L2 cases `K08`, `K09`, `R21`, `R22`) accepted by the independent verifier (L2 rounds 1
and 2), awaiting owner review.

This folder holds the test vectors of the specification in [`../spec/`](../spec/), the programs that make them, and
the tables that say how each vector was checked. An implementer needs only `../spec/` and this folder. Vectors are
JSON (JavaScript Object Notation) files; digests are SHA-256 (Secure Hash Algorithm, 256 bits) in lower-case hex.

## 1. Licences

- The programs (`kcbsvec.py`, `gen_vectors.py`, `gen_formats.py`, `gen_l2_vectors.py`, `oracle_convert.py`,
  `blackbox.sh`) and this file: GPL-2.0-or-later (the GNU General Public License, version 2 or later). Whether the
  part that makes MIT vectors should itself be MIT is an open question ([`../spec/README.md`](../spec/README.md)
  section 5.2, item 26).
- Each vector file carries the licence of the spec it tests in its `license` key: MIT for `kcbx/`
  (it tests [`KCBX.md`](../spec/KCBX.md)), GPL-2.0-or-later for the rest.

## 2. Programs

| File | What it does |
|---|---|
| `kcbsvec.py` | building blocks: the CRC-16 (cyclic redundancy check), packets, records, the dump container, the 60-word layout and the digests of [`HARNESS.md`](../spec/HARNESS.md) section 3; written from `L1-FORMAT.md`; standard library only |
| `gen_vectors.py` | the L1 salvage vectors (`l1/`, `l1/sets/`, `recorded/`) |
| `gen_formats.py` | the words, G.192, MIME (Multipurpose Internet Mail Extensions), detection and KCBX vectors |
| `gen_l2_vectors.py` | the L2 scrolling text (`text/`) and key/acceptance/unmasking/solver (`l2/`) vectors |
| `oracle_convert.py` | converts the output folder of the salvage oracle into the result form of `HARNESS.md` section 2 |
| `blackbox.sh` | runs one command as a black box: standard output and standard error go to files, and only the exit status, an exception line or a command-line error line is printed |

### 2.1 Modes

Synthetic modes run nothing outside this folder and need only Python 3 and its standard library:

```
python3 -I -B gen_vectors.py check           # build S01 to S33; compare the case files, the set runs and l1/INDEX.json
python3 -I -B gen_vectors.py inputs SET OUTDIR # write the input files of set x3, x4, fuzz or pool
python3 -I -B gen_formats.py check           # build the format vectors and compare the stored files
python3 -I -B gen_formats.py write           # write words/, g192/, mime/, detect/ and kcbx/
python3 -I -B gen_l2_vectors.py check        # build text/ and l2/ vectors and compare the stored files
python3 -I -B gen_l2_vectors.py write        # write text/ and l2/
python3 -I -B gen_l2_vectors.py inputs OUTDIR # write the tiny synthetic KMTK model binary used by L205
```

Differential modes run repository scripts through `blackbox.sh` and need the full repository and NumPy:

```
python3 -B gen_vectors.py oracle WORKDIR     # run salvage_msc_packets.py on L1 cases and compare with intents
python3 -B gen_vectors.py write WORKDIR      # run L1 oracle across cases, sets and dumps and write l1/, recorded/
python3 -B gen_l2_vectors.py oracle WORKDIR  # run parse_text_records.py (no --extended) on T01 to T17 and group_text_keys.py on L201/L205
```

Only the spec side and the parity checkers run differential modes. An implementer or porter needs `gen_vectors.py
inputs` to rebuild `l1/sets/`, and `gen_l2_vectors.py inputs` (or `L204-kmtk-container-checks.json`) for the synthetic
KMTK model binary.

## 3. Folders and file formats

Every vector file is one JSON object with `license`, `spec` (the sections it tests), `description` and a name: `id`
in a vector file, `set` in a set file of `l1/sets/`. `spec` is a list in `l1/`, `l1/sets/` and `recorded/`, and a
string in the other folders. Each folder has an `INDEX.json` that lists its vectors with the SHA-256 of each file; the
digests of the set files are in `l1/INDEX.json`, under `sets`.

| Folder | Tests | Format |
|---|---|---|
| `l1/` | salvage, pooling, quarantine, the report (`L1-FORMAT.md` sections 3 to 7) | `HARNESS.md` section 4.1 |
| `l1/sets/` | the same, exhaustively (`x3`, `x4`) and at random (`fuzz`, `pool`) | `HARNESS.md` section 4.2; section 3.5 below |
| `recorded/` | the same, on the bundled dumps | `HARNESS.md` section 4.3 |
| `words/` | the 60 words of a group and their states (`L1-FORMAT.md` section 9) | section 3.1 |
| `g192/`, `mime/` | frame output (`L1-FORMAT.md` section 10) | section 3.2 |
| `detect/` | the detection rule (`L1-FORMAT.md` section 4.2, `KCBS-ABI.md` section 10) | section 3.3 |
| `kcbx/` | the KCBX wire format (including L2 `TEXT` and `GROUP` flags) | section 3.4 |
| `text/` | layer-L2 scrolling text-record grammar and streaming parser (`L2-FORMAT.md` section 7) | section 3.6 |
| `l2/` | layer-L2 idle message, KMTK format, Viterbi solver, rule LA/RF acceptance and unmasking (`L2-FORMAT.md` sections 3 to 6) | section 3.7 |

### 3.1 Words

`input` has `counter` and `phases`, a list of three entries for phases 0, 1 and 2. Each entry is `null`
(nothing at that coordinate), `{"unit": HEX}` (a unit of 716 bytes) or
`{"row": {"ok": MASK, "bodies": [B0, B1, B2, B3]}}` (a packet row, each body 179 bytes in hex or `null`). `expected` has
`words` (60 hex strings of 33 bytes, unknown bytes 0), `states` (60 values of `L1-FORMAT.md` section 9.1),
`known_masks` (60 integers, bit i set when byte i is known) and `words_sha256` (the SHA-256 of the 60 words joined).

### 3.2 G.192 and MIME

`input.groups` is the list of groups in the order they are handed out; each has `counter`, `words` (60 hex strings) and
`states` (60 values), and may have `new_count`: `true` when the writer is told before that group that a new count starts
(`L1-FORMAT.md` section 10.1). `expected` has `frames`, `good_frames`, `bytes`, `sha256` and `hex` of the whole output
file; `hex` is `null` when the file is longer than 8,192 bytes. The same eleven inputs are used for G.192 and for the
storage format of MIME type `audio/evs` (`G01` to `G11`, `M01` to `M11`). `G08` and `M08` hold two groups with one
counter and different words, a group handed out a second time; `G09` and `M09` fill a gap across the counter wrap;
`G10` and `M10` start at counter 5 and step back from 7 to 6, so that 8 is compared with 6; `G11` and `M11` start a new
count at 7002, and 7004 is compared with 7002 (`L1-FORMAT.md` section 10.1).

### 3.3 Detection

`input` holds the fields of `kcbs_sdc_info` by name, with `app_data` in hex. `expected` is `{"kcbs2": true}` or
`{"kcbs2": false}`.

### 3.4 KCBX

- `K01` to `K09`: one record each. `fields` holds the header fields, `payload_hex` the payload and `record_hex` the
  whole record. A writer must produce `record_hex` from `fields` and the payload; a reader must decode `record_hex` to
  `fields` and the payload. `K06` is a L1 `GROUP` record, `K08` is a layer-L2 `TEXT` record (`kind = 8`), and `K09` is a
  layer-L2 `GROUP` record with flags `0x0F` and exact role-0 words.
- `R01` to `R22`: reader cases, by the reader steps of `KCBX.md` section 2. `transport` is `"stream"` or
  `"datagram"`, and `input_hex` holds the bytes (on a datagram transport, one datagram). `R21` tests a stream of
  `TEXT`, L2 `GROUP` and `END`; `R22` tests a malformed `TEXT` payload length. `expected` is the reader result, with
  seven keys:
  - `records`: the records delivered in order, each a K vector id, or an object with the header fields and
    `payload_hex`;
  - `error`: `null`, or the reason a byte stream stopped (`bad_magic`, `bad_version`, `bad_header_bytes`,
    `bad_payload_bytes`, `bad_crc`);
  - `skipped_unknown`: records of unknown kinds skipped (`R08` keeps kind 7 unknown);
  - `dropped_crc`: records dropped for a wrong CRC-32;
  - `dropped_datagrams`: datagrams dropped by the header or length checks;
  - `dropped_layout`: records dropped because their payload does not fit the layout of their kind;
  - `truncated_bytes`: the bytes of a record cut off at the end of a byte stream.
- `S01`: source ids. `expected` lists names with their FNV-1a 32 hash (Fowler-Noll-Vo, variant 1a, 32 bits) and their
  source id; the last name hashes to 0, so its source id is 1.
- `C01`: the CRC-32 check value of the ASCII (American Standard Code for Information Interchange) bytes `123456789`.

### 3.5 Record kinds of the generated sets

The set descriptions name record kinds by letter. Each letter is one record at one slot of the broadcast; slot s has
phase s mod 3 and counter base + s div 3, and the base differs per run (per file in `x3` and `x4`). "Packets" lists the
packets whose CRC is right, in position order 0 to 3.

| Letter | Record |
|---|---|
| `F` | all four packets good, unit CRC right (intact) |
| `A` | packets 0 and 3 good |
| `P` | packet 0 good |
| `Q` | packet 3 good |
| `T` | packets 0, 2 and 3 good |
| `S` | packets 0, 1 and 3 good |
| `Z` | no packet good |
| `X` | packets 1, 2 and 3 good |
| `D` | all four packets good, unit CRC wrong |
| `H` | all four packets good, packet 1 with header byte `0x55` instead of the expected one |
| `h` | packets 0, 1 and 3 good; the bad packet 2 has header byte `0x55` |
| `O` | a record of 729 bytes |
| `N` | packets 0 and 3 good, phase nibble 3 |
| `-` | no record (the slot is missing from the file); written `_` in the input file names of `x3` and `x4` |

- `x3`: every sequence of three letters over all 14 at each of the three slot offsets, one file per
  sequence; 8,232 files in 33 runs of up to 250 files, each file with its own counters.
- `x4`: every sequence of four letters over `F A P Q T D H N -` at each offset; 19,683 files in 79 runs.
- `fuzz`: 300 runs, seeds 1000 to 1299. Each has one to three sources with random letters, some sources with a
  conflicting version of one or two units, some with an older version of packets 1 and 2, and some with a truncated
  tail.
- `pool`: 300 runs, seeds 2000 to 2299. Each has two to four sources that receive the same 7 to 16 slots. About one
  slot in four has a second version: of the whole unit, which each source receives instead of the first with
  probability 0.5; or of packet 1, 2, 3, or 1 and 2, which every source receives, so that its unit CRC fails. Each
  source has its own packet damage (5, 10 or 15 percent per packet), 2 percent of records of 729 bytes, 3 percent of
  records with an unexpected header byte and 6 percent of missing records; one source in four steps back once and
  repeats earlier records byte for byte. In 60 percent of runs one group is received with one bad packet per record in
  every source, at positions that vary between sources, so that only pooling can complete it.

### 3.6 Scrolling text records (`text/`)

`T01` to `T17` have `kind: "buffer"`, `input_hex`, `known_hex` (hex byte map or `null`), `no_charset_gate`, and
`expected.records` matching `kcbs_text_parse_buffer()` and (for base-grammar parity) `scripts/parse_text_records.py`
without `--extended`. `T18-streaming-groups` has `kind: "stream"` with a sequence of group tuples testing 32-bit
counter wrap, duplicate hand-out breaks, unaccepted-group lookahead flush, and idle flush (`L2-FORMAT.md` section 7.6).

### 3.7 Key model, acceptance, unmasking and solver (`l2/`)

- `L201-idle-message`: idle key recovery and corrupted CRC rejection (`L2-FORMAT.md` section 3).
- `L202-rule-la-and-rule-rf`: rule LA acceptance precedence, float32 `5.0f` boundary (`4.999999f` vs `5.0f`), and rule
  RF `M8-usable` gating (`L2-FORMAT.md` section 5).
- `L203-unmasking-role0-and-role1-partial`: 60-slot isolated EVS audit layout, role-0 full unmasking
  (`KCBS_WORD_EXACT`), and opt-in role-1 `j = 0..4` partial unmasking keeping role-1 word states `2`
  (`KCBS_WORD_MASKED_UNKNOWN`).
- `L204-kmtk-container-checks`: valid tiny synthetic `KMTK` version-1 container and six invalid variants returning
  `KCBS_E_FORMAT` (`-6`).
- `L205-tiny-model-solve-and-prev-unit`: `kcbs_keys_solve_group()` on that synthetic `KMTK` model at explicit
  `(beam=8, cycle_beam=4)`, missing phase `present_mask=3`, default `(beam=192, cycle_beam=32)`, and causal
  `R_complete` `prev_unit` context (`L2-FORMAT.md` section 4).

## 4. How each spec item was checked

"Oracle" means the expected outputs are checked against `scripts/salvage_msc_packets.py` (L1) or `parse_text_records.py`
(base mode) / `group_text_keys.py` (L2), run through `blackbox.sh`. "Vectors only" means the expected outputs come from
the generator computing from the specification text and reproduced independently by verifiers.

| Spec item | Checked by | Vectors |
|---|---|---|
| CRC-16, packets, records, units (`L1-FORMAT.md` section 2) | oracle | `l1/`, `l1/sets/`, `recorded/` |
| Dump container and its errors (section 3) | oracle | `l1/S02`, `S10`, `S23` to `S33`; `l1/sets/fuzz` (18 runs end in an error, 44 have truncated tails) |
| Salvage rules A, B and C (section 5) | oracle | `l1/`; `l1/sets/x3`, `x4`, `fuzz`, `pool` |
| Pooling, quarantine, reassembly failure, groups (section 6) | oracle | `l1/S11` to `S16`, `S18`, `S19`; `l1/sets/pool` (table below); `l1/sets/fuzz` (conflicts in 2 runs only) |
| Report (section 7) | oracle, with `records_read` and the `words` digest from the converter | every `l1/` and `recorded/` vector and every set run |
| Unit-level merge (section 8) | none yet | none: an open question for the owner |
| Words and word states (section 9) | vectors only | `words/` |
| G.192 and MIME (section 10) | vectors only; the G.192 frame layout is taken from the project's G.192 writer (`L1-FORMAT.md` section 10.2) | `g192/`, `mime/` |
| Detection (section 4, `KCBS-ABI.md` section 10) | vectors only | `detect/` |
| KCBX (`KCBX.md`, L1 and L2 `TEXT` / `GROUP`) | vectors only | `kcbx/` |
| Live interface (`KCBS-ABI.md` sections 3 to 8) | verified by `libkcbs-core` agent C parity against batch rules | live call scripts: not yet written |
| L2 scrolling text parser (`L2-FORMAT.md` section 7) | oracle (`parse_text_records.py`, no `--extended`, for `T01` to `T17`); vectors only (`T18` streaming) | `text/` |
| L2 idle, acceptance, unmasking, KMTK and Viterbi solver (`L2-FORMAT.md` sections 3 to 6) | oracle (`group_text_keys.py` for `L201`, `L205`); vectors only (`L202` to `L204`) | `l2/` |
| Status JSON, `kcbsd`, `kcbs-receiver`, EVS plug-in (`kcbs_evs_audit` stub tests) | none | none at spec stage |

What the sets and the largest recorded vector cover, counted from their stored expected reports (runs with the item,
and in brackets the total):

| Item | `x3` (33 runs) | `x4` (79) | `fuzz` (300) | `pool` (300) | `recorded/R07` |
|---|---|---|---|---|---|
| runs ending in an error | 0 | 0 | 18 | 0 | no |
| units | 24 (590) | 64 (3,018) | 180 (342) | 293 (1,590) | 2,646 |
| complete groups | 1 (1) | 10 (18) | 14 (16) | 164 (237) | 865 |
| conflicts | 0 | 0 | 2 (2) | 45 (50) | 0 |
| reassembly failures | 0 | 0 | 0 | 33 (36) | 0 |
| extra groups | 0 | 0 | 0 | 36 (36) | 0 |
| missing baseline groups | 0 | 0 | 0 | 23 (23) | 0 |
| truncated tails | 0 | 0 | 44 (45) | 0 | 0 |

## 5. Reproducing the vectors

From the repository root:

```
python3 -I -B upstream/vectors/gen_formats.py check
python3 -I -B upstream/vectors/gen_vectors.py check
python3 -I -B upstream/vectors/gen_l2_vectors.py check
```

`gen_vectors.py check` builds the 33 cases and their intents and compares each stored `l1/` case file with them; it also
rebuilds the inputs of the four sets and compares every key of each run except `expected` (its id,
`allow_truncated_tail`, `first` and `count` or `seed`, and `inputs_sha256`; `HARNESS.md` section 4.2) and the set file's
other keys with the set file, and checks every digest of `l1/INDEX.json`. A missing or extra case or set file counts as
a difference. It exits 0 when nothing differs. `gen_formats.py check` and `gen_l2_vectors.py check` build every format,
text and L2 vector, verify check values, and compare every stored file (including `INDEX.json`) byte for byte, exiting 0
when none differs. `gen_formats.py write` and `gen_l2_vectors.py write` rewrite their vector folders. The files of
`l1/sets/` and `recorded/` come only from the differential mode; their `INDEX.json` digests let a reader check that a
file is unchanged. The recorded runs of the differential mode are listed in
[`../spec/PROVENANCE.md`](../spec/PROVENANCE.md), section "Black-box runs".
