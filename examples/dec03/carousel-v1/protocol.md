# Carousel tool v1 per segment, against the per-group text solver · registration (2026-12-03)

This is the "session-M per-segment v1 run" that the [December 1 memo](../../../docs/next-steps-memo-2026-12-01.md)
(section 4, "(3) B, staged") and the [B0 addenda](../../dec01/b0-carousel/addenda.md) put next for
track B. The repository owner approved the rebuild: network access, a multi-GB restore, the Dream
build. Two things have changed since the memo, and this registration changes the run to fit them.

1. **There is now a per-group solver.**
   - `scripts/keyed_listen.py` (`group_text_keys.py`) keys about 94% of complete groups from one IQ
     recording, without the carousel. It made 0 errors in its sealed TEST run
     ([December 3 handoff](../../../docs/handoff-2026-12-03.md)).
   - Track B's purpose was coverage: about 30% of complete groups in session M and 55% in session E.
     So the question is now whether the carousel tool adds keys beyond that solver, without
     disagreeing with it.
2. **The memo's class-A builder is not rebuilt.**
   - Class A was the strict fill-crib gate. Its builder was lost with `work/acquire`, and
     re-implementing its exclusion sources would open `contrib/kcbsdrm/keys`.
   - So the memo's GO rule is not applied: at least 600 new Edogawa 6140 keys beyond class A, plus
     A/B conflicts. The per-group solver's accepted keys take class A's place as the comparison set.
   - The seeded path, which B0 did not certify, is not used. The session-M seal manifests are not
     read.

Independent reviewers checked a draft (`1cf2006`, unregistered). Their confirmed findings are fixed
here:
- the segment-length rule;
- failed segments;
- a false-accept control for new keys;
- pinned tool and data versions;
- the restore's own clone;
- the arm-M decision field;
- the disclosures below.

## Arms

A segment is one recording, that is, one server connection. A segment is eligible with at least
**481 s** of samples: two nominal carousel passes at P ≈ 601 blocks. One block is one data unit, and
there are 3 per 1.2 s group, so a pass is 601 × 0.4 s = 240.4 s.
- Length counts recorded time, not received data units, so reception gaps can leave fewer passes
  in practice.
- Session M's Edogawa period, 601, was never confirmed. Other KCBS periods (700, 969) need longer.

- **P (prospective; this arm decides).** Capture sessions 1 and 2 ([capture protocol](../capture/protocol.md),
  [addenda](../capture/addenda.md)). Both were recorded after B0's registration and run.
  - **Segments:** every JL1EDU and Edogawa 6140 kHz recording that is eligible, with stamp
    - 20261203T125500Z to 20261203T140300Z in `work/cap-dec03/raw`, or
    - 20261203T195500Z to 20261203T233500Z in `work/cap-dec03/raw-s2`.
  - **Length:** from the receipt's `sample_seconds`, or from the WAV header if the receipt is missing
    or unreadable.
  - **Solver output:** where the frozen capture evaluation has already run `keyed_listen.py` on a
    segment, the same default call, that output is reused (`eval-sN/keyed-<stamp>`; for Edogawa,
    `eval-sN-edo/keyed-<stamp>`). Otherwise `keyed_listen.py` runs here.
  - **When:** arm P runs once, after session 2's capture evaluation has finished.
- **M (session M; development evidence only).** Session M is opened.
  - **Segments:** every `session-M/*-6122-*` recording of `data-nov29-prospective-iq` with at least
    481 s, labelled seg01, seg02, … in start order.
  - **The commit is pinned** at `871ff9c5b50f9545cc5924e533ca8d1601ec7478`, the branch tip fetched on
    2026-12-03.
  - **Restore.** [`restore_sessM.py`](restore_sessM.py) makes its own bare, blob-less clone under the
    output directory, so the main repository's object store is not touched. It restores and verifies
    each recording (part and PCM hashes, as the branch's `restore.py` does). It cuts out the DRM
    channel at +18 kHz with `scripts/extract_iq_channel.py`, at 12 kHz, records each 12 kHz WAV's
    SHA-256, and writes `restore_done.json`.
  - `run_check.sh M` refuses to start without `restore_done.json` or on any WAV hash mismatch. It
    then runs `keyed_listen.py` on each segment.
  - **The path guard is deliberately sidestepped.** The v1 tool's guard lists `*/work/acquire/*`
    ("prospective acquisition recordings"). That entry kept these recordings out of the tool;
    session M's own class-B run passed `--allow-sealed-input`. Here the recordings sit under
    `work/carousel-v1/` with neutral names (seg01, …), so the guard does not fire. This is done
    with the owner's approval of the rebuild, and because session M is opened.
  - `--allow-sealed-input` is not passed, so the sealed TEST counter guard (43,730,000–43,772,000)
    stays active. Session M's counters lie outside that window.
  - Session E is not touched. B0 reserves it for v2's test.

## Per segment (frozen; [`run_check.sh`](run_check.sh))

- **Pins.** Before any work, and again before each v1 call, two checks:
  - [`MANIFEST.sha256`](MANIFEST.sha256) must verify;
  - v1's three files must have B0's certified git blobs: `recover_carousel_keys.py` `eb5e60d4`,
    `parse_text_records.py` `9a8a451c`, `tail_fill_audit.py` `c3d63a41`.

  The v1 interpreter and NumPy versions are logged.
- **Eligible list first.** `eligible.json` is written before any tool runs. It lists every in-window
  6140 recording, with its length, the length's source, its eligibility and its reuse source.
- **Solver.** `keyed_listen.py RECORDING OUT`, default options, at most 3 at a time.
- **v1.** B0's arm-R command (B0 §3.3) on the solver run's data units:
  ```
  python3 scripts/recover_carousel_keys.py --data-units KEYED/rx/transport/data_units.npz \
      --phrase-corpus contrib/kcbsdrm/reference/items_2026-11-25.json \
                      contrib/kcbsdrm/reference/items_2026-11-25_1246KST_merged.json \
      --holdout 0.5 --out OUT
  ```
  It runs seedless, with defaults otherwise. It differs from B0's certified runs in three ways:
  - **Corpus.** B0 certified the I1 reading, one items file per DEV capture. Here both DEV files
    form the corpus. For a target outside DEV, neither holds the target's own text, which is the
    analogue of I1. Both files were the corpus deployed in sessions M and E.
  - **Timeout.** 3,600 s instead of B0's 600 s, for longer segments.
  - **Retry.** One retry into a new directory if a run fails. B0 also retried once.
- **Comparison** ([`compare.py`](compare.py)), on the 16 text-tail bytes ks[0..15]:
  - **Overlap:** agreements and conflicts on counters both tools key.
  - **New keys:** v1 keys on received counters the solver did not accept.
  - **Role-0 audit.** Every v1 key is decoded on its group's present role-0 words by the traced
    stock decoder, the solver's own EVS audit, which checks ks[0..10] only. A wrong-key control
    rolls the keys by n/2.
    - On November 28 (development data, checked before this registration), the rolled wrong keys
      flagged in 49–63% of groups, while correct keys almost never flag.
    - So the audit catches about half of wrong keys, not all. It enters the decision only as a
      bound on the new keys' flagged share.
  - **Period and controls:** the period, gate-A counts and controls, whether XOR-linking was
    blocked, and the final control panel's strict2/filtered links at P±1..3.

## Decision (arm P only, pooled over its eligible segments)

**Pooling:** each count is summed over P's segment rows. Each row is computed within its own
recording, and "new" means not accepted by the solver on that same recording. JL1EDU and Edogawa
overlap in time, so a broadcast group received by both counts once per recording.

**ADOPT_COMPLEMENT** if all of these hold:
- no eligible segment failed: solver output missing, v1 failing twice, or the comparison failing;
- at least 100 agreements and 0 conflicts;
- every segment's controls are clean: no confirmed period, or a confirmed period with XOR-linking not
  blocked and 0 links at every strict2/filtered control;
- at most 10% of v1's new keys flag in the role-0 audit. With the November 28 control rate, a share
  above 0.10 points to about 20% or more wrong new keys;
- v1's new keys are at least 5% of received groups.

v1 then runs beside the solver in the receiver, as a separate reviewed change.

**CLOSE_B** otherwise. The per-group solver supersedes the carousel tool for coverage, and track B
stops: no v2 and no template search. Conflicts are listed with both keys' role-0 flag counts.
Adjudication afterwards does not change the decision.

**Arm M** is reported per segment, and its summary has no decision field. It answers the memo's
question descriptively:
- does any Edogawa 6140 segment confirm a period?
- how many groups does each tool key there?

## Disclosures before registration

- **What was read.** The B0 protocol and addenda, the memo, and `scripts/recover_carousel_keys.py`:
  its CLI, input loader, report fields and exclusion lists.
- **A slip by the investigating agent.** Two of its greps printed two kinds of lines:
  - one line (534) from the no-reread range of `scripts/test_recover_carousel_keys.py`;
  - lines 126–127 of `scripts/run_sealed_test.py`'s file list.

  Both hold paths only. Nothing from them is used here.
- **What is already known about arm P.** Before this registration, the frozen capture evaluation
  decoded session 1's JL1EDU segments. Its backup decoded the two Edogawa segments of 140 s or
  more. Their solver statistics are in the [capture addenda](../capture/addenda.md):
  - complete groups 29, 174, 327 and 291 (JL1EDU), and 9 and 6 (Edogawa);
  - accepted keys 26, 157, 305 and 267 (JL1EDU).

  No arm's data has been through v1. Session 2 has not been recorded yet.
- **The data branch.** It was fetched blob-less into the main repository once, to read its README
  table (the 6122 rows), then removed from it: the remote-tracking ref was deleted and the
  partial-clone settings unset. The restore uses its own clone.
- `compare.py` was tested on November 28 (development data) with stand-in v1 outputs made from the
  solver's own keys. Both outcomes are reachable.
  - With 5 planted conflicts: CLOSE_B.
  - With 150 agreements and 19 new keys: ADOPT_COMPLEMENT.

File hashes: [`MANIFEST.sha256`](MANIFEST.sha256), written in the commit that adds it.
