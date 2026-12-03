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
- **Primary policy: PRIMARY_TBD.** It is chosen by the rule below, which was written (02:47 UTC)
  before the DEV proxy results were read.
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

DEV_TBD

## Evaluations (each to run once, in this order)

1. **Held-out synthetic, na02.** A different reader and text: Na Do-hyang, *Short Stories* part 2,
   read by Eun Ju Choi (LibriVox, `shortstories_2_na_128kb.mp3`, SHA-256 `801731847099f20a…`). The
   first 600 s are encoded exactly like hyun02 (seed 2026120399): 500 groups,
   `work/syn/na02/syn.npz`. Run all three solvers on all groups, then `syn_listen.py` for `base`,
   `base_g`, `solver_p_g`, `solver_all_p_g` and `shuffled_all_p_g`. Report eSTOI against the
   encoder input, plus LSF, pitch and gain key accuracy against the true keys.
2. **November 28 speech.** Run `hidden_listen.py` on `work/nov28/keyed` (keyed stream SHA-256
   `1653820b…`, 229 accepted groups), then `score_am.py` with the 6100 kHz AM reference for all five
   policies. Primary panels are 57–76 and 95–114 s. The lag is chosen on the secondary panels. The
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
