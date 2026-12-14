# Next session for offline Dream demodulation, 2026-12-14 UTC

The [owner accepted step 8](owner-decisions-step8-2026-12-14.md) at
`41af022`. Commit `3a41717` records the decision. The owner later approved
merging and pushing step 8 to this project's `main` and chose Dream
integration for the next session. This brief follows the
[proposal session](next-session-proposals-2026-12-14.md). All
[six messages](upstream-proposal-checks.md) remain unsent.

## Prompt to paste

```text
Continue skgsara/kcbs-drm on the branch assigned by your environment.
Coordinate a local, offline Dream demodulator build for kcbs-receiver.
Implement and independently verify the path from raw in-phase and
quadrature (I/Q) samples to the existing layer 1 receiver. Keep it
codec-free and key-free. The owner approved this work for this session.

Give this entire prompt to every agent before any command. Use fresh
agents for independent verification. No live reception, new captures,
remote receiver connections, maintainer contact, issues, pull requests, sign-off,
merge, push or release. The earlier merge and push approval covered step 8
only. Each future maintainer contact requires separate approval under D8.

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
- For host work use only the screened generic interfaces at the pins below.
  Never follow links to decoder code. If lineage, terms or specifications
  conflict, pause the affected work, tell the owner and continue independent
  work elsewhere.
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
8. The six short local proposals passed independent review at 41af022.
   The owner accepted all six. The record is 3a41717. Steps 1 to 8 of
   upstream preparation are complete. The proposals remain unchanged.

Read first and check the checkout

- In docs/ read owner-decisions-step8-2026-12-14.md, upstream-proposal-checks.md,
  owner-decisions-step7-2026-12-14.md, upstream-adapter-checks.md,
  owner-decisions-step6-2026-12-14.md, D6 to D8 in owner-decisions-2026-12-11.md
  and the confirmed defaults in owner-decisions-2026-12-13.md and
  owner-decisions-l2-2026-12-13.md.
- Read the work plan above with line 135 removed, roadmap.md under
  "Upstream contribution", next-session-upstream-prep-2026-12-11.md under
  "Do not change" and "Fresh container", next-session-readability-2026-12-11.md
  under "Writing" and upstream-hosts-2026-12-05.md under "Order of work",
  item 0. Use glossary.md for terms. Confirmed specifications and owner
  decisions govern over the earlier studies.
- Read upstream/README.md, upstream/kcbsd/{README,PARITY-PROVENANCE}.md,
  upstream/spec/{README,KCBS-RECEIVER,STATUS-JSON,KCBSD-CLI,KCBS-ABI,
  L1-FORMAT,KCBX}.md and upstream/vectors/README.md. Read README.md,
  PROVENANCE.md and PARITY-PROVENANCE.md in each of upstream/adapters/dream,
  upstream/adapters/openwebrx-plus and upstream/adapters/openwebrx.
  Consult recordings/README.md and dumps/README.md for the development inputs.
- Check the assigned branch, edits and ancestry. If behind the step 8
  handoff, fetch only origin main without tags and fast-forward the assigned
  branch only, preserving local work. Record the exact starting commit.
  From the root, with the output filter and status checks above, run:

  git merge-base --is-ancestor 3a41717654c05345b191d4d863e98589ce0ffcaf HEAD
  git merge-base --is-ancestor 665dd4b HEAD
  git diff --exit-code --quiet d639b0f HEAD -- upstream/spec upstream/vectors
  git diff --exit-code --quiet eaf1daf HEAD -- upstream/libkcbs-core
  git diff --exit-code --quiet 9484ed6 HEAD -- upstream/libkcbs-keys
  git diff --exit-code --quiet 3bb0208 HEAD -- upstream/kcbsd upstream/evs-plugin
  git diff --exit-code --quiet 665dd4b HEAD -- upstream/adapters
  git diff --exit-code --quiet HEAD -- upstream/spec upstream/vectors upstream/libkcbs-core upstream/libkcbs-keys upstream/kcbsd upstream/evs-plugin upstream/adapters
  git diff --exit-code --quiet 3a41717 HEAD -- docs/proposals
  git diff --exit-code --quiet HEAD -- docs/proposals

Run the checks before edits. Stop and ask before changing any unexpected
baseline. Use docs/upstream-adapter-checks.md under "Local checks" for the
keys-disabled build and replay commands. Start by reproducing the current
demod: no result and the negative probes. Keep that build for comparison.

Scope and sources

- This is the separate host integration anticipated in the step 6 decision.
  Keep the host-specific work separate from the clean-room libraries.
  Prefer an optional build in a new directory under upstream/ with only
  the necessary changes to upstream/kcbsd/ and its tests. Use the public
  layer 1 interface in upstream/libkcbs-core/include/kcbs.h. Build the
  core without reading its implementation. Preserve the default build
  and kcbsd dump and KCBX replay behaviour. Never feed host code back
  to a clean-room implementer.
- Keep upstream/spec, upstream/vectors, both libraries, the local MIT
  wrapper, adapters, proposals, dated records, registered wording and
  frozen and hash-pinned files unchanged. Never change expected results
  to make a test pass. Apply D2 and both verbatim RR1 sentences wherever
  the role-1 fill policy is described. Never call it supported.
- Start from Drm-tools/dream main at
  7b38ce59637a588960f7f379ca36f1851f68ce6e. Verify the revision and terms.
  Keep the external build under /tmp. Screen names first, then screen
  permitted paths for excluded terms with filenames-only results before
  reading generic build and demodulation interfaces. Leave suspect files
  closed. Follow the Dream provenance record for screening and licences.
  Write the integration fresh. No prior patches or research hooks. No
  3GPP decoder material, FDK-AAC, codecs, keys, models or audio decoding.
  Check build options and linked dependencies. Use GPL-2.0-or-later on
  new receiver files with an SPDX licence identifier on line 1. Keep existing
  notices and line endings intact. Do not vendor or distribute Dream,
  binaries, recordings, raw audio or a hook. Item 0 still applies before
  any external sharing.

Implement the process contract

- Follow KCBS-RECEIVER.md sections 2 to 9. Only a working Dream-enabled
  build may advertise demod: yes. Use KCBS_ENABLE_KEYS=0. Verify the
  Dream version and disabled keys and codec. Keep the demod: no build's --version
  and exit 2 for other receiver invocations. Keep the local dream test
  name off the host search path. Ordinary DRM must keep the real Dream.
- Exercise kcbs-receiver -c 6 --sigsrate 48000 --audsrate 48000 -I - -O -
  with and without --status-socket PATH. Read signed 16-bit little-endian
  I then Q, centred on 0 Hz, at 48,000 pairs per second. Emit one silent
  left/right pair (0, 0) per complete input pair in the same format at
  a fixed delay of at most one second. Ignore a trailing incomplete pair.
  Flush at end of input. Keep diagnostics off standard output.
- Use the fast access channel and service description channel from the same
  configuration. Retain the original type 5 application bytes before Dream
  discards bits. Call kcbs_is_kcbs2() per data service. L1-FORMAT section 4.2
  requires packet mode and data units, packet identifier 0, packet length
  179, domain 1, application prefix 00 00 and stream parts totalling 728
  bytes. The service identifier and label are metadata. Check D01 to D14,
  including D12 matching 123456 and D02 rejecting A00002 in domain 0.
- Pass the matching stream's original 728-byte main service channel (MSC)
  records to kcbs_push_msc() before packet filtering. Preserve damaged
  packets. Follow section 5 for source identity, receive time, signal
  metadata, frame numbering including losses, flags and horizon finality.
  Section 5 requires a frame count that includes losses and flags zero.
  Callback order alone cannot meet that contract. If reliable numbering
  is unavailable, mark the limitation and do not claim conformance. In
  separate tests of unreliable input, set flag bit 2 to disable rule B.
  Call kcbs_end_source() on loss of frame sync and clear stale signalling.
- Serve the layer 1 status specified in STATUS-JSON.md every 500 ms on
  the requested Unix socket, including when no signal is present. Without
  the option open no status socket. Test reconnects, invalid arguments,
  malformed input, shutdown, signal handling and cleanup.

Verify offline and report

- Use the three bundled 2026-03-16 development I/Q recordings in recordings/
  only. Inspect the waveform headers and channel order. Their nominal rate
  is 12 kHz. Convert to the specified raw 48 kHz format outside the tree.
  Document resampling, scaling, sample counts and alignment. Begin with
  the first 45 seconds of the 19:49:43 recording, then run all three.
  Only I/Q feeds the demodulator. Do not use reference dumps to supply
  signalling, timing, lost packets or results.
- Compare recovered records, packet checksums, units, counters and complete
  groups against the corresponding unmodified dumps. The first two inputs
  have one dump each. The last has four overlapping dumps. Align common
  ranges and report acquisition, boundary, loss and payload differences.
  Keep offline replay distinct from the live horizon policy. Separately
  repeat S01 and recorded R01 to R07 with kcbsd --verify and --dumps .
  for recorded cases. Check for skips. R07 pooled all six dumps into 902
  groups, 865 complete. Apply those figures only to dump replay.
  Keys-off replay cannot classify idle groups.
- Test both OpenWebRX modes offline against the actual enabled and disabled
  builds. Use the screened generic files and scratch overlays at these
  step 7 pins from docs/upstream-adapter-checks.md.
  OpenWebRX+ (luarvique/openwebrx, 9bfc9212f51c2f6088052a2f114c8e34da4dc908)
  uses 48 kHz stereo and a Unix status socket. Original OpenWebRX
  (jketterl/openwebrx, 640c5b0b3e19b10d823a7ee703f2a683ec848eac) takes stereo
  then downmixes to mono and omits the socket. Verify ordinary DRM still selects
  Dream. Distinguish a real process and real sample conversion from simulated
  workers, probes or panel tests. Report any dependencies or checks missing.
- Require fresh independent verification against the frozen contracts and
  reference inputs. Keep work labelled WIP (unreviewed) until accepted.
  Record reads, licence evidence, revisions, build commands, input digests,
  checks, findings, fixes, verdicts and an Accidental exposures section.
  For each mismatch report case, expected result, actual result and retest.
  Report the service identifier where known, text checksums not run and
  zero frames sent to an audio decoder. Make no audio quality claim.
- Update docs/README.md and upstream/README.md with actual results and
  limits. Repeat baseline checks excluding only intended receiver changes.
  Check artifacts, caches, links and whitespace. Commit only explicit paths
  on the assigned branch. Never use git add -A. Report commits, reproducible
  commands, evidence, limitations and remaining decisions. Stop for owner
  review. Do not contact anyone, merge, push or release.
```
