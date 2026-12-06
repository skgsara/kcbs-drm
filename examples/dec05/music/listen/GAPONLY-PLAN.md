# Gap-only estimator-vs-conceal blind listen — plan fixed in advance (2026-12-05)

Written **before any arm was rendered and before any metric was computed**. It fixes the question, the
content-selection rule, the arms, the validity checks and the reading of the result. What the rule picks (the
"Applied" section at the end, then `gaponly_selection.json`) is filled in only after this text; the arm
renders and the metrics file (`gaponly_metrics.json`, now untracked under `work/listen-gaponly/_internal/`, see §8 and §11)
come after that. Nothing here is registered; development data; the owner's
ear decides. Generator: [`gaponly_listen.py`](gaponly_listen.py). Owner's sheet: [`GAPONLY.md`](GAPONLY.md).

## 1. The question

Policy ([`M1-protocol §1/§4`](../../../../docs/M1-protocol-2026-12-05.md), [`gap-strategy`](../../../../docs/gap-strategy-2026-12-05.md)):
a **received-unkeyed** group is **concealed** (EVS PLC); a missing group gets PLC. The music estimator won on LSD
inside received-unkeyed groups (E3: about 55 → 10) but ranked worst by ear on syn-dev content
([`LISTEN.md`](LISTEN.md), [`RELISTEN.md`](RELISTEN.md)). Mythos
([`mythos-keying-reply`](../../../../docs/consult/mythos-keying-reply-2026-12-05.md) point 3): that test did not ask
the question that matters. The question here, and only this one:

> Inside the stretches where a real receiver would hold a received-but-unkeyed group, on **real programme music**
> that the estimator was **not fitted on**, with a **real gap pattern**, and with everything outside those
> stretches identical — does the ear prefer the estimator's fill, EVS concealment, or neither?

## 2. Content eligibility (fixed)

A source is eligible only if all four hold:

1. **Music**: at least 95 % of the frames of the chosen window have a clear mode byte in `0xF8..0xFF` (HQ/TCX20).
2. **Real programme-type material**: the repository's Nov-27 KCBS broadcast stream, or a Wangjaesan Light Music
   Band recording from the phase-1 pools. Not synthetic noise, not librosa demo clips.
3. **Held out from the estimator**: the music estimator that E3 arm c uses (`models/kcbs-music-estimator-v1.npz`) is
   fitted to **librosa-brahms, librosa-fishin, librosa-vibeace** (`models/kcbs-music-estimator-v1.json`,
   `donors`; `examples/receiver-control/estimated-music/README.md`: "fitted to Brahms, Fishin and Vibeace").
   Those three are **in-sample for the estimator and are excluded**: an estimator win on them would prove nothing.
   (The refinement model adds choice/trumpet/drese/choir, also librosa; it is not used.)
4. **Not sealed and rebuildable to a pinned hash**: no syn-test source; the stream npz must equal the pinned
   SHA-256 (A3.S `SOURCE_SHA256`, or the 2026-12-01 / A3.S prior-pool pins).

Eligible: `nov27-programme` (real KCBS broadcast, 30 s), `wangjaesan-02-seashore` (150 s),
`wjs-01-happy-country` (120 s), `wjs-07-wellside` (120 s). One excerpt per source, in that order
(excerpts 1 to 4). Not used: `wjs-04/10/13` (no stream hash pinned anywhere), the librosa sources (in-sample).

Caveat recorded in advance: the estimator was *selected* against a fixed 12 s of Nov 27
(`estimated-music/README.md`), so `nov27-programme` is not strictly independent of the estimator's design.

## 3. Real gap patterns (fixed)

Per group counter (a group = 60 words = 1.2 s), three states, as E3 uses them:

- **keyed**: the solver accepted the group (`accepted`);
- **received-unkeyed**: a *complete* group (all three phases) that was not accepted;
- **missing**: anything else, including partial groups (1 or 2 phases). Partial groups are the merge's domain and
  are not part of this test.

Pools: the DEV group sets `work/devsets/dev0448.npz` and `dev1246.npz` (restored from the data branch
`data-dec03-handoff`, hash-checked against its `MANIFEST.sha256`), and the five Dec-4 6140 kHz receivers
(`work/reflabel/keyed/*`, `rx/transport/data_units.npz` for completeness, `keys.npz` `accepted` for keying).

**Correction found while writing this plan** (not changed in `gap_patterns.py`/`e3.py`, reported): for Dec-4 those
two scripts take *every* `keys.npz` row as keyed and *every* counter with at least one data unit as received, so
`gap_patterns.json` shows **0 received-unkeyed groups for all Dec-4 captures**. `keys.npz` carries an `accepted`
flag (e.g. 78 of 86 complete groups on `edo-6140-20261204T214752Z`) and 131 partial groups. With the flag, Dec-4 has
8 / 23 / 4 / 24 / 5 complete-unkeyed groups, nearly all single.

## 4. Excerpt selection rule (fixed before any metric or arm output)

**Gap-pattern window.** `W = 20` groups (24.0 s, inside the 20 to 25 s the brief allows). A window is a candidate if:

- no missing group inside it (every group is keyed or received-unkeyed);
- at least **2** maximal runs of received-unkeyed groups;
- the first 2 and last 2 groups are keyed (context before and after).

The brief's example (at least two runs of at least two groups) is **unattainable on real data**: the longest real
received-unkeyed run is 2 groups, and no 20-group window holds two such runs. So the unit is a run of any length.

Score = total received-unkeyed groups in the window (more gap material is better); ties by the number of runs
(more first), then capture order `dev0448, dev1246, Dec-4 receivers alphabetically`, then earlier counter.
Pick greedily by score, skipping a window that overlaps one already picked from the same capture, at most 2
windows per capture, until there are 4 (the number of eligible sources). Assign to the sources in the fixed order
of §2 by descending score (the best pattern goes to excerpt 1). The assignment is arbitrary by construction: the
real pattern is independent of the content.

**Content window.** The centred window of 20 groups in the source: start group `(n_groups − 20) // 2`. If it
violates eligibility rule 1, or fewer than 90 % of its frames are active (REF frame energy above −60 dBFS), shift
by +5 groups until it fits, else by −5 groups. No audio-quality information is used.

**Stretch** = a maximal run of received-unkeyed groups inside the pattern window, aligned to the content window by
group index. All arms are bit-identical to REF outside the stretches.

## 5. Arms (fixed)

All five clips of an excerpt are the same 24.000 s of the same decode, 32 kHz mono, and differ **only inside the
stretches**. The decoder is the stock `EVS_dec -q -no_delay_cmp 32` (the word grid the estimator and E3 use);
frame `k` of the stream is samples `[640k, 640k+640)`. Every arm is decoded from the start of the whole source
stream; only then is the stretch cut in.

| arm | inside the stretch |
|---|---|
| `REF` (hidden reference) | the exact decode |
| `CONCEAL` (shipped policy) | every frame of the stretch is a lost frame (G.192 `0x6B20`); stock EVS PLC |
| `ESTIMATOR` (the candidate) | the music estimator's waveform (`estimate_kcbs_music`, default coarse model, same code path as E3 arm c) for the stretch's words, estimator run over the 20-group window ±5 groups of context with every word received |
| `NEAR` (fine anchor) | exact, with 12 % i.i.d. lost frames inside the stretch (EVS PLC), seed `[20261205, 7, excerpt]`; expected near-indistinguishable from `REF`, as in RELISTEN |
| `FLOOR` (deliberately broken) | Gaussian white noise, seed `[20261205, 9, excerpt]` (truncated at ±3.5 σ) at the REF stretch's RMS, i.e. static where the music was; must rank last |

Splice: `out = REF` everywhere; inside a stretch `out = REF·(1−w) + arm·w` with `w` a 64-sample linear ramp
(2 ms) at each edge **inside** the stretch and 1 between; identical for every arm except `REF`. So outside the
stretches every sample of every clip equals `REF`.

Refinements to the brief's design, each with its reason:

1. **Recovery transient removed.** After a concealed stretch the stock decoder has a loud first frame and decays to
   within a few LSB only after about 12 frames (measured by bit-equality only, on two sources). A real receiver
   would play that transient after both `CONCEAL` and `ESTIMATOR`; the brief requires bit-identity outside, and the
   transient is common to the two fills, so it is cut for all arms. A transient-inclusive variant is **not** rendered.
2. **Context outside is exact, not the deployed role-0-only.** Required by "bit-identical outside" with `REF` the
   exact decode. This is the most sensitive context for judging the fill, not the most realistic.
3. **`FLOOR` is localised noise, not 90 % global erasure.** A 90 % erasure inside a 1.2 s stretch is close to the
   `CONCEAL` hole and might not rank last; static at programme level cannot be preferred to music.
4. **`NEAR` is gap-local.** Same 12 % as RELISTEN, applied inside the stretches only.
5. **Source names are withheld from the owner's sheet** (familiarity: `nov27` and `seashore` were heard in RELISTEN).
6. **The mapping salt is random** (`os.urandom`), stored only in `work/listen-gaponly/mapping_SPOILER.json`, so
   the repository alone cannot reproduce the clip names. Audio is deterministic (fixed seeds).

## 6. Blinding and format (fixed)

Opaque names `E<n>-<3 chars>.wav`, order of arms random per excerpt. Canonical 44-byte WAV headers (no metadata),
16-bit mono 32 kHz, 768,000 samples in every file (identical size), one fixed modification time on every file,
no file order cue. Spoiler map and audio only under `work/listen-gaponly/`, never in the repository. The sheet gives
the stretch times (identical for all clips of an excerpt, so no leak) so the listener knows where to listen.

## 7. Validity checks (fixed)

Automated at build time (`gaponly_listen.py render`, results in `gaponly_validity.json`):

- **V1** outside the stretches every arm is bit-identical to REF; **V2** every non-REF arm differs from REF
  inside the stretches and the four non-REF arms differ pairwise; **V3** all files same size, format, length,
  mtime; no clip repeats; **V4** rebuilt twice from the same seeds, the arm audio is bit-identical;
  **V5** source npz SHA-256 equals the pin and the DEV sets equal the manifest; **V6** the stock decode with delay
  compensation equals the stored `clean_pcm` (the decoder is the registered one); **V7** the estimator waveform is
  unchanged when run on the whole stream instead of the 20-group window ±5 (partition invariance); **V8** no
  clipping (rail samples counted per arm); **V9** every kit WAV payload equals its arm audio with the one uniform
  sign inversion `WAV_POLARITY` applied (§11).

At scoring (`gaponly_listen.py score`, owner's rankings plus the spoiler map): an excerpt is **valid** only if
`FLOOR` is ranked strictly last (alone) **and** `REF` has **at most one clip ranked strictly above it** (clips tied
with `REF` are not above it, tied clips are not above each other, and a tie for first counts as first). A ranking
with `CONCEAL` and `NEAR` tied above `REF` is therefore not valid: two clips sit above it. (Amended after the audit
and before any ranking exists; the first wording, "first or second", let that ranking count `REF` as second, and
`V9` above was added at the same time.) The owner may discard any excerpt, or the whole listen if fewer than 3 of 4
are valid.

## 8. Reading the result (proposal; the owner decides)

Over the valid excerpts, with ties meaning "conceal not worse" (M1 §2):

- **Retire the estimator as an M1 gap fill** (stays in the repository as research code): `ESTIMATOR` is never
  ranked strictly above `CONCEAL`, and `CONCEAL` is strictly above `ESTIMATOR` in at least half of the valid excerpts.
  **Scope of RETIRE: retired under these conditions, not under deployed role-0-only context.** Only E1 is broadcast
  material (and it is in-selection for the estimator, below); E2 to E4 are CD recordings re-encoded with the same
  codec. Outside the stretches the context is exact and the recovery transient is cut (§5, refinements 1 and 2), which
  favours concealment. The transient-inclusive, role-0-only follow-up therefore stays required for any RESTORE, and a
  RETIRE here says nothing about the deployed receiver beyond these conditions.
- **Restore candidate** (not automatic): `ESTIMATOR` strictly above `CONCEAL` in more than half of the valid
  excerpts and `CONCEAL` never strictly above. Needs a second listener and the transient-inclusive, role-0-only
  context before M1 changes.
- **Inconclusive** otherwise (mostly ties or split): the estimator stays off by default, not retired.

**E1 is in-selection for the estimator** (added after the audit, before any ranking exists). The estimator was fitted
on librosa donors, but it was *scored and its model selected* on one fixed 12 s passage of the Nov 27 programme
(stream time 5.20 to 17.20 s), and E1 (`nov27-programme`, window 2.4 to 26.4 s) contains it: 6.4 s of E1's 8.4 s of
stretches lie inside that passage (the passage is 2.8 to 14.8 s of the clip; the stretches inside it are 3.6-4.8,
6.0-8.4, 9.6-10.8, 12.0-13.2 s and the first 0.4 s of 14.4-15.6 s). E3 is the same song as that passage, from a CD
recording, other seconds (the audit's finding): not in-selection, so not discounted, but not independent in musical
content either. The rule, implemented in `gaponly_listen.py score` (`IN_SELECTION_SOURCES`, `decide`):

- an `ESTIMATOR` win on E1 is **discounted**: it does not count as a win toward a RESTORE candidate (E1 stays in the
  number of valid excerpts, so it counts as a non-win), and it still blocks RETIRE (the cautious side);
- a `CONCEAL` win on E1 still counts, towards RETIRE, and against RESTORE.

After the listen, and only then, `work/listen-gaponly/_internal/gaponly_metrics.json` (LSD and MBLSD, gap-only and
whole clip, per arm) is compared with the ordering the ear gave, as RELISTEN did: does either metric put `CONCEAL` and
`ESTIMATOR` in the ear's order? The file is not in the tracked tree any more (it was tracked from the first commit
onward, so git history still holds a copy of it, by arm name, not by clip name; history cannot be rewritten).

## 9. Limits stated in advance

One listener; four excerpts; stretches of 1 or 2 groups (1.2 to 2.4 s) because that is what real
received-unkeyed runs are (Dec-4's long gaps are *missing* groups, where neither arm has bits and both are PLC);
no Dec-4 window will outrank the DEV windows (§3); the fill is judged with the recovery transient removed and an
exact context; nothing here tests the committer or coverage.

## 10. Applied (filled in after the rule ran and before any arm was rendered or any metric computed)

Source streams rebuilt to their pinned SHA-256 (`gaponly_listen.py sources`): `nov27-programme` `932ac653…`,
`wangjaesan-02-seashore` `fb2e422c…`, `wjs-01-happy-country` `1b163507…`, `wjs-07-wellside` `7d633302…`; DEV sets equal the
`data-dec03-handoff` manifest. Result of `gaponly_listen.py select` (full detail in
[`gaponly_selection.json`](gaponly_selection.json)):

| excerpt | source | window in the source | gap pattern (real) | stretches in the clip, seconds | gap / 24 s |
|---|---|---|---|---|---|
| E1 | `nov27-programme` (real KCBS broadcast) | 2.4 to 26.4 s | `dev0448` @ counter 43679858 (6 runs, 7 groups) | 3.6–4.8, 6.0–8.4, 9.6–10.8, 12.0–13.2, 14.4–15.6, 20.4–21.6 | 8.4 s |
| E2 | `wangjaesan-02-seashore` | 62.4 to 86.4 s | `dev1246` @ 43703395 (6 runs, 6 groups) | 2.4–3.6, 6.0–7.2, 9.6–10.8, 12.0–13.2, 16.8–18.0, 20.4–21.6 | 7.2 s |
| E3 | `wjs-01-happy-country` | 48.0 to 72.0 s | `dev1246` @ 43703888 (5 runs, 5 groups) | 3.6–4.8, 12.0–13.2, 15.6–16.8, 18.0–19.2, 20.4–21.6 | 6.0 s |
| E4 | `wjs-07-wellside` | 48.0 to 72.0 s | `dev0448` @ 43679517 (4 runs, 5 groups) | 2.4–3.6, 6.0–7.2, 16.8–18.0, 19.2–21.6 | 6.0 s |

Eligibility numbers of the content windows (no shift was needed): music share 0.98 / 1.00 / 0.99 / 1.00, active share 1.00 for all.

Things the rule did, stated plainly:

- **All four windows came from DEV; Dec-4 contributed none.** The best Dec-4 window has 3 received-unkeyed groups
  (`jl1edu-6140-20261204T220059Z`) against 5 to 7 for DEV; Dec-4's real gaps are *missing* and *partial* groups, which
  this test cannot fill (no bits).
- **The windows are the most gap-dense ones the rule could pick** (25 to 35 % of the 24 s), against about 10 % received-unkeyed
  in the DEV captures as a whole. It is a stress test of the fill, not a typical night.
- **Stretches are never longer than 2 groups** (2.4 s), the longest real received-unkeyed run.
- `nov27-programme` overlaps the 20 to 30 s of that stream that the owner heard in RELISTEN (different arms).

**Amendment during the first render (before any metric existed):** the first render failed check V8 once, one clipped
(rail) sample in the `FLOOR` noise of E3, a Gaussian tail beyond 4 σ at that stretch's level. The noise is now truncated
at ±3.5 σ. No other arm or window changed, and no metric had been computed.

## 11. After the render (record, not rule)

Order of events, so the sequence is checkable from the files: this plan (§1 to §9) → `gaponly_listen.py select`
→ §10 → first render (V8 failed once, amendment above) → second render, all of V1 to V8 passed → first
`metrics` run (`gaponly_metrics.json`, **not shown to the owner**; since the audit it lives untracked at
`work/listen-gaponly/_internal/gaponly_metrics.json`) → owner-sheet wording and the place where arm
hashes are stored changed, third render with new random clip names. The arm audio and `gaponly_metrics.json` were
bit-for-bit identical between the second and third render (recomputed and compared), so nothing about the arms, the
windows or the rule moved after a metric existed. The two things that did change after the first metrics run were
the owner-sheet wording (a list of sound descriptors that could prime the ear was removed; plain-text references
instead of relative links) and moving the per-arm audio hashes from the tracked validity file to the spoiler map
(a hash of an arm would unblind a clip).

**What this order rests on.** The order selection → arms → metrics rests on the builder's statement and on file
modification times, not on separate commits: the first commit that holds any of it (`4fc06b78`) already contained the
plan, the selection, the validity file and the metrics together, and the plan and the validity file were edited again
in the next commit (`7f07387a`). A reader who needs more than that has only the rule, which the audit's independent
re-implementation from the plan text reproduced (all four windows, runs, scores and source assignment).

**Audit corrections (2026-12-05, after the audit and before the kit went to the owner and before any ranking exists).**
Audio, names, selection and §2 to §5 are unchanged; what changed:

1. *Unblinding by git history.* The first commit's validity file carried the per-arm audio SHA-256 values of the arm
   arrays, they were pushed, and they matched all 20 kit WAV payloads. History cannot be rewritten (`7f07387a` removed
   them from the file; `4fc06b78` still has them). Every kit WAV was therefore rewritten once with
   the sign of every sample inverted (`WAV_POLARITY = -1` in `gaponly_listen.py`, applied only where a WAV is written;
   exact, because no arm has a rail sample, V8), header and modification time unchanged, names unchanged. No hash in
   history now equals the payload hash of any delivered clip (checked), relative differences between clips and the
   bit-identity outside the stretches are unchanged (re-checked on the rewritten files, V9), and a new render with
   the constant reproduces that audio. This protects against accidental unblinding by hashing; it does not protect
   against someone who applies the documented sign inversion on purpose.
2. *Held-out claim.* The sheet said none of the music was used to fit the estimator; that is true for the fit donors,
   but E1 contains the passage the estimator was scored and selected on. The sheet now says so, and §8 discounts an
   estimator win on E1.
3. *Sheet wording.* "DEV and December 4 captures" is now "DEV captures" (§10: all four windows are DEV); the
   parenthesis saying how the earlier listens ranked the two metrics (priming) is gone; a loudness note was added (one
   clip per excerpt carries a loud noise burst); the limits state the scope of a negative result (§8, RETIRE row) and
   that E2 was heard in earlier listens (different seconds).
4. *Metrics file.* `gaponly_metrics.json` was tracked, with per-arm numbers, while the sheet says no numbers are shown;
   it is now untracked at `work/listen-gaponly/_internal/gaponly_metrics.json` (history still holds the first copy).
5. *Validity semantics* (§7): `REF` is acceptable only if at most one clip is ranked strictly above it; the selftest has
   the case.
6. *Listening format.* `docs/M1-capture-plan-2026-12-05.md` §8 had said this kit would use the registered session's
   pairs format; this development check uses the RELISTEN ranking format (rank all five, ties marked).
7. *Pin.* The `wjs-07-wellside` source pin is now the full 64-digit SHA-256 (the value in
   `examples/nov30/a3h/tcx20/results/l2_test.json`; it equals the rebuilt stream npz).

Independent check from the finished WAV files (not from the generator's arrays): all 20 files have one identical
44-byte header, 768,000 samples each, one size (1,536,044 bytes), one modification time; in every excerpt all five
clips are identical outside the stretches and equal the REF clip there; the kit directory holds only the 20 WAVs and
`GAPONLY.md`.

Findings made on the way, recorded here because they bear on how earlier results read (nothing was edited):

1. **The estimator was fitted on the librosa sources**, not on the Wangjaesan or Nov 27 material.
   `examples/dec05/music/E3.md` caveats say the opposite ("strongest on its Wangjaesan training domain
   (nov27-programme, wangjaesan-02-seashore) and the librosa sources are out of domain");
   `models/kcbs-music-estimator-v1.json` lists `librosa-brahms/fishin/vibeace` as the donors. E3's "estimator win
   holds on all five" therefore includes three in-sample sources. The two held-out ones in that table (Nov 27,
   seashore) are the ones the owner heard.
2. **E3's Dec-4 rows treat every counter with at least one data unit as received and keyed** (`gap_patterns.py`,
   `e3.py` `pattern_states`): partial groups (1 or 2 phases, 131 of 217 on `edo-6140-20261204T214752Z`) count as
   keyed, and the `accepted` flag is ignored. The "keyed 1.0" Dec-4 rows of E3 and the zero received-unkeyed counts in
   `gap_patterns.json` are artefacts. With the flag and complete groups only, accepted groups are 8.5 %, 33.7 %,
   35.3 %, 23.3 % and 12.3 % of the span of the five receivers (E3's coverage 0.24 to 0.69 is counters with any data unit).
