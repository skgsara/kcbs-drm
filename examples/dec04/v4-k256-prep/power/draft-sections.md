# Draft sections for a later v4-K256 protocol: the powered rule and the held-out selection rule

> **DRAFT: not frozen, not registered; needs the owner's go-ahead.** This text freezes no listener, registers no
> test and authorises no download. It writes out `../PLAN.md` sections 7 and 8 with the numbers job P computed
> (`power.py`, `results.json`, `NOTES.md` in this directory). PLAN.md's rules are not changed here. Where a number
> still depends on a pending input, the text says so. Points for the owner are marked "Open point". They are not
> part of the rule.

It would be used only if the round's outcome is PROCEED (PLAN.md section 9). If the outcome is STOP or BLOCKED, these
sections are not used.

## A. The powered rule (prerequisite 4)

### A1. Endpoint and test (PLAN.md section 7, fixed before any result)

- **Endpoint.** Role-3 top-1 under exact-key scoring: C256 at K=256 minus v3 at K=32. The comparison is paired and
  pooled over the fresh synthetic sets F1 … FN of section B.
- **Test.** One-sided exact binomial (McNemar) test on the discordant role-3 roles at α = 0.025. It rejects iff
  P(Bin(f + l, 1/2) ≥ f) < 0.025, with f the fixed and l the lost roles. The group-bootstrap 95% interval is reported
  beside it: B = 10,000, seed 20261204, units (set, gid), stratified by set, percentile.
- **Design rates.**
  - p_f = min(0.00713, f_C/491) and p_l = max(0.00102, l_C/491).
  - f_C and l_C are C256's role-3 fixed and lost counts over v3 at K=32 on the 491 calibration roles (line C, job C6).
  - n = 487 role-3 roles per 500-group set.
- **N80** is the smallest number of fresh sets whose exact power is at least 0.80.

### A2. Number of sets and framing

| f_C, l_C from C6 | design rates (p_f, p_l) | N80 | power at 4 sets | framing |
|---|---|---|---|---|
| f_C ≥ 4, l_C = 0 | 0.00713, 0.00102 | **4** | 0.845 | **superiority on 4 pooled sets** |
| f_C ≥ 4, l_C = 1 | 0.00713, 0.00204 | 7 | 0.592 | non-inferiority |
| f_C = 3, l_C = 0 | 0.00611, 0.00102 | 5 | 0.725 | non-inferiority |
| f_C = 2, l_C = 0 | 0.00407, 0.00102 | 10 | 0.356 | non-inferiority |
| every other (f_C, l_C) | – | 9 or more, or not reached within 40 sets | ≤ 0.431 | non-inferiority |

The full table (f_C 0–8, l_C 0–5) is in `results.json`, under `power.framing_lookup_fC_lC`. The framing is
superiority exactly when f_C ≥ 4 and l_C = 0.

- **Status: pending.** C6 had not run when this was written. With the design rates as PLAN.md fixed them before
  f_C and l_C, N80 = 4 and the provisional framing is superiority.
- **Open point (not part of the rule).** The framing turns on a single role: one lost role-3 pick among the 491
  calibration roles (l_C = 1) moves N80 from 4 to 7 and the framing to non-inferiority. The rule is applied as
  fixed; the owner should know how sensitive it is.

### A3. Superiority version (N80 ≤ 4, so N = N80)

- **Primary criterion.** The test of A1 on the N pooled fresh sets rejects. With N = 4 that is 2,000 groups and
  about 1,948 role-3 roles.
- **Guards.**
  - (c) Role-3 correct among accepted does not fall. C256 at its DEV threshold minus v3 at K=32 at 0.7, pooled,
    audio-identical scoring, is at least 0 as a point estimate. This is PLAN.md section 4's definition.
  - (d) Truth-deleted acceptance (td3 and td2) does not rise. It fails iff C256's acceptance at its threshold is above
    the upper 95% Wilson bound of v3 at K=32 at 0.7, or the paired interval's lower bound is above 0.
  - Cost: at most 25 s per group for 2 roles, and at most 3.5× the K=32 cost measured in the same alternating timing
    job.
- **Reported, not a criterion:** the eSTOI gain of the adopted policy over v3's solver_p_g at 0.7, against the prize
  of +0.003.
- **Power with the pre-f_C design rates, N = 4:**
  - exact McNemar: 0.845 (0.845 under the multinomial model too);
  - the bootstrap lower bound above 0: 0.885.
  - Guard (c) passes with probability 0.978 if correct among accepted moves by as much as top-1 (+0.0061); 0.50 if it
    does not move; about 1.0 at the K=256 trial's observed +0.014.
  - Guard (d) passes with probability 0.954 if the null acceptance is unchanged; about 1.0 at the observed −0.051.
  - These guard figures use normal approximations with thresholds at 0.7.

### A4. Non-inferiority version (N80 > 4)

Criteria, as PLAN.md section 7 fixed them:
- (i) Role-3 top-1 is not lower: the paired 95% interval's lower bound is above −0.005.
- (ii) Correct among accepted (audio-identical scoring) is not lower by more than 0.005.
- (iii) Truth-deleted acceptance is not higher, as (d).
- (iv) Cost: at most 25 s per group (2 roles), and at most 3.5× the K=32 cost in the same timing job.
- (v) **The prize: +0.003 eSTOI.** The pooled eSTOI gain of the adopted policy over v3 at K=32 must have its 95% lower
  bound above 0.

Sizing, as PLAN.md fixes it: the sets are sized so that (v) has power 0.80 at a true gain of +0.003, using C5's
per-block SD.
- C5 has not run: it needs D9, and line D stopped at D8. Until it runs, the stand-in is the K=64 round's per-block SD,
  0.0062 (pooled, 10-group blocks).
- With that SD, (v) needs 34 blocks, so **N = 1 set**. It needs 2 sets at √2× that SD and 3 sets at 2×.
- The number is recomputed from C5's SD if C5 runs.

**Open point (not part of the rule).** Sizing by (v) alone leaves (i) and (ii) weak. Suppose K=256 helps as designed:
top-1 +0.0061, correct among accepted moving by the same amount, and an eSTOI gain at the prize. The pass
probabilities are then:

| sets | (i) | (ii) | (v), K=64 SD | all three, if independent |
|---|---|---|---|---|
| 1 | 0.890 | 0.447 | 0.925 | 0.37 |
| 2 | 0.987 | 0.733 | 0.998 | 0.72 |
| 3 | 1.000 | 0.885 | 1.000 | 0.89 |
| 4 | 1.000 | 0.955 | 1.000 | 0.95 |

- (ii)'s margin of 0.005 is the binding criterion. If correct among accepted does not move at all, (ii) needs 12–14
  sets.
- With the plan's sizing (1 set), a K=256 that helps as designed would pass only about 37% of the time.
- The owner may want to state, before registration, a minimum of 3 sets for the non-inferiority version. That would
  be an amendment made before any fresh data exists; it is not made here.
- If K=256 is neutral, (v) passes with probability 0.025 whatever N is. The non-inferiority rule with a prize
  therefore does not adopt a neutral change.

### A5. Common to both versions

- **Data.** Only fresh sets chosen by section B. No spent or development set is pooled with them: hyun02, na02, am02,
  vb05, ps20, the DEV captures and November 27/28 are all excluded. Source-B sets are reported separately as well as
  pooled.
- **No interim look.** All N sets are encoded, checked for usability and run, normal plus td3 and td2 at K=256 with
  K=32 emulated in the same run, before any endpoint is computed.
- **A set that fails its usability check** is replaced before any solver runs (section B, step 7). Nothing is
  replaced after a solver has run.
- **Reporting.** All three scoring conventions (exact, LSF-equivalent, audio-identical), per set and pooled. The gate's
  truth-deleted acceptance is stated as a property of the gate.
- **Cost of a fresh set.** About 7.2 h of CPU: normal 2.75 h, td3 2.97 h, td2 1.41 h, eSTOI 0.1 h. That is about 29 h
  for 4 sets, from the wider K=256 jobs' seconds per group.

### A6. DEV-proxy sizing for the prospective capture (section B(ii))

- **Design rates:** the K=64 DEV discordance, 9 fixed and 4 lost of 490, fixed in PLAN.md.
  - N80 = **2,104 DEV-proxy roles** (exact McNemar, one-sided 0.025). That is about 4.3× the 490 roles of the two
    existing captures.
  - Power at the existing 490 roles is 0.20.
- **If K=256 adds fixes on DEV:**
  - at 17/4 (the K=64 round's 9/4 plus all 8 roles whose truth enters between ranks 64 and 255), N80 is 502 roles;
  - at 13/4 it is 865 roles.
- These DEV roles are new and are not pooled with the 490 existing ones.

## B. Fresh held-out data (prerequisite 5): selection rule

Every step happens only after the owner's go-ahead and after a v4 freeze and registration. Nothing is downloaded
before then. The rule is PLAN.md section 8, unchanged. The implementation notes after it do not change it.

### B(i). Fresh synthetic sets F1 … FN (N from A2: provisionally 4, so 20 readers)

**Source A, unseen speakers: Korean-language LibriVox readings (public domain).**

1. **Exclusion list.** Before any catalogue request, list every LibriVox reader and project named in any file under
   `examples/`, `docs/` and `scripts/` (`grep -ril librivox` on those three directories). This covers the hyun02,
   na02 and am02 sources, the November 28 blind-mask benchmark split and the November 30 identifiability pools.
   Commit the list with its SHA-256.
2. **Catalogue.** Query the LibriVox catalogue once for the Korean language. Save the response and commit its SHA-256
   before any audio download.
3. **Eligible readers.** The reader of each solo project, and the reader of each section of a collaborative project,
   if that reader is not on the exclusion list. The section must be offered as an MP3 at 44.1 kHz or more.
4. **Order.** By LibriVox project id ascending, then section number ascending. Each reader is used once, with their
   first eligible section in this order.
5. **Cut and join.** Take 120 s from 60 s into each chosen section, which skips the LibriVox preamble. Each set has 5
   readers: set Fi takes readers 5(i−1)+1 … 5i in order, joined in that order, 600 s in all.
6. **Encode** with `examples/dec03/syn/make_syn.py`: 600 s, 500 groups. The seeds are fixed: F1 2026120481,
   F2 2026120482, F3 2026120483, F4 2026120484, and F5 onward continuing the sequence.
7. **Usability check, fixed before encoding (as for vb05).** At least 0.9 of the words must fall in the SWB ACELP
   mode-byte range 0x50–0x9F. No solver or listener runs on a failing set. Its readers are skipped, the next readers
   in order are taken, and both are logged.
8. **Shortfall.** If source A gives fewer than 5N eligible readers, source B fills the remaining sets.
   - Source B is VOA Korean *VOA 뉴스 브리핑* episodes published after the selection date, chosen by `make_vb05.sh`'s
     rule: the five most recent in the feed, 60–180 s of each, in feed order. Each source-B set takes the next seed of
     the sequence.
   - Newsreaders recur, so source-B speakers may overlap vb05's. Source-B sets are reported separately as well as
     pooled.
   - At least one set must come from source A.
9. **Handling.** Downloads go into their own new directory `work/syn/dl-<set>/` and are read by ffmpeg only. Their
   hashes are recorded. The selection script and the catalogue copy are committed before encoding.

**Implementation notes (checked on 2026-12-04 by reading code and searching named directories; no rule change):**
- **Seeds.** The seeds 2026120481–84 appear in no file under `examples/`, `docs/` or `scripts/` except `PLAN.md`. They
  follow the dated pattern of vb05's 2026120395.
- **Input to `make_syn.py`.** It reads its input from 0 s for SECONDS (`ffmpeg -ss 0 -t SECONDS`). Its input must
  therefore be the joined 600 s file, as `make_vb05.sh` builds `src.wav` with ffmpeg concat.
- **Usability check.** It needs the encoded words, so it runs after encoding and before any solver or listener. vb05's
  "fixed before encoding" means the rule was fixed then.
- **Exclusion list.**
  - 248 files under those three directories mention LibriVox (a file-name count with `grep -rlI -i`). Few carry a full
    librivox.org or archive.org URL; most name an archive item identifier, a file name or a reader.
  - The listing script should collect every LibriVox item identifier, project id and reader name it finds. Where an
    entry is ambiguous it should exclude, and it should record each match with its file.
  - Excluding a whole project also excludes its other readers. That is conservative and allowed.
- **Supply.** How many Korean LibriVox readers are eligible is unknown until the catalogue is queried. N = 4 needs 20.
  The shortfall rule covers a small catalogue.

### B(ii). A prospective capture

- A 6140 kHz IQ capture with a simultaneous 6100 kHz AM recording, made after the v4 freeze.
- It needs recoverable carousel keys for the DEV proxy: role 0, and role 1 j0–j4.
- **Size:** A6's N80, at least 2,104 new DEV-proxy roles at the K=64 discordance. It is not pooled with the existing
  490 roles. Converting this to hours of recording depends on the share of groups with recoverable keys; that belongs
  to the capture plan.
- Recordings made before the v4 freeze are excluded from v4, including the v3 capture-test recordings.
- Whether it can share sessions with the main-line capture protocol is the owner's decision at registration.
