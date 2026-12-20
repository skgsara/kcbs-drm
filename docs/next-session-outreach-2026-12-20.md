# Next session for maintainer outreach, 2026-12-20 UTC

The [owner confirmed offline Dream demodulation](owner-decisions-dream-2026-12-20.md) at `021ee37` (confirmation commit
`c8bf23f`, merged into `main` at `df7ad90`). Earlier, the [owner accepted the six local proposals](owner-decisions-step8-2026-12-14.md)
at `41af022` (recorded at `3a41717`). All six proposals remain unsent under decision D8 in
[owner-decisions-2026-12-11.md](owner-decisions-2026-12-11.md). This brief records the owner's 2026-12-20 Coordinated
Universal Time (UTC) decisions on follow-up items 2, 3, and 4 and gives the prompt for the next Antigravity session.

## Owner decisions recorded on 2026-12-20 UTC

- Item 2 (OpenWebRX+ indicator polarity): keep frozen [`STATUS-JSON.md`](../upstream/spec/STATUS-JSON.md),
  `kcbs-receiver`, and [`upstream/adapters/openwebrx-plus/kcbs.py`](../upstream/adapters/openwebrx-plus/kcbs.py)
  unchanged for now. When reaching OpenWebRX+ (fourth in order) or preparing an OpenWebRX+ pull request, check pinned
  `luarvique/openwebrx` `csdr/chain/drm.py` and match its indicator remap inside `kcbs.py` only.
- Item 3 (`kcbs-dream` limits): accept the documented intra-epoch `seq` counting without an independent orthogonal
  frequency-division multiplexing (OFDM) frame clock check. Do not set flag bit 2, because that disables rule B. Revisit
  an independent OFDM frame clock counter only if a real capture shows a silent intra-epoch skip. Keep the
  `KCBS_ENABLE_KEYS=1` plus `KCBS_ENABLE_DEMOD=1` build guard in [`upstream/kcbsd/Makefile`](../upstream/kcbsd/Makefile).
  Live layer 1 to layer 2 locally remains available by piping `kcbs-receiver --kcbx-out unix:...` into
  `kcbsd --kcbx unix:... --model ...`.
- Item 4 (outreach order and milestone M1): start maintainer contacts one by one under decision D8 before building
  additional local offline host integrations. Follow the order and open gates in
  [`upstream-proposal-checks.md`](upstream-proposal-checks.md): KiwiSDR first, then DecDRM, then Dream, then
  OpenWebRX+ and OnAir, then original OpenWebRX. Defer the [milestone M1](M1-registered-report-2026-12-11.md) follow-up
  (the two D1b (i) amendments, D4 block-3 cells, fresh registered capture, and listening session) to its own dedicated
  session after launching the first wave of layer 1 contacts.

## Prompt to paste

```text
Continue skgsara/kcbs-drm in Antigravity, starting from main. Verify that
df7ad90be35a6a3d6e434970529950087d4252f8 is an ancestor of HEAD and that all
frozen trees are clean. If you make repository edits, work on the branch
assigned by your environment.

Objective

Run maintainer outreach one host at a time under decision D8 before doing any
additional local offline host integration. Start with KiwiSDR
(docs/proposals/kiwisdr.md), then DecDRM (docs/proposals/decdrm.md), following
the order and open gates in docs/upstream-proposal-checks.md.

Hard D8 gate and scope

- Never open an external issue, pull request, discussion, comment, email, or
  fork without explicit owner approval of that specific host, target channel
  or URL, and final message text in this session.
- Keep initial outreach codec-free and key-free (D1b (iii), D7). Never offer
  or attach upstream/evs-plugin/, 3rd Generation Partnership Project (3GPP)
  Enhanced Voice Services (EVS) code, Fraunhofer FDK-AAC code, keys, models,
  binaries, recordings, or raw audio.
- Leave milestone M1 follow-up (the two D1b (i) amendments, D4 block-3 cells,
  fresh registered capture, and listening session) untouched unless the owner
  asks.

Per-host gates

- KiwiSDR (jks-prv/KiwiSDR): leave DRM.cpp and DRM.js untouched until licence
  terms are clear. Keep station data and export separate. Stick to the
  signalling notice scope in docs/proposals/kiwisdr.md.
- DecDRM (CasualArclamp/DecDRM): stick to the opt-in raw frame event scope in
  docs/proposals/decdrm.md (raw application bytes, damaged-packet KCBX export,
  off by default).
- Dream (Drm-tools/dream): before sharing any Dream hook externally, complete
  item 0 of docs/upstream-hosts-2026-12-05.md (mark and exclude tracked 3GPP
  files, write a fresh hook, use explicit settings, create no files by
  default, preserve licence headers and line endings, and check diagnostic
  formatting).
- OpenWebRX+ (luarvique/openwebrx): before any pull request, check pinned
  csdr/chain/drm.py indicator polarity and remap status inside kcbs.py only.
  Keep STATUS-JSON.md and kcbs-receiver unchanged.
- OnAir (adswill/OnAir-SDR): never follow issue 898's external decoder link.
  Repeat filenames-only screening before any source review. Keep
  GPL-3.0-or-later section 7(b) attribution. The submitter must personally
  sign off future pull request commits under Developer Certificate of Origin
  (DCO) 1.1.
- Original OpenWebRX (jketterl/openwebrx): last in order, AGPL-3.0-only, no
  status socket.

Reading limits and standing rules

- Filter every command's combined standard output and errors through
  grep -vE 'kcbsdrm/(reference|keys)/' while preserving the exit status
  (PIPESTATUS[0]). Never open, list, hash, or grep contrib/kcbsdrm/ or
  /home/user/quarantine. Always run sed '135d' on
  docs/upstream-prep-plan-draft-2026-12-11.md before filtering; never display
  line 135.
- Never read these nine clean-room scripts or their tests:
  salvage_msc_packets.py, tail_fill_audit.py, kcbs_decode_fast.py,
  parse_text_records.py, native_text_records.py, recover_carousel_keys.py,
  render_supported_nonidle.py, drm_row_alignment.py, drm_diversity.py. Never
  read scripts/, core/ code, KoryoFront material, PWxDev decoder code or data
  headers, codec source, or blackbox.sh's stderr.txt.
- Never run a plain git fetch origin (fetch a named branch with --no-tags
  only). Never run git ls-tree -r or git archive on a data branch. Never list
  or restore data-dec05-reflabel. Never run whole-commit listings on commits
  touching contrib/.
- Keep frozen trees (upstream/spec, upstream/vectors, upstream/libkcbs-core,
  upstream/libkcbs-keys, upstream/kcbsd, upstream/kcbs-dream,
  upstream/evs-plugin, upstream/adapters, docs/proposals, models/, recordings/,
  dumps/), dated records, and registered fixed wording (D2, both RR1 sentences
  if role-1 fill is mentioned; never call role-1 fill "supported") untouched
  unless the owner approves.
- Pause builds and heavy tests while a recorder runs (A7, redacted ps aux).
  Use PYTHONDONTWRITEBYTECODE=1 python3 -I -B. Never leak private personal
  details or secrets, and do not copy external git author names or email
  addresses into this repository. Commit by explicit path (never git add -A).
  No merge, push, or release without owner approval.

Session workflow

1. Run preflight checks: verify branch, ancestry of df7ad90, and clean frozen
   trees.
2. Read docs/next-session-outreach-2026-12-20.md,
   docs/upstream-proposal-checks.md, docs/owner-decisions-step8-2026-12-14.md,
   docs/owner-decisions-dream-2026-12-20.md, and docs/proposals/kiwisdr.md.
3. Check jks-prv/KiwiSDR's current public status read-only via gh (without
   following untrusted decoder links) to confirm the right outreach channel and
   verify that no recent upstream change invalidates docs/proposals/kiwisdr.md.
4. Present the exact channel or URL, title, and message body to the owner and
   wait for explicit D8 approval before posting.
5. Log any approved outreach in a new file under docs/ without editing frozen
   proposal drafts or dated records, then stop and ask before proceeding to
   CasualArclamp/DecDRM.
```
