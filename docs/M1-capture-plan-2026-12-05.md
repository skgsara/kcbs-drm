# M1 registered capture — operational plan (DRAFT for owner sign-off, 2026-12-05)

This plan **instantiates** §6–§7 of the frozen [M1 protocol](M1-protocol-2026-12-05.md); it does not change a word of
it. Nothing here has been run. **No recording starts until the owner signs this plan off**, and anything the plan
leaves to "freeze before the capture" is frozen by a commit that precedes the first recording (the protocol's
"committed before its data" rule). Mythos's design advice (evening reply Q1/Q2, `consult/mythos-evening-reply-2026-12-05.md`)
is input: capture both receivers at once, one music-heavy and one speech period chosen from the clear mode bytes,
the streams alongside when up, more than one night. **Window, site and antenna are owner inputs.**

> **Sign-off status: confirmed.** The repository records the M1 protocol as frozen by owner sign-off on 2026-12-05
> (commits `9ae1c02`, `536a79d`; night handoff item 1 "DONE"). The session brief described it as awaiting sign-off;
> the owner then confirmed in this session that they signed off, so the brief's wording was stale. That confirms the
> **protocol freeze only**. This capture plan is still a draft: no recording starts until the owner answers §7.

## 1. What the capture must deliver

M1 is met only when all six conditions hold on the capture. Mapping, with the pass rule from the protocol:

| M1 condition | what the capture measures | pass rule (protocol) | tool |
|---|---|---|---|
| 1 policy table | every decided slot carries a named rule; count of slots with no named rule | **0** unnamed cells | `scheduled_listen.py` `decisions.csv` + a counter |
| 2 never worse | blind listening check, shipped vs conceal-only vs estimator-alone, **per programme** | no listener *prefers* an alternative; floor anchor last, reference near top; tie = pass | `listen/blind_relisten.py` pattern |
| 3 gaps measured | three numbers per class: **received**, **keyed given received**, **committed given keyed**; gap frames scored separately (listening) | reported; listening check as 2 | scoring script (to build) |
| 4 wrong commits | committer ships **off**, so M1 needs no commit bound; measured as a by-product (§4) | off by default unless a bound passes per capture and frequency | `ea/` committer, role-0-as-role-1 adapter |
| 5 truth, controls | role-0-as-hidden truth; ≥ 3 music programmes from ≥ 2 sessions, one TCX-heavy, one HQ-heavy, HQ share reported; counts per frequency | as written | §3 selection rule |
| 6 honest label | the documentation states the figure *inside keyed groups* with key coverage beside it and "one word in four exact" | text review | docs |
| §7 gate | accept rate and margin histogram per session (drift); role-1 bytes 12–15 accuracy **separately**; codec-gate audit of role-0 frames | reported; full eight-column margin where role-1 bytes are used | `group_text_keys.py` audit |

The listening check is ≥ 20 music excerpts, blind A/B, conceal-only against the shipped policy, hidden reference and
floor anchor in every listen (protocol §2, §6).

## 2. Capture design

- **Receivers:** both UberSDR sites used so far, simultaneously — JL1EDU (Yokohama) and 7L4IOU (Edogawa). On
  Dec 4 their group-level losses were statistically independent (both incomplete in 55.1 % of 1,428 both-covered
  groups against 55.6 % expected if independent; `examples/dec05/live-map/results/common-loss.json`), so a
  second site is worth a measured +54 % complete groups and the capture also supplies the merge and soft-combining
  data the protocol's live receiver depends on.
- **Recording:** the grid-aligned loops of amendment 3 (`examples/dec03/capture/amend3/record_loop_grid.sh`,
  `start_session_grid.sh`), 1,200 s cells, so one dropped connection costs one cell and both sites' cells pair. 48 kHz
  stereo I/Q, packet timing on.
- **Band:** 6140 kHz is the proven path from Japan in the Dec-4 early-morning-KST window. Whether to add 3205 kHz
  (the other band the protocol counts separately) is an **owner decision**: it doubles the sites' load, and I have
  no measurement here of 3205 kHz reception quality on the intended nights. For reference only, the census's two DEV
  captures differ: dev0448 (3205 kHz) held 44,082 hidden music words with 86 % gate-eligible, dev1246 (6140 kHz)
  14,580 with 66 %; their durations are not compared here, so this says nothing about which band carries more music.
- **Hours:** record the **whole** of each owner-chosen window (about 1.4 GB/h for two sites on one band; the
  container has about 55 GB free). Programmes are then selected by a frozen rule from the clear mode bytes (§3);
  there is no live choosing that could be steered by outcome. The Dec-4 evidence is that 22:00–22:27 UTC was
  96–99 % ACELP; windows with transform content were at 21:55 UTC (559 TCX20 words) and 22:25 UTC. Which UTC hours
  carry music on a given night is **not known in advance**, so ≥ 2 nights and a window of several hours each is
  the safe design.
- **Alongside:** the Koryo Front HLS streams (`examples/dec04/streams/hls_record.py`) when they are up, as an optional
  second truth; the 6100 kHz AM line as before. Not required for any M1 condition.
- **Container lifetime:** the cloud session is reclaimed after inactivity; a multi-hour capture needs a watcher
  (`Monitor`) and periodic packing to a `data-*` branch **with the owner's go-ahead for each push**.
- **Outward-facing:** connecting to third-party UberSDR servers for hours is the owner's call, as in earlier sessions.

## 3. Programme selection (frozen rule; thresholds are a proposal)

`examples/dec05/m1-capture/mode_mix.py` labels every 300 s window of the **union** transport from the clear mode bytes
(no key, no codec): `speech` if transform words (HQ 0xF8–0xFB + TCX20 0xFC–0xFF) are < 50 % of received words;
otherwise `music-TCX-heavy` if TCX20 is ≥ 60 % of transform words, `music-HQ-heavy` if HQ is ≥ 60 %, else
`music-mixed`; windows with < 2,000 received words are `too-few-words` and never selected. Checked on Dec 4
(it reproduces the 96–99 % ACELP finding).

- A **music programme** is ≥ 2 consecutive music-labelled windows (≥ 10 min). **Every** window meeting the rule is
  analysed; none is dropped for outcome.
- Required: ≥ 3 programmes, ≥ 2 sessions (nights), ≥ 1 TCX-heavy and ≥ 1 HQ-heavy; the HQ share of transform words
  is reported per programme and per frequency.
- **Owner decides:** the 50 % / 60 % / 2,000 / 10-min values. They are my proposal from the census word mix
  (about 35 % ACELP / 35 % TCX20 / 27 % HQ across earlier broadcasts; an HQ-heavy re-encode was 56 % HQ), not frozen.

## 4. The committer bound as a by-product (optional)

Only if the owner wants the option of turning the TCX20 role-1 committer on by default. Bar: 0 wrong in ≥ 300 commits
**and** 0 accepts in ≥ 300 truth-deleted pools, **per capture and per frequency** (protocol §5). Order of magnitude,
assumptions explicit (to be recomputed after night 1): commits ≈ 0.41 × keyed TCX-bearing role-1 groups (the
protocol's deployable operating point); keyed groups ≈ airtime × 0.45 (merged complete) × 0.9 (keyed given received,
Dec 4) × 50 groups/min. That gives **≈ 37 min of TCX-heavy music on air per session** for 300 commits if every keyed
group carries TCX in role 1, so plan **≥ 60 min** of TCX-heavy airtime per session. If a night falls short, the
committer simply stays off (it ships off regardless); that is not an M1 failure.

## 5. Must be built and frozen BEFORE the first recording

| piece | status | note |
|---|---|---|
| two-receiver merge in the scheduled path | in progress this session (`scripts/group_store.py`) | M1's gap rule assumes it |
| soft-combining decision | in progress (`examples/dec05/soft-combining/`, +10 % kill) | decides whether cells must be recorded/shipped |
| **causal replay at a stated playout deadline** | **not built** | M1 is a *live* receiver at 3–5 s: the replay must key with `prev_unit` only (live-map: same accepted set on JL1EDU, 1 byte of ks[14] differs), stop at deadline D, count late groups as concealed. Freeze D (proposal 4 s) |
| three-number coverage scorer per class | not built | received / keyed given received / committed given keyed |
| role-0-as-hidden truth runner | exists on dev (`examples/dec05/music/ea/freetruth_role0.py`) | freeze on this capture's format |
| committer + truth-deleted pools | exists on dev (`ea/`) | needed only for §4 |
| blind listening generator | exists (`music/listen/blind_relisten.py`) | extend to ≥ 20 excerpts, hidden reference + floor anchor, estimator-alone arm |
| gate drift log (accept rate, margin histogram) | partial | add to the replay report |
| truth for role-1 key bytes 12–15 | **open question** | candidates: reference-assisted labels where a reference exists; codec-gate audit of role-1 frames. Name it before the capture |

## 6. Hygiene

Fresh nights only; none of the Dec-3/Dec-4 or November recordings is reused for a number in this protocol. The
capture is not used to tune anything (the combiner, the gate, the thresholds, the listening arms are frozen first).
Sealed `contrib/kcbsdrm/reference|keys` untouched; listener v3 frozen; no raw audio or I/Q in `main` (data branches
only, with the owner's go-ahead).

## 7. Decisions for the owner

1. (Resolved: the owner confirmed the M1 freeze sign-off in this session.)
2. Bands (6140 only, or 6140 + 3205), the nightly windows and number of nights, and whether the two sites stay JL1EDU + Edogawa.
3. The selection thresholds in §3 and the playout deadline D (§5).
4. Whether to pursue the committer bound (§4) at all, given the committer ships off.
5. Who listens, and how many arms: ≥ 20 excerpts × (shipped, conceal-only, estimator-alone, floor, reference) is a long
   session; the protocol's rules (tie = pass) allow fewer arms per excerpt if the owner prefers.
6. When recording may start and who watches the container.
