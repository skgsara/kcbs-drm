<!-- SPDX-License-Identifier: GPL-2.0-or-later -->
# Test vectors for libkcbs-core, kcbsd and KCBX

Status: WIP (unreviewed).

This folder holds the test vectors of the specification in [`../spec/`](../spec/), the programs that make them, and
the tables that say how each vector was checked. An implementer needs only `../spec/` and this folder.

## 1. Licences

- The programs (`kcbsvec.py`, `gen_vectors.py`, `gen_formats.py`, `oracle_convert.py`, `blackbox.sh`) and this file:
  GPL-2.0-or-later. Whether the part that makes MIT vectors should itself be MIT is an open question
  ([`../spec/README.md`](../spec/README.md), "Open questions for the owner").
- Each vector file carries the licence of the spec it tests in its `license` key: MIT for `kcbx/` (it tests
  [`KCBX.md`](../spec/KCBX.md)), GPL-2.0-or-later for the rest.

## 2. Programs

| File | What it does |
|---|---|
| `kcbsvec.py` | building blocks: CRC-16, packets, records, the dump container, the 60-word layout and the digests of [`HARNESS.md`](../spec/HARNESS.md) section 3; written from `L1-FORMAT.md`; standard library only |
| `gen_vectors.py` | the L1 salvage vectors (`l1/`, `l1/sets/`, `recorded/`) |
| `gen_formats.py` | the words, G.192, MIME, detection and KCBX vectors |
| `oracle_convert.py` | converts the output folder of the salvage oracle into the result form of `HARNESS.md` section 2 |
| `blackbox.sh` | runs one command as a black box: standard output and standard error go to files, and only the exit status and an exception line are printed |

### 2.1 Modes

Synthetic modes run nothing outside this folder and need only Python 3 and its standard library:

```
python3 gen_vectors.py check                 # build cases S01 to S29 and compare the stored files
python3 gen_vectors.py inputs SET OUTDIR     # write the input files of set x3, x4 or fuzz
python3 gen_formats.py check                 # build the format vectors and print a summary
python3 gen_formats.py write                 # write words/, g192/, mime/, detect/ and kcbx/
```

Differential modes run the salvage oracle of this repository (`scripts/salvage_msc_packets.py`) through
`blackbox.sh` and convert its output with `oracle_convert.py`. They need the full repository, NumPy, and for the
recorded vectors the bundled dumps; WORKDIR must not exist:

```
python3 gen_vectors.py oracle WORKDIR        # run the oracle on every case and compare with the intents
python3 gen_vectors.py write WORKDIR         # as oracle; if all agree, also run the sets and the dumps and write
                                             # l1/*.json, l1/sets/*.json, recorded/*.json and the indexes
```

Only the spec side and the parity checker run the differential modes. An implementer runs the synthetic modes at
most, and needs none of them to use the vectors.

## 3. Folders and file formats

Every vector file is one JSON object with at least `license`, `id`, `spec` (the sections it tests) and `description`.
Each folder has an `INDEX.json` that lists its vectors with the SHA-256 of each file.

| Folder | Tests | Format |
|---|---|---|
| `l1/` | salvage, pooling, quarantine, the report (`L1-FORMAT.md` sections 3 to 7) | `HARNESS.md` section 4.1 |
| `l1/sets/` | the same, exhaustively (`x3`, `x4`) and at random (`fuzz`) | `HARNESS.md` section 4.2 |
| `recorded/` | the same, on the bundled dumps | `HARNESS.md` section 4.3 |
| `words/` | the 60 words of a group and their states (`L1-FORMAT.md` section 9) | section 3.1 |
| `g192/`, `mime/` | frame output (`L1-FORMAT.md` section 10) | section 3.2 |
| `detect/` | the detection rule (`L1-FORMAT.md` section 4.2, `KCBS-ABI.md` section 10) | section 3.3 |
| `kcbx/` | the KCBX wire format | section 3.4 |

### 3.1 Words

`input` has `counter` and `phases`, a list of three entries for phases 0, 1 and 2. Each entry is `null` (nothing at
that coordinate), `{"unit": HEX}` (a unit of 716 bytes) or `{"row": {"ok": MASK, "bodies": [B0, B1, B2, B3]}}` (a
packet row, each body 179 bytes in hex or `null`). `expected` has `words` (60 hex strings of 33 bytes, unknown bytes
0), `states` (60 values of `L1-FORMAT.md` section 9.1), `known_masks` (60 integers, bit i set when byte i is known) and
`words_sha256` (the SHA-256 of the 60 words joined).

### 3.2 G.192 and MIME

`input.groups` is the list of groups in the order they are handed out; each has `counter`, `words` (60 hex strings)
and `states` (60 values). `expected` has `frames`, `good_frames`, `bytes`, `sha256` and `hex` of the whole output
file. The same seven inputs are used for both formats (`G01` to `G07`, `M01` to `M07`).

### 3.3 Detection

`input` holds the fields of `kcbs_sdc_info` by name, with `app_data` in hex. `expected` is `{"kcbs2": true}` or
`{"kcbs2": false}`.

### 3.4 KCBX

- `K01` to `K07`: one record each. `fields` holds the header fields, `payload_hex` the payload and `record_hex` the
  whole record. A writer must produce `record_hex` from `fields` and the payload; a reader must decode `record_hex` to
  `fields` and the payload.
- `R01` to `R09`: reader cases. `transport` is `"stream"` or `"datagram"`, and `input_hex` holds the bytes (on a
  datagram transport, one datagram). `expected` is the reader result: `records`, the records delivered in order (each
  a K vector id, or an object with the header fields and `payload_hex`); `error`, `null` or the reason the reader
  stopped (`bad_magic`, `bad_version`, `bad_header_bytes`, `bad_payload_bytes`, `bad_crc`); `skipped_unknown`, the
  records of unknown kinds skipped; `dropped_crc`, the records dropped for a wrong CRC.
- `S01`: source ids. `expected` lists names with their FNV-1a 32 hash and their source id; the last name hashes to 0,
  so its source id is 1.
- `C01`: the CRC-32 check value of the ASCII bytes `123456789`.

## 4. How each spec item was checked

"Oracle" means that the expected outputs are the oracle's outputs, converted by `oracle_convert.py`, and that
`gen_vectors.py` compared each hand-written case with the intent the spec predicts. "Vectors only" means that no tool
of this repository checks the item: the expected outputs come from `gen_formats.py`, which computes them from the
spec text, and a verifier reproduces them with code of its own.

| Spec item | Checked by | Vectors |
|---|---|---|
| CRC-16, packets, records, units (`L1-FORMAT.md` section 2) | oracle | `l1/`, `l1/sets/`, `recorded/` |
| Dump container and its errors (section 3) | oracle | `l1/S02`, `S10`, `S23` to `S29` |
| Salvage rules A, B and C (section 5) | oracle | `l1/`, `l1/sets/x3`, `x4`, `fuzz` |
| Pooling, quarantine, reassembly failure, groups (section 6) | oracle | `l1/S11` to `S16`, `S18`, `S19`, `l1/sets/fuzz`, `recorded/R07` |
| Report (section 7) | oracle | every `l1/` and `recorded/` vector |
| Unit-level merge (section 8) | none yet | none: an open question for the owner |
| Words and word states (section 9) | vectors only | `words/` |
| G.192 and MIME (section 10) | vectors only; the G.192 frame layout is taken from the project's G.192 writer (`L1-FORMAT.md` section 10.2) | `g192/`, `mime/` |
| Detection (section 4, `KCBS-ABI.md` section 10) | vectors only | `detect/` |
| KCBX (`KCBX.md`) | vectors only | `kcbx/` |
| Live interface (`KCBS-ABI.md` sections 3 to 8) | vectors only; parity with the batch rules (its section 6) is tested by running the `l1/` and `recorded/` vectors through the live interface in at-flush mode | live call scripts: not yet written |
| Status JSON, `kcbsd`, `kcbs-receiver`, EVS plug-in | none | none in v1 |

## 5. Reproducing the vectors

From the repository root:

```
python3 upstream/vectors/gen_formats.py check
python3 upstream/vectors/gen_vectors.py check
```

`gen_vectors.py check` builds the 29 cases and their intents and compares each stored `l1/` case file with them; it
exits 0 when none differs. `gen_formats.py check` builds every format vector and checks the CRC-16, CRC-32 and FNV-1a
check values and the frame counts. `gen_formats.py write` rewrites its five folders byte for byte: on 2026-12-11 a
second run in a copy of this folder gave identical files. The files of `l1/sets/` and `recorded/` come only from the
differential mode; their `INDEX.json` digests let a reader check that a file is unchanged.
The recorded runs of the differential mode are listed in [`../spec/PROVENANCE.md`](../spec/PROVENANCE.md), section
"Black-box runs".
