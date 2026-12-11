# Review note: PWxDev/kcbs2-drm-player (head `b9bc227`, tag `v0.1.4`), 2026-12-11

A look at a group member's KCBS-2 player, made to see what it does well that this project can learn from, and what
we should keep in mind when we prepare our own upstream work. The owner asked for it, and decided on 2026-12-11 to
commit it ([`owner-decisions-2026-12-11.md`](owner-decisions-2026-12-11.md), item 4). It describes the repository as
it stood at the head named above. It is not an audit and not legal advice. Their project is theirs: nothing here asks
them to change anything, and no one has contacted them on the project's behalf.

**Scope and clean room.** Read: README, HISTORY, ACKNOWLEDGMENTS, CHANGELOG, the build files, CI, the public headers
and the application layer (`src/`). Not read, by our clean-room rule (M1 report D6): `core/*.cpp`,
`core/kcbs_text_keys_data.h`, `core/dprk_acelp_tables.h`, `third_party/evs` and `third_party/dream/src`; their names
and sizes were listed only. Anything the review states from memory, rather than from a file, is marked "unverified".

**Credit.** Their `core/dprk_text_keys.h` says the single-group text-key solver was "ported from skgsara/kcbs-drm", and
their ACKNOWLEDGMENTS credit this repository's data branches, measured masks and several findings. The owner is fine
with this credit (owner decisions 2026-12-11, item 2). For our part of that port, `scripts/group_text_keys.py` is now
also offered under GPL-2.0-or-later (owner decision 2026-12-11, item 4; sidecar notice
`scripts/group_text_keys.py.license`), which matches their project licence. That grant covers only our own file.

## 1. What it is

- A standalone C++17 desktop DRM receiver and player for KCBS-2 (3205 and 6140 kHz), using GLFW, OpenGL 3, Dear ImGui
  1.87, PortAudio and FFTW3, extracted from the author's SDR++ fork. Dream runs in-process as the DRM demodulator. A
  KCBS stage takes 716-byte data units, recovers the text-tail key, unmasks role 0 and role-1 bytes `j0..j4`, runs
  per-mode solvers for hidden-role bytes (TCX20, ACELP, HQ) and decodes with a statically linked, modified 3GPP EVS
  decoder.
- IQ inputs sit behind one `IqSource` interface: raw `.cf32`, `.cs16` and `.cu8` files, FLAC/WAV/OGG through a
  dynamically loaded libsndfile (UberSDR iq48 FLAC, KiwiSDR IQ WAV), RTL-SDR, UHD/B210, Airspy HF+ and HackRF (each
  loaded at run time), and network IQ from UberSDR (WebSocket iq48), KiwiSDR (WebSocket SND IQ) and `rtl_tcp`.
- DSP before Dream: NCO shift, cascaded windowed-sinc decimators to at most 192 kHz, Speex resampling to 48 kHz and a
  switchable 129-tap channel low-pass filter.
- UI: spectrum and waterfall, constellations, channel impulse response, sync indicators, a 4-role by 120-group EVS
  mode timeline, a Korean subtitle log, WAV recording and persistent settings.
- CLI: `--list-backends` probes the optional libraries; `--verify-iq <file>` decodes a file headless and prints one
  `key=value` summary line; `-V` prints build provenance.
- Not in scope there: per-packet salvage (input is whole data units), multi-receiver merge, RSCI/MDI or KCBX input,
  G.192/MIME output, a status socket, or a build without EVS, FDK-AAC or the embedded key model. It is a
  single-receiver GUI application, which is a different goal from our `kcbsd`.

## 2. Ideas worth learning from (ideas only; we reimplement and copy no code)

| idea | where in their tree | what it means for us |
|---|---|---|
| A small IQ-source interface: start(callback)/stop, tuning and gain, sample rate, capability flags (seekable, progress, pause, loop, speed) and a readable status text; each backend has a plain config struct | `src/sources/iq_source.h`, `iq_source.cpp` | A model for `kcbsd`'s input adapters. Ours also needs a source id, a receive time per block, sequence and gap reporting, and end-of-stream versus disconnect, which merge and status JSON depend on |
| A tiny cross-platform dynamic loader with per-OS candidate names, `RTLD_LAZY` with `RTLD_LOCAL`, typed function pointers and clean degradation when a library is missing; `--list-backends` reports what was found | `src/platform_dynlib.h`, `src/main.cpp` | The loader our user-built EVS plug-in needs, and a `--version` line such as `keys: yes/no; evs: yes/no` for host feature probes |
| EVS build hygiene: three EVS global tables renamed with `-D` (our reading, unverified: to avoid clashes with same-named FDK-AAC symbols); EVS compiled with `-ffp-contract=off` (our reading, unverified: so FMA contraction does not change float results) | `core/CMakeLists.txt` | Goes into our EVS build recipe and plug-in design: `-ffp-contract=off`, `RTLD_LOCAL`, `-fvisibility=hidden` and an export list of only the plug-in entry points. Our plug-in uses the unmodified reference decoder |
| A headless regression mode: replay faster than real time with blocking backpressure, stop after a set time, print one machine-readable summary line, set an exit code; a CI smoke test (`--list-backends`) after each build | `src/main.cpp`, `src/player_controller.cpp`, `.github/workflows/ci.yml` | The shape for `kcbsd --replay/--verify`. Our pass criterion should be golden-vector equality (stream hashes, accepted and rejected keys, CRC-verified text records, per-group state map), plus build provenance in every record |
| Two queue policies: unpaced (faster than real time) file replay blocks (no loss); real-time-paced playback and live sources drop the oldest chunk at a fixed depth (96 chunks) and count drops; the UI reads a lock-protected snapshot | `src/player_controller.cpp`, `.h` | Matches our ring-buffer design; make the policy explicit (by pacing, not only by input type), and put per-source drop and gap counters in status JSON |
| Dependency-light network IQ clients for UberSDR, KiwiSDR and `rtl_tcp` | `src/sources/net_iq_source.cpp` | Protocol notes for IQ inputs without Python tools. UberSDR is missing from our upstream-hosts study and may deserve an input adapter. Our plan still prefers RSCI from the KiwiSDR DRM extension |
| Channel conditioning before Dream for wideband SDR IQ; their CHANGELOG reports an adjacent AM carrier overloading Dream's AGC until a channel filter was added | `src/dsp_ddc.cpp`, CHANGELOG v0.1.3 | Document or apply a channel low-pass filter before Dream when the IQ is wider than the DRM channel |
| A telemetry set: sync flags, FAC/SDC counts, SNR, offset, input and audio health, keyed-group counts by source, per-mode frame counts, per-stage solve times, and a compact per-frame mode byte for a timeline | `core/engine.h`, `core/dprk_evs.h`, `src/ui_app.cpp` | Candidate fields for our status JSON. One lesson: a single "decoded" bit mixes exact, estimated and concealed frames, so our exact, masked-unknown, partial, lost and estimated states stay distinct and no UI should show an estimate as decoded |
| A run-time on/off switch per solver stage on the decoder object | `core/dprk_evs.h` | `kcbsd` exposes per-stage switches whose defaults follow the registered findings (concealment default, committer off, no estimator), and status echoes which stages are active |
| Per-stage latency figures against the 1.2 s group budget | `core/dprk_evs.h`, README | Give each stage a deadline with fallback to concealment; report p50, p95 and max, and end-to-end latency from receive time to PCM |
| Build provenance from `git describe`, SHA and CI run number; a three-OS CI matrix; Windows DLL-closure packaging with a clean-PATH smoke test; a `.sha256` per artifact | `CMakeLists.txt`, `ci.yml` | A template for `libkcbs-core` and `kcbsd` CI. Our artifacts never contain EVS, FDK-AAC or the key model |
| A data-unit decoder entry point that carries the sample position of each unit | `core/dprk_evs.h` | Supports our push-unit plus metadata interface and carrying timing with every unit; ours adds a packet-OK mask (salvage) and a source id (merge) |

## 3. Claims we would verify before citing them

These are their claims, in their documents. We do not dispute them here; we note what we would need before quoting
them, because several touch questions our registered work measured differently.

- **"Bit-exact" 4-role TCX20 recovery** (HISTORY section 3, ACKNOWLEDGMENTS, `core/dprk_tcx_rt.h`). Our M1 policy
  conceals hidden TCX20 bytes on broadcast: in our work no hidden transform byte of roles 2 and 3 is recovered
  (protocol section 1), and our role-1 `j5..j8` committer ships off; the M1 registration did not test hidden-role
  TCX20 recovery. Their header defines success as at
  least one of roles 1 to 3 passing a canonical-termination check, and an arithmetic-coder termination check can be
  passed by wrong candidates. Would verify: per-role, per-byte exactness and the false-accept rate on synthetic frames
  with known masks and on real development audio with known masks, held out; then a listening comparison with
  concealment.
- **ACELP roles 2 and 3 at "98-100 %"** on Dec-6 captures, described as unseen (ACKNOWLEDGMENTS) and fresh (README);
  HISTORY section 5 reports them as a cross-date regression. HISTORY calls the figures pass rates, which read as the
  share of roles passing the solver's own confidence gate, not agreement with truth, and their ACKNOWLEDGMENTS list
  our Dec-6 data branches and measured masks among the work they build on. Would verify: per-byte
  exactness against truth on a capture whose masks were never used in training or tuning, and the false-accept rate.
- **HQ "H3 synthesis": LSD down 1.83 dB** (HISTORY section 5). In this project's listening, LSD and similar metrics
  ranked fill arms opposite to the ear, so an LSD gain alone is not evidence of better audio. Would verify: a
  listening comparison with concealment on received-but-unkeyed stretches.
- **About 94 % of non-idle superframes keyed** (HISTORY section 2). The denominator is not defined and no false-key rate
  is given; their accept margin (5.0) matches ours, and our solver keys about 89 % of received groups on the M1
  capture, so a similar figure is plausible but not compared on the same basis. Would verify: accepted, rejected and
  wrong counts against CRC-verified text records with our denominator.
- **"Blind-keyed" groups.** Their decoder header counts blind-keyed groups separately from text-keyed ones
  (`core/dprk_evs.h`); the only description in the files read is one header comment, "Keyless mode retains blind
  Role-0 search + sequential propagation" (`core/dprk_acelp_rt.h`); no method or figure is given. Before citing any such figure we would check
  agreement with text-derived keys and the false-accept rate.
- **Real-time figures** (about 330 ms ACELP plus 39 ms HQ per 1.2 s group). No machine is named and end-to-end latency
  is not given. Would verify: per-stage p50/p95/max and end-to-end latency on a named machine and on a Pi-class host.
- **KiwiSDR WebSocket IQ input.** The parser skips a 10-byte header; whether KiwiSDR IQ-mode packets carry a further
  GPS timestamp header is unverified here. Would verify: against the KiwiSDR client protocol, or a live lock through
  that input.
- **Names shared with this repository.** Several names they use (`vb05`, `E1`, `--drop static`, `h3`) also occur in
  this repository's earlier work; their acknowledgments already credit this repository. Our clone is shallow (depth
  1), so we did not check their commit dates.

## 4. Points to keep in mind for our own upstream work

These are facts about their tree that bear on choices we make, not requests to them.

- **3GPP EVS in distributed binaries.** Their repository carries the EVS reference source (262 files, some modified
  for build guards and for thread-local hooks that export internal decoder state), and their CI attaches binaries with
  EVS built in to GitHub releases. Their README takes the view that redistribution permission needs checking before
  commercial distribution. Our own licence conclusion
  ([`upstream-hosts-2026-12-05.md`](upstream-hosts-2026-12-05.md)) is stricter: no EVS source or binary in anything we
  distribute or propose upstream, with users building EVS themselves behind an MIT plug-in wrapper. The owner
  confirmed this care on 2026-12-11 (owner decisions, item 3). Because upstream maintainers may see both projects, our
  documents state our rule plainly and do not point users to EVS-bearing builds.
- **FDK-AAC.** Their binaries also link FDK-AAC statically for ordinary DRM stations. KCBS needs no AAC decoder, and
  our work carries no FDK-AAC.
- **Licence lineage.** Their README licenses `core/` and `src/` as GPL-2.0-or-later. Their HISTORY names KoryoFront
  and martynw's work as sources for the text-key solver, and their `core/dprk_text_keys.h` names this repository. Our grant covers only our own
  `scripts/group_text_keys.py`. For our new shared core, the two-person clean room (M1 report D6) keeps every outside
  lineage out, and no one on our side reads their `core/*.cpp` or embedded data headers.
- **Release notices.** Their release packages hold the GPL-2 text but no third-party notice files for the bundled
  libraries. Our packaging should ship every bundled library's licence text from the start.
- **Embedded models.** A 3.6 MB source header holding the text-key model and a 642 KB header of ACELP tables are
  compiled into their binary, and their
  documents do not say what data they were trained on. Our plan ships models as separate downloads with their data
  licences stated (CC BY-SA text for the key model; non-commercial speech data for some speech models), and keeps the
  model licence separate from the code licence.
- **Our registered data in their development.** Their ACKNOWLEDGMENTS list our data branches, including the M1
  registered blocks, and our measured masks among the work they build on, and their HISTORY and README report a
  "cross-date regression" on blocks 1 and 2. Their results on those blocks are
  therefore not independent confirmations of ours. If we ever adopt a parameter or model of theirs, our registered
  blocks would no longer be clean for a confirmatory test and fresh captures would be needed.
- **Network security, if we write similar clients.** Their `wss` client does not verify the server certificate or host
  name and has no reconnect. Ours should verify TLS and reconnect with backoff.

## 5. Files read

From their repository at `b9bc227`: `README.md`, `HISTORY.md`, `ACKNOWLEDGMENTS.md`, `CHANGELOG.md`, `LICENSE` (first
40 lines), `.gitignore`, `CMakeLists.txt`, `core/CMakeLists.txt`, `.github/workflows/ci.yml`, `core/engine.h`,
`core/dprk_evs.h`, `core/dprk_text_keys.h`, `core/dprk_tcx_rt.h`, `core/dprk_hq_rt.h`, `core/dprk_acelp_rt.h`,
`src/main.cpp`, `src/platform_dynlib.h`, `src/player_controller.h`, `src/player_controller.cpp`, `src/dsp_ddc.h`,
`src/dsp_ddc.cpp` (first part), `src/audio_out.h`, `src/ui_app.cpp` (selected ranges), `src/sources/iq_source.h`,
`src/sources/iq_source.cpp`, `src/sources/net_iq_source.h`, `src/sources/net_iq_source.cpp`,
`src/sources/file_source.h`, `src/sources/file_source.cpp`, `src/sources/rtlsdr_source.cpp` (first 80 lines),
`third_party/dream/UPSTREAM.txt`, `third_party/dream/SDRPP-NOTICE.md`, `third_party/dream/AUTHORS`,
`third_party/dream/sources.cmake`, `third_party/speexdsp/UPSTREAM.txt`, `third_party/speexdsp/COPYING` (head),
`third_party/fdk-aac/NOTICE` (first 60 lines), `third_party/fdk-aac/SDRPP-NOTICE.md`. Names and sizes only, contents
not opened: `core/*.cpp`, `core/kcbs_text_keys_data.h`, `core/dprk_acelp_tables.h`, `third_party/evs/**`,
`third_party/dream/src/**`, `third_party/imgui/*`.
