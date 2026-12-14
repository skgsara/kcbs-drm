# Local proposals for step 8

Six independent reviewers checked the proposals. The [owner accepted all six](owner-decisions-step8-2026-12-14.md)
at `41af022`. Nothing has been sent.
Only the text under "Proposed message" is for the maintainer. The links below
lead to the [step 7 evidence](upstream-adapter-checks.md#decisions-and-test-scope)
for the [six adapters the owner accepted](owner-decisions-step7-2026-12-14.md).
OpenWebRX+ and OnAir share fourth place. Original OpenWebRX comes last.

## Drafts and licence evidence

The licence identifiers apply to the new adapter files. GPL means GNU
General Public License. AGPL means GNU Affero General Public License.
Existing host files keep their own terms.

| Order and proposal | Host and full revision | Licence evidence for the draft | Step 7 verification |
|---|---|---|---|
| 1. [KiwiSDR](proposals/kiwisdr.md) | `jks-prv/KiwiSDR` develop `dcc2ae912b93b38d17938b6afd853049edb94537` | [Embedded Dream notices](../upstream/adapters/kiwisdr/PROVENANCE.md#host-reads) grant GPL-2.0-or-later. The terms for `DRM.cpp` and `DRM.js` remain unresolved. | [Simulated panel](../upstream/adapters/kiwisdr/PARITY-PROVENANCE.md) |
| 2. [DecDRM](proposals/decdrm.md) | `CasualArclamp/DecDRM` main `7ab4895f4c757bb70038442fce96e737a7963111` | [Workspace and data crate manifests](../upstream/adapters/decdrm/PROVENANCE.md#external-reads) give GPL-2.0-or-later for source. | [Simulated frame input and file replay](../upstream/adapters/decdrm/PARITY-PROVENANCE.md) |
| 3. [Dream](proposals/dream.md) | `Drm-tools/dream` main `7b38ce59637a588960f7f379ca36f1851f68ce6e` | [Settings and data decoder headers](../upstream/adapters/dream/PROVENANCE.md#reads) grant GPL-2.0-or-later. | [Simulated calls and file replay](../upstream/adapters/dream/PARITY-PROVENANCE.md) |
| 4. [OpenWebRX+](proposals/openwebrx-plus.md) | `luarvique/openwebrx` master `9bfc9212f51c2f6088052a2f114c8e34da4dc908` | [Licence and project notice](../upstream/adapters/openwebrx-plus/PROVENANCE.md#host-evidence) specify version 3 without a later-version grant. The choice is AGPL-3.0-only. | [Host interfaces and simulated workers](../upstream/adapters/openwebrx-plus/PARITY-PROVENANCE.md) |
| 4. [OnAir](proposals/onair.md) | `adswill/OnAir-SDR` screened revision `751283019b2ab804daacdc9c9b4c2beae42cc704` | [Contribution and attribution terms](../upstream/adapters/onair/README.md#licence-and-attribution) require GPL-3.0-or-later with section 7(b) attribution. | [Simulated callbacks and file replay](../upstream/adapters/onair/PARITY-PROVENANCE.md) |
| 5. [Original OpenWebRX](proposals/openwebrx.md) | `jketterl/openwebrx` develop `640c5b0b3e19b10d823a7ee703f2a683ec848eac` | [This project's own notices](../upstream/adapters/openwebrx/PROVENANCE.md#sources) specify version 3 without a later-version grant. The separate choice is AGPL-3.0-only. | [Host interfaces and simulated workers](../upstream/adapters/openwebrx/PARITY-PROVENANCE.md) |

## Decisions still open

- Under [D8](owner-decisions-2026-12-11.md), each future contact still
  needs separate owner approval.
- Leave KiwiSDR's two glue files alone until their terms are clear.
  Station data and export are separate work.
- Keep the Dream hook here. Before showing any hook outside the repository,
  follow [item 0](upstream-hosts-2026-12-05.md#order-of-work). Mark and
  exclude tracked files containing 3rd Generation Partnership Project (3GPP)
  material. Write any new hook from scratch. Use explicit settings, create
  no files by default, preserve licence headers and line endings, and check
  diagnostic formatting. No old patch accompanies the draft.
- The OnAir pin predates issue 898, which links to a decoder of uncertain
  lineage. Do not follow that link. Repeat the [filename and content checks
  that report filenames only](../upstream/adapters/onair/PROVENANCE.md#screening-and-lineage)
  before any future source review. Retain the required notices, exact attribution
  and contributor credits for covered work. The submitter must personally sign
  off each future external pull request commit under Developer Certificate of
  Origin 1.1. No one signed here.
- A live Dream demodulator needs a [separate owner decision](owner-decisions-step6-2026-12-14.md).
  Both OpenWebRX modes need a user-installed `kcbs-receiver` that meets the
  [process contract](../upstream/spec/KCBS-RECEIVER.md). Ordinary Digital
  Radio Mondiale (DRM) keeps Dream.
- Under [D1b (iii) and D7](owner-decisions-2026-12-11.md), the first changes
  need no codec or keys. The optional key layer waits for maintainer agreement.
  The local MIT wrapper for Enhanced Voice Services stays here. No proposal
  includes decoder material, binaries, models, recordings or raw audio.
  The music path still waits for [milestone M1](glossary.md#m1). The registered
  capture did not meet M1 because the conceal-only half of condition 2 was
  not measured.

## Evidence behind the messages

The [signalling rule](../upstream/spec/L1-FORMAT.md#42-the-match-rule)
identifies the Korean Central Broadcasting Station's [KCBS-2 service](glossary.md#kcbs-2).
A data service must use packet mode and data units, packet identifier 0,
packet length 179 and application domain 1. Its application bytes must start
with `00 00`. The two parts of that stream must total 728 bytes. The service
identifier and label are metadata. In D12 the changed identifier `123456`
still matched. In D02, domain 0 ruled out `A00002`. Both results were expected.

Exports keep the original 728-byte [main service channel records](glossary.md#msc-msc-record-and-packet)
for KCBS-2. [KCBX](glossary.md#kcbx) carries the source and sequence.
An observation count that cannot account for lost frames requires
[flag bit 2](../upstream/spec/KCBS-ABI.md#33-source-flags). That disables
rule B, which needs consecutive frames. Unknown receive time is zero.
The drafts claim no synchronised clock.

The [step 7 development replays](upstream-adapter-checks.md#local-checks)
tested the receiver separately. R01 to R06 each used one dump. R07 pooled
the six dumps and yielded 902 groups, 865 complete. All seven passed.
The dumps had no signalled identifier. Replay with keys disabled cannot
classify idle groups. No development data entered the adapter checks or
proposed messages.

No full host, live demodulator or real decoder release was tested.
The [current receiver](../upstream/kcbsd/README.md) reports `demod: no`
and produces no audio. Across the adapter checks and key-free replays,
text checksums did not run and zero frames reached an audio decoder.
There is no audio quality result.

## Independent review

A fresh verifier checked each message against the host records above,
the confirmed specifications, licence, writing rules and local links.
Each draft carried "WIP (unreviewed)" until acceptance. The verdicts
cover the proposed wording only. No findings remain open.

| Proposal | Evidence checked and findings resolved | Verdict |
|---|---|---|
| KiwiSDR | The real detector passed D01 to D14 with a simulated panel. K01 to K12 and 70,029 extra rows also passed. The edit separates the two domains and adds a glossary link. | Accepted |
| DecDRM | The simulated caller preserved ordinary events. All 11 pairs of synthetic exports and direct dumps gave identical group files and counters in `kcbsd`. The edit distinguishes identifiers from the match fields and explains KCBX. | Accepted |
| Dream | The simulated calls covered default off and all 11 replay pairs matched. Step 7 fixed the overflow in DR-BAD-END and the retest returned the expected empty result. The edit separates generic export from recognition at replay and makes the file marking requirement explicit. | Accepted |
| OpenWebRX+ | W01 to W09 passed. The feature check and factory rejected the real build. The monitor reconnected to a test server. The edit identifies `HdStereo` as a marker, specifies silence and labels the service identifiers as simulated. | Accepted |
| OnAir | The verifier confirmed the raw domain and the limits of simulated callbacks. As expected, S01 gave one complete group with known positions and zero with callback order alone. No further fix was needed. | Accepted |
| Original OpenWebRX | O01 to O08 passed. The host rejected the real build. The edit distinguishes the silent stereo contract from the current unavailable mode. Substitute workers checked the route to mono without processing samples. | Accepted |

Both OpenWebRX checks ran pinned registry, feature and factory code.
Both used the actual receiver for the negative probe and a simulated
process for the positive probe. Neither ran real sample conversion.
Only OpenWebRX+ requested a status socket. Its test did not measure the
500 ms status interval.

## Sources and checks

The [step 8 brief](next-session-proposals-2026-12-14.md#prompt-to-paste)
at `447bd423a8d910f608ae08cc18657bb5d26adba2` governed this review.
The assigned branch `work` started at `1730588`. A tag-free fetch of
`origin main` and a fast-forward brought it to that pin. No local edits
were found in the checked paths. The redacted process checks found no
recorder. The ancestry test for `665dd4b` and the six comparisons in the
brief passed. Step 8 checked documents against recorded results. No host
tests, builds or receiver replays were repeated.

The documentation check resolved 76 local links, including 34 heading
anchors, in new and changed text. It compared the six pins with the step 7
table and each licence with the three host records. Each message has one
question. The first check also counted an OpenWebRX+ link outside the
revision table and stopped. Restricting that lookup to table rows fixed
the check. All six messages passed. The whitespace and artifact checks
found no problems.

The coordinator read the following sources. Reviewers used the same
brief and the parts relevant to their host.

- In `docs/`, the owner decisions for [step 6](owner-decisions-step6-2026-12-14.md)
  and [step 7](owner-decisions-step7-2026-12-14.md), the adapter checks,
  [D6 to D8](owner-decisions-2026-12-11.md) and the confirmed [layer 1](owner-decisions-2026-12-13.md)
  and [layer 2](owner-decisions-l2-2026-12-13.md) defaults.
- In the same folder, the [work plan](upstream-prep-plan-draft-2026-12-11.md)
  with line 135 removed before filtering, the protection and setup sections
  of the [preparation brief](next-session-upstream-prep-2026-12-11.md), the
  [writing rules](next-session-readability-2026-12-11.md#writing),
  [upstream roadmap](roadmap.md#upstream-contribution), index, glossary and
  relevant parts of the [host](upstream-hosts-2026-12-05.md) and
  [OnAir](upstream-onair-2026-12-11.md) studies.
- In `upstream/`, the overview and each host's `README.md`, `PROVENANCE.md`
  and `PARITY-PROVENANCE.md`. The [receiver guide](../upstream/kcbsd/README.md),
  [receiver audit](../upstream/kcbsd/PARITY-PROVENANCE.md) and
  [vector guide](../upstream/vectors/README.md) give the replay limits and case definitions.
- In `upstream/spec/`, the relevant sections of `README.md`, `L1-FORMAT.md`,
  `KCBS-ABI.md`, `KCBX.md`, `KCBSD-CLI.md`, `STATUS-JSON.md` and
  `KCBS-RECEIVER.md` for recognition, frame numbering, transport and process behaviour.

## Accidental exposures

No excluded code, linked decoder or oracle output was reported. No new host
source was read. A permitted study excerpt displayed public radio callsigns.
They are omitted here. Some heading and evidence lookups used plain
`grep` on explicitly named, permitted Markdown files. The work plan calls
for `git grep` with path exclusions. No such lookup covered an excluded path.
