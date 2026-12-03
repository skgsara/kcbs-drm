# Hidden-role ACELP listener v2 · frozen protocol (2026-12-03)

v2 changes one thing in the [v1 listener](../live/protocol.md): how the LSF key pair (j0, j1) of
roles 2 and 3 is picked and accepted. This protocol is written before any v2 run on the held-out
data below. The development data are the two DEV captures and the synthetic development set
hyun02.

## Method (frozen)

- Entry points:
  - [`hidden_listen_v2.py`](hidden_listen_v2.py) for a `keyed_listen.py` output;
  - [`run_heldout_v2.sh`](run_heldout_v2.sh) for a synthetic set.
- **LSF key.** [`lsf_joint.py`](../lsf-pair/lsf_joint.py) with `--rerank
  work/dec03-rerank/model-dev-both.pkl`, defaults otherwise.
  - The search, null and chain re-score are v1's.
  - The key is then picked from the chain's top 32 by the learned re-ranker
    ([`rerank.py`](../lsf-pair/rerank.py)). This happens inside the search, so role 3 is searched
    with role 2's re-ranked key decoded.
- **The model** is `rerank.py fit`, run on both DEV captures:
  - the candidates come from `lsf_joint.py dev --save-cands`, role 1 pseudo-hidden, scales fitted on
    the other capture;
  - it has two full-covariance GMM densities, a plaintext prior and conditional-logit weights over
    seven features;
  - the live roles see decoded frames 2 apart, so the lag-3 pair density stands in for lag 2.
- **Accept rule:** the re-ranker's softmax confidence is at least **0.7**.
- **Everything else is v1:**
  - pitch j2 keys from `pitch_solve.py`, gain bits from `gain_solve.py`, the fill of every other
    unknown byte, stream assembly, splicing, the stock decoder at 32 kHz;
  - the policies `base`, `base_g`, `solver_p_g`, `solver_all_p_g`, `shuffled_all_p_g`, and their
    tie-breaks and seeds.
- File hashes: [`MANIFEST.sha256`](MANIFEST.sha256), written in the commit that adds this protocol.

## How the threshold and the primary policy were set (DEV only)

They come from the two-fold cross-capture run of the re-ranker on the DEV proxy
([README](../README.md#toward-v2-dev-only-not-evaluated)): role 1 pseudo-hidden, each capture scored
with everything learned on the other, 490 roles. Pooled by confidence band:

| confidence band | roles | correct |
|---|---|---|
| ≥ 0.9 | 372 | 0.95 |
| 0.8–0.9 | 20 | 0.50 |
| 0.7–0.8 | 17 | 0.59 |
| 0.6–0.7 | 27 | 0.37 |
| 0.5–0.6 | 16 | 0.31 |
| < 0.5 | 38 | 0.18 |

- **Threshold.** v1's synthetic measurement puts the break-even for applying a key at about 40%
  correct (right keys about +0.19 eSTOI, wrong keys about −0.12). The threshold is the lowest band
  edge above which every band is at least 0.40 correct: **0.7**. At 0.7 the pooled coverage is 0.835
  at 0.912 correct.
- **Primary policy.** v1's rule: `solver_all_p_g` if accuracy among rejected roles is at least 0.50,
  otherwise `solver_p_g`. Among DEV roles below 0.7, 22 of 81 are correct (0.27). So the primary is
  **`solver_p_g`** with the v2 accept rule.
- Synthetic development results seen before this freeze:
  - offline re-ranking of hyun02's v1 candidates: LSF top-1 0.966 / 0.954 for roles 2 / 3
    (v1: 0.942 / 0.940);
  - eSTOI 0.691 with confidence ≥ 0.9 (v1 gated: 0.656) and 0.693 for every role.

  These did not set the threshold or the policy.
- Integrated development check on hyun02 (`run_heldout_v2.sh`, 500 groups,
  `work/dec03-live-v2/hyun02-dev`), run after the threshold and policy were fixed:
  - LSF top-1 0.966 / 0.950 for roles 2 / 3 (v1's pick in the same run: 0.942 / 0.938);
  - accepted 98.0% / 96.6% of roles, at 98.2% / 96.5% correct;
  - eSTOI:

    | policy | v2 | v1 (README §8) |
    |---|---|---|
    | `base` | 0.472 | 0.472 |
    | `base_g` | 0.486 | 0.486 |
    | `solver_p_g` (primary) | **0.692** | 0.656 |
    | `solver_all_p_g` | 0.693 | 0.692 |
    | `shuffled_all_p_g` | 0.328 | 0.329 |
    | `exact` | 0.890 | 0.890 |

## Evaluations (each to run once, after the freeze)

1. **Held-out synthetic am02 (prospective).**
   - Source: Guk-seon Ahn, *금수회의록* (Assembly of Animals), part 2, LibriVox
     `animal_meeting_1509_librivox`, file `animalmeeting_02_ahn_128kb.mp3`. The archive's SHA-1
     `5dad6d86…` matches; SHA-256 `26ed4b9f…`.
   - It is a different text, author and reader from hyun02 and na02.
   - The first 600 s are encoded like hyun02 (`make_syn.py`, seed 2026120397): 500 groups,
     `work/syn/am02/syn.npz`, SHA-256 `79874684…`.
   - Runs, each once:
     - v2: `run_heldout_v2.sh work/syn/am02/syn.npz work/dec03-live-v2/am02`;
     - for comparison, v1 on the same set: `../live/run_heldout.sh work/syn/am02/syn.npz
       work/dec03-live/am02-v1`. v1's code path is unchanged by the later, default-off
       `lsf_joint.py` options.
2. **Real broadcast (prospective): deferred.** No unseen KCBS DRM capture with an AM simulcast
   exists yet. A new IQ capture of speech with a simultaneous AM recording is needed. When there is
   one: run `keyed_listen.py`, then `hidden_listen_v2.py` and v1's `hidden_listen.py`, then score
   with the AM harness. Its panels and lag rule are to be fixed before scoring, the same way as
   `score_am.py`.
3. **November 28 re-run (not prospective, descriptive only).**
   - Run `hidden_listen_v2.py work/nov28/keyed work/dec03-live-v2/nov28`, then `score_am.py` with
     the same panels, lag rule and shift control as v1.
   - November 28 was used for v1's evaluation, and v1's results there were known when v2 was
     designed. Its numbers are reported, but they cannot pass or fail v2, and they cannot claim the
     0.60 milestone.

## Success rule (stated before any evaluation run)

- **am02:**
  - v2's primary is at least `base` + 0.10 eSTOI;
  - `shuffled_all_p_g` is below `base`;
  - **v2's primary is at least v1's primary (`solver_p_g` with v1's accept rule) + 0.01 eSTOI**;
  - v2's LSF top-1 is at least v1's, pooled over roles 2 and 3.
- **Real broadcast (when captured):**
  - on both primary panels, v2's primary is at least `base` + 0.05;
  - `shuffled_all_p_g` is at least 0.05 below it;
  - the 5 s shift control is at or below 0.05;
  - v2's primary is at least v1's primary.
- Failing is reported as a failure of v2. Nothing is re-tuned on these data.

## Results

**1. Held-out synthetic am02, 500 groups, each listener run once after the freeze**
([v2 log](heldout-am02.log), [v2 scores](scores-heldout-am02.json), [v1 log](heldout-am02-v1.log),
[v1 scores](scores-heldout-am02-v1.json)).

| | v1 | v2 |
|---|---|---|
| LSF top-1, role 2 / role 3 | 0.934 / 0.962 | 0.924 / 0.938 |
| LSF top-1, pooled | **0.948** | **0.931** |
| roles accepted, role 2 / role 3 | 78.4% / 75.6% | 95.8% / 94.8% |
| correct among accepted | 99.5% / 98.9% | 94.8% / 96.6% |
| eSTOI `base` | 0.486 | 0.486 |
| eSTOI `base_g` | 0.504 | 0.504 |
| eSTOI `solver_p_g` (primary) | 0.705 | **0.739** |
| eSTOI `solver_all_p_g` | 0.748 | 0.744 |
| eSTOI `shuffled_all_p_g` | 0.324 | 0.323 |
| eSTOI `exact` | 0.952 | 0.952 |

Pitch and gain keys are identical in both runs: 0.80–0.81 of j2 key bits right, 0.92 of gain bits.

Against the success rule:
- v2's primary is base + 0.254. Required: +0.10. **Met.**
- `shuffled_all_p_g` is below base. **Met.**
- v2's primary is v1's primary + 0.034. Required: +0.01. **Met.**
- v2's pooled LSF top-1 is 0.931, below v1's 0.948. Required: at least v1's. **Not met.**

**v2 fails its held-out rule.** Its gated listener scores higher than v1's only because its accept
rule passes about 96% of roles instead of about 77%. Its keys are less accurate on this reader:
applied to every role, v2 is 0.744 against v1's 0.748.

Within the v2 run, the re-ranker changed 53 role-2 and 38 role-3 picks:
- 44 were right before and wrong after (22 per role), most at confidence above 0.9;
- 24 were wrong before and right after.

The truth was in the top 32 for 98.9% of roles. On DEV, and on hyun02, the same model raised top-1:
- DEV, cross-capture: 0.620 → 0.806;
- hyun02: 0.942 → 0.966 and 0.938 → 0.950.

So the re-ranker does not carry over to every speaker. Evaluations 2 and 3 are unchanged; they
would describe v2, not rescue it.

**2. Real broadcast (prospective):** still waiting for a new capture.

**3. November 28 re-run (not prospective, descriptive only)**
([scores](scores-nov28-rerun.json), [listener report](report-nov28-rerun.json)).
- 229 live groups. LSF keys were solved for 211 / 210 roles (roles 2 / 3).
- 189 / 188 passed the v2 accept rule; v1's rule would pass 130 / 146.
- The re-ranker changed 34 / 29 picks from v1's.
- eSTOI against the 6100 kHz AM simulcast, same harness, lag chosen on the secondary panels:

| policy | 57–76 s | 95–114 s | 5 s shift control |
|---|---|---|---|
| `base` | 0.411 | 0.411 | 0.028 / −0.029 |
| `base_g` | 0.423 | 0.425 | 0.028 / −0.018 |
| v2 `solver_p_g` (primary) | 0.617 | 0.566 | 0.012 / −0.018 |
| v2 `solver_all_p_g` | 0.617 | 0.566 | 0.012 / −0.015 |
| v2 `shuffled_all_p_g` | 0.276 | 0.286 | 0.001 / −0.011 |
| v1 `solver_p_g` (frozen run) | 0.573 | 0.564 | |
| v1 `solver_all_p_g` (frozen run) | 0.612 | 0.567 | |

On this broadcast, v2's gated listener matches applying every key, because it accepts about 90%
of roles. Its keys are no better than v1's: every role, 0.617 / 0.566 against 0.612 / 0.567. The
first panel is above 0.60 and the second is not. This run is not prospective, so it is not a
milestone result.
