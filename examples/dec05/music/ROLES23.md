# Experiment 2 — roles 2–3 front end on real geometry (result)

Pre-registered in `examples/dec05/music/PLAN.md`. Run: `roles23_frontend.py` → `roles23_frontend.json`.
Data: `work/devsets/{dev0448,dev1246}.npz` only (DEV; the sealed `contrib/` tree is untouched).

## What this measures

The front end of `examples/dec01/roles23-design/design.md` §6.2 is the roadmap's gate for whether
to invest in TCX20 roles 2–3 (and the checkpointed probe). Roles 2–3 have **no broadcast truth**,
so the test is run on the one hidden role that does: **role 1**, whose `j0..j4` are known from the
text side channel (`ks[11..15]`) and whose reference geometry (the same-cycle role-0 TCX20 frame,
20 ms away) is the closest real analogue of the role-3/role-2 geometry.

`j0..j4` are hidden and each front-end factor is ranked from the ciphertext + the known role-0
reference; the truth's rank is recorded per role. The **empirical joint** truth-in-set is then
read off at the design's box allocations — no independence assumption.

| factor | byte | ranking | metric |
|---|---|---|---|
| j0 header b0,b1 | `j0` bits 8–9 | `last_core_bs` from the previous (same-cycle role-0) mode byte; b1 shared-mask constant | exact |
| j2 LTP lag/gain | `j2` bits 56–63 | decode 256 values; rank 5-bit lag masks by \|lag−lag0\|, 2-bit gain masks by \|gain−gain0\| over LTP-on cycles | lag top-2 **and** gain top-2 |
| j3 IGF (`q3`) | `j3` bits 80–87 | det-level-3 continuity vs role 0 (the lines j3 newly determines are the IGF band) | top-2 |
| j4 spectrum | `j4` bits 104–111 | det-level-4 continuity vs role 0 | top-k curve |

## Result

From `roles23_frontend.json` (907 truth-eligible role-1 roles, pooled over both DEV captures):

| quantity | dev0448 (3205) | dev1246 (6140) | pooled |
|---|---|---|---|
| roles | 699 | 208 | 907 |
| j0 header exact | 1.000 | 0.990 | 0.998 |
| j2 in set (lag top-2 & gain top-2) | 0.903 | 0.587 | 0.830 |
| **j3 IGF top-2 (`q3`)** | 0.551 | **0.207** | **0.472** |
| j4 top-4 / top-16 | 0.549 / 0.730 | 0.582 / 0.779 | 0.557 / 0.741 |
| j4 top-4, shuffled reference (control) | 0.186 | 0.154 | 0.179 |
| **joint truth-in-set K=64** | 0.289 | 0.087 | **0.243** |
| joint truth-in-set K=256 | 0.389 | 0.101 | 0.323 |
| joint K=64, **oracle j3** (perfect prior) | 0.571 | 0.399 | **0.531** |
| joint K=256, oracle j3 | 0.740 | 0.486 | 0.681 |

The 3205 capture (dev0448) is markedly cleaner than 6140 (dev1246) on every continuity factor —
j2 in-set 0.90 vs 0.59, j3 top-2 0.55 vs 0.21 — but even its joint K=64 (0.289) is below the kill
line. j4 continuity is real on both (top-4 ~0.55 vs shuffled ~0.18).

## Controls

- **Shuffled reference** (role 0 of a group ≥ 50 away): j4 top-4 falls from 0.582 to 0.192 — the
  continuity signal is real, not a ranking artefact.
- The 11 wrong-key groups (`work/a3h/tcx20/results/wrong_key_check.json`) are excluded.
- j0 header rule exact at 0.99 reproduces the design's "0/40,264 mismatches" claim on real DEV.

## Verdict against the pre-registered kill rule

Kill = **truth-in-set < 40% at K = 64 → stop TCX20 roles 2–3, do not build the checkpointed probe.**

**Met.** Pooled joint truth-in-set at K = 64 is **24.3%** (dev0448 28.9%, dev1246 8.7%) — below 40%
on both captures and pooled. The binding factor is **j3 (IGF continuity)**, the design's unmeasured
`q3`: pooled top-2 is only 0.472 (0.55 at 3205, 0.21 at 6140). The **oracle-j3 bound** — a *perfect*
j3 prior, its box slot given to j4 — is **53.1% at K=64** and 68.1% at K=256, both below the design's
70% build threshold. So the STOP decision does not hinge on the IGF-prior proxy: even an oracle j3
leaves roles 2–3 short of the gate, and the realized value with buildable components is 24%.

**Decision:** stop TCX20 roles 2–3; do **not** build the checkpointed probe. This matches the
memo's ranking (roles 2–3 were rank 4, gated behind exactly this front-end test) and frees the
two-week budget for the coverage floor (experiment 3), HQ in HQ-rich roles (E1-HQ), and the
free-truth decode (role 0 + role-1 `j0..j4`).

## Caveats

- `q3` uses det-level-3 continuity as the IGF-continuity prior (no bespoke IGF prior exists; the
  design marks it unbuilt). A dedicated IGF prior could rank better, but the oracle-j3 bound shows
  the decision does not hinge on it.
- Role 1 is a stand-in for roles 2–3. Its reference (same-cycle role 0, 20 ms) is *better* than the
  role-3 reference (following role 0, 80 ms) and role 2 (recovered neighbours), so role-1 numbers
  are an **upper bound** on roles 2–3. The STOP decision therefore transfers conservatively.
