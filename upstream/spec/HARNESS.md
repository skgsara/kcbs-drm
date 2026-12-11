<!-- SPDX-License-Identifier: GPL-2.0-or-later -->
# Test harness output and vector files

Status: WIP (unreviewed).

This file says what an implementation's test harness prints, so that its output can be compared with the vectors in
[`../vectors/`](../vectors/). It also gives the digests that the vectors use. The rules being tested are in
[`L1-FORMAT.md`](L1-FORMAT.md).

## 1. The harness program

An implementation of `libkcbs-core` comes with a harness program. The harness:

1. takes a list of dump files (sources, in this order) and one switch, "allow truncated tails";
2. runs the batch salvage of `L1-FORMAT.md` sections 3 to 7 over them, with packet-level pooling;
3. prints one JSON object, the result, on standard output.

The name of the program and the spelling of its options are up to the implementer. The vectors fix only the inputs
and the result. [design]

## 2. The result

On success the result is:

```json
{
  "report": {
    "files": 1,
    "records_read": 3,
    "records_assigned": 3,
    "units": 3,
    "packet_rows": 3,
    "complete_groups": 1,
    "baseline_groups": 1,
    "extra_groups": 0,
    "missing_baseline": [],
    "conflicts": [],
    "reassembly_failures": 0,
    "rejected": {"bad_unit_crc": 0, "unexpected_header": 0},
    "truncated_tails": []
  },
  "units": [
    {"counter": 1000, "phase": 0, "du_sha256": "..."}
  ],
  "packet_rows": [
    {"counter": 1000, "phase": 0, "ok": 15, "bodies_sha256": ["...", "...", "...", "..."]}
  ],
  "digests": {"units": "...", "packet_rows": "...", "words": "..."}
}
```

- `report`: the fields of `L1-FORMAT.md` section 7. `conflicts` is a list of `[counter, phase]` pairs.
  `truncated_tails` is a list of objects `{"source", "record", "kind", "declared", "bytes"}`, where `source` is the
  index of the dump in the input list, and `declared` is present only when `kind` is `"payload"`.
- `units`: one object per unit, in output order; `du_sha256` is the lower-case hex SHA-256 of the 716 bytes.
- `packet_rows`: one object per packet row, in output order; `ok` is the 4-bit mask; `bodies_sha256[k]` is the
  SHA-256 of body `k`, or `null` when bit `k` of `ok` is clear.
- `digests`: section 3.

On failure (a container error of `L1-FORMAT.md` section 3) the result is `{"error": CODE}`, where CODE is
`"bad_record_length"`, `"truncated_header"` or `"truncated_record"`, and the harness exits with a status other than 0.
[design]

Two results are equal when they are equal as JSON values: key order and white space do not matter.

## 3. Digests

All digests are lower-case hex SHA-256. "BE32(x)" is x as 4 bytes, big-endian.

- `units`: over the units in output order, the bytes BE32(counter), phase (1 byte), the 716 bytes of the unit.
- `packet_rows`: over the rows in output order, the bytes BE32(counter), phase (1 byte), `ok` (1 byte), then the 179
  bytes of each body present, in position order 0 to 3.
- `words`: over the complete groups in counter order, BE32(counter), then the 60 words of the group (33 bytes each, in
  word order, `L1-FORMAT.md` section 9).

An empty list gives the SHA-256 of no bytes,
`e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855`. [design]

## 4. Vector files

### 4.1 Synthetic case vectors (`../vectors/l1/S*.json`)

Each file is one JSON object:

| Key | Meaning |
|---|---|
| `id` | the vector id, for example `S05-intact-bad-unit-crc` |
| `spec` | the sections of `L1-FORMAT.md` the vector tests |
| `description` | one or two sentences |
| `allow_truncated_tail` | the switch of section 1 |
| `sources` | a list of `{"name", "hex"}`: each source is a dump file whose bytes are the hex string |
| `expected` | the result of section 2 |

A test writes each source to a file (or passes the bytes directly), runs the harness and compares its result with
`expected`. `../vectors/l1/INDEX.json` lists the vectors with the SHA-256 of each file.

### 4.2 Generated sets (`../vectors/l1/sets/*.json`)

The exhaustive and random sets are too large to store as hex. Their inputs are rebuilt by the generator
`../vectors/gen_vectors.py` in a synthetic mode, which needs no tool outside `../vectors/` (see
`../vectors/README.md`). Each set file lists its runs. A run is one call of the harness over a list of dump files that
the generator writes; its `expected` holds `report` and `digests` only, without the per-unit and per-row lists.

### 4.3 Recorded vectors (`../vectors/recorded/*.json`)

These name a bundled dump of this repository by path and SHA-256 and hold its expected `report` and `digests`. A test
skips a recorded vector when the dump is absent or its SHA-256 differs. They are never proposed upstream.

### 4.4 Other vectors

The vectors for detection, words, G.192, MIME, KCBX and the live interface have their own formats, given in
`../vectors/README.md` next to each folder.

## 5. The implementer's provenance file

Agent B writes a provenance file next to its code, `upstream/libkcbs-core/PROVENANCE.md`, with these sections:

1. Files read: every file, with the folder (`upstream/spec/` or `upstream/vectors/`) and the commit.
2. Programs run: every program and test run, with its command.
3. Questions: each question to the spec side, as asked, and the answer or the spec revision that answered it.
4. Accidental exposures: anything read or shown that is outside `upstream/spec/` and `upstream/vectors/`, or
   "none".
5. Results: the vectors run, passed and failed, with the commit of the code.

[design]
