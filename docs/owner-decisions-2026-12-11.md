# Owner decisions, 2026-12-11

Decisions the owner made on 2026-12-11, recorded with the owner's words. Each entry says what it changes. The M1
Registered Report ([`M1-registered-report-2026-12-11.md`](M1-registered-report-2026-12-11.md), section 10) gives the
options behind each M1 decision.

## 1. Licence of the shared decoder (M1 report D6)

- **Decided:** new shared code `libkcbs-core`, `libkcbs-keys` and `kcbsd` under **GPL-2.0-or-later**; the EVS plug-in
  wrapper (the one file that links against the user-built 3GPP EVS decoder) and the KCBX wire-format header and spec
  under **MIT**; the existing research code in this repository stays **GPL-3.0-only** for now.
- **Owner's words:** "yes, I agree with you" and "I agree with your recommandation" (answering the recommendation
  above).
- **Why (from the recommendation):** every upstream host on the list accepts GPL-2.0-or-later code (Dream GPL-2+,
  KiwiSDR's embedded Dream GPL-2+, DecDRM GPL-2+, SDRangel GPL-3+, OpenWebRX+ AGPL-3 glue with the decoder behind a
  pipe), and it keeps improvements to the decoder open; MIT at the two boundaries avoids a GPL linking exception for
  EVS and lets any program interoperate with KCBX.
- **What it does not change:** code from KoryoFront (no licence) and martynw (`contrib/kcbsdrm`, GPL-3.0) is not
  relicensed and stays out of the new core (two-person clean room); EVS and FDK-AAC are never distributed; licences of
  model weights and training data are separate decisions. Not legal advice.
- **Group text-key solver (decided later the same day, item 4):** `scripts/group_text_keys.py` is also offered under
  GPL-2.0-or-later through a separate notice file; the file is frozen and hash-pinned and is not edited.

## 2. PWxDev/kcbs2-drm-player crediting this project

- **Owner's words (relevant part):** "I'm fine with their credit of our project".
- **Effect:** no action on their attribution. Their numbers on our registered blocks are still not independent
  confirmations (their acknowledgments list those blocks and our masks among the work they build on, and they report a
  regression run on blocks 1 and 2), and no agent on our side reads their
  `core/*.cpp` or embedded data headers (clean room).

## 3. Upstream care with EVS and FDK-AAC

- **Owner's words:** "it's their project, we want to make our contribution to upstream so we will have to be careful
  with upstream policy and 3gpp evs, fdk-aac license".
- **Effect:** confirms the desk study's rule: no EVS source or binary in anything we distribute or propose upstream
  (users build EVS themselves through the MIT plug-in wrapper), and no FDK-AAC (not needed for KCBS).

## 4. The M1 report decisions, the solver licence grant and the PWxDev note

- **Asked:** whether to take the recommendations on (1) a GPL-2.0-or-later grant on `scripts/group_text_keys.py`
  through a separate notice file, (2) committing the review note on PWxDev/kcbs2-drm-player, and (3) the M1 report
  sign-off and decisions D1 to D5, D7 and D8.
- **Owner's words:** "I'll take your recommandations".
- **Decided, M1 report (section 10):**
  - D1a (a): **M1 is recorded as not met on this capture.** Conditions 1, 3, 5 and 6 met, condition 4 met vacuously
    (committer off); condition 2 NOT_MEASURED: estimator-alone half PASS in 6 of 6 programmes, 20 of 20 excerpts
    (single listener, aware of the hypotheses; not a blind test), conceal-only half not tested. The owner reads the
    condition-3 numbers as met (ANALYSIS-SPEC 4.9 item 7).
  - D1b (i) for the music path: a prospective numbered amendment that turns role-1 fill and solved role-2/3 slots off
    inside music, with a live-computable music definition, plus the second amendment it needs (protocol section 2 and
    LISTEN-SESSION-SPEC 6.8, 11.6 and OQ9), both frozen before a fresh registered capture. Drafted later; capture and
    listening blocks are approved separately. D1b (iii) now: the codec-free and key-free upstream preparation goes
    ahead, since by the roadmap only the music path waits for M1.
  - D2 (a): the role-1 fill row of protocol section 1 stays unchanged for this registration; both RR1 sentences are
    printed wherever the policy is documented and role-1 fill is never called "supported". Any change goes through a
    new numbered amendment and a fresh registered audit.
  - D3 (a): the VALID session stands, with the break of at most 63 s between sittings recorded as a deviation and no
    replication claimed.
  - D4 (a): if the two open block-3 cells still exist on the recording machine, stage them with their raw receipt
    bytes and push them as one fast-forward commit to `data-dec08-m1-block3`. The push needs the owner's go-ahead
    naming the branch and size. This container does not hold the files.
  - D5: the label of report section 8.1, as it stood in revision 2 (commit `bf54d44`), is signed off; condition 6 is
    met on that acceptance. After the acceptance, verifier findings led revision 3 to change the label in five places,
    none stronger and no figure new to the report (report section 8.1, notes): the airtime-share sentence, the music
    sentence (population, programme sums, integer pairs), a new sentence on the other label classes, the key-failure
    sentence (M8 >= 5.0 scope, M8LO failures) and the role-0 sentence ("exploratory"). The owner confirmed the
    revised text later the same day (item 5).
  - D7: the first upstream contributions are codec-free and key-free; the key layer is offered as a separate build
    switch only after a maintainer agrees; no EVS code upstream.
  - D8: no maintainer contact until `libkcbs-core` and `kcbsd` exist and are tested in this repository and a short
    proposal per host is drafted; then each contact is approved by the owner one by one.
- **Decided, licence:** `scripts/group_text_keys.py` is licensed `GPL-3.0-only OR GPL-2.0-or-later`, through the sidecar
  notice `scripts/group_text_keys.py.license` and `LICENSES/GPL-2.0-or-later.txt`. The file itself (sha256
  `104c5013...`) is not edited. The grant does not cover the key models or any other file.
- **Decided, review note:** the review of PWxDev/kcbs2-drm-player is committed as
  [`review-pwxdev-kcbs2-drm-player-2026-12-11.md`](review-pwxdev-kcbs2-drm-player-2026-12-11.md), in a neutral tone.
- **What these decisions do not change:** no registered number, frozen text or policy row. The two D1b (i) amendments,
  any new capture, any data-branch push and any upstream contact each need their own approval.

## 5. The revised label confirmed, a readability pass before upstream preparation, and the merge

- **Asked:** whether the owner confirms the revised label text of report section 8.1 (revision 3), and the plan for
  closing this session.
- **Owner's words:** on the plan, "I would like you to wrap up after the re-check and confirmation, before the
  upstream preparation, I would like to start a separate session to solely focus on improve the readability of all
  aspects of this project to human"; on the label, "yes, I confirm the label, go ahead and merge".
- **Decided, label (D5):** the revised label now in report section 8.1 is confirmed. Condition 6 is met on that text.
- **Decided, order of work:** the next session is a readability pass over the documentation and the code; upstream
  preparation (D1b (iii), D7) starts after it. The readability session's limits (no change to any result or to a frozen
  or hash-pinned file; dated records get at most a short dated status line) are set in the brief,
  [`next-session-readability-2026-12-11.md`](next-session-readability-2026-12-11.md).
- **Decided, merge:** the working branch of this session is merged into `main` as a merge commit, without a pull
  request.
- **What this does not change:** no registered number, frozen text or policy row; the approvals still needed under
  item 4 (the D1b (i) amendments, captures, data-branch pushes, upstream contact) are unchanged.
