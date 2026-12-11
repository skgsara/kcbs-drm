# Mythos reply: live semantics of the shared KCBS decoder library (2026-12-11)

This is the reply to [`mythos-briefing-2026-12-11-upstream-abi.md`](mythos-briefing-2026-12-11-upstream-abi.md), from
the Mythos session `session_01Afh4hZdU2THbfD4cfDmSsy` (model `claude-mythos-5-2`), received on 2026-12-11 at 13:02 UTC.
It is advice; the owner decides. The text below the line is the reply, verbatim.

---

Q1. Platform model

Recommendation: Keep the single-threaded, synchronous library; it is the only shape that suits both Dream's receiver thread and KiwiSDR's cooperative task. I would change four things in push/poll:
- Make finalisation lazy: push only marks groups final, and poll does assembly and emission one event at a time. Otherwise a flush or discontinuity that releases many groups breaks the "bounded work per push" promise.
- No callbacks from inside push, and no global state; one context is one thread's property.
- State event lifetime (valid until the next call on that context; the caller copies).
- Take memory limits (maximum sources, maximum held groups) at creation, with a deterministic, counted behaviour at the cap (finalise the oldest group).

Main risk: a host that polls rarely grows the queue; the cap then forces early finality, which changes output.

Test vector: one call script run under two poll schedules (poll after every push; poll only at the end). The event streams must be byte-identical.

Q2. Finality

Recommendation: Specify both. The horizon is clock-free and reproducible but stalls when the signal fades, because no new counter means the last groups never finalise. The host deadline covers that case and implements D.

For the default: group c's last unit arrives at the leading receiver 0.4 s before the first record of c+1, so the horizon reaches c+W about (W-1) x 1.2 + 0.4 s after it. W = 4 gives 4.0 s and is the horizon equivalent of D = 4 s. Where the daemon applies D through `kcbs_finalize_through`, set W larger (say 8) so it is only a memory backstop.

W = 0 as parity mode is right in substance, but make it a named mode (for example `KCBS_HORIZON_NONE`) rather than a magic zero. State that the discontinuity rule is off in that mode, and that `finalize_through` is monotonic.

Add one normative invariant: for any W, if all late counters are zero at flush, the emitted set equals the batch output. That ties the live mode to the oracle without needing a live oracle.

Main risk: "highest counter assigned by any source" lets one wrong counter finalise everything (see Q3).

Test vector: one multi-source call script run at W = 0, 4 and 8. Expect identical unit sets where no late counter fires. Add a variant where one source lags by five groups: expect specific late counts at W = 4 and none at W = 8. Add a stream that simply stops: nothing is emitted until `finalize_through` or flush.

Q3. Late data and discontinuities

Recommendation: "Never retract" is correct and forced by EVS. Emit the late conflict as an advisory event with its coordinate, not only as a counter. This is the one place where live differs from the oracle (which would quarantine), so say so explicitly.

The draft has a contradiction: classifying a late packet as duplicate or conflict needs the emitted data, but the memory is freed. Keep a tombstone per finalised coordinate (a digest per packet, plus the outcome: emitted, partial or conflict) for a bounded number of groups. Beyond that, classify as "late, unclassified".

On discontinuity, yes, require confirmation. Packet CRCs are 16 bits, so on a noisy night a falsely passing packet 3 with a random counter is an expected event, not a theoretical one. A counter should move the horizon or trigger a reset only when confirmed by one of:
- its phase-0 unit passing the unit CRC (the fast path, usually immediate);
- the same source producing c and c+1;
- a second source reporting the same counter.

Unconfirmed candidates wait in a small bounded side pool.

A forward jump of any size needs no special rule, since it is just a horizon advance. R matters only backwards: within R behind the horizon a packet is late; further back is a new epoch. A restart that lands just behind the horizon loses up to R groups, so keep R small: I suggest 16 groups (about 19 s), with R > W plus the latency spread required.

Main risk: confirmation delays finality by up to one group when the phase-0 unit is damaged, and the side pool adds state the implementer must bound.

Test vectors:
- A crafted CRC-valid phase-0 record with counter +1000 inside a normal stream: no reset, one "unconfirmed outlier" counted, output equal to the stream without it.
- A real restart (counter drops to 5 and continues): all held groups are finalised in order, then one reset event after confirmation.
- A differing good copy from a second source after finality: the emitted unit is unchanged and one late-conflict event appears.
- A late copy arriving after the tombstone has expired.

Q4. Merge rule

Recommendation: Packet-level pooling is normative. It is the oracle, it is order independent, and it yields at least as much as unit merging. Keep unit merge in the daemon.

Leave the frame clock out of v1 behaviour, but reserve room for it now:
- a config struct that starts with its own size;
- a flags field whose unknown bits are rejected with a distinct error, so hosts can probe;
- a rule that hosts ignore unknown event types;
- a provenance field on every emitted unit saying which rule (A, B or C; other values reserved) placed its packets.

Demanding honest per-frame sequence numbers in v1 is the other half of the reservation.

Main risk: an inferred coordinate that is wrong puts a good packet in the wrong pool slot and quarantines units that other receivers got right. When the frame clock arrives, inferred packets must never be able to quarantine rule-assigned ones, and the reserved fields may turn out to be the wrong shape for that.

Test vectors:
- A unit that exists only by combining packets from two sources, neither holding it complete. This separates pooling from unit merge.
- A coordinate with differing good copies: quarantined, with the same result under every permutation of input order.
- A config with a reserved flag set: the "unsupported" error.

Q5. `kcbs_push_unit`

Recommendation: The equivalence holds only under conditions the spec must state.

- Silent drops. If a host drops units (for example on a bad packet 0) and does not advance the sequence, rule B misplaces data. Phases 0, 1, then three dropped units, then 2 look like an intact group, and the phase-2 unit receives the wrong counter. Rule C protects itself through the +1 check; rule B does not. Require the sequence to count DRM frames, not delivered units. Add a per-source "sequence not frame-accurate" declaration under which only rule A (and C, if you accept it) applies.
- Synthesised headers. Say exactly which fields are synthesised and confirm that phase and counter come from body bytes. If phase lives in the header byte, the host must supply it.
- Equality. Define pool equality over the body bytes only, so a unit-derived copy and a record-derived copy of the same packet compare equal. Bytes of packets outside the mask are ignored.
- No per-packet status. For such a host, define the mask as all-good if and only if the unit CRC passes.

Main risk: a host whose mask does not really mean "packet CRC passed" (padded, repeated or stale bodies) injects data marked good and causes conflicts that quarantine other receivers' units.

Test vectors:
- The same capture pushed as records and as units through a reference conversion: identical event streams.
- A unit stream with three units removed, once with an honest sequence gap and once contiguous with the declaration set: no rule-B placement in either, and a documented wrong placement if neither is done (as a negative example in the spec text, not as expected behaviour).

Q6. Other hazards

Recommendation:
- Wall clock. The library must never read a clock. Receive time is opaque pass-through, and finality comes only from counters and explicit calls. The daemon's deadline should run from the receive times in the metadata (a virtual clock), so replay at any speed gives the same result.
- Vector format. Live output depends on how sources interleave, so a live vector must be one totally ordered call script (push by source, finalise, poll, end), not a file per source. Batch vectors should be checked under permutation.
- Event order. Specify it completely (groups ascending by wrapped counter, then phase, then unit, partial, conflict), or hash-table order leaks into vectors. Per-packet source attribution depends on arrival order; either define it (lowest source id) or exclude it from comparison.
- Counter conservation. Every pushed packet should land in exactly one counter, with a stated identity. This is the implementer's cheapest self-check.
- Windows against finality. Rules B and C place records up to three back, and those may target a group already final. Say they are then late. Say `finalize_through` does not look inside windows, and that `end_source` counts unplaced window records as lost.
- Rule conflicts. State precedence when several rules apply, and that an assigned record is never relabelled.
- Backward sequence. A host that restarts and counts from zero would have every record dropped forever. Require `end_source` on restart and add a counted resync after N consecutive backward records.
- Counter comparison. Define it in unsigned terms (d = a - b mod 2^32; ahead if 0 < d < 2^31), because converting to a signed 32-bit integer is implementation-defined in C99.
- Field layout. Give byte order, CRC parameters and field offsets with worked examples.

Main risk: under-specification that the implementer resolves differently from the oracle; the clean room means it is found late.

Test vectors:
- The same script replayed with receive times scaled by 0 and by 100: identical output.
- A run crossing 0xFFFFFFFF to 0, including a rule-C window across the wrap.
- A host restart with the sequence reset.
- A final statistics record checked against the conservation identity.
