<!-- SPDX-License-Identifier: GPL-3.0-only -->
# Provenance of `core/` (clean-room rebuild of the KCBS-2 L1 chain)

*Clean-room, derived from `SPEC.md`.* This file records what the implementer read, what was run, what was
deliberately not read, and one accidental exposure. It is a statement of fact by the implementing agent, not
a legal opinion; the owner decides what it is worth.

## Roles

* **Clean side (this implementer).** Derived `SPEC.md` by experiment and wrote `kcbs_core.[ch]`,
  `kcbs_salvage.c`, `transport_to_npz.py`, `exhaustive.py`, `fuzzgen.py`, `test_core.py`, `test_core_c.c`,
  `Makefile`. No other source of salvage/assembly logic was consulted.
* **Oracle.** `scripts/salvage_msc_packets.py`, executed only as a black box: its command line (public
  `--help`) and the files it writes (`data_units.npz`, `groups.npz`, `packets.npz`, `report.json`,
  `provenance.json`). Its source was not opened (but see "Accidental exposure").

## Files read (complete list)

Read in full unless noted:

* `docs/upstream-koryofront-licence-2026-12-05.md` (scope of the rebuild)
* `docs/upstream-hosts-2026-12-05.md` (L1 contents, merge rules, interface sketch)
* `examples/dec05/live-map/README.md` (prose of S3/S4)
* `scripts/merge_transports.py` (working copy at the start of the session, which already delegates to
  `scripts/group_store.py`; and the original standalone version from git, `git show HEAD:scripts/merge_transports.py`
  and later `git show 4792bc40:scripts/merge_transports.py`, which implements the rule inline). Also
  `git log --format=... -- scripts/merge_transports.py` (commit list only)
* `scripts/group_key_audit.py` (word layout: `PACKET_STARTS`, `MODE_POSITIONS`, `group_words`)
* `scripts/keyed_listen.py` (`words`, `load_transport`; confirmed the same word layout)
* `docs/NOTICE.md`, `docs/CREDITS.md`, `build/README.md`
* `README.md`: lines 440-600 and 640-740 (container and partial-mask section, salvage prose) plus a keyword
  search for "salvag|quarantin|du[|phase|0x1021|CRC"
* `docs/roadmap.md`: only the three lines matching "salvage|clean-room|core/|transport"
* `scripts/salvage_msc_packets.py --help` output (public CLI text)
* Data treated as black-box bytes: `dumps/*.msc.bin`, `work/soft/*/msc.bin`,
  `work/reflabel/keyed/*/rx/rf/msc.bin`, and the oracle's output files for them (including the
  `report.json` of `work/reflabel/keyed/edo-6140-20261204T214752Z/rx/` and its `transport/` directory listing)

## Files NOT read

* `contrib/kcbsdrm/reference`, `contrib/kcbsdrm/keys` (sealed): not opened, listed, hashed or searched.
* `/home/user/quarantine`: not opened.
* The source of `scripts/salvage_msc_packets.py`, `tail_fill_audit.py`, `kcbs_decode_fast.py`,
  `parse_text_records.py`, `native_text_records.py`, `recover_carousel_keys.py`, `render_supported_nonidle.py`,
  `drm_row_alignment.py`, `drm_diversity.py` and their tests; no `git show/diff/blame/log -p` of them.
* `examples/dec05/live-map/prototypes/` (the README says `incremental.py` there ports the salvage rules; it
  was not opened, because it may derive from the original).
* `scripts/group_store.py`, `scripts/group_text_keys.py`, `scripts/receive_drm_iq.py` (not needed; not opened).
* Nothing under `examples/dec03/` or `models/`.

## Oracle commands run

Working directory for every oracle invocation: `/home/user/kcbs-drm`. The output directory must be new.

1. `python3 scripts/salvage_msc_packets.py --help`
2. `python3 scripts/salvage_msc_packets.py INPUT [INPUT ...] --transport-only --save-packets --out DIR`, with and
   without `--allow-truncated-tail`, on:
   * each `dumps/*.msc.bin` alone and all six together; each `work/soft/*/msc.bin` and each
     `work/reflabel/keyed/*/rx/rf/msc.bin` alone, the five Dec-4 dumps together, the Dec-4 dumps with the
     bundled dumps, soft+rx pairs;
   * hand-constructed inputs (SPEC evidence E2..E20), built by `core/test_core.py`, by `core/exhaustive.py`
     and by throw-away scripts of the same construction kept in the session scratchpad;
   * exhaustive small-sequence files (`core/exhaustive.py`) and fuzz files (`core/fuzzgen.py`, seeds recorded
     by the test runner).
3. `scripts/merge_transports.py` in its original committed form (`git show 4792bc40:...`, copied to scratch),
   executed as a black box on the oracle's per-input transport directories, to compare `kcbs_salvage
   --unit-merge`.
4. A scratch Python window model (not in the repository) was written *from the observations* and compared with
   the oracle on the exhaustive sets before the C code; it is not part of the deliverable.

## Accidental exposure (declared)

The first oracle invocation of the session reused an output directory that already existed. Python printed the
resulting traceback, which echoed two source lines of the oracle's command-line wrapper (about lines 171 and
201): the statement that creates the output directory with `exist_ok=False`, and the call
`salvage(a.inputs, a.out, transport_only=..., save_packets=..., allow_truncated_tail=...)` that passes the
four command-line options to a function named `salvage`. That is wrapper code, not salvage logic. The only
facts taken from it, "the output directory must not exist" and "the CLI forwards its four options", are also
visible from the public error message (`FileExistsError`), from `--help`, and from the live-map README (which
names `salvage()`). Nothing from those lines was used in `core/`. After this, the harness showed only the last
line of the oracle's stderr (the exception message), so no further source lines were displayed.

## Independence statements

* The CRC table in `kcbs_core.c` was generated by a small loop from the polynomial `0x1021`.
* The rule structure (usable record, rules A/B/C, pooling, quarantine, reassembly check) was inferred from
  oracle outputs on constructed inputs, then confirmed on exhaustive and random inputs (SPEC section 10).
  `SPEC.md` states for each rule whether it is documented in the repository's prose or observed behaviour only.
* The word layout was taken from `scripts/group_key_audit.py` (a file the task lists as clean) and is checked
  against it in `test_core.py`.
* The unit-merge rule follows the docstring and code of `scripts/merge_transports.py` (listed as clean).
* No code was copied from any file; names, structure and comments of `core/` are the implementer's own.

## Licence

Every new file carries `SPDX-License-Identifier: GPL-3.0-only` (the repository's licence). Relicensing is the
owner's open decision; nothing here chooses another licence.
