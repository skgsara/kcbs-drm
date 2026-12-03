# December 3 (later) handoff · hidden-role ACELP words recovered from codec structure

**Status.** Three hidden ACELP fields can now be recovered from codec structure, using the exact
role-0 and role-1 neighbours the IQ-only receiver already gives:
- the LSF pair (j0, j1);
- the coarse pitch (j2);
- the gain-index bits of j5/j7/j9.

On synthetic KCBS-condition speech this lifts eSTOI from 0.472 to 0.692, matching the oracle for true
j0–j2. On the real broadcast the LSF pair is harder: 0.55–0.67 top-1 on the DEV proxy. The accept rule
stays about 94% correct on the roles it passes.

A listener using the recovered words was frozen at `a111459` and evaluated once:

| run | keyed listener (base) | **hidden-role listener (primary)** | shuffled-key control |
|---|---|---|---|
| November 28 speech, eSTOI vs AM, primary passages | 0.411 / 0.411 | **0.573 / 0.564** | 0.284 / 0.288 |
| held-out synthetic reader, eSTOI vs encoder input | 0.478 | **0.698** | 0.324 |

Both pass the pre-registered success rule. The primary applies LSF keys only where the accept rule
passes. Applying every solved key gives 0.612 / 0.567. The 0.60 speech milestone is therefore met on
one passage, and only by the variant the decision rule did not pick, so it is not claimed.

[Results, tables and scripts](../examples/dec03/README.md) ·
[frozen protocol](../examples/dec03/live/protocol.md)

**Update, later on December 3 · re-ranker and listener v2.**
- **Re-ranker.** [`rerank.py`](../examples/dec03/lsf-pair/rerank.py) is a learned re-ranker of the
  LSF search's top 32. On the DEV proxy, cross-capture, it raises real-data top-1 from 0.620 to
  0.806. Its strongest feature is the pre-sort inversion count.
- **v2, frozen.** v2 is v1 with the re-ranker, accepting at confidence ≥ 0.7. It was frozen at
  `0cb1620` ([protocol](../examples/dec03/live-v2/protocol.md)) and run once on a new held-out
  reader, am02.
- **v2 fails its rule.**
  - Its gated eSTOI is 0.739, against v1's 0.705 on the same set, through coverage: 95% of roles
    against 77%.
  - Its LSF top-1 is 0.931 against v1's 0.948. The re-ranker overturned 44 correct picks on this
    reader. The rule required top-1 at least v1's.
- **Also measured** ([README §7–8](../examples/dec03/README.md)):
  - the FCB damage is spread over roles 1–3;
  - voicing-conditional gain substitution is another null fill;
  - a wrong pitch key costs 0.024 eSTOI below the neighbour copy, and a right one gains 0.045.
- **Real data.** A real-data test of any new version needs a new 6140 kHz IQ capture of speech with
  a simultaneous 6100 kHz AM recording. The November 19 wideband files carry an unusable AM
  channel, and their programme was music.

**Update, end of December 3 · E1, B0 and a3s-fill finished; listener v3 passed.**
- **E1** finished at 09:21 UTC, with 2,441 records and an identical determinism check. Its verdict
  is **FAIL_M4_PASS_M7**:
  - leaks at m = 4–7: 29 of 624, 4 of 572, 0 of 544, 0 of 514;
  - the 6140 capture's m = 4 leaks: 0 of 187;
  - W4 = 79, so E2 runs v2.1;
  - j9 is not allowed on broadcast;
  - broadcast TCX20 commits stay exploratory; the next step is a v3 taking eligibility from the
    leak curve, tested on E3 ([summary](../examples/dec01/a3t-v2-e1/results/dev_summary.json),
    [addenda](../examples/dec01/a3t-v2-e1/addenda.md)).
- **B0**, registered at `f74f452`, ran 138 of 138 runs.
  - Overall **PASS**: REPRODUCED_I1, 623/623 and 365/365 seedless, 0 wrong keys.
  - Edit arm **EDIT_NOT_HANDLED**, with the session-M signature REPRODUCED.
  - The memo's order stands. Next is the per-segment v1 run on session M, which needs the user's OK
    for the rebuild ([addenda](../examples/dec01/b0-carousel/addenda.md)).
- **a3s-fill** ran its registered run: 9 of 9 sources, valid. Its two parts:
  - **Part (i): SHIP.** Dm 3.70, Sa 0.490. Headline flags: the bootstrap 95% interval [−1.76, 5.87]
    includes 0 and 3, and the dense grid gives NO_SHIP_MUSIC.
  - **Part (ii): DROP_J0TO4_ONLY.** The best memo small class, `j0j2`, reaches 0.593; only full
    `j0to4` reaches 0.60, at 0.747. A3.S closes under the memo
    ([addenda](../examples/dec01/a3s-fill/addenda.md)).
  - Before the run, `work/phase1/streams` was rebuilt to its pinned hashes, and pystoi 0.4.1 was
    installed with `--no-deps`.
- **Listener v3** is v2 with a signed re-ranker that drops the static density. It was frozen at
  `d97961a` ([protocol](../examples/dec03/live-v3/protocol.md)) and run once on vb05: five VOA
  Korean news briefings, new speakers.
  - **It passes.** Gated eSTOI 0.716 against v1's 0.652, and pooled LSF top-1 0.934 against 0.916.
  - Role 3 is level with v1. Its truth is in the top 32 for only 93% of roles.

## What is new

| Path | What it does |
|---|---|
| [`examples/dec03/live/hidden_listen.py`](../examples/dec03/live/hidden_listen.py) | `keyed_listen.py` output → hidden-role solvers → spliced G.192 → 32 kHz WAV per policy, plus `report.json` |
| [`examples/dec03/lsf-pair/lsf_sweep.py`](../examples/dec03/lsf-pair/lsf_sweep.py) | Patched decoder that evaluates all 65,536 (j0, j1) plaintexts per frame from the real predictor state |
| [`examples/dec03/lsf-pair/lsf_joint.py`](../examples/dec03/lsf-pair/lsf_joint.py) | Joint LSF key search: anchors, chain re-score, random-mask null, even/odd halves |
| [`examples/dec03/pitch-byte/pitch_solve.py`](../examples/dec03/pitch-byte/pitch_solve.py) | j2 key from pitch-contour continuity |
| [`examples/dec03/gain-bytes/gain_solve.py`](../examples/dec03/gain-bytes/gain_solve.py) | 13 gain-index key bits of j5/j7/j9 from the memoryless gain tables |
| [`examples/dec03/fcb/`](../examples/dec03/fcb/) | FCB dump decoder and index-decoder port, identifiability probe (null) and fill test (no gain) |
| [`examples/dec03/syn/`](../examples/dec03/syn/) | Synthetic sets with full truth (`make_syn.py`) and the policy listener (`syn_listen.py`) |

## Environment

As in the [December 3 handoff](handoff-2026-12-03.md#environment), plus these `work/` items, none in
git:
- **Synthetic sets.**
  - hyun02: development set. Source `short_stories_02_hyun_128kb.mp3` from the LibriVox
    `short_stories_hyun_1411_librivox` item, built with
    `make_syn.py SRC 600 2026120302 work/syn/hyun02/syn.npz`.
  - na02: held out, now spent. Source `shortstories_2_na_128kb.mp3` from
    `short_stories_na_1412_librivox`, built with seed 2026120399.
  - am02: held out for v2, now spent. Source `animalmeeting_02_ahn_128kb.mp3` from
    `animal_meeting_1509_librivox`, built with seed 2026120397 (`work/syn/dl-am02`, `work/syn/am02`).
  - vb05: held out for v3, now spent. Built by `examples/dec03/live-v3/make_vb05.sh` (downloads in
    `work/syn/dl-voa`), then `make_syn.py work/syn/vb05/src.wav 600 2026120395 work/syn/vb05/syn.npz`.
  - ps20: Pansori TEDxKR, rejected as WB-coded (`work/syn/dl-pansori`, `work/syn/ps20`). Unused.
- **Re-ranker files** (`work/dec03-rerank/`):
  - the DEV candidate runs `joint-dev*-r1.npz` and `cands-dev*-r1.pkl`;
  - the models `model-dev-both.pkl` (v2, `rerank.py fit`) and `model-v3-signed-nostatic.pkl` (v3,
    `rerank.py fit MODEL --signed --drop static`, reproducible byte for byte);
  - the hyun02 candidate runs `joint-syn-s{0,250}.npz` and `cands-syn-s{0,250}.pkl`.
- **Decoders.**
  - The sweep decoder: `python examples/dec03/lsf-pair/lsf_sweep.py --build`.
  - The FCB dump decoder: `python examples/dec03/fcb/fcb_dump.py --build`.

## Data-hygiene disclosures (this session)

- Early in the session, before the rules were re-read: a few recursive greps over `examples/`, one
  `find` under `examples/`, and one `examples/*.md` glob. None touched `contrib/kcbsdrm/reference/`,
  `contrib/kcbsdrm/keys/` or the seed-scan receipt.
- The December 2 TEST run decoded TEST role-0 audio for the EVS audit, as its frozen protocol
  required. No TEST audio or text was used for any model here.
- Each downloaded audio file went into its own directory (`work/syn/dl-hyun02`, `work/syn/dl-na02`)
  and was read only by ffmpeg.
- November 28 was used earlier for development (byte-value measurements). The hidden-role solvers
  first touched it in the single frozen run above.

## Where to resume

1. **E1, B0 and a3s-fill are finished** (update block above). The open next steps from their
   decision rules:
   - E2 runs v2.1 (E1, widening dropped);
   - a leak-curve v3 tested on E3 (E1);
   - the session-M per-segment v1 run (B0), which needs the user's OK for the rebuild;
   - the separate, reviewed receiver change if `role1_donor` is to be replaced (a3s-fill part i).
2. **Real-data LSF accuracy is the lever.** The synthetic set is clean read speech, and real
   programme audio cuts top-1 by about 20 points.
   - **Already measured on DEV.** Two `lsf_joint.py` options, both off by default, which is v1:
     `--prior DEV.npz` (a j0/j1 plaintext prior per coder family) and `--combine-w 0.5` (chain +
     table pick). Together they raise pooled DEV top-1 from 0.620 to 0.684 and accepted-key accuracy
     from 0.943 to 0.987 ([README](../examples/dec03/README.md#toward-v2-dev-only-not-evaluated)).
   - **Still open:**
     - LSF transition densities fitted with correlation across dimensions, not independent Laplace
       terms;
     - DEV-like synthetic material: broadcast speech with music beds.

   Any new version needs its own freeze and a fresh reference recording: a KCBS DRM IQ capture of speech with
   a simultaneous AM simulcast. November 28 is spent for this method. Note that
   `lsf_joint.py` gained these options after the v1 freeze, so v1 is the file at `a111459`.
3. **The FCB bits are not recoverable** with the methods tried here. Copying them from a neighbour is
   the best fill found.
4. **Listener v3 passed on vb05.** The re-ranker's limit is now role 3's search: its truth
   is in the top 32 for 93% of roles.
   - In 30 of the 34 misses, role 2's key was right. So the cause lies in role 3's own search, not
     in a wrong role-2 key.
   - A wider candidate list for role 3 is the next lever. This diagnosis was made on vb05 after its
     evaluation. Any change needs its own freeze and new held-out speakers. vb05 is now
   spent, and so are am02, na02 and November 28. The real-broadcast test of v3 waits for a new
   6140 kHz IQ capture of speech with a simultaneous 6100 kHz AM recording:
   `hidden_listen_v2.py KEYED OUT --model work/dec03-rerank/model-v3-signed-nostatic.pkl`.
