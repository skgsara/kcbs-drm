# Upstream hosts for KCBS-2 decoding · December 5

A desk study by a research workflow (readers: KiwiSDR, OpenWebRX/OpenWebRX+, Dream, DecDRM, licensing; one synthesis). It read public code and documentation, made no contact, and opened no issue or pull request. Figures marked "verified here" were checked against this repository's captures by the workflow; everything else is as the sources state it. Not legal advice.

Order of work agreed with the owner: music (TCX20 and HQ) coverage comes before any upstream contribution. This note records the research so the design can start from it.

## Hosts compared

### KiwiSDR (jks-prv/KiwiSDR; DRM extension with its own Dream 2.2.1 copy)

- **Best integration.** Use two tiers, plus a later third. (1) No change needed today: Kiwi's RSCI-over-UDP output (v1.901+; profiles A/D/M carry str0, the raw 728-byte KCBS MSC frame, plus fac_ and sdc_). Alternatively, kiwirecorder --mode iq into the shared decoder, which can merge several Kiwis. (2) A small PR against develop (not master). In the embedded Dream's CDataDecoder, GetAppType(DAB, UA 0) returns AT_NOT_SUP and the data falls into 'default: do nothing'. The PR would recognise KCBS-2 by structure (service ID A00002, DAB domain, UA 0x000, packet length 179, data unit indicator 1, stream 728 bytes) and show 'KCBS-2 data service (EVS voice)' instead of dead air. It would also correct the 'DPRK (testing)' entries in web/extensions/DRM/stations.cjson, and a sister PR would add a --drm-rsci option to kiwiclient. (3) Later: vendor the shared core's transport and text layers into extensions/DRM/dream/datadecoding/kcbs/ and show Korean scrolling text and KCBS status through a new DRM_MSG type. Audio is never decoded on the BeagleBone. EVS frames or data units go to the listener's side (kiwirecorder or kcbsd), where the listener's own EVS build decodes them.
- **DRM path today.** Each channel runs console Dream 2.2.1. On single-core BBG (every KiwiSDR 2 and both public South Korean sites) it is a cooperative task inside kiwid, and DRM lock_set is refused when more than nreg_chans (default 3) other users are on or a heavy extension runs. On multi-core boards it runs as kiwi.drm-NN processes, rx 0-3 only. Input is post-AGC 12 or 20.25 kHz IQ. PCM goes through CSoundOutKiwi into DRM_SHMEM drm_buf. KCBS-2 packets are CRC-checked and reassembled into 716-byte units, then thrown away.
- **Licence fit.** The tree is mixed: LGPL-2+ core, GPL-2+ embedded Dream, some MIT. The DRM glue files (DRM.cpp, DRM.js) have no licence header, so ask how contributions there are licensed. GPL-2.0-or-later core code fits inside the DRM extension. EVS cannot enter the tree, jks's prebuilt binaries (BINARY_DISTRO) or the KiwiSDR.files/distro.kiwisdr.com mirror. A Kiwi-served WASM EVS would also count as distribution. The libfdk-aac.so precedent does not transfer, because FDK permits redistribution and EVS does not. KiwiSDR is also sold hardware, so bundling EVS would create per-unit patent exposure.
- **Acceptance risk.** Recognition notice and station-list fix: low to moderate. jks is effectively the sole maintainer and often re-applies outside PRs himself ('merged indirectly'). develop has diverged from master, with no release since v1.902 (23 Jul 2026). Text decoding in the panel: medium (new code, a data file, character-model provenance). In-Kiwi EVS audio: high, very unlikely. A fork-only deployment does not reach operators: auto-update runs 'git clean -fd; git checkout .; git pull'. Private extensions survive but cannot patch Dream internals.
- **Reach near Korea.** Largest of all hosts. The kiwisdr.com/public mirror (05 Dec 2026) lists 833 public Kiwis: 745 advertise DRM and 805 run v1.902 with auto-update. South Korea has 4 listings at 2 sites. Daegu HL5NTR advertises DRM but is a busy BBG (6-7 of 8 users). Daejeon does not advertise DRM. Japan has 26 (23 with DRM), Taiwan 6, Hong Kong 2. receiverbook shows 31 Kiwis in a Korea/Japan box. The project's own captures come from hl5ntr. A merged release reaches about 97% of public units.

### OpenWebRX+ (luarvique/openwebrx)

- **Best integration.** Add a new primary mode 'kcbs', modelled on TETRA. It touches owrx/modes.py, owrx/feature.py (has_kcbs: a user-installed kcbs-receiver on PATH, which reports whether a user EVS build is present), owrx/dsp.py, and new csdr/chain/kcbs.py and csdr/module/kcbs.py. An ExecModule feeds 48 kS/s CS16 IQ to the kcbs-receiver process, which is Dream with --rsiout to 127.0.0.1 plus the shared decoder. The process returns S16 PCM with the HdAudio marker, so EVS bandwidth is not cut to 8-12 kHz. Status JSON follows the Dream 2.2 --status-socket schema, so DrmMetaPanel shows sync and the recovered text (set modes=['DRM','KCBS']). Add a background service (DigitalMode service=True) that runs one shared decoder per frequency on a schedule and keeps text and audio locally; this is the CPU-sane option on a Pi. A generic alternative: add --rsiout to DrmModule and a 'DRM data-service plugin' dispatch keyed by service ID.
- **DRM path today.** Each user who picks DRM gets one process: 'dream -c 6 --sigsrate 48000 --audsrate 48000 -I - -O - [--status-socket]', using the wwek-derived Dream 2.2 from the PPA (FDK-AAC linked). For KCBS-2 the panel shows sync lights and a 'Data' entry in the service list, and no audio. Tested here: stock Dream --rsiout str0 equals KCBS_DUMP_MSC (212 of 214 records), but only with the repo's MMJEE build in offline mode, not with the PPA binary over stdin.
- **Licence fit.** OpenWebRX+ is AGPL-3.0; csdr, pycsdr and codecserver are GPL-3.0. The 200-300 lines of OpenWebRX glue would be AGPL-3. The kcbs-receiver binary is a separate program over a pipe (aggregation), and GPL-3 code may be combined with AGPL-3 under section 13 anyway. EVS cannot go into the PPA, the Pi images or the Docker images. Precedents for user-built components: tetrarx (users compile it) and mbelib through codecserver-softmbe.
- **Acceptance risk.** Medium. The maintainer merges small external PRs and adopted third-party DRM status work (wwek, 1.2.97) and 'unencrypted Tetra' (1.2.117). Risks: a mode for a single broadcaster, how 'decryption' reads (note the 'unencrypted' wording for TETRA and the caution over mbelib), and a dependency he cannot package. Discuss in the Telegram chat before opening a PR.
- **Reach near Korea.** Small. receiverbook (05 Dec 2026) lists 5 OpenWebRX receivers in lon 120-146 / lat 30-46, all OpenWebRX+: 6K0FM (Korea), Hiroshima, Sapporo, Kanagawa and Shanghai. OpenWebRX+ is 398 of the 429 listed OpenWebRX receivers. Unlisted private installs are unknown.

### OpenWebRX (jketterl/openwebrx, original)

- **Best integration.** None as a primary target. At most, offer a courtesy port of the OpenWebRX+ 'kcbs' mode once that has been accepted.
- **DRM path today.** Dream 2.1.1 'dream-headless', mono downmix, no status socket, no service selection.
- **Licence fit.** AGPL-3.0. The README offers a commercial licence from the original author on request, but there is no CLA in the repo. Otherwise the same as OpenWebRX+.
- **Acceptance risk.** High. The project is dormant: last develop commit 2024-12-11, 1.3.0 never released, 15 open PRs.
- **Reach near Korea.** Very small: 31 of 429 listed OpenWebRX receivers, none identified near Korea.

### Dream (GitHub Drm-tools/dream main/qt6; SourceForge SVN dream-mjf; rafael2k/dream fork)

- **Best integration.** No patch needed: --rsiout host:port, or --rsirecordprofile to a file, exports str0, byte-identical to KCBS_DUMP_MSC (212 of 213 records on the pinned 2.3 build, 107 of 108 on main). Upstream, in order: (1) a generic opt-in export of raw data units and streams for data applications Dream cannot decode, configured in Settings.cpp, replacing the repo's getenv hooks; (2) finite-file offline input, rebased on main's CAudioFileIn SetItem/Read API; (3) after discussion in an issue, a generic external data-application plug-in interface. That plug-in would be a dlopen handler registered for (domain, UA, service ID). It receives units plus FAC/SDC, and returns PCM and text into AudSoDecBuf and the text display. The KCBS handler ships out of tree as libkcbs plus the user's own EVS library.
- **DRM path today.** CDataDecoder::ProcessDataInternal checks packet CRCs and reassembles 716-byte units. GetAppType(DAB, 0) returns AT_NOT_SUP, so the units are discarded; the Qt GUI says 'unsupported data application'; no audio comes out. DataDecoder.cpp/.h is identical across 2.3, main, qt6, dream-mjf and rafael2k, and has the same structure in KiwiSDR's 2.2.1 copy, so one hook design serves all of them. The roadmap's condition 'once the owner creates the GitHub repository' is already met (imported Dec 2025).
- **Licence fit.** COPYING is GPL-2.0; file headers say GPL-2.0-or-later (some newer files have no header). Contributions must be GPL-2.0-or-later, so code ported from this GPL-3.0-only repo must be relicensed. Dream already loads FAAD2, FAAC and Opus at runtime through CLibraryLoader, which is the pattern for a user-built EVS library. The GPL FAQ treats a tightly coupled dlopen plug-in as one program: fine for private builds, but a design question for distribution. FDK-linked Dream binaries are already of doubtful redistributability; a KCBS-only build needs no AAC.
- **Acceptance risk.** The generic export and offline-input PRs are low to medium risk on content but high on timing. Branch protection needs an approving review; PRs #50 and #51 got no review; #52 moved to rafael2k/dream; issue #53 (requests to join the team) is unanswered. A full in-tree KCBS decoder: high. Upstream is fragmented across main (2.4.0pre0), qt6, SVN dream-mjf and rafael2k.
- **Reach near Korea.** Indirect. Desktop users only. There has been no stable release since 2.2 (2019), and GitHub's 'Latest' is still 2.1.1. Downstreams lag: OpenWebRX ships 2.1.1 and KiwiSDR embeds a 2.2.1-based copy. Dream's main value is as the shared demodulator for OpenWebRX and the code base KiwiSDR's copy comes from.

### DecDRM (CasualArclamp/DecDRM, Rust)

- **Best integration.** Best technical fit. crates/decdrm-evs/src/kcbs.rs already parses the identical KCBS framing, and the engine already locks the service as 'EVS 13.2 kbit/s SWB, no decoder, likely encrypted'. PR1, codec-free, would add: group assembly (phase = data-group continuity index = du[1]>>4, counter in phase 0 at du[664:668]), the text-tail key solver, Korean text as SessionEvent::Text, status counts, and export of unmasked role-0 frames as G.192/MIME under --data-dir. PR2: opt-in per-packet salvage (PacketDemux now drops the whole unit on any packet CRC failure) and a capture that keeps the phase. PR3, only after asking: a loader for a user-built EVS library. The code can be a decdrm-kcbs-sys crate wrapping libkcbs, matching DecDRM's fdk/opus/xaac -sys pattern, or a native Rust port held to the same test vectors. Its built-in KiwiSDR client and two-Kiwi cell-level diversity give near-Korea reception to users anywhere.
- **DRM path today.** decdrm-data PacketDemux (a port of Dream's code) emits DataEvent::Raw for application 0x000. observe_evs detects EVS, and rebuild_pipelines deliberately starts no audio pipeline for it. Verified here: 2194 of 2201 CRC-good units byte-identical to this repo's Dream dumps; about 49x real time on one core.
- **Licence fit.** The workspace is GPL-2.0-or-later; its README says binaries that include libxaac are GPL-3.0. Policy: no 3GPP code, recordings or model weights in the repo, so the character model must ship as a download, like the DAC weights. Contributions must be GPL-2.0-or-later. martynw's GPL-3.0 contrib code and any KoryoFront code need consent or a clean reimplementation.
- **Acceptance risk.** Codec-free PRs: low to medium. EVS playback: high, because the maintainer removed his own working 3GPP build on 2026-10-01 so the repo could be public. It is a solo, AI-assisted project with no external PR merged yet and no commits since 2026-11-17. It is responsive on issues (#7 answered within 2 days), and its release notes invite PRs.
- **Reach near Korea.** Small user base (15 stars, 5 forks; Windows and Linux x86_64 desktop), but it reaches near-Korea Kiwis remotely. Many Kiwi owners allow few or no app connections.

### SDRangel (f4exb/sdrangel), optional extra host

- **Best integration.** A KCBS data component in modemdrm alongside Journaline, SPI and slideshow (drmreceiver.cpp push(sdc, streams)), a tab in the DRM demod GUI, and an optional find_package for libkcbs and a user EVS build, modelled on LibMBEVocoder.
- **DRM path today.** Native modemdrm; its readme says 'Not supported: other data services', so KCBS is ignored.
- **Licence fit.** GPL-3.0-or-later. It accepts GPL-2+ code, and optional encumbered vocoders have precedent (mbelib).
- **Acceptance risk.** Medium. The project is very active and merges external PRs often. Its DRM demod is new (v8.0.0, Oct 2026, partly AI-written) and still changing, and a PR would need Swagger regeneration.
- **Reach near Korea.** Not researched. It has a broad SDR user base (RTL-SDR, Airspy HF+, SDRplay).

### Others (Katwijk drm-receiver/drm-module/SDRuno plugin, Dxing.org fork, OFFgrid-SDR, SDR++, gr-drm, SDR#/SDRuno/SDRconnect/SDR Console)

- **Best integration.** Not recommended now. The Katwijk decoders are audio-only with no packet mode. Dxing.org's data hub keeps damaged units, which suits salvage, but it is Windows-only and has no PR history. OFFgrid-SDR is browser-only, and EVS there would mean shipping 3GPP code as WASM. SDR++ has no DRM decoder and its maintainer rejects copied code. gr-drm is a transmitter only. The closed hosts have no plug-in path for this.
- **DRM path today.** Varies; none decodes DRM packet-mode application 0x000.
- **Licence fit.** GPL-2.0 (Katwijk, Dxing.org), GPL-3+ (OFFgrid, SDR++), or closed.
- **Acceptance risk.** Unknown to high, or not applicable.
- **Reach near Korea.** Unknown.

## Recommended architecture

PRINCIPLE: one decoder, many thin adapters. The handover point is the raw KCBS MSC frame (728 bytes per 400 ms, the str0 stream), not IQ and not PCM. Every host researched already demodulates KCBS-2 correctly and CRC-checks its packets. Dream, KiwiSDR's Dream copy and DecDRM agree byte for byte on the bundled captures (212/213, 107/108, 2194/2201). None of them needs a new demodulator. They only need to hand the stream over and, where they accept it, take back text and PCM.

LAYERS
- L0, host (thin, per host): DRM demodulation, FAC/SDC, and handing over the KCBS stream with metadata (receive time, SNR, frequency, source name). There are two ways to do it.
  (a) No patch, via RSCI/MDI: Dream --rsiout or --rsirecordprofile; KiwiSDR v1.901+ RSCI panel; OpenWebRX+ by adding --rsiout to its dream command line.
  (b) An in-process hook at the existing data-application dispatch: Dream/KiwiSDR CDataDecoder GetAppType and the ProcessDataInternal switch; DecDRM DataEvent::Raw/observe_evs; SDRangel modemdrm push.
  Host-side UI: a recognition notice; Korean text and status where the host shows text; PCM only where the host has an audio path for it (Dream plug-in, OpenWebRX+ ExecModule stdout; not on the KiwiSDR device).
- L1, libkcbs-core (shared, GPL-2.0-or-later, portable C99 with no dependencies, vendorable into Dream and KiwiSDR; DecDRM uses a -sys crate or a Rust port checked against the same vectors). Contents:
  - structural detection;
  - packet CRC (poly 0x1021, init 0xFFFF, final XOR 0xFFFF; headers 80 01 02 43) and the data-unit CRC at du[714:716];
  - phase = du[1]>>4, and the big-endian counter in phase 0 at du[664:668], carried along a source's frame sequence for phases 1-2;
  - per-packet salvage;
  - multi-source merge keyed by (counter, phase, packet index), with conflicting valid copies quarantined (the rules of scripts/salvage_msc_packets.py and scripts/merge_transports.py) and trailer-fragment alignment as a fallback (README: 183 of 187 peer records located);
  - extraction of the 60 words in phase/cycle/position order (payloads at 7/40/73/106 + 131c, mode byte at du[2+c]);
  - G.192/MIME writer;
  - status counters (service ID, text checksum results, EVS frames supplied: the per-receiver report docs/roadmap.md asks for).
- L2, libkcbs-keys (same licence, a separate build switch, KCBS_ENABLE_KEYS, so a host can take L1 without it): the text-tail key solver ported from scripts/group_text_keys.py, with the Korean character model as an external downloaded data file; role-0 unmasking (plain[3j] = cipher[3j] XOR ks[11*role+j]); parsing and CRC-checking the UTF-16LE text records.
- L3, the EVS stage (never distributed by anyone): built by each user from the ETSI zip. Either EVS_dec reads G.192/MIME from a pipe, or a small libkcbs_evs.so is built from this repo's shim source plus the untouched 3GPP sources and loaded with dlopen (rtpengine pattern: re-declared prototypes, no 3GPP headers in any host). Output is 32 kHz, resampled to the host rate.
- L4, heavy and research stages (stay in this repository): listener v3 hidden-role solving, station models and music estimators. They run in kcbsd on a desktop or server, never per user on a Pi and never on a BeagleBone.

kcbsd, the source-agnostic live receiver (this repository): one daemon/CLI built on L1-L3.
- Input adapters: kcbs-rsci (AF and PFT over UDP or file, str0/fac_/sdc_, gap detection); KCBX records over a pipe or TCP; the existing length-prefixed .msc.bin dumps; DecDRM rawunits / --data-dir; and IQ via kiwirecorder or a sound card into a bundled Dream.
- Core: merges any number of receivers at packet level.
- Outputs: PCM (stdout, WAV, or local playback), text, status JSON in the Dream 2.2 status schema, and KCBX records to subscribers.
- The same binary, invoked as 'kcbs-receiver' (CS16 IQ on stdin, PCM on stdout, status on a socket), is what OpenWebRX+ runs.

PER-HOST SPLIT
- KiwiSDR: recognition notice, station list, later vendored L1+L2 for text in the panel, and RSCI/kiwiclient for everything else. No EVS and no listener v3 on the device; audio is decoded on the listener's side.
- Dream: generic export and plug-in hook upstream; the KCBS plug-in (L1+L2, plus a dlopen of the user's L3) out of tree.
- OpenWebRX+: mode, feature detection and chain modules (AGPL glue); kcbsd/kcbs-receiver as an external, user-installed binary; an optional background service so one decoder per frequency serves all users.
- DecDRM: L1+L2 in tree (codec-free), G.192 export, opt-in salvage. L3 loader only if the maintainer agrees; otherwise a downstream companion built on the DecDRM Session API.
- Merging across receivers happens in kcbsd. Inputs can be several Kiwis' RSCI streams, a local Dream, DecDRM captures and OpenWebRX+ instances. DecDRM's cell-level two-Kiwi diversity complements this packet-level union and should be measured against it (roadmap: 22% complete groups with one receiver, 33% with two).

WHAT CROSSES EACH BOUNDARY
- IQ: only between the SDR and its host, plus the standalone kiwirecorder/sound-card path into kcbsd.
- MSC records (728 bytes plus metadata): the main host-to-decoder unit. They keep CRC-failed packets, so salvage and merging still work.
- Data units (716 bytes plus phase and packet-OK mask): a second accepted form, for hosts that only expose reassembled units (DecDRM --data-dir, a hook after Dream's reassembly). Packets lost to CRC failure are already gone in this form.
- EVS words (60 x 33 bytes per 1.2 s group, each with role and state: exact, masked-unknown, partial, lost): from the decoder to the EVS stage only. Never produced by a host.
- PCM: from the EVS stage to a host's audio output, only where the host accepts it.

EVIDENCE NOTES
- The RSCI zero-patch path is verified only for Dream builds in offline file mode. It has not been verified for a live KiwiSDR (code reading and changelog only) or for the OpenWebRX+ PPA binary over stdin.
- The phase = continuity-index claim from the DecDRM report agrees with this repo's README (phase = du[1]>>4).

## Interface sketch

1) C ABI, used in-process by Dream, KiwiSDR, SDRangel and a DecDRM -sys crate. kcbs.h, ABI v1, GPL-2.0-or-later:

  #define KCBS_ABI 1
  enum kcbs_kind { KCBS_MSC_RECORD=1, KCBS_DATA_UNIT=2, KCBS_SIGNALLING=3, KCBS_EVS_GROUP=4,
                   KCBS_STATUS=5, KCBS_TEXT=6, KCBS_PCM=7, KCBS_HELLO=8 };
  typedef struct {
    uint32_t source_id;   /* hash of a source name such as "kiwi:hl5ntr.ddns.net:8073/3205", declared in HELLO */
    uint32_t seq;         /* per-source DRM frame number, +1 per 400 ms; a gap means lost frames */
    int64_t  rx_time_us;  /* UTC end of the frame at the receiver; 0 = unknown */
    int32_t  freq_hz;     /* 3205000 or 6140000 */
    int16_t  snr_cdb;     /* MSC SNR in centi-dB; INT16_MIN = unknown */
    uint8_t  robustness;  /* 0..3 = A..D */
    uint8_t  flags;       /* bit0 clock NTP/GPS-disciplined, bit1 from file, bit2 host already checked packet CRCs */
  } kcbs_meta;
  typedef struct { uint32_t service_id; uint8_t app_domain, packet_mode, data_unit_ind, packet_id;
                   uint16_t ua_type, packet_len, stream_len; const char *label_utf8; } kcbs_sdc_info;
  int  kcbs_is_kcbs2(const kcbs_sdc_info *);  /* 0xA00002, domain 1, UA 0x000, len 179, DUI 1, stream 728; the hook calls it on SDC change */
  kcbs_ctx *kcbs_open(const kcbs_config *);    /* abi, model_path (NULL = keys off), evs_lib (NULL = no PCM), pcm_rate,
                                                  merge_window_frames, own_worker_thread */
  int  kcbs_push_msc(kcbs_ctx *, const kcbs_meta *, const uint8_t rec[728]);           /* raw str0 frame (preferred) */
  int  kcbs_push_unit(kcbs_ctx *, const kcbs_meta *, const uint8_t du[716], uint8_t pkt_ok_mask); /* if only units exist */
  int  kcbs_push_signalling(kcbs_ctx *, const kcbs_meta *, const uint8_t *fac, size_t, const uint8_t *sdc, size_t);
  int  kcbs_poll(kcbs_ctx *, kcbs_event *);   /* non-blocking; returns STATUS, TEXT, EVS_GROUP or PCM events */
  void kcbs_close(kcbs_ctx *);

The push_* calls only copy into a ring buffer: no allocation, no locks held, tens of microseconds. That makes them safe inside Dream's receiver thread and KiwiSDR's cooperative drm_task. Group assembly, key search and EVS run on the library's worker thread or in kcbsd.

Event payloads:
- EVS_GROUP: u32 counter, then 60 entries of { u8 role (= index % 4), u8 state (0 lost, 1 exact, 2 masked-unknown, 3 partial), u8 mode, u8 payload[32], u64 known_mask (one bit per octet) }.
- TEXT: UTF-8 text, the counter span it covers, and crc_ok.
- PCM: int16 mono at pcm_rate, plus counter and sample offset.
- STATUS: one JSON object per second. It is a superset of the Dream 2.2 --status-socket schema, so OpenWebRX+'s DrmMetaPanel reads it unchanged:
  {"service_id":"A00002","label":...,"groups_complete":n,"units_ok":n,"packets_ok":n,"packets_salvaged":n,"keys":{"accepted":n,"rejected":n},"evs_frames_supplied":n,"role0_exact":n,"text_crc_ok":n,"text_crc_bad":n,"sources":[{"id":..,"name":..,"last_seq":..,"snr":..,"contributed_units":n}]}
  This carries the per-receiver report docs/roadmap.md asks for.

2) Wire form, 'KCBX' (the same records over pipes, TCP, UDP or files; used by kcbsd, by OpenWebRX+ modules and for multi-receiver merging). Little-endian, 32-byte header:

  0 magic "KCBX" | 4 u8 version=1 | 5 u8 kind | 6 u16 header_len=32 | 8 u32 payload_len | 12 u32 source_id |
  16 u32 seq | 20 i64 rx_time_us | 28 u32 crc32 (IEEE, over the header with this field zeroed, plus the payload)

Payload by kind:
- MSC_RECORD: u32 service_id, i32 freq_hz, i16 snr_cdb, u8 robustness, u8 host_pkt_crc_mask (0xFF = not checked), then 728 raw bytes.
- DATA_UNIT: u8 phase, u8 pkt_ok_mask (low 4 bits), u16 reserved, then 716 bytes (missing packets zero-filled).
- SIGNALLING: TLV entries 'fac_' (raw), 'sdc_' (raw), 'labl' (UTF-8), 'sdc5' (parsed type-5 fields).
- HELLO: JSON {"source_id","name","host":"KiwiSDR 1.902|Dream 2.4|DecDRM 0.7.1|OWRX+ 1.2.133","freq_hz","clock":"ntp|none"}.
- EVS_GROUP, STATUS, TEXT and PCM: as in the C ABI.

3) Merge rules in kcbsd:
- The key is (counter, phase, packet index).
- Phase 0 takes its counter from du[664:668]. Phases 1 and 2 inherit it along the same source's seq.
- If a source has no phase-0 unit, align it by matching 33-byte trailer fragments, then by rx_time within one frame.
- A CRC-good packet wins. Two CRC-good copies that differ are both quarantined.
- Every assembled unit must pass its data-unit CRC.
- rx_time breaks ties only. Receiver latencies differ by seconds, so the in-band counter is authoritative.
- UDP inputs must tolerate loss (3 of 223 RSCI packets were lost at 75x replay), and PFT should be supported.

4) Process contract for OpenWebRX+:
  kcbs-receiver -c 6 --sigsrate 48000 --audsrate 48000 [--status-socket PATH] [--evs-lib PATH] [--model PATH]
- stdin: CS16 IQ at 48 kS/s, 0 Hz IF. stdout: S16LE mono PCM at 48 kHz (silence when nothing decodes). Status: JSON lines.
- 'kcbs-receiver --version' prints 'kcbs-receiver 1.x; keys: yes|no; evs: yes|no' for owrx/feature.py.
- RSCI ports bind to 127.0.0.1, one per instance.

5) EVS plug-in ABI. It exists only in builds users make themselves from the ETSI zip plus this repo's shim source:
  int   kcbs_evs_abi(void);                 /* returns 1 */
  void *kcbs_evs_open(int out_hz);          /* 16000, 32000 or 48000 */
  int   kcbs_evs_frame(void *, const uint8_t mime[33], int bfi, int16_t *pcm, int cap);  /* returns samples written */
  void  kcbs_evs_close(void *);
  Fallback with no shim: write G.192/MIME and pipe it to the user's own EVS_dec.

## Licence conclusion

1) INSIDE THE HOSTS, under the host's licence. This covers the host glue (detection, notices, export options, the mode registration in OpenWebRX+) and the shared libkcbs-core: CRCs, unit and group assembly, salvage, merge, frame extraction, the G.192/MIME writer and status.
- Offer the shared code as GPL-2.0-or-later. That fits Dream (GPL-2+), the GPL-2+ Dream inside KiwiSDR's DRM extension, DecDRM (GPL-2+) and SDRangel (GPL-3+). It can also be combined with OpenWebRX+'s AGPL-3 code, though there it should sit behind a process boundary anyway. The OpenWebRX+ glue itself is AGPL-3.
- libkcbs-keys (key solver, unmasking, text) can legally go in on the same terms. Whether it should is a policy question for each maintainer, not a copyright one.
- Preconditions:
  (a) This repo is GPL-3.0-only. Every copyright holder of code being ported must agree to GPL-2.0-or-later. A permissive licence such as MIT is the alternative if you want no future friction.
  (b) contrib/kcbsdrm (martynw, GPL-3.0) and anything from KoryoFront/kcbs2-drm-decode (no LICENSE file at 2fc071b) must be left out, relicensed with the author's written consent, or reimplemented cleanly from the documented format.
  (c) Ask jks how contributions to the KiwiSDR DRM glue files are licensed; DRM.cpp and DRM.js carry no licence header.

2) OUTSIDE EVERY HOST, every distributed binary, package, image and WASM bundle: the 3GPP TS 26.443 / ETSI TS 126 443 EVS reference code. Reasons:
- No redistribution licence. The 3GPP FAQ allows compiling it to build products but says 'you must not provide verbatim copies of source code (or lightly modified copies) without seeking permission'. The ETSI copyright notice forbids reproduction without written permission.
- basop32.c is under the separate ITU-T STL copyleft.
- EVS is patent-licensed and enforced: the Via LA Voice Codec pool at US$0.40-0.60 per unit with no published open-source exemption, VoiceAge EVS LLC with 420+ patents, and others. GPLv2 section 7 and GPLv3 section 12 independently forbid distributing a GPL work that carries a royalty-bearing patent obligation.
So each user builds EVS from the ETSI zip, as docs/NOTICE.md and build/README.md already require.
- A host may contain at most an optional loader with re-declared prototypes (the rtpengine pattern) or a pipe to a user-supplied binary, and only where the maintainer agrees. DecDRM's maintainer has already refused in-tree 3GPP code.
- No KiwiSDR-served EVS (WASM or .so), no PPA or Pi-image EVS, no EVS in DecDRM release binaries.
- Whether compiled EVS binaries may be distributed at all is unclear and needs legal advice. Asking ETSI for permission is a decision only you can make.

3) KEPT IN THIS REPOSITORY, source only: the shim that links against 3GPP code (scripts/evs_candidate_decoder.c, and the planned libkcbs_evs shim). Its copyright holders should add a GPLv3 section 7 additional permission allowing linking with the 3GPP EVS reference code. That makes users' private combinations clearly lawful under this project's own licence. It does not lift 3GPP's or the patent holders' restrictions on distributing the result.

4) DATA ASSETS
- The Korean character model behind the key solver was trained on Wikipedia (CC BY-SA) and public legal text. It needs a provenance and attribution statement; whether CC BY-SA extends to the statistics is a judgement call. Ship it as a separate download, which DecDRM's no-weights policy requires anyway.
- The speech models in models/ were fitted on CC BY-NC-SA 4.0 (RAVDESS) and CC BY-NC 2.0 (KCSS) data. Do not offer them upstream. Retrain on CC BY or CC0 data if a host should ever carry them.
- The music donors include CC BY 3.0 files that need attribution.

5) REPO HYGIENE: tracked files already reproduce small amounts of 3GPP material. These are the rom_com.c tables in scripts/evs_gsc_codebooks.py, evs_direct_tbe.py, evs_direct_lsf*.py; the 3GPP context lines in examples/**/*.patch|diff (e.g. h3.patch); and harnesses that include prot.h and rom_com.h. None of this may go into an upstream contribution, and it should be reviewed against the 3GPP FAQ in this repository too.

6) PRECEDENTS
- FDK-AAC does not carry over. FSF calls its licence GPL-incompatible, yet hosts ship it because its own licence permits redistribution; EVS code has no such grant.
- The KCBS path needs no AAC. Using RSCI from any Dream and keeping KCBS code in a separate process adds nothing to the existing FDK ambiguity in the PPA, KiwiSDR or DecDRM binaries.

Points marked 'from knowledge, not verified' in the reports: the patent pool details beyond the cited pages, the expiry estimate of about 2034-35, FSF's position on FDK beyond the cited licence list, and CC BY-SA inheritance for derived statistics.

## Order of work

- 0. Decisions and cleanup in this repository, before any fork. (a) Choose the shared-core licence (GPL-2.0-or-later recommended) and collect relicensing consent from every author of code being ported. Exclude martynw's GPL-3.0 contrib code and any KoryoFront-derived code unless their authors grant it in writing. (b) Mark which tracked files carry 3GPP material so they never leave the repo. (c) Fix the existing Dream hooks before showing them to anyone: they create ./kcbs_aud.bin and ./kcbs_msc.bin for every station even with no environment variable set, use getenv configuration, rewrite CRLF files to LF, print a literal '%s' because of a '%%s' typo, and put includes above licence headers. (d) Update docs/roadmap.md: the Dream GitHub repository (Drm-tools/dream) already exists, and the user has now added OpenWebRX.
- 1. Write the interface spec (kcbs.h C ABI, KCBX records, status JSON as a superset of the Dream 2.2 schema, kcbs-receiver process contract, EVS plug-in ABI). Add synthetic test vectors (packets, units, groups, text tails, expected frames and keys), plus tests on bundled recordings that skip when the samples are absent (the DecDRM CI pattern).
- 2. Build libkcbs-core in C99 by porting salvage_msc_packets.py, merge_transports.py, the unit and group assembly, and frame extraction. Prove parity with the Python on the hl5ntr captures and the November and June examples. The roadmap's report fields (service ID, text checksum results, EVS frames supplied) come out of the status counters.
- 3. Build kcbs-rsci and kcbsd, the source-agnostic live receiver, with no upstream changes. Validate the three RSCI paths not yet tested: (a) the OpenWebRX+ PPA dream with --rsiout over stdin in real time; (b) one live KiwiSDR RSCI session (needs a reachable UDP endpoint, and courtesy to the Kiwi's owner); (c) PFT and loss handling. Then merge two Kiwis and compare against DecDRM's two-Kiwi cell-level diversity (baseline: 22% of time in complete groups with one receiver, 33% with two).
- 4. Port the text-tail key solver into libkcbs-keys behind a build switch, with the character model as a downloaded file that carries a provenance statement. Prove parity with group_text_keys.py. Measure the CPU cost of keys plus EVS on ARM (BeagleBone Green Cortex-A8, Pi 4) before any on-device KiwiSDR work; the current Cortex-A8 figure is an extrapolation.
- 5. KiwiSDR PR 1, small (roadmap item 1, recast): recognise KCBS-2 and show a panel notice instead of dead air; correct the DPRK 3205/6140 kHz entries in stations.cjson; target develop; post on forum.kiwisdr.com first. Sister PR to kiwiclient: a --drm-rsci option, so kiwirecorder can point a Kiwi's RSCI at kcbsd.
- 6. DecDRM PR 1, codec-free: group assembly with phase, the key solver, Korean text events, status, and G.192/MIME export of role-0 frames, all inside decdrm-evs. Correct the kcbs.rs doc comments (the 52-byte trailer is more than a counter; 11 masked bytes per word). PR 2: opt-in per-packet salvage and a capture that keeps the phase. Open an issue about an EVS loader (PR 3) before writing it; if refused, keep it as a downstream companion built on the Session API.
- 7. Dream PRs on Drm-tools/dream main: (a) a generic opt-in data-unit/stream export for unsupported data applications, configured in Settings.cpp; (b) offline finite-file input rebased on main's CAudioFileIn API. Then open an issue proposing the external data-application plug-in interface, and ship the KCBS handler (libkcbs plus the user's EVS) as an out-of-tree plug-in. Expect slow review; reach is through downstream packagers.
- 8. OpenWebRX+ PR: the 'kcbs' mode (modes.py, feature.py, dsp.py, csdr/chain/kcbs.py, csdr/module/kcbs.py, the DrmMetaPanel modes list, the HdAudio marker) and an optional background service. kcbs-receiver is distributed as source from this repo, as tetrarx is, unless the packagers agree to package the non-EVS part. Discuss in the OpenWebRX Telegram chat first. Skip jketterl/openwebrx except as a courtesy port afterwards.
- 9. KiwiSDR PR 2, only if PR 1 lands and the ARM figures allow it: vendor libkcbs core and keys into extensions/DRM/dream/datadecoding/kcbs, show Korean text and KCBS status through a new DRM_MSG type, and add an admin toggle defaulting to off. Optionally add an extension message that forwards data units or EVS groups to kiwirecorder or kcbsd. EVS audio stays on the client side, never on the device.
- 10. Optional: a SDRangel modemdrm KCBS component with an optional find_package for libkcbs and a user EVS build.
- 11. Listener v3 and the other heavy stages stay in kcbsd (desktop or server), behind a flag. Port them to C only after the real-time path is stable, and never into per-user host processes.

## Risks

- [licence] The EVS reference code has no redistribution licence (3GPP FAQ, ETSI notice, ITU-T STL in basop32.c), and EVS patents are actively licensed and enforced (Via LA US$0.40-0.60 per unit; VoiceAge EVS LLC won against HMD in China in 2025). Any host shipping EVS breaks those terms and GPLv2 section 7 / GPLv3 section 12. Every audio path therefore depends on users building EVS themselves, which cuts reach sharply: many operators will stop at 'text only'.
- [licence] Relicensing from GPL-3.0-only to GPL-2.0-or-later needs every author's consent. martynw's GPL-3.0 contrib code and KoryoFront's unlicensed code cannot be ported without written grants. The KiwiSDR DRM glue files have no licence header. The character model (Wikipedia CC BY-SA) and the NC-trained speech models carry their own terms. Tracked 3GPP tables and patch context in this repo must not leak into contributions.
- [upstream] All four target projects have one maintainer or are short of reviewers. KiwiSDR: jks re-implements outside PRs, develop has diverged, no release since Jul 2026. DecDRM: no external PR merged, no commits since 17 Nov. Dream: required reviews never arrive (PRs #50, #51), and contributors fork away (rafael2k). OpenWebRX+: one maintainer who often rewrites contributions. Timing and form are at their discretion.
- [upstream/policy] Maintainers may refuse code that recovers a per-group XOR keystream as 'breaking encryption'. DecDRM already labels the stream 'likely encrypted' and removed its EVS build. OpenWebRX+ stresses 'unencrypted' TETRA and keeps mbelib out of its images. A counterpoint for the discussion: FAC/SDC signal no conditional access (3,832 CRC-valid FAC blocks with CA flags 0, no SDC type 2). Mitigation: lead with codec-free, key-free recognition and export PRs, and offer the key layer as a separate switch.
- [upstream] Single-broadcaster scope. A mode for one DPRK service may be judged too niche. Generic framings (a DRM data-service export or plug-in interface) are more acceptable but more work. The broadcaster can change the service ID, framing or masking at any time, leaving station-specific code in upstream trees stale. UA 0x000 is a reserved value, so detection must be structural and fail quietly.
- [legal, operators] South Korea: the National Security Act (Article 7, on producing or distributing 'enemy-benefiting' material) and rules on North Korean materials may make it risky for a South Korean public receiver operator (e.g. the Daegu HL5NTR Kiwi) to relay decoded DPRK speech or text to anonymous web users, or to archive it. Listening alone is reportedly tolerated but not clearly lawful. From knowledge, not verified; needs Korean legal advice. Mitigations: decode features default to off with an admin toggle in KiwiSDR and OpenWebRX+, OpenWebRX+ background recordings kept local and opt-in, and no public hosting of decoded programme audio by this project.
- [legal, general] It is unclear whether the XOR mask counts as a technological protection measure under anti-circumvention law (US DMCA 1201, Korean Copyright Act, EU InfoSoc). South Korea may treat North Korean broadcast works as copyrighted. Sanctions regimes (e.g. US OFAC DPRK rules) are believed to exempt informational materials. All from knowledge, not verified. The receive-only, free-to-air framing helps but is not a legal opinion.
- [technical] CPU on KiwiSDR. Every KiwiSDR 2 and both public South Korean Kiwis are single-core Cortex-A8 BeagleBones, where Dream already runs cooperatively and locks out other users. EVS on top was extrapolated at 10-25% of the core, not measured. Listener v3 cannot run there. DRM lock_set is refused on busy Kiwis (Daegu showed 7 of 8 users), and RSCI flows only while DRM holds the lock.
- [technical] Audio quality and coverage. Only role-0 words are exact (keyed eSTOI 0.411, against a 0.60 intelligibility target). Listener v3's 0.699/0.750 eSTOI comes from development data and heavy Python. Complete groups cover only 22-33% of the time. A mainstream receiver playing garbled, gappy speech may be judged not ready and will draw support questions to the host maintainers.
- [technical] RSCI/UDP path. It needs a publicly reachable UDP listener for remote Kiwis. The Kiwi RSCI box is open to any DRM-panel user (a possible abuse vector jks may later restrict), and the feature is labelled 'for experimenting'. UDP loses packets (3 of 223 at 75x replay), so PFT or gap handling is needed. Untested so far on a live Kiwi and on the OpenWebRX+ PPA dream over stdin in real time.
- [technical] Dream variant drift. KiwiSDR embeds 2.2.1 with Kiwi edits; OpenWebRX ships 2.1.1; OpenWebRX+ ships a wwek 2.2 fork; this repo pins MMJEE 2.3.0; upstream has main 2.4.0pre0, qt6 and dream-mjf. DataDecoder.cpp is stable across them, but DrmReceiver.cpp, main.cpp and audiofilein are not, and the repo's offline-input and signalling-observer patches already fail on main. Each host's hook must be redone, not cherry-picked.
- [technical] Merge correctness. Counters exist only in phase-0 units, so phases 1 and 2 inherit them along one source's sequence. Header-position anomalies break that chain. Trailer-fragment alignment located 183 of 187 records, not all. Receiver latencies differ by seconds. A CRC false pass can inject wrong units; conflicting valid copies must be quarantined.
- [technical] Per-user process models (OpenWebRX+, KiwiSDR multi-core) multiply CPU per listener. Heavy stages must run once per frequency (background service or kcbsd), not once per user. In OpenWebRX the KCBS chain needs the HdAudio marker, or EVS wideband content is cut to the 8-12 kHz client rate.
- [operational] Forks do not reach operators. KiwiSDR auto-update wipes local patches; Dream has had no stable release since 2019 and downstreams lag; DecDRM users are few. Reach depends on upstream merges, and then on packagers (the PPA, KiwiSDR.files, Debian).
- [evidence] Several facts are unverified or second-hand. kiwisdr.com and forum.kiwisdr.com returned 503, so receiver counts come from the rx.linkfanel.net mirror and receiverbook (two different sources, not in conflict). The 2019 BBAI DRM CPU figure comes from search snippets. The KiwiSDR 2 on Raspberry Pi 5 claim is contradicted by the README. GitHub API access was blocked for one researcher. Small count differences between reports (str0 matching 212/213 versus 212/214 on the same 87 s capture) come from end-of-file and start-up records, not a real conflict. The licensing report's statement that KiwiSDR offers no external path is superseded by the KiwiSDR report's finding of RSCI output in v1.901+.

## Open questions for user

- Licence for the shared decoder: will you and the other authors license libkcbs as GPL-2.0-or-later (or MIT) instead of GPL-3.0-only? Should martynw's contrib/kcbsdrm code and anything derived from KoryoFront/kcbs2-drm-decode be kept out, or do you want to ask those authors for written grants?
- Scope upstream: should the first upstream contributions be codec-free and key-free (recognition, export, salvage), with key recovery and unmasking offered only after each maintainer says yes? Or do you want the key layer in from the start?
- Order: the roadmap says KiwiSDR, then Dream, then DecDRM. Do you accept the revised order: shared core and kcbsd with RSCI first (no upstream needed), then a small KiwiSDR recognition PR, DecDRM's codec-free PR, the generic Dream PRs, and the OpenWebRX+ mode, with in-Kiwi text decoding last?
- Language for the shared core: portable C99 that can be vendored into Dream and KiwiSDR, used by DecDRM through a -sys crate (my recommendation)? Or Rust with a C ABI, which would add a Rust toolchain to KiwiSDR's on-device builds and to Dream's qmake build?
- Should this project run a public kcbsd merge endpoint that receives RSCI from public Kiwis? That needs a reachable UDP host and courtesy to Kiwi owners, and raises the question of who hosts decoded DPRK audio and text.
- Legal: do you want legal advice on (a) distributing compiled EVS binaries, (b) asking ETSI for redistribution permission (only you can decide to contact them), and (c) the position of South Korean operators and listeners under the National Security Act? Should decode features default to off with an admin toggle in KiwiSDR and OpenWebRX+?
- Is it acceptable that no host will ship EVS audio, so the upstream result is 'service recognised, text shown, frames exported, bring your own EVS build'? Or should a non-upstream all-in-one package (kcbsd with build scripts) be the main way to listen?
- May I (or you) now contact maintainers (forum.kiwisdr.com or support@kiwisdr.com, the OpenWebRX Telegram chat, a DecDRM issue, a Drm-tools/dream issue)? This research phase forbade contact, and every PR route above recommends a discussion first.
- Should the Korean character model be retrained on data with a clearer licence, and published as a separate download with a provenance statement? Should the NC-licensed speech models be retrained on CC BY or CC0 data, or kept out of every host?
- Which Dream line should the Dream PRs target: Drm-tools main, the qt6 branch (most recent activity), SVN dream-mjf, or rafael2k/dream?
- By 'OpenWebRX', do you mean OpenWebRX+ (luarvique, active, about 93% of listed installs), or do you also want the dormant jketterl original? Should SDRangel be added as a fifth host?
