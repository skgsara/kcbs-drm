# Hidden-role ACELP listener v1 · frozen protocol (2026-12-03)

This freezes a listener that adds recovered hidden-role ACELP words to the keyed listener's stream.
It is written before any run on the held-out synthetic set or on the November 28 broadcast. It is
development data only: syn hyun02 and the two DEV captures.

## Method (frozen)

- Entry point: [`hidden_listen.py`](hidden_listen.py), on a [`keyed_listen.py`](../../../scripts/keyed_listen.py)
  output directory. Every accepted, complete group gets:
  - roles 2 and 3: the joint (j0, j1) LSF key from [`lsf_joint.py`](../lsf-pair/lsf_joint.py)
    (defaults: 2 rounds, top-32 chain re-score, 100 null replicates);
  - roles 2 and 3: the j2 key from [`pitch_solve.py`](../pitch-byte/pitch_solve.py);
  - roles 1, 2 and 3: the 13 gain key bits of j5/j7/j9 from [`gain_solve.py`](../gain-bytes/gain_solve.py).
  Every other unknown byte is copied from the nearest exact word: for role 2 the role-1 word before
  it, for role 3 the role-0 word after it, and for role 1 the role-0 word before it.
  Stream assembly is [`syn_listen.py`](../syn/syn_listen.py)`stream()`. The stock decoder renders it
  at 32 kHz.
- Densities and scales come from the DEV captures only (`work/devsets/devvals.npz`,
  `dev1246.npz`, `dev0448.npz`).
- File hashes: [`MANIFEST.sha256`](MANIFEST.sha256), written in the commit that adds this protocol.
- Policies:
  - `base`: the keyed listener, roles 2–3 concealed.
  - `base_g`: base plus role-1 gain bits.
  - `solver_p_g`: roles 2–3 only where the LSF accept rule passes. The rule: the best key's score
    beats the maximum of 100 random-mask null keys, and the even and odd frame halves pick the same
    key.
  - `solver_all_p_g`: every solved role.
  - `shuffled_all_p_g`: control. `solver_all_p_g` with each role's solved keys taken from another
    group of the same role, a fixed derangement with seed 20261203.
- **Primary policy: `solver_p_g`.** It was chosen by the rule below. The rule was committed
  (`2c8a163`, 02:44 UTC) before the DEV proxy results were read.
  - The DEV proxy runs `lsf_joint.py` in `dev` mode on role 1 of both DEV captures (key truth known),
    with scales fitted on the other capture.
  - If the pooled top-1 (j0, j1) accuracy among roles the accept rule *rejects* is at least 0.50,
    the primary is `solver_all_p_g`. Otherwise it is `solver_p_g`.
  - Reason: on synthetic speech, correct keys in every hidden role are worth about +0.19 eSTOI and
    deranged (wrong) keys about −0.12. Applying a rejected key pays when it is right more than about
    40% of the time; 0.50 leaves a margin.
- Deterministic tie-breaks:
  - first index on argmax;
  - null draws seeded by group index and role;
  - eSTOI seeds as in the harnesses.

## Development results that set the policy

**Synthetic hyun02, 500 groups** (the development set; [README §4, §8](../README.md)):
- LSF top-1 is 0.942 / 0.940 (roles 2 / 3).
- The accept rule covers 78.6% / 73.6% of roles at 99.2% / 98.9% correct.
- eSTOI:

  | policy | eSTOI |
  |---|---|
  | `base` | 0.472 |
  | `base_g` | 0.486 |
  | `solver_p_g` | 0.656 |
  | `solver_all_p_g` | 0.692 |
  | `shuffled_all_p_g` | 0.329 |
  | `exact` | 0.890 |

**DEV proxy, real broadcast.** Role 1 is pseudo-hidden. The left exact role 0 is 1 frame away, the
right one 3 frames away, and roles 2–3 are concealed. Scales are fitted on the other capture.

| capture | roles | top-1 (j0, j1) | j0 right | truth in chain top-32 | accepted | correct among accepted | correct among rejected |
|---|---|---|---|---|---|---|---|
| 2026-11-25 12:46 | 293 | 0.666 | 0.812 | 0.945 | 0.304 | 0.966 (3 wrong) | 0.534 |
| 2026-11-25 04:48 | 197 | 0.553 | 0.761 | 0.939 | 0.259 | 0.902 (5 wrong) | 0.432 |
| pooled | 490 | 0.620 | | | 0.286 | 0.943 | **0.491** |

Pooled accuracy among rejected roles is 0.491, below 0.50, so the primary is `solver_p_g`.

Calibration of the proxy:
- In the same geometry, synthetic role 1 gives top-1 0.84, with 0.714 among rejected roles (100
  groups). Live roles 2–3 on synthetic give 0.94. So the proxy geometry costs about 10 points, and
  real programme audio about 20 more.
- On the edogawa capture, live roles 2–3 pass the accept rule at 46% / 58%.
- In the DEV runs, real accuracy rises with the number of active (non-INACTIVE) frames per role:
  0.35–0.41 with 0–4 active frames, 0.67–0.72 with 10–15.

The DEV proxy was run twice, the second time saving the top-32 scores, and gave identical keys.
Picking from the top 32 by chain + 0.5 × table score would raise pooled DEV top-1 from 0.620 to 0.637,
which is within noise. It is not adopted in v1.

## Evaluations (each to run once, in this order)

1. **Held-out synthetic, na02.** A different reader and text: Na Do-hyang, *Short Stories* part 2,
   read by Eun Ju Choi (LibriVox, `shortstories_2_na_128kb.mp3`, SHA-256 `801731847099f20a…`). The
   first 600 s are encoded exactly like hyun02 (seed 2026120399): 500 groups,
   `work/syn/na02/syn.npz`. Run all three solvers on all groups, then `syn_listen.py` for `base`,
   `base_g`, `solver_p_g`, `solver_all_p_g` and `shuffled_all_p_g`, with `exact` as a reference.
   Report eSTOI against the encoder input, plus LSF, pitch and gain key accuracy against the true
   keys. Runner: [`run_heldout.sh`](run_heldout.sh).
2. **November 28 speech.** Run `hidden_listen.py` on `work/nov28/keyed` (keyed stream SHA-256
   `1653820b…`, 229 accepted groups), then `score_am.py` with the 6100 kHz AM reference for all five
   policies. The reference is `work/nov28/am/6100.wav`; `score_am.py` checks its SHA-256,
   `c9215072…`. Primary panels are 57–76 and 95–114 s. The lag is chosen on the secondary panels. The
   5 s shift control is included.

## Success rule (stated before any evaluation run)

- **Held-out synthetic:** the primary policy is at least `base` + 0.10 eSTOI, and `shuffled_all_p_g`
  is below `base`.
- **November 28, on both primary panels:**
  - the primary policy is at least `base` + 0.05 eSTOI (base is 0.411 / 0.411);
  - `shuffled_all_p_g` is at least 0.05 below the primary;
  - the 5 s shift control is at or below 0.05 for the primary.
- The 0.60 speech milestone is reported, not required.
- Failing either part is reported as a failure of v1. The policy is not re-tuned on these data.

## Results (each run once, after the freeze at `a111459`)

**1. Held-out synthetic na02, 500 groups**
([log](heldout-na02.log), [scores](scores-heldout-na02.json)).
- LSF top-1 is 0.956 / 0.944 for roles 2 / 3. The accept rule covers 78.4% / 75.0% of roles at
  99.7% / 99.2% correct.
- Pitch: 0.81–0.82 of key bits right on average.
- Gains: 0.88–0.89 of key bits right on average.

| policy | eSTOI |
|---|---|
| `base` | 0.478 |
| `base_g` | 0.498 |
| **`solver_p_g` (primary)** | **0.698** |
| `solver_all_p_g` | 0.745 |
| `shuffled_all_p_g` | 0.324 |
| `exact` | 0.960 |

The primary is base + 0.220, against the required +0.10. The shuffled control is below base.
**Passes.**

**2. November 28 speech** ([scores](scores-nov28.json), [listener report](report-nov28.json)).
- 229 live groups.
- LSF keys were solved for 211 / 210 roles (roles 2 / 3), and 129 / 149 passed the accept rule
  (61% / 71%).
- eSTOI against the 6100 kHz AM simulcast, with the lag chosen on the secondary panels:

| policy | 57–76 s | 95–114 s | 5 s shift control |
|---|---|---|---|
| `base` | 0.411 | 0.411 | 0.028 / −0.029 |
| `base_g` | 0.423 | 0.425 | 0.028 / −0.018 |
| **`solver_p_g` (primary)** | **0.573** | **0.564** | 0.009 / −0.014 |
| `solver_all_p_g` | 0.612 | 0.567 | 0.012 / −0.013 |
| `shuffled_all_p_g` | 0.284 | 0.288 | 0.004 / −0.008 |

- The primary is base + 0.162 / + 0.153, against the required +0.05.
- The shuffled control is 0.289 / 0.276 below the primary, against the required 0.05.
- The primary's shift control is at most 0.009, against the 0.05 limit.

**Passes.** The 0.60 milestone is not reached by the primary (0.573 / 0.564). `solver_all_p_g`, the
policy the decision rule did not pick, reaches 0.612 on the first panel and 0.567 on the second.
