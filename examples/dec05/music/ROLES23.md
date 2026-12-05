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

From `roles23_frontend.json` (821 truth-eligible role-1 roles — groups whose key was accepted, with
the 11 wrong-key counters excluded — pooled over both DEV captures):

| quantity | dev0448 (3205) | dev1246 (6140) | pooled |
|---|---|---|---|
| roles | 628 | 193 | 821 |
| j0 header exact | 1.000 | 0.990 | 0.998 |
| j2 in set (lag top-2 & gain top-2) | 0.946 | 0.705 | 0.889 |
| **j3 IGF top-2 (`q3`)** | 0.553 | **0.192** | **0.468** |
| j4 top-4 / top-8 / top-16 | 0.556 / 0.640 / 0.736 | 0.596 / 0.668 / 0.793 | 0.565 / 0.647 / 0.749 |
| j4 top-4, shuffled reference (control) | 0.182 | 0.161 | 0.177 |
| **joint truth-in-set K=64** | 0.298 | 0.098 | **0.251** |
| joint truth-in-set K=256 | 0.395 | 0.109 | 0.328 |
| joint K=64, **oracle j3** (perfect prior) | 0.604 | 0.492 | **0.577** |
| joint K=256, oracle j3 | 0.783 | 0.596 | 0.739 |

The 3205 capture (dev0448) is markedly cleaner than 6140 (dev1246) on every continuity factor —
j2 in-set 0.95 vs 0.71, j3 top-2 0.55 vs 0.19 — but even its joint K=64 (0.298) is below the kill
line. j4 continuity is real on both (top-4 ~0.57 vs shuffled ~0.18).

## Controls

- **Shuffled reference** (role 0 of a group ≥ 50 away): j4 top-4 falls from 0.565 to 0.177 — the
  continuity signal is real, not a ranking artefact.
- The 11 wrong-key groups (`work/a3h/tcx20/results/wrong_key_check.json`, matched by **counter**) are
  excluded, and only groups whose key was **accepted** are scored (valid truth). Input + probe hashes
  are recorded in the JSON `provenance`.
- j0 header rule exact at 0.998 reproduces the design's "0/40,264 mismatches" claim on real DEV.

## Verdict against the pre-registered kill rule

Kill = **truth-in-set < 40% at K = 64 → stop TCX20 roles 2–3, do not build the checkpointed probe.**

**Met.** Pooled joint truth-in-set at K = 64 is **25.1%** (dev0448 29.8%, dev1246 9.8%) — below 40%
on both captures and pooled. The binding factor is **j3 (IGF continuity)**, the design's unmeasured
`q3`: pooled top-2 is only 0.468 (0.55 at 3205, 0.19 at 6140).

**Two decisions, kept separate (review correction):**

1. **Do not build the checkpointed probe now — fully supported.** Even a *perfect* j3 prior (the
   oracle-j3 bound, its box slot given to j4) reaches only **57.7% at K=64** (74% at K=256), below the
   design's 70% build threshold; the realized value with buildable components is 25.1% at K=64. There
   is no configuration of today's front end that clears the build gate, so the probe is not worth the
   ~1 session to build.
2. **Roles 2–3 are *not* "dead" — redesign candidate, not kill.** The realized 25.1% uses det-level-3
   continuity as a stand-in for the IGF prior the design marks *unbuilt*. The oracle-j3 bound shows a
   real/near-perfect IGF prior could roughly double the realized truth-in-set toward ~58% at K=64 and
   ~74% at K=256 — which lands in the design's own 40–70% "one redesign" band (§6.2 lists "a measured
   j3 prior with top-1 close to 1" as exactly such a redesign). So the honest classification is:
   **buildable front end does not clear the gate today; a dedicated IGF prior is the one measured
   lever that could, and is the prerequisite for reopening roles 2–3.** This is weaker than "the front
   end is dead," which an earlier draft overclaimed.

**Decision:** stop TCX20 roles 2–3 for now and do **not** build the checkpointed probe. Reopen only if
a dedicated IGF (j3) prior is built and measured to lift `q3` substantially. This matches the memo's
ranking (roles 2–3 were rank 4, gated behind this test) and frees the two-week budget for the coverage
floor (E3), HQ in HQ-rich roles (E1-HQ), and the free-truth decode (role 0 + role-1 `j0..j4`).

## Caveats

- **`q3` is a proxy, and it is the lever.** `q3` uses det-level-3 continuity as the IGF-continuity
  prior (no bespoke IGF prior exists; the design marks it unbuilt). A dedicated IGF prior could rank
  materially better — the oracle bound (0.58/0.74) shows the headroom — so the realized 25.1% is a
  *lower* bound on what the structured front end could achieve, and the build decision (not the kill)
  is what the oracle bound settles.
- **LSF chooser not run (pre-registered, deferred).** PLAN.md E2 also registered an LSF-continuity
  chooser for the 14 invisible bits (`j0` b2–b7 and `j1`) with its own keep/drop kill. That was **not
  implemented here**, so this "truth-in-set" measures only the geometric V subset (`j0` b0–b1, `j2`,
  `j3`, `j4`); the full `j0..j4` prefix (V **and** I) is not validated. Since roles 2–3 are stopped,
  the LSF chooser is deferred with them; it must run before any roles-2–3 reopening.
- **Role 1 is a stand-in for roles 2–3.** Its reference (same-cycle role 0, 20 ms away) is a **fair**
  analogue of the role-3 reference (the *following* group's role 0, also 20 ms away — corrected from an
  earlier "80 ms"; Mythos reply 2026-12-05, correction 4), and an **optimistic** one for role 2 (nearest
  role 0 is 40 ms away). So role-1 numbers are a fair estimate for role 3 and an upper bound for role 2;
  the STOP transfers to role 3 fairly and to role 2 conservatively.
- **Truth gate.** Scored only accepted-key groups; the earlier draft's claim that the 11 wrong-key
  groups were excluded was true only after the counter-vs-index fix in this revision.
