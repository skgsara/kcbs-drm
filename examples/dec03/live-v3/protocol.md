# Hidden-role ACELP listener v3 · frozen protocol (2026-12-03)

v3 changes one thing in the [v2 listener](../live-v2/protocol.md): the re-ranker's model. v2 failed
its held-out rule on am02 (its LSF top-1 fell below v1's). The diagnosis on am02 found two causes
([README](../README.md#toward-v2-dev-only-not-evaluated)):
- the static GMM density of LSF vectors, learned on DEV broadcast audio, penalised a new speaker's
  true vectors;
- the chain score carried a negative weight, a collinearity artefact of the DEV fit.

v3 refits the re-ranker with sign-constrained weights and without the static density. This protocol
is written before any v3 run on the held-out data below.

The development data are:
- the two DEV captures;
- hyun02;
- am02, which v1 and v2 used as held-out and which has been development data since v2's diagnosis.

## Method (frozen)

- **Entry points:**
  - for a synthetic set, [`run_heldout_v3.sh`](run_heldout_v3.sh), which is v2's runner with the v3
    model;
  - for a `keyed_listen.py` output, `../live-v2/hidden_listen_v2.py KEYED OUT --model
    work/dec03-rerank/model-v3-signed-nostatic.pkl`.
- **LSF key.** [`lsf_joint.py`](../lsf-pair/lsf_joint.py) with `--rerank
  work/dec03-rerank/model-v3-signed-nostatic.pkl`, defaults otherwise. The search, null, chain
  re-score and in-search re-ranking are v2's.
- **The model** is `rerank.py fit MODEL --signed --drop static`, run on both DEV captures. The
  candidates and the conditional-logit fit are v2's, with two changes:
  - **signed:** the weights of the quality scores (table, chain, prior, pair) are bounded at ≥ 0, and
    those of the counts (bit errors, inversions) at ≤ 0;
  - the static density's weight is fixed at 0.
- **Fitted weights,** on the raw feature scale:

  | table | chain | prior | static | pair | nber | ninv |
  |---|---|---|---|---|---|---|
  | 0.0908 | 0 (at its bound) | 0.8913 | 0 (dropped) | 0.3090 | −0.0048 | −2.5325 |

  The fit does not use the chain score: its weight sits at the bound. Refitting with the committed
  `rerank.py` reproduces the model file byte for byte (SHA-256 `33327126…`).
- **Accept rule:** the re-ranker's softmax confidence is at least **0.7**.
- **Everything else is v1's,** as in v2:
  - pitch, gain and fill;
  - stream assembly, splicing and the decoder;
  - the policies, with their tie-breaks and seeds.
- **Code change since v2's freeze.** [`rerank.py`](../lsf-pair/rerank.py) gained the default-off
  `--signed` and `--drop` options. Without them the optimiser gets `bounds=None`, which is v2's call
  unchanged. `rank()` and the features are unchanged.
- File hashes: [`MANIFEST.sha256`](MANIFEST.sha256), written in the commit that adds this protocol.

## How the threshold and the primary policy were set (DEV only)

They come from the v3 two-fold cross-capture run on the DEV proxy (`rerank.py OUT.json --signed
--drop static`, `work/dec03-rerank/rerank-cv-v3.json`):
- role 1 is pseudo-hidden;
- each capture is scored with everything learned on the other;
- 490 roles, pooled top-1 0.829 (v2: 0.806; v1 pick: 0.620).

| confidence band | roles | correct |
|---|---|---|
| ≥ 0.9 | 385 | 0.95 |
| 0.8–0.9 | 12 | 0.50 |
| 0.7–0.8 | 23 | 0.57 |
| 0.6–0.7 | 22 | 0.32 |
| 0.5–0.6 | 15 | 0.40 |
| < 0.5 | 33 | 0.21 |

- **Threshold.** Same rule as v2: the lowest band edge above which every band is at least 0.40
  correct. The 0.6–0.7 band is below 0.40, so the threshold is **0.7**. Pooled coverage at 0.7 is
  0.857, at 0.919 correct.
- **Primary policy.** Same rule as v2: `solver_all_p_g` if at least half the rejected roles are
  correct, otherwise `solver_p_g`. 20 of the 70 DEV roles below 0.7 are correct (0.29), so the
  primary is **`solver_p_g`** with the v3 accept rule.
- Development results seen before this freeze, from offline re-ranking of saved candidates
  ([README](../README.md#toward-v2-dev-only-not-evaluated)). LSF top-1:

  | | DEV 12:46 | DEV 04:48 | hyun02 | am02 diagnosis (100 groups) |
  |---|---|---|---|---|
  | v1 pick | 0.666 | 0.553 | 0.941 | 0.930 |
  | v2 | 0.799 | 0.817 | 0.960 | 0.910 |
  | **v3** | **0.840** | **0.812** | **0.964** | **0.950** |

  The variant was chosen from these columns and the alternatives in the README table. On am02 the
  decoder-intrinsic-only variant scored higher (0.965), but it was weaker on DEV.
- **Integrated development check on hyun02** (`run_heldout_v3.sh`, 500 groups,
  `work/dec03-live-v3/hyun02-dev`), run after the threshold and policy were fixed:

  - LSF top-1 0.974 / 0.954 for roles 2 / 3. In the same run v1's pick scored 0.942 / 0.936; v2's
    run scored 0.966 / 0.950.
  - Accepted 97.6% / 98.0% of roles, at 99.2% / 96.3% correct.
  - Pitch and gain keys are the same as in v1 and v2.
  - eSTOI:

    | policy | v3 | v2 (its protocol) | v1 (README §8) |
    |---|---|---|---|
    | `base` | 0.472 | 0.472 | 0.472 |
    | `base_g` | 0.486 | 0.486 | 0.486 |
    | `solver_p_g` (primary) | **0.693** | 0.692 | 0.656 |
    | `solver_all_p_g` | 0.694 | 0.693 | 0.692 |
    | `shuffled_all_p_g` | 0.328 | 0.328 | 0.329 |
    | `exact` | 0.890 | 0.890 | 0.890 |

## Held-out data

**vb05 (prospective, multi-speaker broadcast speech).**
- Source: VOA Korean, *VOA 뉴스 브리핑* (daily news briefing). VOA's own productions are US-government
  works.
- The selection rule was fixed before any of this audio was downloaded
  ([`make_vb05.sh`](make_vb05.sh)):
  - the five most recent episodes in the podcast feed (`zoneId=8419`) as fetched on 2026-12-03,
    dated 2026-12-03, 12-02, 12-01, 11-28 and 11-27;
  - 60–180 s of each, which skips the shared opening;
  - joined in feed order, 600 s in total.
- Hashes:
  - feed copy: SHA-256 `46787e72…`;
  - episodes: 44.1 kHz MP3, about 100 kb/s; hashes in the manifest;
  - `work/syn/vb05/src.wav`: `dc340525…`.
- Encoded like hyun02 (`make_syn.py`, seed 2026120395): 500 groups, `work/syn/vb05/syn.npz`,
  SHA-256 `5c44f77e…`.
- Usability check, fixed before encoding: at least 0.9 of words in the SWB ACELP mode-byte range
  (0x50–0x9F). It came out at 0.947, so the set is usable.
- No version has seen these speakers or this programme. They differ from every reader in hyun02,
  na02 and am02. They are newsreaders and reporters rather than audiobook readers.

**A held-out source tried and rejected before any run: ps20.**
- The first choice was 20 speakers from the Pansori TEDxKR corpus (OpenSLR 58), built with
  [`make_multispk.py`](../syn/make_multispk.py):
  - corpus `tar.gz` SHA-256 `acfe2c88…`;
  - `src.wav` SHA-256 `3db6416b…`.
- That corpus is 16 kHz audio. With no energy above 8 kHz, the encoder's bandwidth detector coded it
  as WB: only 0.023 of words fell in the SWB ACELP range, against 0.996 for am02.
- The listener handles SWB 13.2 kb/s frames only, as KCBS sends them. No solver or listener ran on
  ps20. It was rejected on that encoder statistic alone, and vb05 was chosen next.

## Evaluations (each to run once, after the freeze)

1. **Held-out synthetic vb05.** Each of these runs once:
   - v3: `run_heldout_v3.sh work/syn/vb05/syn.npz work/dec03-live-v3/vb05`;
   - v1, for comparison: `../live/run_heldout.sh work/syn/vb05/syn.npz work/dec03-live/vb05-v1`;
   - v2, descriptive only (not part of the success rule): `../live-v2/run_heldout_v2.sh
     work/syn/vb05/syn.npz work/dec03-live-v2/vb05`. It shows whether v2's am02 failure recurs on new
     speakers.
2. **Real broadcast (prospective): deferred.** It needs a new 6140 kHz IQ capture of speech with a
   simultaneous 6100 kHz AM recording. When there is one:
   - run `keyed_listen.py`;
   - run the v3 listener above, and v1's `hidden_listen.py`;
   - score with the AM harness, with its panels and lag rule fixed before scoring, as for
     `score_am.py`.

## Success rule (stated before any evaluation run)

- **vb05:**
  - v3's primary is at least `base` + 0.10 eSTOI;
  - `shuffled_all_p_g` is below `base`;
  - v3's primary is at least v1's primary (`solver_p_g` with v1's accept rule) + 0.01 eSTOI;
  - v3's LSF top-1, pooled over roles 2 and 3, is at least v1's.
- **Real broadcast (when captured):**
  - on both primary panels, v3's primary is at least `base` + 0.05;
  - `shuffled_all_p_g` is at least 0.05 below it;
  - the 5 s shift control is at or below 0.05;
  - v3's primary is at least v1's primary.
- A failure is reported as a failure of v3. Nothing is re-tuned on these data.

## Results

The protocol above is as frozen at `d97961a`, which `MANIFEST.sha256` pins. This section was added
after the runs.

**1. Held-out synthetic vb05: 487 live groups, each listener run once after the freeze**
([v3 log](heldout-vb05.log), [v3 scores](scores-heldout-vb05.json), [v1 log](heldout-vb05-v1.log),
[v1 scores](scores-heldout-vb05-v1.json)).

| | v1 | v3 |
|---|---|---|
| LSF top-1, role 2 / role 3 | 0.914 / 0.918 | 0.951 / 0.918 |
| LSF top-1, pooled | **0.916** (892 / 974) | **0.934** (910 / 974) |
| roles accepted, role 2 / role 3 | 69.4% / 62.6% | 97.3% / 97.9% |
| correct among accepted | 99.4% / 99.3% | 96.8% / 93.7% |
| eSTOI `base` | 0.470 | 0.470 |
| eSTOI `base_g` | 0.489 | 0.489 |
| eSTOI `solver_p_g` (primary) | 0.652 | **0.716** |
| eSTOI `solver_all_p_g` | 0.715 | 0.718 |
| eSTOI `shuffled_all_p_g` | 0.334 | 0.334 |
| eSTOI `exact` | 0.940 | 0.940 |

Pitch and gain keys are identical in both runs: 0.78–0.80 of j2 key bits right, 0.97 of gain bits.

Against the success rule:
- v3's primary is base + 0.246. Required: +0.10. **Met.**
- `shuffled_all_p_g` (0.334) is below base (0.470). **Met.**
- v3's primary is v1's primary + 0.064. Required: +0.01. **Met.**
- v3's pooled LSF top-1 is 0.934, against v1's 0.916. Required: at least v1's. **Met.**

**v3 passes its held-out rule on vb05.**

What carries the gain:
- **Role 2.** The re-ranker changed 47 of v1's role-2 picks: 26 from wrong to right, 8 from right to
  wrong, and 13 from one wrong key to another.
- **Role 3.** It is level with v1 at 0.918. Of 38 changed picks, 3 went from wrong to right and 5
  from right to wrong.
- **Truth in the top 32.** The truth was there for 98.8% of role-2 roles but only 93.0% of role-3
  roles. A re-ranker of the top 32 cannot reach the rest.
- **Picks lost.** Five of the 13 picks turned from right to wrong were at confidence ≥ 0.9.
- **Where the eSTOI gain comes from.** Most of the gated gain is coverage: 97.6% of roles accepted
  against v1's 66%. Applied to every role, v3's keys score 0.718, against v1's 0.715.
- **Rejected roles.** 23 roles fell below 0.7, and 17% of them were correct. That supports the
  gated primary.

**v2 on vb05 (descriptive only, not part of the rule)**
([log](heldout-vb05-v2.log), [scores](scores-heldout-vb05-v2.json)):

| | v1 | v2 | v3 |
|---|---|---|---|
| LSF top-1, role 2 / role 3 | 0.914 / 0.918 | 0.924 / 0.877 | 0.951 / 0.918 |
| LSF top-1, pooled | 0.916 | 0.900 | 0.934 |
| eSTOI, gated primary | 0.652 | 0.710 | 0.716 |
| eSTOI, every role | 0.715 | 0.712 | 0.718 |

v2's failure recurs on these new speakers: its pooled top-1 is again below v1's, by 1.5 points, and
role 3 loses 4 points. Signing the weights and dropping the static density removed that loss, the
fix the am02 diagnosis pointed to.

**2. Real broadcast (prospective):** waiting for a new capture.

**3. November 28 (post hoc, descriptive only).** This run is not in the frozen protocol. November 28
was spent for v1 and v2, and v1's and v2's results there were known before v3 was designed. So it
cannot pass or fail v3, and it cannot claim the 0.60 milestone. It ran once:
`hidden_listen_v2.py work/nov28/keyed work/dec03-live-v3/nov28 --model
work/dec03-rerank/model-v3-signed-nostatic.pkl`. It was scored with `score_am.py`, using the same
panels, lag rule and shift control ([scores](scores-nov28-descriptive.json),
[report](report-nov28-descriptive.json)).
- 229 live groups. LSF keys were solved for 211 / 210 roles (roles 2 / 3), and 189 / 190 passed the
  accept rule.
- v3 changed 31 / 23 picks from v1's. 401 of 421 picks equal v2's.

| policy | 57–76 s | 95–114 s | 5 s shift control |
|---|---|---|---|
| `base` | 0.411 | 0.411 | 0.028 / −0.029 |
| v3 `solver_p_g` (primary) | 0.617 | 0.567 | 0.012 / −0.014 |
| v3 `solver_all_p_g` | 0.617 | 0.567 | 0.012 / −0.014 |
| v3 `shuffled_all_p_g` | 0.278 | 0.287 | 0.000 / −0.010 |
| v2 `solver_p_g` (its descriptive run) | 0.617 | 0.566 | |
| v1 `solver_p_g` (frozen run) | 0.573 | 0.564 | |

On this broadcast v3 is practically identical to v2. Its gain over v1's gated listener is coverage,
as on vb05. The second panel stays below 0.60.
