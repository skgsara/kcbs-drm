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

## Arms

- **P (prospective; this arm decides).** Session 1 of 2026-12-03, recorded from 12:55 UTC
  ([capture protocol](../capture/protocol.md)), after B0's registration and run.
  - The segments are every JL1EDU and Edogawa 6140 kHz recording with stamp 20261203T125500Z to
    20261203T140300Z and at least 240 s of samples (receipt `sample_seconds`). That is two carousel
    passes at P ≈ 601.
  - The JL1EDU segments reuse the `keyed_listen.py` outputs of the frozen capture evaluation
    (`work/cap-dec03/eval-s1/keyed-<stamp>`, the same default call). Edogawa segments run it here.
- **M (session M; development evidence only).** Session M is opened.
  - The segments are every `session-M/*-6122-*` recording of `data-nov29-prospective-iq` with at least
    240 s, labelled seg01, seg02, … in start order.
  - [`restore_sessM.py`](restore_sessM.py) restores and verifies each recording (part and PCM
    hashes, as the branch's `restore.py` does). It then cuts out the DRM channel at +18 kHz with
    `scripts/extract_iq_channel.py`, at 12 kHz, and `keyed_listen.py` runs on that.
  - The inputs live under `work/carousel-v1/`, a path not on the tool's exclusion list.
    `--allow-sealed-input` is not passed, so the sealed TEST counter guard (43,730,000–43,772,000)
    stays active. Session M's counters lie outside that window.
  - Session E is not touched. B0 reserves it for v2's test.

## Per segment (frozen; [`run_check.sh`](run_check.sh))

- **Solver.** `keyed_listen.py RECORDING OUT`, default options. Its `keys.npz` gives the received,
  complete and accepted groups.
- **v1.** B0's certified call on the solver run's data units:
  ```
  python3 scripts/recover_carousel_keys.py --data-units KEYED/rx/transport/data_units.npz \
      --phrase-corpus contrib/kcbsdrm/reference/items_2026-11-25.json \
                      contrib/kcbsdrm/reference/items_2026-11-25_1246KST_merged.json \
      --holdout 0.5 --out OUT
  ```
  - It is seedless: no `--seeds`, no `--allow-sealed-input`, defaults otherwise, with a 3,600 s
    timeout.
  - The corpus is the two DEV items files, which are the tool's deployed default. Neither holds
    either arm's own text.
- **Comparison** ([`compare.py`](compare.py)), on the 16 text-tail bytes ks[0..15]:
  - agreements and conflicts on counters both tools key;
  - v1 keys on counters the solver did not accept ("new");
  - the period, gate-A counts and controls, and whether XOR-linking was blocked;
  - the final control panel's strict2/filtered links at P±1..3.

## Decision (arm P only, pooled over its segments)

- **ADOPT_COMPLEMENT** if all three hold:
  - 0 conflicts;
  - every segment's controls are clean: no confirmed period, or a confirmed period with XOR-linking
    not blocked and 0 links at every strict2/filtered control;
  - v1's new keys are at least 5% of received groups.

  v1 then runs beside the solver in the receiver, as a separate reviewed change.
- **CLOSE_B** otherwise. The per-group solver supersedes the carousel tool for coverage, and track B
  stops: no v2 and no template search. Any conflict is listed and adjudicated afterwards, by role-0
  EVS decoder flags of both keys. Adjudication does not change the decision.
- **Arm M** is reported per segment and decides nothing. It answers the memo's question descriptively:
  - does any Edogawa 6140 segment confirm a period?
  - how many groups does each tool key there?

## Disclosures before registration

- **What was read.** The B0 protocol and addenda, the memo, and `scripts/recover_carousel_keys.py`:
  its CLI, input loader, report fields and exclusion lists.
- **A slip by the investigating agent.** Two of its greps printed two kinds of lines:
  - one line (534) from the no-reread range of `scripts/test_recover_carousel_keys.py`;
  - lines 126–127 of `scripts/run_sealed_test.py`'s file list.

  Both hold paths only. Nothing from them is used here.
- No arm's recording has been through v1. Session M has not been fetched. Session 1's 6140 recordings
  have not been decoded (the capture evaluation runs separately, under its own frozen protocol).

File hashes: [`MANIFEST.sha256`](MANIFEST.sha256), written in the commit that adds this file.
