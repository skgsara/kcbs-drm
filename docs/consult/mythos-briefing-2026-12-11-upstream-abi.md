# Briefing for Mythos: live semantics of the shared KCBS decoder library (2026-12-11)

Sent by the spec side of the upstream preparation session on 2026-12-11. The owner decides; the reply is advice.

## Context

The project decodes the KCBS-2 DRM shortwave broadcast (North Korea) from I/Q. It is preparing a shared C library,
`libkcbs-core` (C99, GPL-2.0-or-later), for open receiver hosts: Dream, KiwiSDR, OpenWebRX+, DecDRM and others. The
library is written in a two-person clean room: a spec side writes a specification and test vectors; a later
implementer reads only those. I am the spec side. The questions below are design choices the specification must
make, or must list as open for the owner. Please answer each with a recommendation, the main risk of it, and what a
test vector for it would look like.

## Facts the design rests on

- A host demodulates DRM and hands over one MSC record per 400 ms DRM frame: 728 bytes, four packets of 182 bytes
  (1 header byte, 179 body bytes, 2 CRC bytes). Packets can fail their CRC. Hosts give each record a per-source
  sequence number (+1 per frame; a gap means lost frames) and, where known, a receive time.
- The four bodies make a 716-byte data unit (unit) with its own CRC. A unit has a phase 0, 1 or 2 (read from packet
  0). A phase-0 unit carries a 32-bit group counter (in packet 3). Three units of one counter make a group (1.2 s).
  The counter increases by 1 per group on air; it is the same at every receiver.
- The reference behaviour comes from the project's offline salvage tool (an oracle, used as a black box). Per
  source, a record is assigned a (counter, phase) coordinate only by three rules over a window of at most four
  consecutive records of that source:
  - rule A: a phase-0 record with packets 0 and 3 good;
  - rule B: three intact consecutive records with phases 0, 1, 2 (counter from the first);
  - rule C: four consecutive usable records with phases 0, 1, 2, 0 whose two counters differ by +1 mod 2^32 (the
    middle two get the first counter).
  A record whose packet 0 is bad cannot be placed. Phase-1 and phase-2 records outside such a window are lost.
- Good packets of assigned records go into one pool keyed by (counter, phase, packet), across all sources. Four
  pooled packets make a unit, which must pass its CRC (else a reassembly failure is counted). If two good copies of
  one (counter, phase, packet) differ, the whole (counter, phase) is quarantined: no unit, listed as a conflict. The
  decision is order independent.
- A second, older rule (a merge tool) merges finished units instead: per (counter, phase), first copy wins within one
  input; differing copies across inputs are all dropped. On five receivers of one night, packet-level pooling gave
  2,545 units against 2,540 from unit-level merging.
- A third idea from an earlier design note, not in the oracle: phases 1 and 2 inherit the counter along a source's
  sequence numbers (a "frame clock"), with alignment by 33-byte trailer fragments as a fallback. An earlier
  measurement on one night reported +17 % units and +9.6 % groups from it, and 136 of 136 cross-receiver
  confirmations; it is not specified or verified beyond that note.
- Receivers differ in latency by seconds. The registered live receiver of the project's milestone used a playout
  deadline D = 4 s, counted from the arrival of a group's last unit at the first-arriving receiver; a group not keyed
  by then is concealed.
- Downstream, each group's 60 words (33 bytes each, one 20 ms EVS frame each) go to key recovery and an EVS decoder
  that the user builds. A committed EVS frame cannot be revised, so the library's output must not change after it is
  emitted.

## The draft design

1. Platform model. `libkcbs-core` is plain C99, single-threaded and synchronous: no threads, atomics or dynamic
   loading. `kcbs_push_msc(ctx, meta, rec, len)` does bounded work (window rules, pool insert, maybe assembly) and
   queues events; `kcbs_poll(ctx, &ev)` returns them. Worker threads, ring buffers between a host's receiver thread
   and the library, and EVS loading live in the daemon `kcbsd`, not in the library. (An earlier sketch had the
   library own a worker thread.)
2. Per-source sequence. A record whose sequence is not last+1 (mod 2^32) clears that source's window first (a gap
   breaks runs). A duplicate or backward sequence is dropped and counted. For dump files, sequence = record index.
3. Finality. A coordinate's unit is held in the pool until its group is final; then units, partial packet rows and
   conflicts of that group are emitted once and the memory is freed. Two mechanisms:
   (a) a counter horizon: group c is final when the highest counter assigned so far by any source exceeds c by at
       least W groups (W configurable; W = 0 means "hold until flush", which is the batch mode and must equal the
       oracle exactly);
   (b) host-driven: `kcbs_finalize_through(ctx, counter)` lets the daemon apply a time-based deadline such as D.
   `kcbs_end_source` and `kcbs_flush` finalise what a source or the whole context still holds.
4. Late data. After group c is final, any packet offered for it is dropped and counted: as a late duplicate if equal
   to what was emitted, a late conflict if a differing good copy, otherwise a late packet. Nothing emitted is ever
   retracted. Counters compare with signed 32-bit differences, so wrap is handled.
5. Counter discontinuity. In live mode (W > 0), a counter more than R groups away from the horizon finalises
   everything held, resets the horizon and is counted (R to be chosen; a transmitter restart or a false CRC pass are
   the cases).
6. Normative merge rule for ABI v1: packet-level pooling as in the oracle. Unit-level merge is a daemon option for
   finished transports. The frame clock is left out of v1.
7. Units from hosts that expose only reassembled units (716 bytes plus a packet-OK mask): `kcbs_push_unit` is defined
   as exactly equal to pushing a record whose packets in the mask are good with the expected headers, and whose other
   packets are bad.

## Questions

1. Is the single-threaded, synchronous library (design 1) the right call for hosts like Dream's receiver thread and
   KiwiSDR's cooperative task, given that the work per record is small? What would you change in the push/poll shape?
2. Finality (3): counter horizon in groups, host-driven deadline, or both? What default W, and how does it relate to
   D = 4 s? Is it right that W = 0 (hold until flush) is the parity mode with the batch oracle?
3. Late data and discontinuities (4, 5): is "never retract, count late conflicts" right when a later good copy proves
   an emitted unit was one of two differing copies? What R, and should a discontinuity need confirmation (for
   example two consecutive counters) before it resets the horizon?
4. The normative merge rule (6): packet-level pooling, unit-level merge, or the frame clock? Should the frame clock be
   reserved in the ABI (a flag or a config field) so that v1 hosts can later opt in without an ABI break?
5. `kcbs_push_unit` (7): is the equivalence sound, or does it hide a case (for example a host that has already
   dropped units whose packet 0 failed)?
6. Anything in this design that will hurt the implementer, a host maintainer, or deterministic test vectors (for
   example replay faster than real time, where status and finality must not depend on the wall clock)?
