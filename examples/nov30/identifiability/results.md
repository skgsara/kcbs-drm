# A2 results · identifiability of the hidden mask bytes (oracle ladder)

**No evidence type singled out all 27 hidden bytes of a group: 0 of 22 four-role groups, at every oracle level and for every score.** The registered outcome is **retire**: the per-group bit-exact milestone is not attainable from codec redundancy with these evidence types, byte by byte. This is conditional on the key sweep (C) staying null; it is null so far.

- **Single bytes are often identifiable.** With everything else known (L0), the best score puts the true hidden byte first 0.44 of the time (census-weighted). Operationally (L1) that falls to 0.33, and with only the prefix known (L2) to 0.09 for the combined score and 0.26 for the field-level params score. TCX20 bytes 0–3 are the exception: params gets them right 0.81–0.99 of the time at L1.
- **Wrong values do not sound the same.** The median number of candidates that decode bit-identically to the truth is 0 in every cell. The codec does not hide the bytes; what these scores lack is a way to tell which of the 256 different decodes is right without the clean audio.
- **Params' confident calls are always right in this sample.** At a maximum probability of at least 0.98, params calls 111 of the 1,022 hidden bytes at L1 (10.9%), and all 111 are correct (167 of 167 at L0, 44 of 44 at L2).

The run followed the registration in [protocol.md](protocol.md), with the deviations listed below.

## What was run

- **Data.** The nine syn-dev eval sources (557 groups), as in A1. Priors and combined weights come from the prior pool, fitted leave-one-source-out ([receipts/fit.json](receipts/fit.json)).
- **Items.** 4,174: 1,496 at L0, 1,496 at L1, 1,144 at L2 and 38 null items, over 70 target groups. In 22 of those groups all four roles were scored, which gives the joint metrics.
- **Candidates.** All 256 values per item, decoded at 32 kHz with the fork-snapshot candidate decoder over the group plus 8 frames, with a concealment reference in the same batch.
- **Scores.** `flags`, `prior`, `diag`, `acoustic`, the registered `combined` logit, and `params` (the frozen field-level method in oracle mode, rebuilt in `params_bridge/`, which passed its own review before the run: decoder, field model and weights rebuild byte-identical to the frozen method, and the oracle-mode inputs leak nothing).
- **Reproduce.**

  ```bash
  python examples/nov30/identifiability/oracle.py fit work/phase1/streams work/a2/full
  python examples/nov30/identifiability/oracle.py confusability work/phase1/streams work/a2/full
  python examples/nov30/identifiability/oracle.py score work/phase1/streams work/a2/full --stride 8 --all-roles-every 4 --l2-every 2 --null-every 2 --jobs 3
  ```

  ```bash
  bash work/a2/params/a2run/run.sh
  ```

  ```bash
  python examples/nov30/identifiability/params_bridge/summarize.py work/a2/params_summary.json work/a2/params/a2run/*_shard*.npz
  ```

  ```bash
  python examples/nov30/identifiability/analyze.py work/a2/full work/a2/analysis.json --params work/a2/params/a2run/*_shard*.npz
  ```

  ```bash
  python examples/nov30/identifiability/resolve_l0.py work/phase1/streams work/a2/full work/a2/resolve_l0.json --jobs 2
  ```

  ```bash
  python examples/nov30/identifiability/resolve_diag.py work/a2/full work/a2/resolve_diag.json --check work/a2/resolve_l0.json
  ```

  ```bash
  python examples/nov30/identifiability/decide.py work/a2/analysis.json work/a2/resolve_diag.json work/a2/decision.json
  ```

  ```bash
  python examples/nov30/identifiability/nframes.py work/a2/full work/a2/nframes.json
  ```

- **Receipts.** In [receipts/](receipts/): the run summary, the registered analysis, the float32 resolution and re-decode check, the decision, the params summary, the confusability tables, the fit and the n-frame curves. The per-item score file (`items.npz`, 40 MB) is not committed; the commands above rebuild it.

### Deviations from the registration

1. **Stride 8, not 4.** Every 8th group is a target, to fit the CPU budget. This halves the item count; the joint metrics rest on 22 groups, not about 44.
2. **Null every 2nd target group, not every 3rd,** to keep the null control at a usable size after the stride change: 38 items from 9 sources.
3. **A float32 resolution step was added after the run.**
   - `oracle.py` ranked float32 scores in memory but stored per-frame components as float16. The registered analysis therefore brackets every joint figure, and the bracket left the decision undetermined (see [Decision](#decision)).
   - `resolve_diag.py` recovers the one unresolved score, `diag`, in exact float32 from its look-up tables. `resolve_l0.py` re-decodes the joint groups' L0 items as an independent check. `decide.py` then applies the registered rules unchanged.
   - Both steps are deterministic and checked against the run, but neither was registered.
4. **Analysis script fix.** `analyze.py` ran out of memory on the full run and was fixed (arrays loaded once) before its first complete output. No logic changed.

## Controls

| Control | Result |
|---|---|
| Null: prior mean log2 rank within 0.5 of 6.578 and top-1 ≤ 0.02 | **pass**: 38 items, 9 sources; mean log2 rank 6.60, top-1 0.000. With 38 items, a single chance hit (top-1 1/38 > 0.02) would have failed the control; that had a 13.8% chance |
| Planted positive: `truth_audio` top-1 = 1/(1 + identical candidates) | **pass**, 4,174 of 4,174 items |
| Cells: ≥ 30 items and ≥ 3 sources | Per family, only **TCX20** (5 sources) and the **mixed** roles (6 sources) are evaluable. HQ, GEN-TBE, INA and VOI-TBE pure-family roles come from 2 sources each and are reported but not evaluable. The census-weighted figures below weight every frame by its own family, so these families still count there |
| Sanity: some score's L1 hidden top-1 ≥ 0.219 | **pass**: params 0.303, combined 0.331, acoustic 0.276 |

## Hidden-byte top-1

Tie-aware top-1 on the 27 hidden bytes, census-weighted, with a source-bootstrap 95% interval. 1,022 items at L0 and L1, 770 at L2. Chance is 1/256 = 0.004.

`diag` is in exact float32 (from `resolve_diag.py`). `flags` and `params` are stored exactly. `prior`, `acoustic` and `combined` are recomputed per item from float16 values; these recounts match `summary.json`'s float32 cell figures in all but 4 cells (3 acoustic, 1 combined), which have 4–50 items and differ by at most 0.125.

| score | L0 | L1 | L2 |
|---|---|---|---|
| flags | 0.016 (0.007–0.026) | 0.016 (0.007–0.026) | 0.013 (0.007–0.019) |
| prior | 0.066 (0.046–0.086) | 0.066 (0.046–0.086) | 0.067 (0.045–0.092) |
| diag | 0.074 (0.011–0.148) | 0.053 (0.007–0.103) | 0.013 (0.005–0.023) |
| acoustic | 0.398 (0.209–0.576) | 0.276 (0.123–0.437) | 0.074 (0.051–0.096) |
| combined | **0.438** (0.247–0.618) | **0.325** (0.159–0.493) | 0.094 (0.069–0.114) |
| params | 0.319 (0.279–0.345) | 0.306 (0.269–0.331) | **0.258** (0.216–0.285) |

The acoustic and combined scores depend on knowing the target role's later bytes: they lose three quarters of their accuracy from L1 to L2. Params loses little, because it scores fields, not audio.

## Joint metrics

Strict rank 1 (ties never count) for all 27 hidden bytes of a group, and for all 11 bytes of a role. All values are exact float32 figures. For every score except `diag` the two ends of the registered float16 bracket agree; `diag` is resolved as described under [Decision](#decision). Census weighting changes nothing here, since every rate is 0.

| score | all 27 hidden at rank 1, L0 / L1 / L2 (22 groups each) | all 11 of a role, L0 / L1 / L2 (136 / 136 / 104 roles) | hidden bytes at rank 1 per group, L0: median (max) of 27 |
|---|---|---|---|
| flags | 0 / 0 / 0 | 0 / 0 / 0 | 0 (2) |
| prior | 0 / 0 / 0 | 0 / 0 / 0 | 1 (5) |
| diag | 0 / 0 / 0 (upper bracket 0.53 / 0.59 / 0.34) | 0 / 0 / 0 (upper bracket 0.60 / 0.59 / 0.39) | 0 (18) |
| acoustic | 0 / 0 / 0 | 0 / 0 / 0 | 6 (22) |
| combined | 0 / 0 / 0 | 0 / 0 / 0 | 7 (23) |
| params | 0 / 0 / 0 | 0 / 0 / 0 | 8 (13) |

The best group reaches 22–23 of 27 hidden bytes with the acoustic or combined score, but no group reaches 27. Params never gets more than 13 in a group: it is strong on early bytes and weak on late ones (its top-1 at L1, over all scored roles, is 0.58–0.84 for j0–j3 and 0.02–0.18 for j4–j10).

## Decision

**Registered analysis: undetermined.**
- The lower bracket gives retire, because every score has all-27 = 0.
- The upper bracket picks `diag`, with a possible all-27 of 0.53, and gives keep.
- `diag` is a sum of look-up-table log-probabilities, so many candidates tie with the truth exactly. Its tie-aware top-1 on hidden bytes is only 0.074 at L0. The upper bracket counts every float16 tie as possibly strict, so for `diag` it says nothing.

**Resolution.** `diag` is the only score whose bracket ends differ, and its float32 values can be recovered exactly:
- **Exact inversion.** Each of the 28 mode bytes in the run has at most 40 possible per-frame float32 values, and no two of them share a float16 value. So each stored value identifies its float32 value. `resolve_diag.py` rebuilds every item's float32 scores this way and sums them as `oracle.py` did.
- **Check against the run's own figures.** The rebuilt scores reproduce `summary.json`'s float32 `diag` top-1 in all 198 cells, which `analyze.py`'s float16 recount missed in 16.
- **Independent check by re-decoding.** `resolve_l0.py` re-decoded the 594 hidden-byte L0 items of the 22 joint groups from the streams. All 594 reproduce the stored run bit for bit (float16 components and ESR). The inverted `diag` agrees with the re-decoded float32 `diag` on strict rank 1 and on ties at the top in all 594. The re-decoded float32 all-27 is 0 of 22 for `flags`, `prior`, `diag`, `acoustic` and `combined`.
- **Result.** `diag`'s exact all-27 is 0 of 22 at every level, and its all-11 is 0 at every level. The lower bracket was exact.

**Registered rules on the resolved figures** (`decide.py`):

| Clause | Value | Met |
|---|---|---|
| All-27 at L0, best score (combined; all six scores are 0) | 0.000 (0 of 22 groups) | < 5%: yes |
| Families with median min-D < 1 or ≥ 1 equivalent candidate | 96.3% of broadcast frames (TCX20, HQ, GEN-TBE, INA, VOI-TBE) | ≥ 25%: yes |
| Keep: all-27 > 50% and L2 all-11 > 30% | 0.000 and 0.000 | no |
| Controls: null, planted, sanity | pass, pass, pass | |

**Outcome: retire.** The per-group bit-exact milestone is retired as "not attainable from codec redundancy with these evidence types". This is conditional on the key sweep (C) staying null. It is null so far, with two scans still running ([key-sweep results](../key-sweep/results.md)).

## A1 × A2: sensitive and unidentifiable bytes

A1 classed each (family, j) byte as must-exact (**M**), guess-acceptable (g) or indifferent (i). This table puts that next to the best score's tie-aware top-1 at each level. Only TCX20 is evaluable per family; the other families are listed in [receipts/analysis.json](receipts/analysis.json) (`a1_x_a2`) with 4–5 items from 2 sources each.

| TCX20 byte | A1 tier (median EERF) | L0 best | L1 best | L2 best | L1 params |
|---|---|---|---|---|---|
| j0 | **M** (28) | params 0.97 | params 0.85 | params 0.42 | 0.85 |
| j1 | g (4) | params 0.96 | params 0.81 | params 0.65 | 0.81 |
| j2 | **M** (24) | params 1.00 | params 0.93 | params 0.69 | 0.93 |
| j3 | **M** (22) | params 1.00 | params 0.99 | params 1.00 | 0.99 |
| j4 | **M** (32) | combined 0.99 | combined 0.79 | params 0.50 | 0.25 |
| j5 | **M** (35) | combined 0.94 | combined 0.81 | acoustic 0.04 | 0.03 |
| j6 | **M** (34) | acoustic 0.90 | acoustic 0.77 | acoustic 0.02 | 0.03 |
| j7 | **M** (31) | acoustic 0.85 | acoustic 0.68 | combined 0.10 | 0.07 |
| j8 | **M** (26) | combined 0.75 | combined 0.62 | combined 0.31 | 0.06 |
| j9 | g (14) | combined 0.25 | combined 0.15 | combined 0.10 | 0.02 |
| j10 | g (2) | combined 0.06 | acoustic 0.03 | acoustic 0.04 | 0.00 |

68 items from 5 sources per row. Choosing the best of six scores per cell on the same items flatters these figures slightly.

- **Identifiable and must-exact:** TCX20 j0–j3. Params resolves them operationally, mostly even from the prefix alone.
- **Must-exact but identifiable only when the later bytes are known:** TCX20 j4–j8. At L2 the best score falls to 0.02–0.50. Sequential decoding byte by byte cannot recover these; any method has to infer the role's late bytes jointly.
- **Unidentifiable but guess-acceptable:** TCX20 j9–j10. A1 says a wrong value here costs little.

## n-frame curves (exploratory)

Tie-aware top-1 on hidden bytes when only n of the role's 15 frames carry evidence, for the combined score (8 random subsets per item; post hoc, as the protocol allows). Dropping a frame removes only its evidence terms; the decode itself still saw every frame, so this overstates what a receiver that loses frames would get.

| condition, family | n = 1 | 3 | 5 | 8 | 11 | 15 |
|---|---|---|---|---|---|---|
| L0, all | 0.07 | 0.19 | 0.27 | 0.34 | 0.38 | 0.43 |
| L0, TCX | 0.12 | 0.31 | 0.44 | 0.55 | 0.62 | 0.68 |
| L0, HQ | 0.03 | 0.17 | 0.20 | 0.25 | 0.27 | 0.27 |
| L0, ACELP | 0.02 | 0.04 | 0.07 | 0.10 | 0.12 | 0.15 |
| L1, all | 0.05 | 0.13 | 0.19 | 0.25 | 0.29 | 0.33 |
| L2, all | 0.02 | 0.03 | 0.04 | 0.06 | 0.08 | 0.09 |

These are raw (not census-weighted) means. The curves are still rising at 15 frames for TCX, so more frames of evidence per byte would help there; for HQ they flatten by 8.

## What this does and does not show

- **It is a lower bound.** A2 measures what these six scores achieve. A method that models whole roles jointly, or uses evidence types not tried here, is not ruled out.
- **The confusability clause is about byte statistics only.** It says that the contextual byte prior cannot tell XOR-shifted values apart (median min-D below 1 nat in families covering 96.3% of broadcast frames). It does not bound field-level or decoder-based evidence.
- **The joint rate rests on 22 groups.** 0 of 22 gives a one-sided 95% upper bound of 12.7% on the true all-27 rate for these scores. The registered rule is on the point estimate, so the outcome stands, but the data alone cannot exclude a rate a little above the 5% line.
- **The eval set is mostly TCX and mixed roles.** Pure-family HQ and ACELP roles are thin (2 sources each). The census weighting corrects the averages, not the evidence behind them.
