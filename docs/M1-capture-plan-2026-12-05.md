# M1 registered capture — operational plan (DRAFT for owner sign-off, 2026-12-05)

This plan **instantiates** §6–§7 of the frozen [M1 protocol](M1-protocol-2026-12-05.md); it does not change a word of
it. Nothing here has been run. **No recording starts until the owner signs this plan off**, and anything the plan
leaves to "freeze before the capture" is frozen by a commit that precedes the first recording (the protocol's
"committed before its data" rule). Mythos's design advice (evening reply Q1/Q2, `consult/mythos-evening-reply-2026-12-05.md`)
is input: capture both receivers at once, one music-heavy and one speech period chosen from the clear mode bytes,
the streams alongside when up, more than one night. **Window, site and antenna are owner inputs.**

> **Revision 2 (2026-12-05, same day) — SIGNED OFF by the owner the same day.** The owner answered the six §7
> questions; the answers and what this plan did with them are in §7, the listening-session and monitoring designs are
> §8–§9. The owner then (a) signed off revision 2, (b) agreed the §8 aggregation rule as suggested, and (c) said yes
> to the §10 scout. **Frozen by this sign-off** (the plan's stated proposals, adopted unchanged): the §3 programme
> rule and thresholds, the playout deadline **D = 4 s after the group's last data unit arrives** (§5; **owner confirmed this definition, 2026-12-05**; inside the protocol's 3–5 s; it affects analysis only, not
> recording, and is the one value the sign-off did not name, so it was flagged; **the owner then agreed it
> explicitly**, 2026-12-05), the §8 listening
> design and rule, the §9 watcher, the committer bound dropped. Everything the registered blocks need is therefore
> decided; what remains is building the §5 analysis pieces, which are committed before any registered block is analysed.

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
- **Band:** **both 6140 and 3205 kHz at once, at night** (owner, 2026-12-05: "it really depends on shortwave
  propagation"). Four I/Q channels (2 sites × 2 bands), 0.7 GB per channel-hour. Every December session so far
  recorded 6140 kHz only; **3205 kHz has never been recorded from either Japanese site**, so whether it is heard
  there at all is unknown and is what the scout below tests. Counts are reported per frequency, never pooled (protocol §6).
  For reference only: in the two March DEV captures (single recordings, different hours) the 5-minute windows
  labelled music were 6 of 7 at 3205 kHz and 1 of 4 at 6140 kHz. That says nothing about December or about which
  band is better from Japan.
- **Scout (development data, not registered):** before the first registered block, at most about 1 h in total of
  short probes (10 min per band per site at two or three hours of the night) to see which band is open at which
  hour. The registered blocks are then fixed **in advance** as whole blocks (below); the scout only places them.
  Windows are never trimmed after the fact: every recorded window is reported, music or not, so the received
  coverage is not conditioned on good minutes.
- **Hours:** record the **whole** of each pre-fixed block (2.8 GB/h for four channels; the container has about
  52 GB free, so a 6 h block is about 17 GB and **at most two blocks fit before packing**). "Night" here is Korean
  darkness (sunset about 17:15 KST, sunrise about 07:30 KST in December, i.e. about 08:15–22:30 UTC); 3205 kHz is
  a night band and 6140 kHz also works near dawn and dusk. Programmes are then selected by a frozen rule from the clear mode bytes (§3);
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
- **Programme, made executable (revision 2).** The prose above left open how a programme gets its family. Rule now
  in `mode_mix.py programmes()`: a programme is a **maximal run of ≥ 2 consecutive windows carrying the same music
  label**; a speech, too-few-words or differently-labelled window ends the run. The 50 % / 60 % / 2,000 / 10-min
  values are my recommendation to **keep** (owner asked for my opinion), from the March real-broadcast data:
  - *music share 50 %:* the eleven 5-minute windows of the two DEV captures have transform shares (sorted) 0.29,
    0.29, 0.41, 0.49, then 0.73, 0.83, 0.87, 0.89, 0.98, 1.00, 1.00: **no window lies between 0.49 and 0.73**, and
    50 % sits in that gap near its low edge (the 0.49 window is a 34-group partial one). Any cut in the gap gives
    the same labels; I would still keep the proposed 50 % rather than tune on eleven windows. (The March
    Korean-receiver dumps agree: every full minute is 0 % or 100 %.)
  - *family share 60 %:* HQ share of transform words runs 0.00, 0.00, 0.73, 0.47, 0.65, 0.39 over the six music
    windows of the 3205 kHz capture. 0.60 (or 0.55) separates the two HQ-heavy windows from the mixed one; a cut of
    0.50 would turn the 0.53-TCX window into a TCX-heavy one. A tiny sample, so I would not move it.
  - *2,000 words:* a full 300 s window holds up to 15,000 words, so this is about 13 % reception; it only keeps the
    label from resting on a handful of words. It does not make a window useful. Reception is reported per window anyway.
  - **The real risk is the HQ-heavy requirement, not the thresholds.** In the 27 min 3205 kHz capture the two
    HQ-heavy windows (0.73 and 0.65) are **separate single windows** (a mixed and a speech window sit between
    them), so the ≥ 2-same-label rule yields **one TCX-heavy programme and zero HQ-heavy programmes** there. HQ-heavy
    music does air; stretches of ≥ 10 min may be rare. The sample is one capture, so I will not tune the rule on it.
    **If an HQ-heavy programme has not appeared after the planned nights, the protocol's condition 5 is not met and
    the answer is more nights, not a lower threshold** — an openly numbered protocol amendment would be the owner's
    call, never a quiet change to 60 %.

## 4. The committer bound as a by-product (optional)

Only if the owner wants the option of turning the TCX20 role-1 committer on by default. Bar: 0 wrong in ≥ 300 commits
**and** 0 accepts in ≥ 300 truth-deleted pools, **per capture and per frequency** (protocol §5). Order of magnitude,
assumptions explicit (to be recomputed after night 1): commits ≈ 0.41 × keyed TCX-bearing role-1 groups (the
protocol's deployable operating point); keyed groups ≈ airtime × 0.45 (merged complete) × 0.9 (keyed given received,
Dec 4) × 50 groups/min. That gives **≈ 37 min of TCX-heavy music on air per session** for 300 commits if every keyed
group carries TCX in role 1, so plan **≥ 60 min** of TCX-heavy airtime per session. If a night falls short, the
committer simply stays off (it ships off regardless); that is not an M1 failure.

**Recommendation (owner asked for an opinion): do not pursue the bound as part of M1.** The committer ships off,
so M1's condition 4 needs no bound, and the bar is expensive: ≥ 60 min of TCX-heavy airtime *per frequency and per
capture*, i.e. about twice that over two bands, on top of whatever HQ-heavy airtime the HQ requirement already
needs, and a TCX-heavy hour is not guaranteed on any night. Cost without a shipped feature. The counts
(commits, wrong commits, truth-deleted accepts) are computed as a **by-product** and reported as they fall out; if
the owner ever wants the committer on by default, that is a dedicated later capture with the airtime planned for it.

## 5. Must be built and frozen BEFORE the capture is analysed (revision 2: recording may start earlier, §9)

| piece | status | note |
|---|---|---|
| two-receiver merge in the scheduled path | in progress this session (`scripts/group_store.py`) | M1's gap rule assumes it |
| soft-combining decision | in progress (`examples/dec05/soft-combining/`, +10 % kill) | decides whether cells must be recorded/shipped |
| **causal replay at a stated playout deadline** | **not built** | M1 is a *live* receiver at 3–5 s: the replay must key with `prev_unit` only (live-map: same accepted set on JL1EDU, 1 byte of ks[14] differs), stop at deadline D, count late groups as concealed. **D = 4 s, measured from the arrival of the group's last (phase-2) data unit at the first-arriving receiver** (arrival = recording clock of the unit's last frame + Dream's emission delay of about 0.4–0.8 s, from the packet timing). It is NOT measured from the group's air time T(c): phase 2 cannot arrive before about T(c)+4.2–5.0 s (live-map README), so a 4 s limit from T(c) would conceal every group. Any later data (a second receiver, a late key) is used only if it arrives within D of that moment |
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

## 7. Owner replies (2026-12-05) and what the plan does with them

| # | question | owner's reply | outcome in this plan |
|---|---|---|---|
| 1 | M1 sign-off | confirmed | recorded (header) |
| 2 | bands, nights | "depends on shortwave propagation, so if we can get better results from monitoring both of them at night, do it" | **both 6140 and 3205 kHz, at night** (§2); scout first; whole pre-fixed blocks; at least two nights, more if the HQ-heavy requirement is not met (§3) |
| 3 | sites | "up to you to explore ... if you can find any online SDRs that work better, go for it" | JL1EDU + Edogawa stay the baseline; a public-listing survey is under way (results go to a short note, no connection to any new server before the owner's yes on the specific host) |
| 4 | selection thresholds | "what's your opinion?" | **keep 50 % / 60 % / 2,000 / 10 min**, with the programme rule made executable (§3). The risk is HQ-heavy supply, not the cuts |
| 5 | committer bound | "what's your opinion?" | **drop it as an M1 requirement**; counts as a by-product (§4) |
| 6 | listening session | "wdym? what's your idea?" | §8 |
| 7 | recording start, container | "you should monitor the container ... what's your idea?" | §9 |

## 8. Listening session (what condition 2 and 3 ask the owner to do)

The frozen protocol (§2, §6) turns "never worse" and "gaps measured" into a **blind listening check**: the shipped
policy is compared by ear with conceal-only and with estimator-alone on real broadcast music, per programme. Someone has
to listen; the repo cannot do it. My proposal is that **the owner listens**, as in the November re-listen
(`examples/dec05/music/listen/RELISTEN.md`), but in a lighter form:

- **Material.** ≥ 20 excerpts of ~8–10 s, chosen by a frozen rule (not by ear) from the selected music programmes,
  at least a few per programme, concentrated on gap stretches where the arms differ. Played from the shipped
  receiver's replay, so what is heard is what a listener would hear live.
- **Format: pairs, not rankings.** Each trial plays two clips in random order; the answer is *first better /
  second better / can't tell*. Every excerpt appears twice: shipped vs conceal-only, shipped vs estimator-alone.
- **Validity trials inside the same session (protocol §2).** Reference vs floor anchor (reference must win), shipped vs
  floor (floor must lose), reference vs shipped (reference should not lose), and identical-clip pairs (must be
  "can't tell"). If the floor is not rejected or the reference not preferred, the session is discarded as too
  coarse, exactly as written.
- **Size.** 40 test trials + about 20 validity and identical trials = about 60 trials × about 25 s = about
  25 min, in **two sittings** (fresh ears). The order is shuffled across programmes; the key is a file the owner
  does not open until the answers are saved.
- **Pass (protocol, unchanged text; aggregation decided by the owner 2026-12-05):** the shipped policy fails only
  if the listener **prefers an alternative**; a tie passes. The protocol did not say how many excerpts per
  programme that is. **Rule (agreed): a programme fails if the alternative is preferred in more excerpts than the
  shipped policy is, ties ignored, and every single preference for an alternative is listed by name so it can be
  inspected.** The stricter "any preference fails" reading was considered and not adopted.
- **Not in the repo:** the WAV clips and the answer sheet never enter the repository; they are sent to the owner
  as files, and only the answers (a small CSV) are committed.

This is separate from the earlier **gap-only estimator-vs-conceal listen on real content**, a development check, not
registered, which was run on 2026-12-05 (it used the RELISTEN ranking format, rank all five clips, ties marked, while the
registered session uses pairs): conceal above the estimator in 4 of 4, so the estimator is retired as an M1 gap fill
(`examples/dec05/music/listen/GAPONLY-RESULTS.md`, protocol section 4).

## 9. Starting and monitoring a recording

What earlier sessions teach (`docs/handoff-2026-12-04.md`, `docs/handoff-2026-12-01.md`): the container restarted
after 10–25 idle minutes with no background task; scheduled check-ins alone did not stop it; none occurred once a
`run_in_background` watcher was kept running; a watcher's search patterns must live inside its script file.

- **Watcher.** One `run_in_background` script (to be written and committed first, `examples/dec05/m1-capture/watch.sh`)
  loops every 5 min and appends a status line: cells recorded per site and band, newest receipt age, free disk. It **exits, and so wakes me,** on: a site or band silent for more than
  two grid periods, free disk under 10 GB, or all loops finished. Its search patterns live in the script, not on its
  command line. A `send_later` check-in every 2 h is the fallback.
- **Health checks only while recording.** File sizes and receipts only. **No mode-mix or decoding of a registered
  block before the analysis pieces of §5 are committed**, so nothing is tuned on the capture. Recording itself may
  begin before those pieces are built, which costs no frozen decision, but the two that must be frozen first
  by commit are the programme rule (§3) and the playout deadline D.
- **Grid loops** as in §2 (1,200 s cells, one dropped connection costs one cell).
- **Packing.** The disk allows two blocks. Packing a night to a `data-*` branch needs the owner's go-ahead; I will
  ask once, naming the branch and the size, **at the start of the night**, so the capture never waits on me.
- **Start.** Not before the owner signs off revision 2 (§10). The container clock at the time of this note is 17:54 UTC
  (02:54 KST), a little over four hours before Korean sunrise; a registered block starting tonight would be a partial
  night. My preference is the first full Korean night after sign-off, with the scout at the beginning of it.

## 10. Owner decisions: status

1. Sign-off on revision 2: **given** (2026-12-05).
2. The §8 aggregation rule: **agreed as suggested** (2026-12-05).
3. Scout 3205 and 6140 kHz from JL1EDU and Edogawa, about 1 h of connection in total: **yes** (2026-12-05). Scout
   plan: `examples/dec05/m1-capture/SCOUT.md`.
4. Still needed later, per host: the yes to any new receiver from the survey.
5. Still needed at the start of each night: the go-ahead to pack to a named data branch.
6. Decision list of 2026-12-06 (`M1-owner-decisions-2026-12-06.md`): **"All recommended"** (2026-12-06). Eight numbered
   amendments to this plan and the protocol (A-1 to A-8, A-4 changes section 8 of this plan) are in
   [`M1-amendments-2026-12-06.md`](M1-amendments-2026-12-06.md); no other sentence of this plan changes. The go-aheads
   named there (scout rounds 3 and 4, then the first registered block placed by the frozen rule) were part of that answer.
   Still needed at the start of each night: the go-ahead to pack to a named data branch.
