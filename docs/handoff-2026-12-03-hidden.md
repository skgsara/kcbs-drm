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

1. **E1** is still running (1,771 of 2,441 instances at 04:10 UTC, about 1.8 per minute). Keep the waiter armed. See
   the [December 1 handoff](handoff-2026-12-01.md) for the waiter, the summarizer steps, and the
   shutdown steps if a session must end first.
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

   A v2 needs its own freeze and a fresh reference recording: a KCBS DRM IQ capture of speech with
   a simultaneous AM simulcast. November 28 is spent for this method. Note that
   `lsf_joint.py` gained these options after the v1 freeze, so v1 is the file at `a111459`.
3. **The FCB bits are not recoverable** with the methods tried here. Copying them from a neighbour is
   the best fill found.
