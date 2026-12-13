<!-- SPDX-License-Identifier: GPL-2.0-or-later -->
# Test harness output and vector files

Status: reviewed and confirmed by the owner on 2026-12-13; accepted by the independent verifiers (rounds 29 and 30).

This file says what an implementation's test harness prints, so that its output can be compared with the vectors in
[`../vectors/`](../vectors/). It also gives the digests that the vectors use and the form of the vector files. The
rules being tested are in [`L1-FORMAT.md`](L1-FORMAT.md). Results and vectors are JSON (JavaScript Object Notation);
digests are lower-case hex SHA-256 (Secure Hash Algorithm, 256 bits).

## 1. The harness program

An implementation of `libkcbs-core` comes with a harness program. The harness:

1. takes a list of dump files (sources, in this order) and one switch, "allow truncated tails";
2. runs the batch salvage of `L1-FORMAT.md` sections 3 to 7 over them, with packet-level pooling;
3. prints one JSON object, the result, on standard output.

The name of the program and the spelling of its options are up to the implementer. The vectors fix only the inputs
and the result. [design]

## 2. The result

On success the result has four keys. The example is vector `S01-rule-b-intact-group`, with each digest shortened to
`...`:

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
    {"counter": 1000, "phase": 0, "du_sha256": "..."},
    {"counter": 1000, "phase": 1, "du_sha256": "..."},
    {"counter": 1000, "phase": 2, "du_sha256": "..."}
  ],
  "packet_rows": [
    {"counter": 1000, "phase": 0, "ok": 15, "bodies_sha256": ["...", "...", "...", "..."]},
    {"counter": 1000, "phase": 1, "ok": 15, "bodies_sha256": ["...", "...", "...", "..."]},
    {"counter": 1000, "phase": 2, "ok": 15, "bodies_sha256": ["...", "...", "...", "..."]}
  ],
  "digests": {"units": "...", "packet_rows": "...", "words": "..."}
}
```

- `report`: the fields of `L1-FORMAT.md` section 7. `conflicts` is a list of `[counter, phase]` pairs.
  `truncated_tails` is a list of objects `{"source", "record", "kind", "declared", "bytes"}`, where `source` is the
  index of the dump in the input list, and `declared` is present only when `kind` is `"payload"`.
- `units`: one object per unit, in output order; `du_sha256` is the SHA-256 of the 716 bytes.
- `packet_rows`: one object per packet row, in output order; `ok` is the 4-bit mask; `bodies_sha256[k]` is the
  SHA-256 of body `k`, or `null` when bit `k` of `ok` is clear.
- `digests`: section 3.

On failure (a container error of `L1-FORMAT.md` section 3) the result is `{"error": CODE}`, where CODE is
`"bad_record_length"`, `"truncated_header"` or `"truncated_record"`, and the harness exits with a status other than 0.
[design]

The equality rule: a result matches a vector's `expected` value when every top-level key present in `expected` is
present in the result with an equal value. Values are compared as JSON values, so key order and white space do not
matter. A case vector's `expected` holds all four keys, or only `error`; with four keys the whole result must be equal.
A set run's and a recorded vector's `expected` hold only `report` and `digests`, so the `units` and `packet_rows` lists
are not compared there. An `expected` of `{"error": CODE}` matches only the result `{"error": CODE}`. [design]

## 3. Digests

"BE32(x)" is x as 4 bytes, big-endian.

- `units`: over the units in output order, the bytes BE32(counter), phase (1 byte), the 716 bytes of the unit.
- `packet_rows`: over the rows in output order, the bytes BE32(counter), phase (1 byte), `ok` (1 byte), then
  the 179 bytes of each body present, in position order 0 to 3.
- `words`: over the complete groups in counter order, BE32(counter), then the 60 words of the group (33 bytes each, in
  word order, `L1-FORMAT.md` section 9).

An empty list gives the SHA-256 of no bytes, `e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855`.
[design]

## 4. Vector files

### 4.1 Synthetic case vectors (`../vectors/l1/S*.json`)

Each file is one JSON object:

| Key | Meaning |
|---|---|
| `license` | the SPDX (Software Package Data Exchange) line of the file's licence |
| `id` | the vector id, for example `S05-all-good-bad-unit-crc` |
| `spec` | a list of the sections of `L1-FORMAT.md` the vector tests |
| `description` | one or two sentences |
| `allow_truncated_tail` | the switch of section 1 |
| `sources` | a list of `{"name", "hex"}`: each source is a dump file whose bytes are the hex string |
| `expected` | the result of section 2 |

A test writes each source to a file (or passes the bytes directly), in list order, runs the harness and compares its
result with `expected`. `../vectors/l1/INDEX.json` lists the vectors with the SHA-256 of each file. [design]

### 4.2 Generated sets (`../vectors/l1/sets/*.json`)

The exhaustive and random sets are too large to store as hex. Their inputs are rebuilt by the generator
`../vectors/gen_vectors.py` in its synthetic mode `inputs`, which needs no tool outside `../vectors/`:

```
python3 gen_vectors.py inputs SET OUTDIR
```

SET is `x3`, `x4`, `fuzz` or `pool`, and OUTDIR must not exist. The generator writes one folder per run,
`OUTDIR/RUN/`, holding that run's dump files, and the file `OUTDIR/runs.json`:

```json
{"set": "fuzz", "runs": [
  {"run": "fuzz-1000", "files": ["s0.msc.bin", "s1.msc.bin"], "allow_truncated_tail": true, "seed": 1000,
   "inputs_sha256": "582499240c10074e06f60d13b3ba9223fc91ad9afbc290065d506d04972cec4a"}
]}
```

The example shows the first of the 300 runs of set `fuzz`.

`inputs_sha256` is the SHA-256 of the SHA-256 digests (32 bytes each) of the run's files, joined in the order of
`files`. A test computes it from the files it was given, not from `runs.json`, and compares it with the run's
`inputs_sha256` in the set file. When the two differ, the test reports the run as a changed input, neither passed nor
failed, so that a change in the generated inputs (for example under another Python version) does not show as a failure
of the code under test; the implementer then asks the spec side (section 5, item 3). When they are equal, the test
passes the files of the run to the harness in the order of its `files` list, which fixes the `source` index of a
truncated tail, with the run's `allow_truncated_tail`. The `first` and `count` (sets `x3` and `x4`) or `seed`
(`fuzz` and `pool`) of a run only say how the generator made it.

Each set file is one JSON object:

| Key | Meaning |
|---|---|
| `license` | the SPDX line of the file's licence |
| `set` | the set name |
| `spec` | a list of the sections of `L1-FORMAT.md` the set tests |
| `description` | one or two sentences; the record kinds it names are listed in `../vectors/README.md` section 3.5 |
| `inputs` | the command that writes the inputs |
| `runs` | a list of runs, each with `run` (its id, the name of its folder), `allow_truncated_tail`, `first` and `count` or `seed`, and `inputs_sha256` as in `runs.json`, and `expected` |

A run's `expected` holds `report` and `digests` only, or `{"error": CODE}` for a run that ends in a container error.
The SHA-256 of each set file is in `../vectors/l1/INDEX.json`, under `sets`. [design]

### 4.3 Recorded vectors (`../vectors/recorded/*.json`)

These name bundled dumps of this repository by path and SHA-256 and hold their expected `report` and `digests`. They
are never proposed upstream, and an implementer's checkout, which holds only `upstream/spec/` and `upstream/vectors/`,
does not have the dumps. Each file is one JSON object:

| Key | Meaning |
|---|---|
| `license` | the SPDX line of the file's licence |
| `id` | the vector id, for example `R01-2026-03-16T19_49_43Z_3205-000__c000` |
| `spec` | a list of the sections of `L1-FORMAT.md` the vector tests |
| `description` | one or two sentences |
| `allow_truncated_tail` | the switch of section 1; `false` in every recorded vector |
| `sources` | a list of `{"path", "sha256"}`: the dumps in input order, each path relative to the root of the repository |
| `expected` | `report` and `digests` of section 2 |

A test skips the vector when any listed dump is absent or its SHA-256 differs; otherwise it compares as for a set run.
[design]

### 4.4 Other vectors

The vectors for detection, words, G.192, MIME (Multipurpose Internet Mail Extensions) storage and KCBX have their own
formats, given in `../vectors/README.md` section 3. Vectors for the live interface, as call scripts, are not written yet
([`README.md`](README.md) section 5.1, item 11). [design]

## 5. The implementer's provenance file

Agent B writes a provenance file next to its code, `upstream/libkcbs-core/PROVENANCE.md`, with these sections:

1. Files read: every file, with the folder (`upstream/spec/` or `upstream/vectors/`) and the commit.
2. Programs run: every program and test run, with its command.
3. Questions: each question to the spec side, as asked, and the answer or the spec revision that answered it.
4. Accidental exposures: anything read or shown that is outside `upstream/spec/` and `upstream/vectors/`, or
   "none".
5. Results: the vectors run, passed, failed and skipped (section 4.3), the set runs reported as a changed input
   (section 4.2), and the commit of the code.

[design]
