# Next session for six local host proposals, 2026-12-14 UTC

The [owner accepted step 7](owner-decisions-step7-2026-12-14.md) at `b9e2aaa`.
Commit `665dd4b` records that decision. The owner subsequently authorised the
documentation update, merge into `main` and push of step 7 to this project.
The [adapter checks](upstream-adapter-checks.md) give the exact host revisions,
licences and independent results. This brief replaces the
[step 7 prompt](next-session-adapters-2026-12-14.md).

## Prompt to paste

```text
Continue skgsara/kcbs-drm on the branch assigned by your environment.
Coordinate step 8 of the upstream plan. Draft one short proposal for each
of the six hosts in this repository only. Use fresh agents for independent
review where available. Pass the following rules to everyone before any
command. Do not contact anyone, open issues or pull requests, connect to
receivers, merge, push, sign off or publish anything.

Reading limits

- Filter every command's combined standard output and errors through
  grep -vE 'kcbsdrm/(reference|keys)/' before display. Preserve exit statuses
  with Bash PIPESTATUS[0] or an equivalent wrapper. Remove personal data,
  credentials and private process arguments. Never open, list, hash or search
  any part of contrib/kcbsdrm. Never open /home/user/quarantine. Always run
  sed '135d' on docs/upstream-prep-plan-draft-2026-12-11.md before filtering.
  Never display line 135 of that file.
- Never inspect scripts/, core/ code, example code, research prototypes,
  KoryoFront material, PWxDev decoder code or data headers, codec source,
  KCBS-specific host code or existing Dream patches. This includes online
  copies. Never read these nine clean-room scripts or their tests anywhere:
  salvage_msc_packets.py, tail_fill_audit.py, kcbs_decode_fast.py,
  parse_text_records.py, native_text_records.py, recover_carousel_keys.py,
  render_supported_nonidle.py, drm_row_alignment.py and drm_diversity.py.
  No oracle is needed. Never call an oracle or read blackbox.sh's stderr.txt.
- Use git grep only on explicitly permitted paths with excludes for prohibited
  files and their tests. No repository-wide searches or recursive scripts/
  searches. Never list a whole commit touching contrib/. Never list or restore
  data-dec05-reflabel. Never use git ls-tree -r or git archive on a data branch.
  Fetch only a named branch if needed, such as git fetch --no-tags origin main.
- Use the pinned local evidence. No new host source or linked decoder is needed.
  If lineage, terms or specifications conflict, pause that host, report the
  conflict to the owner and continue independent work on the others.
- Use a redacted ps aux check before analysis, builds and tests. Pause while
  a recorder runs (A7). Ask the owner if uncertain. Keep generated files
  in a fresh /tmp directory. Set PYTHONDONTWRITEBYTECODE=1 and always use
  python3 -I -B. Set TMPDIR and VEC_TMP under that directory for builds.

Project goal

Decode North Korea's KCBS-2 Digital Radio Mondiale (DRM) shortwave broadcast
from raw in-phase and quadrature (I/Q) samples alone. Aim for good Enhanced
Voice Services (EVS) audio for speech in algebraic code-excited linear
prediction (ACELP) frames and music in 20 ms transform coded excitation
(TCX20) and high quality (HQ) frames. Contribute the decoder to the six hosts.
Milestone M1 was not met on the registered capture. The conceal-only half of
condition 2 was not measured. The music path waits for M1. Codec-free and
key-free work proceeds under D1b (iii) and D7. Leave the D1b (i) amendments,
D4 block-3 cells and new captures alone.

Roadmap

1. OnAir and UberSDR desk study complete.
2. Layer 1 (L1) specification and vectors confirmed at 4339b80, with interface
   clarifications at fc16e11.
3. Clean-room C99 libkcbs-core merged at eaf1daf.
4. Layer 2 (L2) specification and vectors merged at d639b0f.
5. Optional libkcbs-keys merged at 9484ed6.
6. Receiver, entry points and local MIT wrapper merged at 3bb0208.
   kcbsd reads dumps and KCBX. The receiver has no demodulator or audio output.
7. The owner accepted six independently checked local drafts at b9e2aaa.
   Acceptance and status updates are in 665dd4b. No full host ran.
8. This session writes short local proposals for owner review. D8 requires
   separate later approval for every individual contact, even after review.

Read first and check the checkout

- Read docs/owner-decisions-step7-2026-12-14.md, docs/upstream-adapter-checks.md,
  docs/owner-decisions-step6-2026-12-14.md, decisions D6 to D8 in
  docs/owner-decisions-2026-12-11.md and the confirmed defaults in
  docs/owner-decisions-2026-12-13.md and docs/owner-decisions-l2-2026-12-13.md.
- Read the work plan above with line 135 deleted, docs/roadmap.md under
  "Upstream contribution", docs/next-session-upstream-prep-2026-12-11.md under
  "Do not change" and "Fresh container", and docs/next-session-readability-2026-12-11.md
  under "Writing". Use docs/glossary.md for terms. The studies
  docs/upstream-hosts-2026-12-05.md and docs/upstream-onair-2026-12-11.md
  are recommendations. Later decisions and confirmed specifications govern.
- Read upstream/README.md and the README.md, PROVENANCE.md and
  PARITY-PROVENANCE.md of each host in upstream/adapters/. Check claims
  against upstream/kcbsd/README.md and its PARITY-PROVENANCE.md, and
  upstream/spec/{README,L1-FORMAT,KCBS-ABI,KCBX,KCBSD-CLI,STATUS-JSON,KCBS-RECEIVER}.md
  as needed. Use upstream/vectors/README.md for case definitions.
- Check the assigned branch, local edits and ancestry. If the checkout
  predates the step 7 handoff, bring the assigned branch up to date from
  main by fast-forward only, preserving edits. Check the following from the
  root with the output filter above. Stop and ask before changing a baseline.

  git merge-base --is-ancestor 665dd4b HEAD
  git diff --exit-code --quiet d639b0f HEAD -- upstream/spec upstream/vectors
  git diff --exit-code --quiet eaf1daf HEAD -- upstream/libkcbs-core
  git diff --exit-code --quiet 9484ed6 HEAD -- upstream/libkcbs-keys
  git diff --exit-code --quiet 3bb0208 HEAD -- upstream/kcbsd upstream/evs-plugin
  git diff --exit-code --quiet 665dd4b HEAD -- upstream/adapters
  git diff --exit-code --quiet HEAD -- upstream/spec upstream/vectors upstream/libkcbs-core upstream/libkcbs-keys upstream/kcbsd upstream/evs-plugin upstream/adapters

Write the six proposals

Use one local Markdown draft per host. A suggested location is
docs/proposals/<host>.md. Write for each maintainer in plain language.
Explain the current behaviour, the smallest useful change, its integration
point, default behaviour, evidence, limitations and one concrete question.
Keep internal notes, licence evidence, revision pins and review findings
separate from the proposed message. Do not send it. Keep the first change
codec-free and key-free. Preserve normal DRM behaviour.

Use the full commits and licence evidence in docs/upstream-adapter-checks.md.
Keep the approved order, with OpenWebRX+ and OnAir at equal priority.

- KiwiSDR (jks-prv/KiwiSDR develop). Recognition and a simulated panel
  notice only. GPL-2.0-or-later covers the fresh draft. Terms for DRM.cpp
  and DRM.js remain unresolved. Keep station data and export separate.
- DecDRM (CasualArclamp/DecDRM main, GPL-2.0-or-later). Raw event before
  packet filtering and opt-in export. Preserve packet bytes and sequence
  provenance. No key solver, model or audio.
- Dream (Drm-tools/dream main, GPL-2.0-or-later). Generic default-off
  export for unsupported packet streams. Preserve raw application bytes.
  No existing patches, live Dream build or external sharing of the hook.
  See the December 5 study, "Order of work", item 0.
- OpenWebRX+ (luarvique/openwebrx, AGPL-3.0-only). Separate external
  process mode with 48 kHz stereo and a Unix status socket. Test results
  cover a real negative probe and a simulated positive process.
- OnAir (adswill/OnAir-SDR, GPL-3.0-or-later with section 7(b) attribution).
  Raw domain 1, recognition and opt-in logical frame export at the screened
  pin. Callback order alone is unreliable. Respect the issue 898 lineage
  warning. Do not follow links to decoder code. Any future source review
  needs the prior filename-only screening. Future external pull request
  commits require the submitter's Developer Certificate of Origin 1.1
  sign-off. Never sign for the owner. No keys, text decoding or audio.
- Original OpenWebRX (jketterl/openwebrx develop, AGPL-3.0-only). Separate
  port. Stereo process output precedes the host's mono conversion. The
  optional status socket is omitted. No real sample conversion was tested.

Evidence limits and review

- Recognition follows L1-FORMAT.md section 4.2. The identifier and label
  are metadata. D12 matches 123456 and D02 rejects A00002 in domain 0.
  Preserve the original 728-byte main service channel records. Never claim
  a reliable clock or frame count without evidence. Both OpenWebRX modes
  reject the real demod: no build. Ordinary DRM still selects Dream.
- Use the per-host verdicts. Distinguish simulations, actual interfaces
  and file replay. Report service identifiers where known, text checksums
  not run and zero frames sent to an audio decoder. No audio quality claim.
  The seven separate development replays passed. The six pooled dumps
  yielded 902 groups, 865 complete. Keys-off replay cannot classify idle
  groups. Keep development data out of the proposals.
- The optional key layer waits for maintainer agreement. The MIT EVS wrapper
  stays local. Never include 3GPP decoder material, FDK-AAC, binaries, models,
  recordings or raw audio. No live tests, new receiver work, SDRangel or
  UberSDR proposals. Preserve dated records, registered wording, frozen and
  hash-pinned files and all existing code. Apply D2 and both verbatim RR1
  sentences wherever the role-1 fill policy is described. Never call it supported.
- Mark drafts WIP (unreviewed) until a fresh verifier checks each against
  the pinned sources, test limits, licences, writing rules and links. Record
  reads, checks, findings, fixes, verdicts and an Accidental exposures section.
  Use docs/upstream-adapter-checks.md under "Local checks" if repeating tests.
  Resolve mismatches by case identifier, expected and actual result.
- Update docs/README.md and upstream/README.md with actual status. Check
  for artifacts and caches. Commit only explicit paths on the assigned
  branch. Never use git add -A. Report the commit, six draft paths, verdicts
  and unresolved decisions. Stop for owner review. No outreach, issue,
  pull request, merge, push or release without fresh approval.
```
