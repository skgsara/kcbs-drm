# Upstream hosts: OnAir and UberSDR · December 11

Abbreviations: DRM is Digital Radio Mondiale and DAB is Digital Audio Broadcasting. SDR is software-defined radio. EVS
is Enhanced Voice Services, the speech codec of the 3rd Generation Partnership Project (3GPP) that KCBS-2 carries. ETSI
is the European Telecommunications Standards Institute. FAC and SDC are the DRM fast access and service description
channels. RSCI is the DRM receiver status and control interface, and MDI its multiplex distribution interface. IQ is
in-phase and quadrature sample data, and MS/s is millions of samples per second. UA is the user application type that
SDC type 5 signals. MOT (Multimedia Object Transfer), EPG (electronic programme guide) and TPEG (Transport Protocol
Experts Group) are DAB and DRM data applications. CRC is a cyclic redundancy check and ABI an application binary
interface. PR is a pull request, CI continuous integration and DCO the Developer Certificate of Origin. GPL is the GNU
General Public License, AGPL the GNU Affero General Public License and CC BY-SA the Creative Commons
Attribution-ShareAlike licence. A host entry is a place in the project's list of upstream hosts. PCM is pulse-code
modulation, and PCMv4 is version 4 of UberSDR's PCM packet format. AAC is Advanced Audio Coding. GSM is the Global
System for Mobile Communications. DPRK is the Democratic People's Republic of Korea. IF is intermediate frequency and IP
the Internet Protocol. Other terms are in the [glossary](glossary.md).

A desk study made in the upstream-preparation session of 2026-12-11. It extends
[`upstream-hosts-2026-12-05.md`](upstream-hosts-2026-12-05.md) to two more projects, with the same fields: best
integration, DRM path today, licence fit, acceptance risk and reach near Korea. The owner confirmed on 2026-12-11 that
"onair" in the project's list of hosts is OnAir, `https://github.com/adswill/OnAir` (GitHub now serves it as
`adswill/OnAir-SDR`). UberSDR was added because the review note
[`review-pwxdev-kcbs2-drm-player-2026-12-11.md`](review-pwxdev-kcbs2-drm-player-2026-12-11.md) (section 2) asked
whether it deserves a [`kcbsd`](glossary.md#kcbsd) input adapter or a host entry. Not legal advice.

How it was made. Research workflows read public code, documentation, issue pages, the UberSDR directory feed and the
ETSI TS 101 968 text, plus this repository's documents listed under "Sources read". For OnAir, two researchers, one
synthesis and one adversarial verifier read a shallow clone at commit `751283019b2ab804daacdc9c9b4c2beae42cc704`
(2026-12-07, version 5.1). The verifier confirmed 66 of 72 claims; 4 were wrong in a citation or an inventory detail and
are corrected below, and 2 cannot be checked: a code-reading prediction that needs OnAir to be run, and a researcher's
effort estimate. For UberSDR, one researcher and one adversarial verifier read the `madpsy/ka9q_ubersdr`,
`madpsy/ubersdr-drm` and `madpsy/ubersdr-iq` repositories and the public instance directory. The verifier confirmed 45
of 49 facts; 1 was wrong and 3 cannot be checked from the sources, and its corrections are applied below. A second
verification of this record, on 2026-12-11, corrected two more UberSDR facts (silence packets and resync packets), the
quotation from issue #898, the reply record of issues #873 and #898, the claim about the November 19 files, the process
notes, and some wording. A third verification accepted the record and asked for nine small fixes, which are applied. No
one contacted a maintainer, opened an issue or pull request, ran OnAir or UberSDR, or connected to any receiver. The
field labels are in bold to keep the layout of the 2026-12-05 study.

## OnAir (adswill/OnAir, served as adswill/OnAir-SDR)

OnAir is a multi-mode software-defined radio receiver in C++20 with a Rust workspace (`rust/`) for protocol layers.
It runs on macOS, Windows, Linux, Android and, since 5.0, in the browser. Its DRM receiver is its own code, written from
ETSI ES 201 980; it is not a Dream port and contains no Dream code.

- **Best integration.** There is no RSCI or MDI output, so the zero-patch path that Dream and KiwiSDR offer does not
  exist. The hook point is `DrmReceiver::Impl::onLogical` (`core/src/drm/drm_rx.cpp` lines 1221-1226), which for every
  logical frame calls a stream callback, then the Journaline decoder, then the data services. Three tiers:
  - - Tier 0, no change: users record IQ in OnAir and would feed it to `kcbsd` once it exists. The default recording is
    8-bit `cs8` with a sidecar in the Signal Metadata Format (SigMF). This is how the November 19 recording at 17:31:39
    reached the project, and likely the other two, whose full file names are not known (open questions).
  - Tier 1, small codec-free and key-free changes, proposed in one issue before any PR, only after
    [`libkcbs-core`](glossary.md#libkcbs-core) and `kcbsd` are tested here and the owner approves the contact
    ([D8](glossary.md#owner-decisions-d1-to-d8)):
    (a) correct the SDC application domain. OnAir treats domain 0 as DAB (`core/include/dect2/drm/drm_msg.h` line 73;
    `rust/onair_drm/src/names.rs` lines 110-113), while ETSI TS 101 968 V1.4.1, clause 4.3.1, Table 2 gives 0 = DRM and
    1 = DAB. Until this is fixed OnAir never derives UA 0x000 for KCBS-2;
    (b) structural recognition of KCBS-2 (service A00002, DAB domain, UA 0x000, packet length 179, data unit indicator
    1, stream 728 bytes), shown as a notice in the desktop data panel and on Android;
    (c) an opt-in export of raw logical frames for data applications OnAir does not decode, as
    [KCBX](glossary.md#kcbx) records or
    length-prefixed records, with per-packet salvage later. `DrmReceiver::setStreamCallback` is documented for tests
    and tools only (`core/include/dect2/drm/drm_rx.h` lines 42-43), and `tools/drmtool.cpp` has an `rx --dump` that
    the build does not reference.
  - Tier 2, only if the maintainer agrees: a vendored `libkcbs-core` called next to the Journaline and data-service
    decoders, or a Rust port held to the project's test vectors, since OnAir is moving protocol layers to Rust.
  - Text, keys and audio stay in `kcbsd`. OnAir's speech-codec ABI (`onair_speech_*`, declared in a
    GPL-3.0-or-later header) could host a user-built EVS, but audio needs the key layer, which OnAir's policy excludes
    (acceptance risk).
- **DRM path today.** DRM30 modes A to D and DRM+ (mode E), from code in `core/src/drm` and `rust/onair_drm`. AAC and
  xHE-AAC are decoded by the bundled FFmpeg 8.0, with libfdk-aac optional at run time and libxaac optional since 4.9
  (`docs/CHANGELOG-4.9.md` line 75). Packet-mode data units are decoded for MOT slide show, MOT broadcast website, EPG,
  TPEG and Journaline only. `DrmDataService::feed()` returns at once unless the domain is 0 and the UA is 0x002, 0x003,
  0x004 or 0x007 (`core/src/drm/drm_data.cpp` lines 89-92), so KCBS-2 packets are not even CRC-checked and the panel's
  counters stay at 0, although its text says "The packets are counted below" (`app/drm/drm_ui.cpp` line 209). Dream,
  KiwiSDR and DecDRM at least CRC-check and reassemble before they discard. The same domain mapping would keep real
  DAB-domain Journaline stations from decoding. Issue #873 (opened 2026-12-08, open) reports that symptom, Journaline
  not decoded, for real stations, including a BBC World Service IQ recording, on desktop and Android 5.1; that thread's
  IQ could test fix (a) without sharing any KCBS-2 recording. KCBS-2 itself is known to OnAir users: issue #158 (opened
  and closed 2026-10-16) reported the 6140 kHz signal at 0.912 MS/s with a Korean label that did not render, fixed the
  same day, and issue #898 (opened 2026-12-10, open, no reply) says of the 6140 kHz signal "The current Android V5.1
  only identifies it as data content". By code reading, OnAir would list KCBS-2 as "DRM domain application" with zero
  counters; nobody has run it to see. OnAir's own audit says its DRM measurements are synthetic (`docs/DRM-AUDIT.md`
  lines 3-5). OnAir offers no DRM from a KiwiSDR (`docs/kiwisdr.md` lines 25-26).
- **Licence fit.** OnAir is GPL-3.0-or-later (LICENSE is the GPL-3.0 text, 674 lines). Since 4.1, `ADDITIONAL-TERMS.md`
  adds a section 7(b) attribution term for anyone who conveys a work that contains OnAir code; it does not cover
  third-party code listed in `THIRD_PARTY.md`. Contributions are inbound = outbound under the same terms, with no
  copyright assignment. Every commit of an outside PR needs a DCO 1.1 `Signed-off-by`; CI enforces it (`CONTRIBUTING.md`
  lines 38-42, `.github/workflows/dco.yml`), and the contrary sentence on line 42 of `docs/PROVENANCE.md` is stale.
  `libkcbs-core` (GPL-2.0-or-later) fits as vendored third-party code with its own licence, as `third_party/uat_fec`
  already does. Glue written inside OnAir becomes GPL-3.0-or-later with the 7(b) term in OnAir's copy. OnAir code must
  never flow into `libkcbs-core`; OnAir runs a provenance scanner, ARGUS, that looks for OnAir-derived code in public
  repositories (`NOTICE.md` line 26). OnAir vendors no 3GPP code and says it never includes a patented codec
  (`docs/CODECS.md` lines 674-676); its GSM 06.10 codec is its own implementation of the specification (`THIRD_PARTY.md`
  line 51). But its README (line 704) and `docs/CODECS.md` (line 5) point users to a Discord-posted download of
  ready-built codec files, and every codec install screen has a "Join the Discord" button; an EVS codec id would put
  that button next to EVS, against the project's rule not to point users to EVS-bearing builds (review note, [section
  4](review-pwxdev-kcbs2-drm-player-2026-12-11.md#4-points-to-keep-in-mind-for-our-own-upstream-work)). OnAir has no
  app-store distribution.
- - **Acceptance risk.** About 8,200 commits up to 7 December 2026, and 38 releases from v0.1.0 (3 October) to v5.1 (6
  December); 245 PRs merged, all 25 on the first page from accounts other than the maintainer's. The maintainer usually
  answers issues within a day (#158, #498, #516, #638), but the newest DRM issues, #873 (8 December) and #898 (10
  December), had no reply from the maintainer on 2026-12-11. By item: (a) the domain fix, low to medium: standards-based
  and helpful to every user, but it changes decoded output and golden tests, and `CONTRIBUTING.md` lines 23-24 ask for a
  test and forbid changing decoded output unless that is the point; (b) the recognition notice, low, with the risk that
  the maintainer writes it first; (c) the export, low to medium, given fast churn and outside PRs that are sometimes
  closed and redone. Key recovery or text inside OnAir: high. `docs/KEYS.md` lines 6-7 say OnAir "never recovers,
  guesses, searches for or cracks a key", and the plug-in store policy bars tools that break encryption, although both
  allow decoding with a key the user imports (`docs/KEYS.md` line 3; `tools/marketplace/sample-registry/POLICY.md` line
  7). Issue #898 asks the maintainer to use PWxDev's player as a reference; if code is ported from it, OnAir's DRM tree
  gains a KCBS lineage that this project's [clean room](glossary.md#two-person-clean-room) must keep out.
- **Reach near Korea.** About 1,400 stars and 233 forks (2026-12-11). There are no analytics and no user count. The
  interface has no Korean catalogue, but Korean text renders since #158. As far as the two desk studies found, OnAir is
  the only host whose users already file KCBS-2 issues (#158, #898), and the project's November 19 IQ came from it (one
  file shown by its name, two likely). Its reach depends on listeners with their own SDR in range: it cannot use the
  KiwiSDRs near Korea that give KiwiSDR the largest reach. The OnAir Web directory is filled by JavaScript, and its size
  near Korea is unknown.

The November 19 recordings. The name `onair_drm_6.140MHz_0.912Msps_20261119-173139.cs8` matches OnAir's default pattern
`onair_{mode}_{freq}MHz_{rate}Msps_{date}-{time}` (`core/src/source/iq_record.cpp` line 89; `app/ui/settings_table.h`
line 169). The time is the recording computer's local time (`localtime_r`), which is consistent with the "likely UTC+8"
reading in [`../README.md`](../README.md). The `.sigmf-meta` sidecar, on by default, holds a UTC start time; whether the
group member kept it is not known. 0.912 MS/s is the fastest rate of the Airspy HF+ by OnAir's own comments, so that
radio is likely but not shown.

KCBS-specific code. At the commit read, OnAir has no KCBS-2 code and no EVS code: no file name contains kcbs, dprk, evs,
korea, kcbx or 3gpp, and name-only content scans found no "kcbs", no "EVS" and no "26.443". It has DPRK-specific code
for television: a multiplex in the second-generation terrestrial digital video broadcasting standard (DVB-T2) whose
programme map table packet identifiers (PMT PIDs) are inverted (issue #498, `docs/PATHWAY.md` line 2186). Those files
(`core/src/tv/ts.cpp`, `core/include/dect2/tv/ts.h`, `tests/tv/test_ts_pid_invert.cpp`) and the 16 files under
`core/include/dect2/voicekeys/` (7), `core/src/voicekeys/` (6) and `tests/voicekeys/` (3) were listed by name and size
only and not opened. The name and content check is to be repeated before any future read of OnAir, because of issue
#898.

Recommendation of the study (the owner decides the order). OnAir is a source and recognition host: a source of IQ
recordings for `kcbsd` and a place for a KCBS-2 recognition notice, not a host that decodes text or audio. Place it
after KiwiSDR, DecDRM and Dream, level with OpenWebRX+. Now, with no contact: (1) the IQ adapter of `kcbsd` should read
OnAir `cs8`, `cs16` and `cf32` files and SigMF, and parse the default file name for centre frequency and rate; (2) the
owner may ask the group member for the November 19 `.sigmf-meta` sidecars, the radio and the OnAir version; (3) issue
#898 is watched read-only. Later, after the D8 conditions and the owner's approval, one issue proposing (a), (b) and
(c), saying plainly that no keys, no EVS and no codec go into OnAir, and that text and audio stay in `kcbsd`.

## UberSDR (madpsy/ka9q_ubersdr, with madpsy/ubersdr-drm)

UberSDR is a web SDR server (GPL-3.0) built on ka9q-radio, with a DRM audio extension that runs a stripped Dream
2.3.0 fork, `madpsy/ubersdr-drm` (GPL-2.0), once per listener. The project's [M1](glossary.md#m1) capture recorded from
two UberSDR sites, JL1EDU and Edogawa ([glossary](glossary.md#ubersdr-jl1edu-and-edogawa)).

Verdict: both, an input adapter first and a host entry at low priority.

- **Best integration.**
  - Input adapter `kcbs-ubersdr` in `kcbsd`, native C. It would get a session grant with `POST /connection` and honour
    the fields returned (allowed IQ modes, session timeout, maximum session time, daily time remaining). It would open
    the WebSocket `/ws` with `mode=iq48`, `format=pcm-zstd` and `version=4`, which gives PCMv4 predictive packets, and
    send a ping every 30 s. The PCMv4 decoder should be written fresh in C from the format text in `madpsy/ubersdr-iq`
    (`SPEC.md`, CC BY-SA 4.0), whose README says the licences do not cover the format itself. Gap handling must allow
    for three facts the verifiers found:
    - After more than 200 ms without audio, the server sends an all-zero packet every 100 ms. Each holds SampleRate/50
      int16 samples, sized as 20 ms of mono audio; in iq48 that is 960 samples, 480 IQ frames, 10 ms. It is stamped
      with the host clock at send time (`time.Now()`), not the capture clock (`websocket.go`). The adapter must take
      durations from the packet's sample count, not assume 20 ms.
    - - A resync packet comes at start, on a rate or channel change, on a backward jump or a forward jump larger than
      the resync interval, and also every 5 s of stream time (the server's periodic resync, `pcm_v4_header.go`). So a
      resync packet alone does not mean a gap, and a gap of up to 5 s shows only in the timestamp: as a larger delta or,
      when that packet is also a periodic resync, as an absolute timestamp later than expected.
    - The capture timestamp can be 0 when unknown.

    Both Japanese sites report `gps_enabled: false`, so their timestamps come from the host clock or the Network Time
    Protocol (NTP). The adapter should verify TLS (Transport Layer Security), reconnect with backoff, run one session
    per band and stop at session or daily limits. Connecting needs a [block](glossary.md#block) or
    [scout](glossary.md#scout) the owner has approved.
  - Host entry, codec-free: an issue to `madpsy/ubersdr-drm` proposing structural KCBS-2 detection reported in the
    status JSON on file descriptor 3, with an opt-in export of units; or a matching notice in the DRM panel of
    `ka9q_ubersdr`; or, with no merge at all, an operator-installed add-on for text and status only. An audio
    extension can request a private iq48 channel, so such an extension could run where iq48 is not public. No EVS on
    any UberSDR server, image or add-on.
- **DRM path today.** The DRM extension starts the `ubersdr-drm` binary once per listener, feeds it zero-IF IQ on
  standard input, encodes its 12 kHz PCM to Opus and forwards its status JSON. The status fields describe only the
  current audio service. `DataDecoder.cpp` is upstream Dream: it CRC-checks packets and reassembles units, then
  `GetAppType` returns `AT_NOT_SUP` for UA 0 in the DAB domain and the units are dropped, as in stock Dream and
  KiwiSDR. MDI/RSCI is compiled in but not exposed. Which build the deployed binary is, is uncertain: the Dockerfile
  installs release 1.0.0, tagged at `a3f99ca` before the commits that added the status descriptor and static
  fdk-aac.
- **Licence fit.** `ka9q_ubersdr` is GPL-3.0 with no file headers, so "only" versus "or later" is unstated.
  `ubersdr-drm` is GPL-2.0 with Dream files under GPL-2.0-or-later, so `libkcbs-core` fits as it does in Dream. UberSDR
  ships prebuilt images and binaries, so EVS can never be in any UberSDR contribution. For the PCMv4 decoder, the
  GPL-3.0 `pcm_v4_native.c` would make the adapter GPL-3.0, and the `ubersdr-iq` implementations are AGPL-3.0-or-later;
  a fresh decoder from the CC BY-SA format text, under GPL-2.0-or-later or MIT, avoids both. Its writer should not have
  read the GPL or AGPL decoders.
- **Acceptance risk.** Moderate for a small status field and notice; high for anything more. One very active
  maintainer (about 6,900 commits). Of 7 PRs ever opened, 3 were merged; in #78 and #114 the maintainer re-implemented
  the change himself, and in #80 he asked the contributor not to reply with AI-generated text. So the approach is an
  issue first, with a short structural spec written by a person, expecting re-implementation.
- **Reach near Korea.** Small as a host; as a source, its 2 Japanese sites gave the M1 data. The public directory listed
  79 instances on 2026-12-11: 2 in Japan (Edogawa and JL1EDU, both with iq48 public; Edogawa has a maximum session time
  of 3600 s, and JL1EDU 0, which the source code defines as unlimited), none in South Korea, Taiwan or China. KiwiSDR
  had 26 listings in Japan and 4 in South Korea on 2026-12-05
  ([upstream-hosts-2026-12-05.md](upstream-hosts-2026-12-05.md#hosts-compared)). Both Japanese sites have RX888 radios
  that cover 0-30 MHz, so 3205 and 6140 kHz may both be available at once; their inactivity timeout and daily per-IP
  limits (returned only by `POST /connection`) were not read.

## Open questions for the owner

- Host order: does OnAir move up level with OpenWebRX+ (roadmap item 6), as the study recommends?
- The November 19 recordings: may the project ask the group member, through the owner, for the `.sigmf-meta`
  sidecars, the radio and the OnAir version, and the full names of the 17:00:52 and 17:09:40 files?
- Does KCBS-2's SDC type 5 really carry application domain 1 (DAB)? The 2026-12-05 study says so; it can be checked
  on the project's own IQ with its own Dream build, without OnAir.
- Would the OnAir maintainer count KCBS-2's per-group masking as encryption under `docs/KEYS.md`, given that its FAC
  and SDC signal no conditional access?
- May `kcbsd` hold long iq48 sessions on the two Japanese UberSDR sites?
- Is a fresh PCMv4 decoder in C, under GPL-2.0-or-later or MIT, the route for the UberSDR adapter?
- Host route for UberSDR: an issue to `ubersdr-drm`, an issue to `ka9q_ubersdr`, or an operator add-on only. Any of
  them needs the owner's approval to contact (D8).
- Is an MIT EVS plug-in wrapper that implements OnAir's speech-codec ABI, which is declared in a GPL-3.0-or-later
  header, a separate work? This needs legal advice.

## Sources read

OnAir:

- Shallow clone of `https://github.com/adswill/OnAir` at `751283019b2ab804daacdc9c9b4c2beae42cc704` (2026-12-07, version
  5.1). Files read by the synthesis and the verifier: `core/src/drm/drm_data.cpp`, `core/include/dect2/drm/drm_msg.h`,
  `rust/onair_drm/src/names.rs`, `rust/onair_drm/src/sdc.rs`, `core/src/drm/drm_rx.cpp`, `app/drm/drm_ui.cpp`,
  `core/include/dect2/drm/drm_rx.h`, `core/include/dect2/drm/drm_dec.h`, `core/include/dect2/dab/dab_journaline.h`,
  `core/src/drm/drm_gen.cpp`, `core/src/source/iq_record.cpp`, `core/src/engine/engine.cpp`, `app/ui/settings_table.h`,
  `app/app.h`, `app/state/prefs.cpp`, `app/state/app_state.cpp`, `core/src/cdr/cdr_rx.cpp` (one line),
  `core/include/dect2/codec/speech_codec.h`, and the documents `README.md`, `ARCHITECTURE.md`, `THIRD_PARTY.md`,
  `REUSE.toml`, `CONTRIBUTING.md`, `ADDITIONAL-TERMS.md`, `NOTICE.md`, `LICENSE`, `docs/PROVENANCE.md`, `docs/KEYS.md`,
  `docs/plugins.md`, `docs/CODECS.md`, `docs/DRM-AUDIT.md`, `docs/kiwisdr.md`, `docs/NETWORK_RADIOS.md`,
  `docs/INSTALL.md`, `docs/REMOTE-API.md`, `docs/PATHWAY.md` (DRM and DVB-T2 lines), `docs/CHANGELOG-4.1.md`,
  `docs/CHANGELOG-4.9.md` and `tools/marketplace/sample-registry/POLICY.md`. Each generic DRM or recording file was
  scanned for KCBS terms before it was opened.
- Web pages read 2026-12-11: the repository, releases, tags and commits pages; issues #158, #498, #513, #516, #638,
  #873, #893 (title), #898 and #904; `https://on-air.dev/modes/drm/` (version 5.1); `https://web.on-air.dev/`.
- ETSI TS 101 968 V1.4.1 (2020-11), clause 4.3.1, Table 2:
  `https://www.etsi.org/deliver/etsi_TS/101900_101999/101968/01.04.01_60/ts_101968v010401p.pdf`.

UberSDR:

- `https://github.com/madpsy/ka9q_ubersdr`, branch `main`, read 2026-12-11 (the head commits of the three UberSDR
  repositories were not recorded): `LICENSE.TXT`, `README.md`, `main.go`, `session.go`, `websocket.go`,
  `audio_extension.go`, `kiwi_websocket.go`, `docker/Dockerfile`, `config/extensions.yaml.example`,
  `config/addons.yaml.example`, `addons.json`, `addon_mqtt.md`, `audio_extensions/drm/` (`extension.go`, `decoder.go`,
  `register.go`), `static/extensions/`, `clients/python/` (`README.md`, `pcm_v4.py`, `pcm_v4_native.c`,
  `radio_client.py`, `public_instances_display.py`), `clients/iq-recorder/README.md`, the commits, pull-request and
  issue pages, and PRs #78, #80, #108 and #114. The verifications of this record also read the cited lines of
  `pcm_v4_header.go`, `pcm_v4_stream.go`, `config.go`, `audio.go` and `capture_time.go`.
- `https://github.com/madpsy/ubersdr-drm`, branch `main`: `README`, `AUTHORS`, `CMakeLists.txt`,
  `src/main-ubersdr.cpp`, `src/Version.cpp`, `src/datadecoding/DataDecoder.cpp`, the releases (1.0.0), commits
  `93cd711` and `41123c8`, and the pull-request page.
- `https://github.com/madpsy/ubersdr-iq`, branch `master`: `README.md` and `SPEC.md`; its decoders were not read.
- `https://github.com/madpsy/ubersdr_hfdl` (README) and `https://ubersdr.org/`.
- `https://instances.ubersdr.org/api/instances` (the JSON feed behind the public directory, read 2026-12-11 around
  12:22 UTC). This is a directory service, not a receiver.

Local files: `docs/upstream-hosts-2026-12-05.md`, `docs/roadmap.md`, `docs/glossary.md`,
`docs/review-pwxdev-kcbs2-drm-player-2026-12-11.md`, `docs/M1-capture-plan-2026-12-05.md` section 2,
`docs/november-2026.md`, `README.md` (the November 19 section),
`examples/nov27/validation/frame-order/protocol.md` and its result, and
`examples/dec01/direct-acoustics/on-air-level/nov19/` (README and receipt).

## Process notes

- Nothing was read from PWxDev's player, KoryoFront or martynw's code. The repository that issue #898 links was not
  followed.
- Name-only content scans (`git grep -l`, `grep -c`) ran over the whole OnAir clone and printed names and counts for
  code files. One researcher printed matching lines from four documentation files (`docs/CHANGELOG-4.1.md`,
  `RELEASE-NOTES-4.1.0`, `docs/PATHWAY.md`, `scratchpad/ISSUE-TRIAGE-4.5.md`). `CMakeLists.txt` has a "dprk" match and
  was read only through filters that drop it; the OnAir verifier later read `scratchpad/ISSUE-TRIAGE-4.5.md` the same
  way. OnAir's `CLAUDE.md` and `AGENTS.md` were read as data, and no instruction in them was followed.
- One researcher printed lines 405-440 of this repository's `README.md`, a little beyond the lines it needed, and saw
  but did not follow a KoryoFront link there. Local reads were filtered for sealed paths.
- The UberSDR researcher and verifier read `pcm_v4_native.c` (GPL-3.0), and the later verifiers of this record read
  cited lines of the GPL-3.0 PCMv4 encoder (`pcm_v4_header.go`, `pcm_v4_stream.go`), so none of them may write the PCMv4
  decoder of `kcbsd`.
- The last verifier of this record could not re-check the comment counts of issues #873 and #898: GitHub access to that
  repository is not enabled for the session, and no content was received. It also read a scratch file holding the
  owner's answers, which is not among its inputs; that file records only the confirmation that onair is OnAir.
- Personal names and contributor handles from OnAir and UberSDR licence files, commit metadata and web summaries are
  left out; the two UberSDR sites are named as this project's documents already name them.
