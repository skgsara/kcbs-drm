# Free-truth role-0-as-hidden on real DEV content (2026-12-05)

Rank-1 of the music-strategy consult: *free truth — role 0 posed as hidden.* Development data
(`work/devsets/dev0448,dev1246`); sealed TEST untouched; v3 frozen. Harness
[`freetruth_role0.py`](freetruth_role0.py) → [`freetruth_role0.json`](freetruth_role0.json).

Role 0 of an accepted group is the one hidden class with **free truth on a real capture**: its full key comes
from the text tail, so its exact decode is the truth, and it carries the real on-air mix of TCX20, HQ and
ACELP. Each role-0 accepted word is posed as hidden (bytes `k..10` unknown) and the policies are scored against
the exact role-0 decode, per content class, over the role-0 active frames. Roles 1–3 stay concealed in truth
and in every arm, so the difference isolates role 0. Role-0 words sit 80 ms apart, so the metric is per-frame
spectral (LSD, ESR); eSTOI needs contiguous audio and is measured elsewhere (`examples/dec05/reflabel`).

Counts (both caps): TCX20 ~8.6 k, HQ ~3.8 k, ACELP ~1.9 k role-0 active frames.

> **Scope (Mythos reply 2026-12-05, correction 2).** In this pose the *truth* has roles 1–3 concealed and the
> conceal arm conceals every frame (∞, LSD 60.9), so the equivalent-erasure numbers here are **not on the A1
> stream scale** (there, random-filling all eleven bytes 60.7 % *beats* concealment — the opposite of A1's steady
> state, where all-random >75 % and conceal ≈64 %). **Use these curves for ordering *within* a class, not as
> absolute stream equivalent-erasure.** In particular, "`randomfill_8` 29.8 % matches the 28.2 % full-commit
> stream floor" was two different regimes agreeing, not a confirmation.

## Results — equivalent i.i.d. erasure % (and raw LSD 50–8000 Hz), mean of caps and draws

| policy (knowledge) | TCX20 (music) | HQ (music) | ACELP (speech) |
|---|---|---|---|
| exact (control) | 0.0 \| 0.00 | 0.0 \| 0.00 | 0.0 \| 0.00 |
| conceal | ∞ \| 60.9 | ∞ \| 71.5 | ∞ \| 56.8 |
| randomfill_0 (j0) | 60.7 \| 15.2 | 65.0 \| 16.5 | 48.9 \| 12.4 |
| randomfill_1 | 58.0 \| 14.1 | 56.4 \| 12.6 | 44.3 \| 11.4 |
| randomfill_2 | 56.1 \| 13.3 | 48.2 \| 9.5 | **27.4** \| 8.6 |
| randomfill_3 | 49.0 \| 10.5 | 43.5 \| 8.8 | 26.3 \| 8.4 |
| randomfill_4 (j0–j4) | 47.8 \| 10.2 | 39.6 \| 8.3 | 24.4 \| 8.1 |
| randomfill_5 | 45.7 \| 9.7 | 35.9 \| 7.7 | 18.4 \| 7.2 |
| randomfill_6 | 41.4 \| 8.8 | 32.3 \| 7.2 | 16.3 \| 6.8 |
| randomfill_7 | 37.3 \| 8.0 | 28.4 \| 6.7 | 10.2 \| 5.9 |
| randomfill_8 (j0–j8) | **29.8** \| 6.4 | **22.7** \| 5.9 | 9.4 \| 5.8 |
| randomfill_9 (j0–j9) | 18.6 \| 4.4 | **8.7** \| 4.2 | **2.1** \| 4.2 |

EA on TCX20 role-0 words (HQ/ACELP `ea_*` rows omitted — `tcx_ea`'s control byte acts only on TCX20 words, so
there those rows decode the word exactly and only measure overlap spill-over):

| EA policy (j0–j8 known, j9/j10 EA) | TCX20 eq % | raw LSD |
|---|---|---|
| ea_9_p0 (zero unknown signs) | 52.3 | 11.6 |
| ea_9_p1 (random signs) | 33.9 | 7.3 |
| ea_10_p1 (only j10 unknown) | 20.4 | 4.8 |

## Findings

1. **The EA-kill holds on real content — on the LSD / equivalent-erasure scale.** At the `j0..j8` state, EA's best
   (ea_9_p1, 33.9%) loses to plain random-fill (randomfill_8, 29.8%); zeroing unknown signs (p0, 52.3%) is far
   worse. This matches the syn-dev pricing tightly (syn: random-fill 27.6%, ea_9_p1 34.3%), so the decision —
   **random-fill the tail, no EA for TCX20** — transfers from syn-dev to the real broadcast, and the kill rests on
   the syn-dev stream pricing (27.6 vs 34.3), which is enough under the keep rule.
   - **ESR caveat (Mythos correction 2).** On an **energy-error (ESR)** scale the ordering flips at the `j0..j8`
     state: raw ESR dB is `ea_9_p0` (zeroed signs) **0.05** < `randomfill_8` **0.45** < `ea_9_p1` **1.66**. Zeroing
     unknown signs minimises energy error but digs spectral valleys, so it **loses on LSD by construction** and
     wins on ESR. The kill is therefore **scale-dependent**: it is firm on the decision scale (LSD / equivalent
     erasure, where the stream pricing lives), but "EA closed for good" should wait for the Q8 second
     (non-saturating) metric and a listen, since an energy-weighted ear might prefer the zeroed-sign fill.

2. **Per-class prefix curves on real on-air audio** (no new capture needed):
   - **TCX20 (music):** usable only from ~`j8` (29.8%), good at `j9` (18.6%); concealment off-scale. `j9` is
     barred, so the cheap ceiling is `j8` ≈ 30%, reachable only once the `j5..j8` solver commits.
   - **HQ (music):** degrades gracefully — `randomfill_8` 22.7%, `randomfill_9` 8.7%. HQ's late bytes are cheap
     (no barred byte), confirming HQ as the better exact-music target (consult rank 3).
   - **ACELP (speech):** the `j2` hinge is visible (`randomfill_1`→`randomfill_2`: 44.3→27.4%), and speech is the
     cheapest class (`randomfill_9` 2.1%). Early bytes matter most, consistent with A1's "ACELP hinges on `j2`."

3. **The pose gives real-broadcast per-class truth for free.** The three curves above are exact-truth
   measurements on real December-4 on-air role-0 content, with no reference recording and no new capture — the
   rank-1 deliverable. They feed the roadmap's per-class quality bars and bound what each class needs: TCX20 the
   `j5..j8` solver, HQ the whole-role recovery, speech the early bytes (already largely solved by v3).
