# Reference labels for the hidden LSF keys on the December 4 broadcast (development, 2026-12-05)

**Development work on development data. Descriptive; it decides nothing, registers nothing and changes no
registered result. Listener v3 stays frozen and is only measured.** Plan, written before any hidden-role
label was compared with v3: [PLAN.md](PLAN.md). Consult memos: `docs/consult/mythos-reflabel.md` on branch
`claude/mythos-reflabel-consult` (method), and [what to do next](../../../docs/consult/mythos-next-direction.md),
written after these results.

From 22:00 to 22:26 UTC on December 4 the DRM service aired the KCBS-3 stream's programme near-live
([probe](../../dec04/streams/probe-2000.md)). That stream is a clean copy of what the DRM's hidden roles
encode. This study uses it to label the hidden-role LSF keys (`j0`, `j1` of roles 2 and 3) on the real
broadcast, checks the labels against known keys and nulls, and uses them to measure frozen v3. The same
reference also gives the first eSTOI of the IQ-only listener on the real broadcast against a clean
programme reference.

## Results in one table

| | value |
|---|---|
| Pseudo-hidden validation, standard tier (pooled, 4 files) | **885 of 886** accepted keys exact (1 wrong) |
| The same, gated tier (post hoc; group fit under the null's 1st percentile) | 884 of 884 exact |
| Shifted-reference nulls (−3, +3, +10 groups), standard tier | **0 of 984** hidden and 0 of 984 validation roles accepted |
| Hidden-role labels, standard / gated tier | 887 / 885 (807 / 805 unique (counter, role); both hidden roles in 403 groups) |
| Frozen v3's LSF key equals the label: JL1EDU 22:00:59 / Edogawa 22:07:57 / unique roles | **97.8%** of 315 / 98.6% of 506 / **98.3%** of 765 |
| v3 / label disagreements (13 unique), withheld codec evidence | favours the label or ties in 10 of the 11 outside the misfitting group 44406886, v3 in 1 |
| eSTOI vs clean reference, JL1EDU, 29 labelled speech windows of 4.8 s (15 stretches): keyed / v3 / v3 with label LSF / codec ceiling | **0.455 / 0.699 / 0.701 / 0.922** |
| The same, Edogawa, 45 windows (22 stretches) | 0.485 / **0.750** / 0.752 / 0.942 |
| v3 − keyed, 95% block bootstrap over stretches, JL1EDU / Edogawa | **+0.244** (0.229 to 0.262) / +0.265 (0.247 to 0.280) |
| Controls: 5 s shifted reference / shuffled keys (JL1EDU; Edogawa) | 0.013 / 0.302; −0.007 / 0.338 |
| GF(2) relations of hidden key bytes to `ks[0..15]` or the counter | none (planted control found) |
| Complete groups 21:49–22:30, best receiver / two-receiver union | 449 / 676 (+51%) of 2,026 |

Per-receiver detail is in [Second receiver](#second-receiver) below.

## What the labels show

**The labels are right.** On pseudo-hidden keys whose truth is known from the text (role 1 `j0`,`j1` and
role 0 `j0`,`j1`, labelled exactly as a hidden role is), the standard tier fixed in the plan accepted 886
keys, of which 885 are exact. With the reference moved by −3.6, +3.6 or +12 s, so that it no longer carries the
frame's audio, it accepted none of 1,968 roles, hidden or validation (95% upper bound on the false-accept
rate about 0.3%; [+3](results/summary-null-shift3-jl1edu-2200.json),
[−3](results/summary-null-shift-3-jl1edu-2200.json), [+10](results/summary-null-shift10-jl1edu-2200.json)). Under the label key the decoded LSF are inverted before
sorting in 1.3% of frames, against 32% over all keys of the same frames and 2.4% for exact keys. No label
decodes an invalid index. The label score uses neither.

**The one wrong label comes from a group the reference does not fit, not from the scoring.** It is
role 0 of counter 44406886 (Edogawa 22:07:57 file, about 22:17:24 UTC), an isolated group just after an
8-group reception gap. There the group's own exact role-0 words fit the reference at a median 288 Hz,
against 64 Hz typically; the groups after it fit at 59–69 Hz, and the 9.6 s alignment windows around it
are good (r 0.83–0.90 at one lag). Why this one group misfits is not established. Validation fails
mostly in such groups: with the group fit (gfit) under 100 Hz, all 882 accepted validation keys are
exact; at 100 Hz or more, 3 of 12 validation picks are exact and the rule accepted 4, one of them wrong. A
post-hoc **checked** tier (standard, and the group's own validation roles exact) drops that group's two
hidden labels: 885 hidden labels remain. It uses only keys known live from the text, but validation
cannot test it, since it conditions on validation. The **gated** tier, as the second consult proposed,
does the same job without that circularity: standard, and gfit under 115.6 Hz, the 1st percentile of
gfit in the shifted-reference null (where it has a median of 178 Hz and a minimum of 89 Hz; in the real
runs the median is 63–66 Hz). Validation accepts 884 keys there, all exact, and 885 hidden labels remain.
Both tiers were added after the error, so the standard tier (1 wrong of 886) stays the headline. A future
labelling run should fix the gfit gate in advance.

## What the labels say about v3

[`compare_v3.py`](compare_v3.py), jl1edu 22:00:59 ([table](results/compare-v3-jl1edu-2200.json)):

| stratum | n | v3 top-1 | v3 `j0` | v1 chain top-1 | label in v3's top 32 | v3 gate (conf ≥ 0.7) coverage, precision |
|---|---|---|---|---|---|---|
| role 2 | 157 | 98.1% | 99.4% | 95.5% | 99.4% | 99.4%, 98.7% |
| role 3 | 158 | 97.5% | 97.5% | 96.8% | 97.5% | 100%, 97.5% |
| all | 315 | **97.8%** | 98.4% | 96.2% | 98.4% | 99.7%, 98.1% |
| 4–9 ACELP frames | 6 | 83% | 83% | 67% | 83% | |
| 15 ACELP frames | 291 | 97.9% | 98.6% | 96.6% | 98.6% | |
| GENERIC / VOICED / INACTIVE majority | 155 / 88 / 69 | 99.4% / 95.5% / 97.1% | | | | |
| strict tier | 311 | 97.7% | | | | |

Labelled roles are the easier ones (enough ACELP frames, a fitting reference), so these figures flatter
v3 on the whole broadcast. Of the 7 disagreements ([detail](results/disagree-jl1edu-2200.json), from
[`disagree.py`](disagree.py)), v3's key differs from the label by 1–3 bits in 6 (1 bit in three, 2 in two, 3 in one) and by 5 bits
in one. Under the label the decoded LSF are never more inverted than under v3's key (fewer in 4 of 7,
equal in 3), and their minimum gap is larger in all 7. That makes these look like v3 errors; it does not
prove it, since the reference score that picked the label is the main evidence. Six of the seven passed
v3's 0.7 gate (confidence 0.91–0.999). Over both receivers the gate rejected 5 labelled roles, all of
them v3 errors, and passed 9 errors. It is low-recall, and on December 4 it was shown to accept 77–83%
of synthetic roles with the true key deleted, so it is no safeguard against an absent truth.

**LSF keys are no longer what limits speech.** Replacing v3's LSF keys by the labels wherever one exists
([`label_listen.py`](label_listen.py)) moves eSTOI from 0.699 to 0.701.

## The first clean-reference eSTOI of the IQ-only listener

[`score_ref.py`](score_ref.py) scores 4.8 s windows that lie wholly in accepted complete groups, at one
lag, with at least half ACELP slots, against the reference at that window's lag. With `--groups-npz` every
group must also carry labels for both hidden roles. [`codec_ceiling.py`](codec_ceiling.py) passes the
reference itself through the stock EVS encoder (13.2 kb/s SWB, DTX off) and decoder: what an error-free
DRM chain would score on the same audio (the broadcast's own encoder input is unknown, so this is a
re-encode, not the broadcast's own clean decode).

| render (jl1edu 22:00:59) | 29 labelled windows | 36 windows (no label requirement) |
|---|---|---|
| keyed (roles 2–3 concealed, role-1 fill) | 0.455 | 0.441 |
| v3 `base_g` | 0.473 | |
| **v3 `solver_p_g` (the frozen primary policy)** | **0.699** | **0.675** |
| v3 `solver_all_p_g` | 0.700 | |
| v3 with label LSF keys | 0.701 | |
| v3 `shuffled_all_p_g` (control) | 0.302 | 0.298 |
| codec ceiling | **0.922** | 0.918 |
| keyed against the reference 5 s later (control) | 0.013 | 0.011 |

Block bootstrap over the 15 separate stretches (the windows overlap; [`bootstrap.py`](bootstrap.py),
[result](results/bootstrap-jl1edu-2200.json)), 95% intervals: v3 0.664–0.737, keyed 0.423–0.490, ceiling
0.910–0.935; v3 − keyed +0.229 to +0.262; label LSF − v3 0.000 to +0.004.

**How much of the gap v3 closes.** From keyed (0.455) to the ceiling (0.922), v3 closes 52%. The ceiling
re-encodes the stream, which is itself the reference, while the broadcast's encoder input came through
another chain (exact role-0 LSF differ from the reference's by a median 64 Hz). So the broadcast's own
ceiling against this reference is lower by an unknown amount, and "v3 closes at least half of the gap"
is the supported statement.

The real broadcast reproduces the synthetic ladder of [December 3](../../dec03/README.md#8-what-the-solvers-are-worth-on-synthetic-speech-syn_listenpy):
there, base 0.472, `solver_all_p_g` 0.692 and the exact stream 0.890. The synthetic oracles put the
remaining gap in the fixed-codebook pulse bits of the hidden roles and of role 1's late bytes, for which
no codec-internal evidence has been found. Listen: [keyed](listen/keyed-220825.flac) ·
[v3](listen/v3-220825.flac) (9.6 s from 22:08:25.632 UTC, jl1edu).

These windows are keyed, received and speech. On the broadcast as a whole, coverage decides more: complete
groups are 22% of the 21:49–22:30 span on the better receiver and 33% for both together.

## Second receiver

The Edogawa 22:07:57 file (overlapping JL1EDU from 22:08 to 22:20; the 56 roles both receivers labelled
got identical v3 picks) repeats every finding ([comparison](results/compare-v3-edo-2207.json),
[disagreements](results/disagree-edo-2207.json), [scores](results/score-edo-2207.json),
[bootstrap](results/bootstrap-score-edo-2207.json)):

| | JL1EDU 22:00:59 | Edogawa 22:07:57 |
|---|---|---|
| labelled roles: v3 top-1 / `j0` / v1 chain | 97.8% / 98.4% / 96.2% (315) | 98.6% / 99.2% / 95.8% (506) |
| v3 errors rejected by its gate / passed | 1 / 6 | 4 / 3 |
| labelled windows (stretches) | 29 (15) | 45 (22) |
| keyed | 0.455 | 0.485 |
| **v3 `solver_p_g`** | **0.699** (0.664–0.737) | **0.750** (0.730–0.764) |
| v3 with label LSF keys | 0.701 | 0.752 |
| codec ceiling | 0.922 | 0.942 |
| shuffled keys / shifted reference | 0.302 / 0.013 | 0.338 / −0.007 |
| v3 − keyed (95%) | +0.244 (0.229–0.262) | +0.265 (0.247–0.280) |
| share of the keyed-to-ceiling gap v3 closes | 52% | 58% |
| all qualifying windows, no label requirement: n, v3, ceiling | 36, 0.675, 0.918 | 52, 0.731, 0.937 |

Two of Edogawa's seven disagreements are in group 44406886, which the reference does not fit (above); the gated
tier drops those labels. Of the other five, the withheld evidence favours the label in four and v3 in one
(44406542 role 3, one bit of `j1`, a role v3 had not passed through its gate at 0.48).

## Coverage: merging receivers

[`scripts/merge_transports.py`](../../../scripts/merge_transports.py) unions the CRC-checked data units of
several receiver runs by (counter, phase), dropping any unit whose bytes disagree. On December 4 the two
receivers' units that overlap are byte-identical (0 conflicts of 2,540 merged units), and the union has
676 complete groups against 449 for Edogawa and 308 for JL1EDU alone ([merge](results/merge-2200.json)).
`keyed_listen.py --transport` keys 618 of them. The listener does not merge receivers yet.

**What merging buys a listener** ([`score_coverage.py`](score_coverage.py), [result](results/coverage-overlap.json)).
- **Method.**
  - The scorer uses 113 windows of 4.8 s on one DRM-time grid over 22:08–22:21 UTC, where both receivers
    recorded.
  - Every window whose programme lag is defined is scored. Reception gaps and concealment count, as a
    listener hears them; `score_ref.py`, by contrast, scores only keyed speech windows.
  - The v3 render of the merged transport finished after the restart.
- **Results** (eSTOI against the stream, mean over windows):

  | render | JL1EDU alone | Edogawa alone | both merged |
  |---|---|---|---|
  | keyed | 0.162 | 0.242 | 0.330 |
  | v3 (`solver_p_g`) | 0.245 | 0.372 | **0.510** |
  | windows fully in keyed groups | 12% | 15% | 27% |

- **Paired block bootstrap** (blocks of 8 windows, 10,000 draws):
  - merged v3 minus Edogawa v3: +0.138 (0.056–0.201);
  - merged v3 minus merged keyed: +0.180 (0.151–0.202).
- **What this shows.**
  - Coverage, not only per-frame quality, decides what a listener gets.
  - A second receiver roughly doubles the keyed share and adds about as much as v3 does on one receiver
    (Edogawa v3 minus keyed: +0.130).
- **Listen.** The same 9.6 s at 22:19:16 UTC
  ([note](listen/merge-221916.json)):
  - [Edogawa alone, v3](listen/edo-v3-221916.flac), window eSTOI about 0.29 there;
  - [both receivers merged, v3](listen/merged-v3-221916.flac), about 0.75.

## Is the keystream structured? (GF(2), hidden bytes)

[`gf2.py`](gf2.py) asks whether a labelled hidden key bit (`ks[22]`, `ks[23]`, `ks[33]`, `ks[34]`, strict
labels, 401 groups per role) is an affine GF(2) function of the 128 known key bits, of the counter, or of
both, by RANSAC over subsets of unknowns + 30 rows with hold-out validation, and whether a hidden byte is
a function of one known byte or the XOR of two ([result](results/gf2-strict.json)). No bit has a
consistent draw in any regressor set. The planted relation (1% flipped labels) is found (hold-out
agreement 0.98 and 0.98), deranged targets are not. The best byte-function equal-output rate is
1.3–2.0% over 136 input choices and about 300 pairs each, about the chance maximum at 1/256. This is the
first direct test on hidden key bytes; it agrees with gate C's null.

## Files

- Tools: [`ref_audio.py`](ref_audio.py), [`align.py`](align.py), [`enc_dump.py`](enc_dump.py),
  [`reftrack.py`](reftrack.py), [`calib.py`](calib.py), [`reflabel.py`](reflabel.py),
  [`summarise.py`](summarise.py), [`compare_v3.py`](compare_v3.py), [`disagree.py`](disagree.py),
  [`label_listen.py`](label_listen.py), [`score_ref.py`](score_ref.py), [`codec_ceiling.py`](codec_ceiling.py),
  [`gf2.py`](gf2.py), [`score_coverage.py`](score_coverage.py), and [`scripts/merge_transports.py`](../../../scripts/merge_transports.py) with its test.
- Results: [`results/`](results/): per-file label tables (`labels/*.npz`, keys only: counter, role,
  label, truth for validation roles, scores), group fits, alignment windows, summaries, comparisons and
  scores. No recording, stream audio or reference audio is committed; those stay in the container
  (`work/streams/probe-2000/`, `work/reflabel/`).

## How to rerun

```bash
python examples/dec05/reflabel/ref_audio.py work/streams/probe-2000/streams/kcbs3 2026-12-04T21:45:00Z 2026-12-04T22:33:00Z work/reflabel/ref/kcbs3-2145-2233.wav
```

```bash
python examples/dec05/reflabel/align.py work/reflabel/keyed/jl1edu-6140-20261204T220059Z work/reflabel/ref/kcbs3-2145-2233.wav work/reflabel/align/jl1edu-6140-20261204T220059Z.json
```

```bash
python examples/dec05/reflabel/reftrack.py work/reflabel/ref/kcbs3-2145-2233.wav work/reflabel/ref/track-kcbs3.npz --from 900
```

```bash
python examples/dec05/reflabel/reflabel.py work/reflabel/keyed/jl1edu-6140-20261204T220059Z work/reflabel/align/jl1edu-6140-20261204T220059Z.json work/reflabel/ref/track-kcbs3.npz work/reflabel/labels-jl1edu-6140-20261204T220059Z.npz --fit work/reflabel/fit-jl1edu-6140-20261204T220059Z.json
```

Run with `work/venv311/bin/python`. The keyed directories are `scripts/keyed_listen.py` reruns of the December 4 probe's 6140 kHz I/Q
(`data-dec04-streams`); their streams reproduce the packed hashes. v3 runs are
`examples/dec03/live-v2/hidden_listen_v2.py KEYED OUT --model work/dec03-rerank/model-v3-signed-nostatic.pkl`.

## Music is not covered yet

On December 4, the received complete groups at 22:00–22:27 UTC are 96–99% ACELP (speech-coder) words,
so everything above measures speech. v3 changes only ACELP words of the hidden roles. TCX20 and HQ
(transform) words, which EVS uses for music and other non-speech audio, stay concealed in roles 1–3.
Only role 0, one word in four, is exact. Across earlier broadcasts the word mix was about 35% ACELP,
35% TCX20 and 27% HQ. The December 3 keyed listener left music where it was (14.28 dB, worse than 75%
equivalent erasure). A1 found near misses in TCX20 worse than concealment and HQ needing bytes 1–5
exact. Listen: [21:59:10 UTC music, keyed render](listen/keyed-music-215910.flac). Only 12% of its
slots are exact words: partial reception, then concealment of roles 1–3. v3's render is identical
here. The stream reference fits only two music groups (22:03:32–22:03:37) in these recordings, too few
to measure. Labelling TCX20/HQ keys needs a reference period with music (item 4 of the next steps).

## Limits

- One evening, one programme, about 26 minutes of near-live carriage. Speech-heavy; music not assessed.
- The labels cover only `j0`, `j1` of roles 2–3; pitch, gain and fixed-codebook bytes are not labelled.
- Labelled roles and scored windows are the well-received, keyed, speech-rich ones.
- The checked tier and the gfit finding are post hoc. The codec ceiling is a re-encode of the stream audio.
- Development data: nothing here may serve a registered test.

## Addendum (2026-12-05, after the headline)

The one wrong label (counter 44406886) is probably a key error of the batch audit, not a reference problem; see [KEY-44406886.md](KEY-44406886.md). The numbers above are unchanged until the study can be rescored with the reference data.
