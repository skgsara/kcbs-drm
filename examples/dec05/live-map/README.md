# Live any-source receiver: pipeline map · December 5

A desk-and-bench map by a research workflow (readers: input, Dream, transport, keys, solvers, render, protocols; one synthesis). It read the code, ran offline experiments on the December 4 development recordings, and connected to no live receiver. Order of work agreed with the owner: music coverage comes before the live receiver and any upstream contribution; this map is kept for that later design. Related: [upstream host study](../../../docs/upstream-hosts-2026-12-05.md).

**Prototypes kept from scratch** (`prototypes/`, not wired into any build, unreviewed):
- `dream-stream-input.patch`: about 20 lines in `FileTyper.cpp` and `audiofilein.cpp` so Dream reads a FIFO or stdin; the workflow found its output bit-identical to file mode on 20–180 s streams. Not soak-tested.
- `incremental.py`: the salvage counter/phase rules as a 4-record sliding window; byte-identical to `salvage_msc_packets.py` on three dumps in the workflow's check.
- `causality.py`, `partial.py`: checks of causal (no-lookahead) text keys and partial-group behaviour on JL1EDU.

## Pipeline map

End-to-end map, from IQ source to audio. File:line references come from the stage reports. Where I re-checked something myself it is marked [checked].

S0 SOURCES (protocols, input)
- Only one live client exists in the repo: UberSDR iq48 in scripts/record_ubersdr_iq.py. grant:44-55 does an HTTPS POST to /connection. open_stream:103-111 opens wss with mode=iq48, format=pcm-zstd, version=4. copy_packets:58-100 decodes each packet with work/ext/ka9q_ubersdr/clients/python/pcm_v4.py:PCMv4Decoder.decode_packet_le into int16 LE I/Q at 48 kHz, about 320 pairs per packet (6.67 ms). Each packet carries a station timestamp in ns.
- The output is a fixed-length WAV opened 'xb'. examples/dec03/capture/record_loop.sh restarts the recorder every 1200 s, which leaves 4.5-6.5 s gaps, and 13-30 s after a drop.
- No client code exists for KiwiSDR, OpenWebRX+, rtl_tcp, SoapySDR, SDR++, GQRX or SDRconnect. Their formats were mapped from upstream sources only:
  - Kiwi: about 11999.03 Hz, big-endian int16, with a GPS stamp.
  - rtl_tcp: cu8, drops buffers silently.
  - SDR++ and GQRX: headerless UDP/TCP int16 at 48 kHz.
  - OWRX+: ADPCM plus AGC.
- pcm_v4_native.c is referenced at pcm_v4.py:786 but is not vendored [checked: the directory holds only pcm_v4.py]. Decoding is therefore pure Python, costing 0.27-0.7 of a core per stream.

S1 NORMALISE / CHANNELISE (input)
- Target format: 48 kHz stereo PCM16, I left and Q right, DRM channel at 0 Hz (Dream -c 6, Settings.cpp:666-671), RMS 50-3200 LSB, channel inside about -1..+12 kHz.
- The routing in receive_drm_iq.py:405-458 is whole-file:
  - 12 kHz ±3 Hz or 48 kHz inputs go to demod_iq_window.
  - .cs8 goes through resample_iq.convert_cs8:68-88.
  - .cf32 and any other rate go through extract_iq_channel.extract to 12 kHz float (Kaiser FIR, 3 ms delay).
- Reusable DSP: channel_filter (extract_iq_channel.py:23-31), the absolute-index mixer (resample_iq.py:68-88) and derotate (track_drm_pilots.py:55+).
- The recovery passes are whole-file computations and optional: pilot centring (track_drm_pilots.pilot_offsets), the clock survey and correct_rate (drm_sample_clock_measure.py:168-217, drm_sample_clock.py:22-141), narrow lines (drm_narrow_lines.py) and the 3-profile and reacquire unions (receive_drm_iq.py:202-402).
- Hard requirement from the dream stage, exp4: deleting 20 ms or more of samples forces a resync (about 4 s outage, 6-8 records lost). Gaps must therefore be zero-filled with the exact sample count.

S2 DREAM (dream)
- Invocation: `env KCBS_DUMP_MSC=… DREAM_FILE_OFFLINE=1 build/dream-src/dream -c 6 --sigsrate 48000 -m 1 -f iq48.wav [--mlciter k]`, with a per-cwd Dream.ini profile (demod_iq_window.py:190-209).
- Dream is single-threaded and causal. It runs at RTF 0.0101, uses 16.7 MB RSS, and needs 1.2% of one core when paced in real time.
- Output: one record per 400 ms DRM frame, `<u32 LE 728><4×182-byte packets>`, written with one write() per record and fflush'd (DataDecoder.cpp:69-94, inserted by build/apply_kcbs_patch.py). The dump is opened 'wb' lazily at the first frame. Records carry no timestamp.
- Cold start: the first record appears after 2.25-3.0 s of input. In steady state a record is emitted about 0.4 s after its frame ends.
- The stock binary cannot read a FIFO, stdin or raw input: FileTyper probes (FileTyper.cpp:48-93) plus the seek probe (audiofilein.cpp:150-165). A roughly 20-line patch prototyped in scratch fixes this with bit-identical output: /tmp/claude-0/s/874799866746/scratchpad/live-understand/dream/stream-input.patch [checked: present, binary built].

S3 TRANSPORT (transport)
- Each record's 4 packets carry header byte, 179 payload bytes and a CRC16. The 4 payloads concatenated give a 716-byte DU with its own CRC in du[714:716].
- phase = du[1]>>4. The counter is du[664:668], and is meaningful only in phase 0.
- salvage() (salvage_msc_packets.py:71-187) assigns counters with rule (a) standalone phase 0, rule (b) a 0/1/2 run, and rule (c) a 0/1/2/0 run. It pools packets by (c, p, q) and quarantines any conflict. Outputs go to transport/data_units.npz (counters, phases, du), groups.npz and packets.npz.
- Batch only, run once after Dream exits (receive_drm_iq.py:101-108). A 4-record sliding-window port in scratch (transport/incremental.py) is byte-identical at 7.5-11.4 µs per record.
- Phases 1 and 2 carry no counter, so assignment must happen per source, before any merge.

S4 MULTI-SOURCE MERGE
- merge_transports.py:107-141 rejects a (c, p) present in two sources with different bytes. keyed_listen.load_transport:52-66 keeps the first copy.
- [checked] jl1edu-220059Z and edo-220757Z share 204 coordinates, all 204 byte-identical. The DU-level union has 2029 DUs, 818 groups and 552 complete.
- Inside the overlap window, counters 44406436..44407058:

  | | Complete groups | Accepted groups |
  |---|---|---|
  | jl1edu alone | 132 | 121 |
  | edo alone | 185 | 171 |
  | Union of both | 279 | 255 (from work/reflabel/merged-2200/keyed/keys.npz) |

S5 TEXT KEYS (keys)
- group_text_keys.solve_and_audit:372-425 makes 2 passes. Pass 2 adds prev_unit from c-1 and next_unit from c+1 (lines 319-337) [checked].
- Model: frozen models/kcbs-text-keys-v1.npz, 309 MB RSS.
- Acceptance (line 415 [checked]) requires choice >= 0, all 3 phases (min_phases=3) and margin >= 5, or the idle message.
- The audit is role0_flags (group_key_audit.py:101-126), which runs a traced EVS decoder.
- Cost about 0.13 s per group. Output: keys.npz (ks (G,16), accepted, present, …).
- keyed_listen.keyed_timeline:79 builds per-group G.192: role 0 exact, role-1 fill, everything else erased. It is per-group exact (same SHA-256).

S6 FROZEN v3 SOLVERS (solvers)
- examples/dec03/live-v2/hidden_listen_v2.py:55-110 rebuilds the keyed stream and checks its sha256, then builds live.npz with hidden_listen.live_groups (accepted & present.all(1), indexed by file-local gid). It shells out to the solvers under `--python python3` (line 43 [checked]):
  - lsf_joint.py: 65,536-key sweep in 2 rounds plus top-32 chain re-decodes and the v3 re-ranker. Role 2 must finish before role 3.
  - pitch_solve.py
  - gain_solve.py: train() costs 20.7 s at each start.
- Group-independent, verified on 1- and 5-group slices. The only exception is null_max, whose RNG is seeded by gid.
- Cost: lsf_joint 2.43 s per role per group, about 4.7-5.1 s per group, single process.
- Needs system python3 with numpy 2.5.3 and sklearn 1.9.1. venv311 has numpy 1.26.4 and sklearn 1.5.2 [checked].

S7 SLOT POLICY (render)
- examples/dec04/scheduler/scheduler.py:126 schedule() calls frame_policy.decide:109-137 for each slot. All donors and templates lie inside the same group.
- Driven per group with solver dicts re-indexed from gid to counter, it is bit-exact with keyed.192 (gate none) and solver_p_g.192 (gate v3), at 0.36 / 1.1 ms per group.
- G.192 writer: group_key_audit.write_g192:75-83. It takes a path, so streaming needs a file-object variant.

S8 EVS DECODE (render)
- work/evs_gcc_independent/EVS_dec -q 32 runs at RTF 0.037-0.041, and 0.072-0.076 during long erasure runs. It reads seekably (io_dec.c:280, bitstream.c:1296).
- On a pipe it works with a primer (2-byte sync word plus any good 264-bit frame), bit-identical over the full 1159.2 s. Verified on glibc 2.39 only.
- PCM must go to fd 3, because stdout carries text.
- Persistent alternative: scripts/evs_candidate_decoder.c with the evs_candidates.CandidateDecoder client. RTF 0.024, fork-based CHECKPOINT/RESTORE, 5-group rollback verified bit-exact. Linux only.

S9 SINKS (render)
- ffmpeg 6.1.1. Measured cost: Opus RTF 0.014, FLAC 0.002, MP3 0.0055.
- Tested: rolling FLAC segments, sample-exact, and an HTTP Ogg/Opus stream via -listen 1, which serves a single client and blocks the pipeline until one connects.
- Untested: Icecast, HLS, and alsa/pulse playback (no audio device here).

CLOCKS
- Counter clock: T(c) = 1795934381.232 + (c-44000000)·1.2 (examples/dec04/streams/analyse_probe.py:39 [checked]).
- [checked] jl1edu sample 0 is at UNIX 1796421660.443 (receipt: first timestamp at sample 2880 = 1796421660.503). The first transport counter, 44406093, has T(c) 32.4 s later. The dream stage places that counter's phase-0 frame at about T(c)+2.6..3.0 s of station time.
- So RF arrival lags T(c) by about 2.6-3.0 s (one receiver, ±0.25 s).
- edo sample 0 is at UNIX 1796422079.377, which is 418.9 s after jl1edu sample 0.

## Feasibility by stage

### S0 source adapters (UberSDR, KiwiSDR, rtl_tcp, raw stdin/TCP/UDP, SDR++/GQRX, SoapySDR, files)

- **Streamable today.** Partly. The UberSDR protocol code exists (grant, open_stream, copy_packets) but writes fixed WAVs; it needs a generator refactor. No code for the others. websockets is only in work/venv-rec.
- **Causal context.** None: per packet. UberSDR 6.7 ms; Kiwi about 43 ms (inferred); rtl_sdr 54.6 ms buffers.
- **Realtime factor.** PCMv4 pure-Python decode 0.27 (escape-packet proxy) to about 0.6 (upstream figure) of a core per iq48 stream; holds the GIL
- **Minimum latency.** 1 packet plus a network jitter buffer (not measured; live connections were not allowed)
- **Work needed.** (1) Refactor the UberSDR client into a generator yielding (iq, timestamp_ns, sample_offset), with reconnect and backoff. (2) Native PCMv4 (C source not vendored) or one process per stream. (3) Kiwi client (reimplement; kiwiclient has no licence). (4) rtl_tcp client. (5) Generic raw adapter with declared format, rate and offset (cu8, cs8, cs16le/be, cf32). (6) kiwi-wav and SigMF readers.

### S1 normaliser / channeliser / gap filler

- **Streamable today.** No. The DSP exists only inside whole-file drivers (extract_iq_channel.py:41-125, resample_iq.py:27-88), which need a total length, seek and stat checks.
- **Causal context.** About 3 ms FIR group delay plus block size; no future samples needed. Gap zero-fill needs per-packet sample offsets or timestamps.
- **Realtime factor.** 0.0008 (48k pass-through); 0.0025 (12k to 48k); 0.05-0.165 (0.77-2.4 Msps via resample_poly); 0.46 for the existing single-stage 14,401-tap FIR at 2.4 Msps CF32
- **Minimum latency.** About 3 ms plus one block (for example 100 ms)
- **Work needed.** Stateful block processors: phase-continuous mixer, polyphase decimator, output 48 kHz cs16 at DC, level control to 200-3000 LSB RMS, exact zero-fill of gaps (Dream resyncs after 20 ms or more of deleted samples), multistage decimation for high rates. Fractional Kiwi rates (11999.03 Hz) either resampled or left to Dream's tracking (12k ±3 Hz is accepted today; not verified over long runs).

### S1b recovery passes (pilot centring, sample-clock correction, narrow lines, 3-profile diversity, reacquire windows)

- **Streamable today.** No. Every pass is a whole-file median or survey with stat and length guards.
- **Causal context.** Pilot: 2 s windows. Clock survey: at least 128 s (120 s failed, 1200 s qualified). Narrow lines: whole-file median plus 8 s zero-phase look-ahead. Diversity: independent Dream instances, causal.
- **Realtime factor.** All under 0.01 per pass. Each extra Dream profile instance costs about 0.012 core.
- **Minimum latency.** Not needed on the main live path: Dream tolerates ±1 kHz offsets (single slice) and tracks rate. Diversity profiles add no latency when run in parallel.
- **Work needed.** Live v1: run 2-3 Dream profile instances in parallel per source (wiener, linear-time, linear-time-modmetric), each from its own cwd and Dream.ini, and union by (c,p). Optional: sliding pilot or clock estimates, or a configured -22 ppm. The streaming value of these passes is unmeasured.

### S2 Dream demodulation

- **Streamable today.** Stock binary: no. FIFO or stdin crashes, spins or hangs (FileTyper probes plus the seek probe); a growing file stops at its length at open. Scratch patch (stream-input.patch, about 20 lines in 2 files): yes, bit-identical to file mode, progressive output, idle while stalled, rc 0 at writer close. Not in the repo.
- **Causal context.** Strictly causal. Holds at most 1 frame. Cold start 2.25-3.0 s. Resync after deleted samples: about 4 s and 6-8 records lost.
- **Realtime factor.** 0.0101 offline (180 s in 1.81 s); 1.2% of one core paced in real time; 16.7 MB RSS
- **Minimum latency.** About 0.4 s after a frame ends (0.8 s after its first sample); a 3-phase group is out about 0.4 s after its last frame
- **Work needed.** Commit the patch as a fifth build patch, preserving CRLF in FileTyper.cpp and the marker strings checked by receive_drm_iq.offline_dream. A supervisor that restarts Dream on EOF with a new dump path (the hook opens 'wb'). Dump to a stdout pipe (verified atomic 732-byte writes) or a per-instance file. Without the patch, only chunked finite files are possible.

### S3 per-source transport (counter and phase assignment)

- **Streamable today.** No in the repo (salvage reads whole dumps; records() is not resumable). Yes as a scratch prototype: incremental.py is byte-identical to salvage on 3 dumps.
- **Causal context.** Phase 0: 0 lookahead. Phase 1: up to 2 records. Phase 2: up to 1. Prototype finalises 3 records (1.2 s) late. Optional frame clock: 0 lookahead once anchored, but it must re-anchor after any resync.
- **Realtime factor.** About 2e-5 to 8e-5 (7.5-37 µs per 400 ms record)
- **Minimum latency.** 0-0.8 s after the record (exact rules); the group is final when the next phase 0 arrives
- **Work needed.** Port the salvage rules into a record-at-a-time state machine with a resumable tail reader. Emit (source, c, p, du, record_idx, arrival_ns). Optionally add the frame clock (+17% DUs and +9.6% groups on Dec 4; 136/136 cross-receiver confirmations), but it contradicts the convention at trace_transport.py:23 and needs segmenting at arrival gaps.

### S4 multi-source merger / group store

- **Streamable today.** No (merge_transports.py and load_transport work on finished npz files). The logic is trivial.
- **Causal context.** A group completes when its last phase arrives from any source, so the slowest useful source sets completion time. Conflict detection is open-ended.
- **Realtime factor.** Negligible
- **Minimum latency.** Equal to the latest contributing source, bounded by a playout deadline D
- **Work needed.** In-memory (c,p) to du store with first-wins, a byte-compare log for later copies (204/204 identical on Dec 4) and a per-counter deadline from the counter clock. Publish group-complete and group-deadline events. Optionally a packet-level merge (+0.2% with current rules; +2.5% with the frame clock).

### S5 per-group text keys and keyed timeline

- **Streamable today.** The functions yes (solve_group, role0_flags, keyed_timeline work on any slice); the driver no (keyed_listen.py works on the whole file).
- **Causal context.** Causal (pass 2 with prev_unit only): same 225 accepted on jl1edu, 224/225 identical in all 16 bytes, 1 differs in ks[14] only. File-exact: needs c+1 (one group, 1.2 s) or a timeout.
- **Realtime factor.** About 0.11 (0.13 s per group on one core); model 309 MB RSS, loaded once
- **Minimum latency.** About 0.13 s after group complete (causal); +1.2 s plus timeout for file-exact keys
- **Work needed.** Per-group wrapper around solve_group plus role0_flags plus the acceptance logic copied from group_text_keys.py:405-416, run in a persistent process. Choose causal or lookahead mode. Only jl1edu was tested; repeat on edo.

### S6 frozen v3 hidden-role solvers (lsf_joint, pitch_solve, gain_solve)

- **Streamable today.** The solvers are group-local (1-group slice is bit-exact), but the driver hidden_listen_v2 is whole-file (sha check, gid indexing, batch subprocesses).
- **Causal context.** One complete accepted group, no neighbours. Role 2 must finish before role 3.
- **Realtime factor.** About 4 single-core: 4.7-5.1 s per group (both roles) against 1.2 s of audio. Measured 4.9 s per group at load about 4.1; joint.log 4.71-5.11 s; a merged-2200 lsf_joint run (another agent's job) seen at 04:39 advanced 540 to 560 groups in 93 s = 4.65 s per group at load 1.3-1.8. pitch about 0.16 s per run; gain 17 ms per group plus 20.7 s train per process start.
- **Minimum latency.** About 4.9 s after keys (2.43 s per role, serial) when a worker is free
- **Work needed.** Persistent per-group workers under system python3, with the model and gain/pitch training loaded once. Index by counter, not gid. Seed null RNG by counter (picks unaffected). A worker pool sized to the accept rate: about 1.6 cores average at the 41% accept rate of the two-receiver overlap; about 3.9 cores at 100%. Optionally a persistent EVS decoder for the about 34 spawns per group per role (must stay bit-exact).

### S7 slot policy / G.192 assembly

- **Streamable today.** Yes in substance: scheduler.schedule on a one-group K is bit-exact with keyed.192 and solver_p_g.192. Needs counter-indexed solver dicts and a file-object G.192 writer.
- **Causal context.** One group (60 slots); all templates and donors are inside the group
- **Realtime factor.** About 0.001 (0.36-1.1 ms per group)
- **Minimum latency.** Under 2 ms after inputs are ready; audio leaves in 1.2 s bursts, so the player needs a playout buffer of at least 1 group
- **Work needed.** Live driver: at each group deadline emit 60 records (erasures when absent or unkeyed), append decisions.csv rows. gate v1 per-group use is untested.

### S8 EVS decode

- **Streamable today.** Yes with a primer: stock EVS_dec on a pipe is bit-identical over 1159.2 s (glibc 2.39 only), PCM on fd 3. Yes with the candidate decoder (needs an 11.7 s build, Linux only).
- **Causal context.** Zero-frame lookahead; state depends on the full history; a committed frame cannot be revised; a restarted decoder never re-converged within 60 s
- **Realtime factor.** Stock 0.037-0.041 (0.072-0.076 during long erasure runs); candidate 0.024
- **Minimum latency.** 18-27 ms per group (up to about 90 ms during erasure runs) plus up to 64 ms of stdio buffering (stock)
- **Work needed.** Feeder with a wall clock that never stalls (fread blocks). 74-sample delay compensation for the candidate decoder. Checkpoint per group if rollback is wanted. Decide whether live PCM must be bit-exact with file mode (archive tier).

### S9 output sinks

- **Streamable today.** Yes (ffmpeg pipelines tested for FLAC segments and single-client HTTP Opus)
- **Causal context.** None beyond the encoder frame
- **Realtime factor.** Opus 0.014, FLAC 0.002, MP3 0.0055
- **Minimum latency.** Encoder frame (20 ms Opus) plus segment_time for file consumers
- **Work needed.** A fan-out server (Icecast or HLS, untested); -listen 1 serves one client and blocks upstream. Local playback is untested (no audio device here).

## Blockers

- Stock Dream cannot take a live stream: FIFO and stdin crash, spin or hang (FileTyper.cpp:48-93 probe-opens three times; audiofilein.cpp:150-165 seek probe), and a growing WAV is read only up to its length at open. The fix (/tmp/claude-0/s/874799866746/scratchpad/live-understand/dream/stream-input.patch, about 20 lines) exists only in scratch. Without it, only chunked finite-file runs are possible, paying a 2.25-3.0 s cold start per chunk.
- v3 compute: lsf_joint costs 4.65-5.1 s per accepted complete group on one core (about 4x slower than real time). Groups are independent, but role 3 needs role 2, so per-group latency is at least about 4.9 s, and full coverage needs about 3.9 cores. That is the whole 4-core machine (shared with other agents; an lsf_joint job was using about 0.6 core during this synthesis). It is feasible at the Dec 4 accept rates (23-41% of counters, about 0.9-1.6 cores average) only with a backlog or deadline policy for bursts.
- The v3 model pickle needs system python3 (numpy 2.5.3, sklearn 1.9.1); work/venv311 has numpy 1.26.4 and sklearn 1.5.2 [checked]. A live system spans two interpreters (hidden_listen_v2.py:43 already shells to 'python3'), and gain_solve.train() costs 20.7 s per process start, so workers must be persistent.
- Every driver is whole-file: receive_drm_iq stat, length and 'Reached end of input' checks (lines 67-98, 469-472); salvage batch with mkdir exist_ok=False; keyed_listen load_transport and one-shot solve_and_audit; the hidden_listen_v2 whole-stream sha256 check and gid indexing; scheduler.main. New per-record and per-group drivers keyed by counter are required at every stage boundary.
- Phases 1 and 2 carry no counter (du[664:668] is valid only in phase 0), so counter assignment must run per source on that source's own record sequence before the merger. A central merger cannot place bare phase-1 or phase-2 DUs.
- Sample continuity: deleting 20 ms or more of samples makes Dream resync (about 4 s outage, 6-8 records lost); zero-filling costs only the overlapped records. rtl_tcp drops buffers silently, and GQRX and SDR++ UDP have no sequence numbers, so gaps on those sources are invisible and will cause resyncs.
- Stock EVS_dec needs a seekable input. A pipe works only with the primer trick, verified on glibc 2.39 only. Committed audio cannot be revised and a restarted decoder is not bit-exact, so late DUs are lost unless there is a playout deadline or the Linux-only candidate decoder's checkpoint and rollback is used.
- Source clients: only UberSDR exists, and its PCMv4 decoder runs in pure Python (no pcm_v4_native source or .so vendored; 0.27-0.7 core per stream, holds the GIL). venv311 lacks websockets, websocket-client and SoapySDR (not on PyPI). There is no Kiwi, rtl_tcp, OpenWebRX+ or raw-IQ adapter. Live protocol behaviour, latency and jitter were not verified, because connecting was not allowed.
- Dream's record stream during hours of live input is uncharacterised. It writes no records while acquiring, record index is not time, and resyncs drop records. This matters for the frame-clock option and for timestamping DUs.

## Candidate architectures

### A: Overlapping chunked offline runs with (counter, phase) dedupe (no C changes)

- **Outline.** Per source: a live reader (refactored record_ubersdr_iq or another adapter plus a streaming normaliser with zero-fill) keeps a continuous ring or growing 48 kHz cs16 WAV. Every H seconds it cuts a finished chunk WAV of length L = H + O, with O >= 4 s overlap (cold start 2.25-3.0 s plus 2 records of salvage context). It runs the unchanged demod_iq_window --whole-file (stock Dream, DREAM_FILE_OFFLINE=1), optionally 2-3 profiles in parallel, then salvage(transport_only) on that chunk's dumps. New (c,p,du) go into a shared group store: first-wins plus byte-compare across chunks and sources, the rule merge_transports already uses. Groups go to per-group keys (solve_group, role0_flags, accept logic), then a persistent v3 worker pool (system python3, counter-indexed), then scheduler.schedule on a one-group K, then EVS_dec with primer or the candidate decoder, then ffmpeg. Reuses almost everything as-is; only Python glue.
- **Latency.** Data for a group is available after the chunk containing it closes: at most H + O plus about 0.01·L of Dream time plus about 0.1 s salvage, on top of RF arrival (about T(c)+4.2-4.6 s for the group's last frame). For H=16, O=4: keyed audio about T(c)+10..25 s; v3 about 5 s more plus queueing. Smaller H cuts latency but repeats the about 2.4 s acquisition on every chunk (cheap at RTF 0.01).
- **Risks.** High, variable latency. Every chunk restarts acquisition and the channel estimator; DUs near chunk edges may be lost if O is too small (whether the cold-start loss falls at the start is answered by the dream report: it is at the start, plus at most 1 frame held at the end). Duplicate DUs across overlapping chunks are handled by dedupe, but a resync at a chunk edge can drop a group's context for rule (c). Reading a growing WAV races its header updates (record_ubersdr_iq.py:91). The v3 CPU blocker is unchanged. Good as a first deliverable and as the bit-exactness oracle, since each chunk is the validated offline path.

### B: Single-host streaming: patched Dream on a FIFO or stdin per source, incremental transport tailer, shared group store, per-group workers

- **Outline.** Each source has one process chain: adapter, then streaming normaliser (48 kHz cs16 at DC, level control, exact zero-fill from timestamps or sequence numbers), then the patched Dream reading '-f -' with a streaming WAV header (RIFF size 0xFFFFFFFF; verified with ffmpeg) or a FIFO named *.iq48. KCBS_DUMP_MSC=/dev/stdout or a per-instance file; optionally 2-3 Dream profile instances per source at 1.2% of a core each. Then an incremental transport: a port of the salvage rules as a 4-record window state machine (the scratch incremental.py is byte-identical), emitting (source, c, p, du, record_idx, arrival_ns). A central group store gives first-wins per (c,p), logs conflicts, and runs a per-counter deadline from T(c). On group complete: causal keys (prev_unit only), or wait for c+1 for file-exact keys. A keyed tier then runs scheduler.schedule with gate none and feeds a live EVS decoder within deadline D1. In parallel, a v3 tier sends accepted complete groups to persistent python3 workers (lsf_joint, pitch, gain, keyed by counter), then scheduler gate v3, then a second decoder with deadline D2 (candidate decoder with checkpoint per group so late phases within D2 can roll back). ffmpeg sinks (Opus or Icecast, FLAC segments). A Dream supervisor restarts on EOF or stall with a new dump path and re-anchors the transport.
- **Latency.** From the counter clock (jl1edu; web-SDR network lag not included or measured): phase-0 frame on air about T(c)+2.6-3.0 s; phase 2 emitted by Dream about T(c)+4.2-4.6 s; transport +0-0.4 s; causal keys +0.13 s; keyed audio starts about T(c)+5 s (+1.2 s for file-exact keys) plus a 1.2 s playout buffer. v3 tier: +4.9 s per group when a worker is free, so about T(c)+10-12 s, more under bursts (4.7 core-s per accepted group).
- **Risks.** The Dream patch must be committed and soak-tested; only 20 s to 180 s streams were tested. Behaviour over hours, after resyncs and network gaps, is unknown. v3 throughput needs about 1.6 cores average at the 41% accept rate and about 3.9 at 100%, so on 4 cores the v3 tier must drop or defer groups. Two interpreters (venv311 and system python3). The PCMv4 pure-Python decoder costs 0.3-0.7 core per UberSDR stream. Primer and fd-3 tricks are glibc-specific. Two audio tiers may confuse users. Supervisor complexity (one Dream per source per profile).

### C: Distributed edge/hub with DU shipping and three output tiers (live keyed, delayed v3, archive)

- **Outline.** EDGE, run by each operator near their SDR (KiwiSDR, UberSDR, rtl_tcp, a local SoapySDR or CLI pipe): adapter, normaliser, patched Dream (or chunked stock Dream as in A when the patch is unavailable), incremental per-source transport. It ships assigned DUs, or raw 728-byte records with per-source sequence numbers so the hub can assign, about 1.8 kB/s per source, to the hub over WebSocket or HTTPS with source ID, record_idx and arrival time. Each edge needs about 0.02-0.2 core (more for pure-Python PCMv4). HUB: group store keyed by (c,p) with first-wins plus conflict log and quarantine statistics per source (CRC plus 4 packet CRCs guard integrity); per-group keys; v3 worker pool sized to the hub's cores (or several hubs splitting groups by counter mod N, which is possible because groups are independent); scheduler; decoders. Three outputs: (1) live keyed stream with deadline D1 about T(c)+6-7 s; (2) v3 stream with deadline D2 about T(c)+20-30 s using the candidate decoder with checkpoint and rollback to absorb late phases and slow solver groups; (3) periodic archive re-render from the merged transport through the existing file pipeline (merge_transports, keyed_listen, hidden_listen_v2, scheduler), bit-exact with offline. Also usable on a single host (all edges local).
- **Latency.** Live keyed: as in B plus WAN delivery from the slowest useful edge (not measured; payload is tiny). v3 tier: fixed D2 (for example 20-30 s), making it robust to bursts and late sources. Archive: minutes, bit-exact.
- **Risks.** Operators must build and run the patched Dream on Linux (Windows untested; the candidate decoder is Linux only on the hub). Trust and abuse: a buggy edge could inject wrong but CRC-valid DUs (16-bit DU CRC); conflicts are only detectable when two sources overlap. Counter assignment at the edge relies on that edge's record continuity, and the frame-clock option adds risk at resyncs. Network and protocol work (auth, reconnect, backpressure) is large. Deadlines D1 and D2 need data on inter-source lag, which was not measured. Most components, CPU and v3 constraints are shared with B.

## Acceptance test ideas

- Replay harness: stream work/streams/probe-2000/iq/jl1edu-6140-20261204T220059Z.wav and edo-6140-20261204T220757Z.wav as 48 kHz cs16 at their true relative timing (sample 0 at UNIX 1796421660.443 and 1796422079.377, so edo starts 418.9 s after jl1edu), packetised like UberSDR (sizes and timestamps from each *.wav.timing.csv, about 150 packets/s). Speeds: 1x for latency tests, 4-10x for equivalence tests. Run with nice -n 5 and log uptime and per-process CPU.
- Single-source DU equivalence: live jl1edu alone must yield exactly the 920 DUs of work/reflabel/keyed/jl1edu-6140-20261204T220059Z/rx/transport/data_units.npz, byte for byte (architecture B: patched Dream plus incremental transport, both shown bit-identical in scratch). The same holds for edo (1313 DUs). For architecture A, report recall against the offline set as a function of chunk hop and overlap (H=16/30/60 s, O=3/4/6 s), require byte-identity on all shared coordinates, and list any extra DUs with their CRC status.
- Two-source merge: over the overlap counters 44406436..44407058, the live merged store must reach at least 279 complete groups and 1060 DUs (offline DU-level union; jl1edu alone 132, edo alone 185). Over the whole replay: 2029 DUs, 552 complete groups, 204/204 shared coordinates byte-identical, 0 conflicts.
- Keys equivalence: per-group live keys against work/reflabel/keyed/<name>/keys.npz. Causal mode: identical accepted set (225 for jl1edu, 318 for edo) and identical ks[0..10] on every accepted group; report ks[11..15] differences (expected: 1 group, 44406372 ks[14], on jl1edu). Lookahead mode: all 16 bytes and accepted flags identical. Merged replay: at least 255 accepted groups in the overlap window (work/reflabel/merged-2200/keyed/keys.npz).
- v3 equivalence: per-group live solver outputs, re-indexed by counter, against work/reflabel/v3/<name>/joint.npz, pitch.npy and gain.npy. k0, k1 and conf must be bit-exact; exclude null_max and null_q95 unless the RNG is seeded the same way. When the in-progress merged run finishes (work/reflabel/merged-2200/v3, not complete at 04:39 UTC), compare the merged replay against it too.
- Audio equivalence with an infinite deadline: the live G.192 stream must hash to 9e2fe8a2…2857 (gate none, jl1edu keyed.192) and to the v3 report's solver_p_g stream_sha256 685e9ecf… (gate v3). PCM must hash to c460bfcd… (keyed) and b612bced… (v3) after appending the 74-sample EOF pad. For edo: keyed 2fe501cf… / a17eb6d7…, v3 d9400197… / cd56c3a4…. Also hash each group separately so that, with a finite deadline, the only differences are the groups committed late.
- Latency and throughput at 1x: for every counter, log wall times for phase-0 DU arrival, group complete, keys done, v3 done and PCM written, relative to the replay position of T(c). Pass if keyed-tier p95 is within a target (for example T(c)+7 s) and the v3 backlog stays bounded over 1200 s with both sources, with deadline misses counted. Report CPU per stage, and the v3 core demand against the observed accept rate (23-41%).
- Gap and robustness injection: in one source, drop 50 ms, 500 ms and 5 s of packets, once with exact zero-fill and once without. Check that the merger still completes those groups from the other source, that the transport re-anchors (frame-clock variant) without wrong counters, that the Dream supervisor recovers after a forced EOF or kill in about 2.5-3 s, and that the DU set outside the affected spans still equals offline.
- Late-source test: delay edo by +2, +5 and +10 s relative to jl1edu. Measure groups lost at D1 and D2. With the candidate decoder, check that rollback re-renders any group completed before D2 bit-exactly (as in render's cand_test with a 5-group-late rollback), and that audio already played is never changed.
- Source-format conversion: transcode 60-180 s of jl1edu into (a) cu8 at 2.4 Msps with a +100 kHz offset (rtl_tcp or rtl_sdr), (b) big-endian int16 at 11999.028 Hz with a 10-byte GPS header per 512 samples (KiwiSDR), (c) cf32 at 768 kS/s (Airspy HF+), (d) 4-bit IMA-ADPCM with AGC (OpenWebRX+). Push each through its adapter and compare CRC-good DU counts and byte identity against the native 48 kHz slice (the input report found 58-59 against 54 packets for synthetic CS8/CF32 on a 20 s slice).

## Contradictions and gaps

- Stock Dream on a FIFO: the input report says it hangs until timeout (rc=124); the dream report says it segfaults in pcap_close via the RSCI fallback, or spins at 100% CPU with '-f -'. Both agree it fails. The likely reason is how the writer reacts when the FileTyper probe closes the read end (EPIPE, then a blocking re-open, versus reaching the pcap path). This is inference; I did not re-run it.
- Where the cold-start loss falls (an input open question) is answered by the dream report: records(L) ≈ (L-2.4)/0.4, and at most one complete frame is held at the end. The loss is at the start, so a chunked design needs about 3 s of overlap plus 2 records of salvage context.
- Counter at sample 0 (input: predicted 44406066, first transport counter 44406093). I checked: the jl1edu receipt puts sample 0 at UNIX 1796421660.443, and T(44406093)=1796421692.832 is 32.4 s later. The dream report attributes the late first complete group (records 84-86, about 35-37 s of input) to a fade at the start. The 27-counter gap is therefore the fade, not a clock fault. T(c) is not RF arrival time: the phase-0 frame appears at about T(c)+2.6..3.0 s of station time. One receiver only, ±0.25 s; what T_REF physically denotes is not verified.
- Group-locality of lsf_joint and gain_solve: the render report says 'not verified'; the solvers report verified bit-exact picks on 1- and 5-group slices, except null_max and null_q95, which are seeded by gid at lsf_joint.py:243. I accept the solvers report.
- Docs against code: docs/iq-only-roadmap.md:36 and keyed_listen.py:10 say keys come from 'one group's own three tails'. I checked group_text_keys.py:320-336: pass 2 adds prev_unit from c-1 and next_unit from c+1. The keys report is right; file-exact keys need one group of lookahead. The causal-variant equivalence (same accepted set, 1 byte in ks[14] differs) was shown on jl1edu only.
- Interpreter: the task says to use work/venv311 for project Python, but the v3 solvers need system python3. I checked: venv311 has sklearn 1.5.2 and numpy 1.26.4; system python3 has sklearn 1.9.1 and numpy 2.5.3; hidden_listen_v2.py:43 defaults to --python python3. There is no contradiction in the code, but a live system has a two-interpreter boundary.
- v3 cost figures agree across sources: 4.9 s per group in the solvers micro-benchmark at load about 4.1 (they reported about 57% contention); 4.71-5.11 s per group in the joint.log files; and a currently running merged-2200 lsf_joint (another agent's job) advanced 540 to 560 groups in 93 s = 4.65 s per group at load 1.31/1.52/1.80 (uptime 04:39 UTC). The uncontended single-core cost was not measured separately.
- Frame-clock counter assignment (transport report, +17% DUs) contradicts the project convention 'Do not use nominal spacing to pair the dumps' [checked at examples/receiver-control/trace_transport.py:23]. The 5 Dec 4 dumps show no mid-file slips: edo-214752Z's 31 missing records match its 13.2 s late first anchor, so they are at the start. But dream exp4 shows that resyncs after deleted samples drop 6-8 records, a number not necessarily a multiple of 3, so a live frame clock must re-anchor after every resync.
- Dream's ±200 in Settings.h:51-52 (cited by the protocols report) is MIN/MAX_SAM_OFFS_INI, the initial sample-rate offset parameter [checked], not the frequency acquisition window. It does not conflict with the input report's measured -1000..+12000 Hz offset tolerance, which itself comes from one 40 s strong-signal slice.
- KiwiSDR rate: the nominal 11999.028 Hz is 81 ppm from the 12000 Hz header that demod_iq_window accepts (±3 Hz). One 87 s KiwiSDR recording decoded well (851 CRC packets), so Dream tracks it over short spans; long-run drift is not verified.
- PCMv4 throughput: input says 'not measured'. Protocols measured 176k frames/s only on synthetic escape packets, a proxy; the upstream figure is 70-85k frames/s for real Rice-coded packets. Real-packet cost on this machine is still unverified. pcm_v4.py:786 refers to pcm_v4_native.c, which is not in work/ext/ka9q_ubersdr/clients/python/ [checked].
- Not verified anywhere: web-SDR network latency and jitter, and inter-receiver lag (needed for deadlines D1 and D2); Dream behaviour over hours of live input; the Dream patch on non-48 kHz raw input; the primer trick on non-glibc systems; OpenWebRX+ ADPCM and 8-bit RTL quality on the 16-QAM channel; Icecast and HLS fan-out; local audio playback.
- Workspace note: git status shows an untracked examples/dec05/music/MAP.md that I did not create. In this synthesis I ran only read-only checks and created no files. Load at 04:39 UTC was 1.31/1.52/1.80, with another agent's hidden_listen_v2/lsf_joint job running at about 0.6 core.
