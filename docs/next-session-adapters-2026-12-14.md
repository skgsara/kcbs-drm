# Next session for KCBS-2 host adapters, 2026-12-14 UTC

The [owner confirmed step 6](owner-decisions-step6-2026-12-14.md). The merge into `main` is
`3bb02088583f38f4b5078c15078348769669e24f`. See the [receiver audit](../upstream/kcbsd/PARITY-PROVENANCE.md)
and [plug-in audit](../upstream/evs-plugin/PARITY-PROVENANCE.md). This brief replaces the
[step 6 prompt](next-session-kcbsd-2026-12-13.md). No host adapter has been approved or written yet.

## Prompt to paste

```text
Continue skgsara/kcbs-drm on the branch assigned by your environment. Coordinate step 7 of the upstream
plan. Use fresh agents where the tool supports them. Apply the reading limits below before running any
command. This is a local development session. Do not contact maintainers or connect to live receivers.

Project goal

Decode North Korea's KCBS-2 Digital Radio Mondiale (DRM) shortwave broadcast from raw in-phase and
quadrature (I/Q) samples alone. The broadcast uses Enhanced Voice Services (EVS). Aim for good audio
for speech in algebraic code-excited linear prediction (ACELP) frames and music in 20 ms transform
coded excitation (TCX20) and high quality (HQ) frames. Contribute the decoder to Dream, DecDRM,
OpenWebRX, OpenWebRX+, KiwiSDR and OnAir. See docs/glossary.md for terms.
The music path waits for milestone M1. The registered capture
did not meet M1 because the conceal-only half of condition 2 was not measured. Codec-free and key-free
work proceeds under D1b (iii) and D7. Leave the two D1b (i) amendments, D4 block-3 cells and new
captures alone unless the owner separately requests them.

Reading limits for everyone, including reviewers

- Filter all command output, including errors, through grep -vE 'kcbsdrm/(reference|keys)/' before display.
  Never open, list, hash or search any part of contrib/kcbsdrm, including its sealed folders. Never open
  /home/user/quarantine. Never print line 135 of docs/upstream-prep-plan-draft-2026-12-11.md.
  Use sed '135d' on that document before filtering. Keep personal information and secrets out of output.
- Never read the nine clean-room scripts or their tests, including online copies. They are
  salvage_msc_packets.py, tail_fill_audit.py, kcbs_decode_fast.py, parse_text_records.py,
  native_text_records.py, recover_carousel_keys.py, render_supported_nonidle.py, drm_row_alignment.py
  and drm_diversity.py. Do not inspect scripts/, core/ code, example code, research prototypes,
  KoryoFront material, PWxDev decoder code or data headers, or codec source. No oracle is needed.
  Never call an oracle directly or read stderr.txt written by upstream/vectors/blackbox.sh.
- Use git grep on explicitly permitted paths with excludes for prohibited files and their tests. Never search the entire
  repository or scripts/ recursively. Never list a whole commit touching contrib/. Never list or restore
  data-dec05-reflabel. Never use git ls-tree -r or git archive on a data branch. Fetch only a named
  branch if needed, for example git fetch --no-tags origin main.
- Adapter authors may inspect a host's licence, documentation and generic interfaces for the selected
  revision. Exclude all KCBS-specific host code, including DecDRM's kcbs.rs, and any third-party codec
  code. Do not copy code from other decoders, research code or existing Dream patches. Record the exact
  source, commit, permitted paths and purpose of each read. If lineage is unclear, pause that host and
  ask the owner. Keep host code out of the shared libraries, formats and MIT wrapper.

Read first

1. docs/next-session-adapters-2026-12-14.md, docs/owner-decisions-step6-2026-12-14.md and the D6 to D8
   decisions in docs/owner-decisions-2026-12-11.md. See docs/owner-decisions-2026-12-13.md and
   docs/owner-decisions-l2-2026-12-13.md for confirmed defaults.
2. docs/upstream-prep-plan-draft-2026-12-11.md (omit line 135), docs/next-session-upstream-prep-2026-12-11.md
   ("Do not change" and "Fresh container"), docs/next-session-readability-2026-12-11.md ("Writing"),
   docs/roadmap.md ("Upstream contribution"), docs/upstream-hosts-2026-12-05.md and
   docs/upstream-onair-2026-12-11.md. The studies are recommendations. Later owner decisions and the
   confirmed specifications govern the work.
3. upstream/README.md, upstream/kcbsd/README.md and PARITY-PROVENANCE.md, upstream/spec/README.md,
   L1-FORMAT.md section 4, KCBS-ABI.md, KCBX.md, kcbx.h, KCBSD-CLI.md, STATUS-JSON.md,
   KCBS-RECEIVER.md and upstream/vectors/README.md. Consult the public header
   upstream/libkcbs-core/include/kcbs.h as needed.

Road map

1. The OnAir and UberSDR desk study is complete.
2. Layer 1 (L1) specification and vectors confirmed at 4339b80, with interface clarifications at fc16e11.
3. The clean-room C99 libkcbs-core merged at eaf1daf.
4. The layer 2 (L2) specification and vectors merged at d639b0f.
5. The optional libkcbs-keys library merged at 9484ed6.
6. The owner confirmed kcbsd, the kcbs-receiver and dream entry points and the local MIT EVS wrapper.
   They merged at 3bb0208. All 95 independent cases passed. The six pooled development dumps produced
   902 groups, including 865 complete idle groups. The plug-in tests used mocks. The current receiver
   takes dumps or KCBX, reports "demod: no" and produces no audio. No real decoder release was validated.
7. This session covers thin local drafts under upstream/adapters/<host>/ and independent verification.
8. A later session drafts a short proposal per host. Each contact then needs separate owner approval (D8).

Preflight

Check the checkout, assigned branch and local edits. If the checkout predates step 6, bring the assigned
branch up to date from main without discarding local edits. Verify ancestry and compare HEAD and the
working tree with these baselines. Stop and ask before changing any baseline.

git merge-base --is-ancestor 3bb0208 HEAD
git diff --exit-code d639b0f HEAD -- upstream/spec upstream/vectors
git diff --exit-code eaf1daf HEAD -- upstream/libkcbs-core
git diff --exit-code 9484ed6 HEAD -- upstream/libkcbs-keys
git diff --exit-code 3bb0208 HEAD -- upstream/kcbsd upstream/evs-plugin
git diff --exit-code HEAD -- upstream/spec upstream/vectors upstream/libkcbs-core upstream/libkcbs-keys upstream/kcbsd upstream/evs-plugin

Use ps aux with private data filtered out before builds and tests. Pause analysis, builds and heavy tests
while a recorder runs (A7). Ask the owner if you cannot tell. Put builds, generated inputs and captures
in a fresh directory under /tmp. Use PYTHONDONTWRITEBYTECODE=1 and python3 -I -B throughout. From the
repository root, run the following checks with the output filter above. Preserve command exit statuses.

export PYTHONDONTWRITEBYTECODE=1
D=$(mktemp -d)
python3 -I -B upstream/vectors/gen_formats.py check
make -C upstream/libkcbs-core BUILD_DIR="$D/core" check-abi check-cpp check-vectors
make -C upstream/kcbsd BUILD_DIR="$D/receiver" KCBS_ENABLE_KEYS=0 check
"$D/receiver/kcbsd" --version
"$D/receiver/kcbs-receiver" --version
"$D/receiver/kcbsd" --verify upstream/vectors/l1/S01-rule-b-intact-group.json

The built-in checks exercise the missing-dump skip path. For actual development replay, run each
recorded vector from the repository root with "$D/receiver/kcbsd" --verify "$vector" --dumps .
using upstream/vectors/recorded/R*.json. Record skips separately if inputs are missing or changed.
Keep development data out of the host drafts.

Owner decisions before drafting

Prepare a short table for the owner with the host, exact repository and revision, integration point,
proposed scope, licence identifier and evidence, unresolved terms and test plan. Check for decisions
already recorded. Ask for the intended order and each missing host licence decision together before
writing that host's draft. The work plan requires the owner to decide the licence per host. Do not infer
approval from step 6, this prompt, a study or a subagent. Continue independent checks while waiting.
If one host is blocked, proceed with hosts whose scope and licences are settled.

The studies suggest KiwiSDR, DecDRM, Dream, then OpenWebRX+ and OnAir at similar priority. This order
is a recommendation. Check the following points against the chosen revisions.

- KiwiSDR (jks-prv/KiwiSDR, develop). Start with structural recognition and a panel notice. Separate a
  station-list correction from any export. The embedded Dream and the surrounding glue have different
  licence evidence. DRM.cpp and DRM.js lacked licence headers in the study. Do not guess their terms.
- DecDRM (CasualArclamp/DecDRM). Use a generic raw stream or data-unit event with sequence metadata
  for export or an L1 bridge. Preserve packet validity when available. No key solver, model or audio.
- Dream (Drm-tools/dream). Confirm the target branch. Draft fresh, generic, opt-in export of unsupported
  data streams or units. Default off. Preserve line endings and licence headers. See the December 5 study,
  "Order of work", item 0. A live Dream demodulator build needs a separate owner decision. No EVS or
  Fraunhofer Advanced Audio Coding library (FDK-AAC) in that build.
- OpenWebRX+ (luarvique/openwebrx). Draft a separate mode and external process check. Test that
  "demod: no" leaves the mode unavailable and normal DRM unchanged. Use simulated process and status
  data for the positive path. Follow KCBS-RECEIVER.md sections 4 and 6 for 48 kHz stereo and the
  status socket. Check the original OpenWebRX (jketterl/openwebrx) separately. The study suggests
  a later courtesy port.
- OnAir (adswill/OnAir-SDR). Repeat the name and content screening in the OnAir study before reading
  host source, using filenames only for matches. Check issue 898 for lineage risk without opening
  linked decoder code. Review section 7(b) attribution. The study records Developer Certificate of
  Origin (DCO) 1.1 sign-off for each future external pull request commit. Never sign on the owner's
  behalf. Check application-domain mapping, structural recognition and opt-in export. Keep keys,
  text decoding and audio out of OnAir.
- SDRangel is optional. UberSDR is a separate possible input source. Neither is automatically in scope.
  No receiver connections, live tests, receiver status and control interface (RSCI) input, I/Q demodulator,
  layer 3 audio synthesis or changes to the frozen receiver are authorized by this brief.

Implementation and review

- For each approved host, keep the draft, instructions, synthetic test code and provenance
  under upstream/adapters/<host>/. Keep test outputs outside the repository. Use the owner's chosen
  Software Package Data Exchange (SPDX) identifier on line 1 or a .license sidecar when required.
  Record exact files read, revisions, commands, results, limits and an "Accidental exposures" section.
  Mark drafts WIP (unreviewed) until an independent verifier accepts them.
- Keep the first contribution codec-free and key-free. The optional key layer can be offered only after
  a maintainer agrees. The MIT EVS wrapper stays in this repository and is never proposed upstream.
  Never include 3rd Generation Partnership Project (3GPP) decoder material, FDK-AAC, binaries, models,
  recordings or raw audio. No external releases.
- Follow L1-FORMAT.md section 4.2 for recognition. Use kcbs_is_kcbs2() or verify equivalent logic.
  Check packet mode 1, data unit indicator 1, packet length 179, packet id 0, domain 1, two leading
  zero bytes of application data and stream parts totalling 728 bytes. The observed service identifier
  A00002 and the label are metadata. Test a different identifier with matching structure and a familiar
  identifier with wrong structure. Use the frozen detection cases. Ordinary stations must keep their original behaviour.
- Where export applies, prefer unmodified 728-byte main service channel records. For reassembled
  716-byte units preserve the packet validity mask. Follow KCBX for source identity, sequence, gaps,
  receive time, metadata, framing, checksum, HELLO and END. Never invent a reliable clock or sequence.
  Feed the draft's output to a keys-disabled kcbsd over files or loopback. Compare it with direct
  replay of the same synthetic records. Check malformed input, reconnects and loss where applicable.
  Report the service identifier, text-checksum results and number of frames sent to an audio decoder.
  Mark stages that did not run. Do not infer audio quality from frame counts.
- Have a fresh verifier repeat builds and tests, audit licences and clean-room limits, check links and
  provenance, and record a verdict per host. Separate actual host tests from simulations. Report
  mismatches by case identifier, expected result and actual result. Fix and retest. Stop and ask
  the owner about specification or interface conflicts. If a second-model consultation tool is configured,
  save a safe briefing and its verbatim reply under docs/consult/ without any excluded material or
  personal details. Keep any affected draft unreviewed until resolved.
- Preserve scripts/group_text_keys.py, core/, listener v3, examples/dec03, models/, examples/dec05/m1-capture/,
  hash-pinned files, dated records, names and registered wording. Apply D2 and both verbatim RR1 sentences
  wherever the role-1 fill policy is described. Never describe this fill as supported.
  Use the writing rules from the readability brief.
- Update upstream/README.md and docs/README.md with actual status. Check for zero build artifacts and
  Python caches under upstream/. Commit only explicit paths on the assigned branch. Never use git add -A.
  Report the commits, evidence, remaining decisions and limits. Ask the owner to review step 7.
  Do not begin step 8, open an issue or pull request, merge, push or contact anyone without fresh approval.
```
