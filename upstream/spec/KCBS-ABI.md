<!-- SPDX-License-Identifier: GPL-2.0-or-later -->
# kcbs.h: the C interface of libkcbs-core, ABI v1

Status: reviewed and confirmed by the owner on 2026-12-13; accepted by the independent verifiers (rounds 29 and 30).

This file specifies the behaviour behind [`kcbs.h`](kcbs.h), the C interface and application binary interface
(ABI) of `libkcbs-core`: how a host pushes records from live receivers or dumps, when groups become final, what the
library hands back, and what it counts. The byte-level rules (packets, salvage, pooling, words) are in
[`L1-FORMAT.md`](L1-FORMAT.md). The header holds the declarations; where the two differ, this file wins and the header
is fixed.

Almost every rule here is [design]: the oracle is a batch tool, so it says nothing about live input. The one link to
the oracle is the parity rule of section 6. No design rule is confirmed by the owner yet; [`README.md`](README.md)
section 5, "Open questions for the owner", lists the choices with real alternatives (5.1) and every other design rule
by topic (5.3). Design advice from a consult on 2026-12-11 was weighed for this file; [`PROVENANCE.md`](PROVENANCE.md)
says what was taken and what was left.

## 1. Platform model

- `libkcbs-core` is plain C99 with no dependency beyond the C standard library. It uses no threads, atomics, signals,
  dynamic loading, files, sockets or clocks. [design]
- One context (`kcbs_ctx`) belongs to one thread at a time. The library has no global state, so separate contexts can
  run in separate threads. It never calls back into the host. [design]
- With a limit of held groups (`max_held_groups` above 0), `kcbs_open()` pre-allocates fixed space for `max_held_groups`
  held groups, per-coordinate source bitsets of `max_sources` bits, and one call's worst-case pending output (separate
  storage for up to `max_held_groups + 2` finalized groups awaiting `kcbs_poll()`, 1 `KCBS_EV_EPOCH` event, and 12
  `KCBS_EV_LATE` events); it frees memory only in `kcbs_close()`, and the limits of section 2 bound all its memory.
  When `max_held_groups` is above 0, the host drains `kcbs_poll()` until it returns `KCBS_OK` before calling
  `kcbs_push_msc()`, `kcbs_push_unit()`, `kcbs_finalize_through()`, or `kcbs_flush()`; calling any of those four
  functions while unpolled events remain returns `KCBS_E_STATE` and changes nothing (`kcbs_end_source()`,
  `kcbs_poll()`, `kcbs_get_stats()`, `kcbs_get_source_stats()`, and `kcbs_close()` remain allowed). With
  `max_held_groups` 0 (including at-flush mode), the pool and pending event queues grow dynamically; a call that
  cannot allocate returns `KCBS_E_NOMEM` and changes nothing. [design]
- Every call does bounded work. `kcbs_push_*` applies the window rules, updates pool state, and records tombstones for
  any group that becomes final (so subsequent offers in the same or a later push are classified). Assembly of finalized
  groups, building of events, and updates to assembly-derived finality counters (section 8) happen in `kcbs_poll()`, one
  event per call. [design]
- Pointers inside an event stay valid until the next call on the same context. The host copies what it keeps.
  [design]
- The library never reads a clock. Receive times in the metadata pass through unchanged. Finality comes only from
  counters and from explicit calls, so a replay at any speed gives the same events. [design]
- Worker threads, ring buffers between a host's receiver thread and the library, the EVS (Enhanced Voice Services)
  plug-in and all output formats live in `kcbsd` (see [`KCBSD-CLI.md`](KCBSD-CLI.md)), not in the library. [design]

## 2. Opening a context

`kcbs_config_default()` fills a `kcbs_config`; the host changes fields and calls `kcbs_open()`.

| Field | Default | Meaning |
|---|---|---|
| `struct_size` | `sizeof(kcbs_config)` | lets later versions grow the struct |
| `abi` | `KCBS_ABI_VERSION` (1) | the ABI the host was built against |
| `flags` | 0 | no flag is defined in v1; any set bit gives `KCBS_E_UNSUPPORTED` |
| `finality` | `KCBS_FINAL_HORIZON` | `KCBS_FINAL_HORIZON` or `KCBS_FINAL_AT_FLUSH` (section 4) |
| `horizon_groups` | 4 | W, section 4.3 |
| `epoch_backward` | 512 | E, section 4.4 |
| `tombstone_groups` | 512 | T, section 5.2 |
| `max_sources` | 16 | sources a context can hold at once |
| `max_held_groups` | 64 | groups held at once; 0 means no limit (section 4.6); must be 0 in at-flush mode |
| `resync_backward` | 4 | N, section 3.2 |
| `reserved[6]` | 0 | must be 0 |

`kcbs_open` returns `KCBS_E_UNSUPPORTED` when `abi` is not 1, when `struct_size` is smaller than the v1 struct, when a
flag bit or a reserved field is set, or when `finality` is unknown; and `KCBS_E_ARG` when a limit is out of range (in
horizon mode, `horizon_groups` 1 to 1024 and `epoch_backward` from 2 x `horizon_groups` to 2^30; at-flush mode checks
neither, since it uses neither (section 4.1); `tombstone_groups` 0 to 65536, `max_sources` 1 to 1024,
`max_held_groups` 0 or 1 to 1,048,576, `resync_backward` 1 to 1024) or when `finality` is `KCBS_FINAL_AT_FLUSH` and
`max_held_groups` is not 0. A host that wants at-flush mode therefore sets `max_held_groups` to 0 after
`kcbs_config_default()`. [design]

Every struct that a host passes starts with `struct_size`, except `kcbs_meta`, which is fixed at 32 bytes. For
`kcbs_event`, `kcbs_stats`, `kcbs_source_stats` and `kcbs_sdc_info`, a `struct_size` below the v1 size gives
`KCBS_E_ARG` (for `kcbs_is_kcbs2()`, the result 0); a larger one is allowed, and the library fills the v1 fields and
leaves the rest as the host set them. `kcbs_close(NULL)` does nothing. [design]

## 3. Sources, metadata and sequence numbers

### 3.1 Metadata

Every push carries a `kcbs_meta`:

| Field | Meaning |
|---|---|
| `source_id` | the source, a non-zero 32-bit id; `kcbs_source_id(name, len)` derives it from a name by the rule of [`KCBX.md`](KCBX.md) section 4 |
| `seq` | the DRM (Digital Radio Mondiale) frame number at this source: +1 per 400 ms frame, counting frames the host lost |
| `rx_time_us` | receive time, microseconds since 1970-01-01 in Coordinated Universal Time (UTC); 0 when unknown; passed through only |
| `freq_hz` | tuned frequency in Hz; 0 when unknown |
| `snr_cdb` | signal-to-noise ratio in hundredths of a dB; `INT16_MIN` when unknown |
| `robustness` | DRM robustness mode, 0 to 3 for A to D; 255 when unknown; passes through unchanged without error |
| `flags` | section 3.3 |

The fixed fields `reserved0` and `reserved1` in `kcbs_meta` must be 0; a non-zero value returns `KCBS_E_UNSUPPORTED` and
changes nothing.

A source is open from its first push until `kcbs_end_source()`. The context has `max_sources` slots, and a slot holds
one source, open or ended, with its counters:

- A push for an id that holds no slot takes a free slot, or else the slot of the source that ended longest ago, whose
  counters are then forgotten. Reusing a slot for a different `source_id` also clears that slot's contributor bit
  across all held and not-yet-polled finalized coordinates, incrementing each affected coordinate's `departed_sources`
  count by 1 (section 7.1), so the new occupant does not inherit `units_contributed` and a later reopen of the old
  `source_id` starts a new source lifetime. When every slot holds an open source, the push returns `KCBS_E_LIMIT` and
  changes nothing.
- A push for an ended source that still holds its slot opens it again. Its counters go on from where they were; its
  sequence state starts afresh (section 3.2).
- `kcbs_get_source_stats()` fills the counters of any id that holds a slot, open or ended, and returns `KCBS_E_ARG`
  for any other id.

[design]

### 3.2 Windows and sequence numbers

The salvage windows of `L1-FORMAT.md` section 5 run over the records of one source in sequence order. For a dump, `seq`
is the record index in the file, from 0. [design]

When a record arrives at a source whose last accepted record had sequence `s`:

- `seq = s + 1 (mod 2^32)`: the record is consecutive with the last one and joins the window.
- `seq` ahead of `s + 1` (section 3.4): a gap. The window is cleared first, so no rule spans the gap, and
  `seq_gaps` grows by 1 and `seq_frames_lost` by the number of missing frames.
- `seq = s`: a duplicate. The record is dropped and `seq_duplicates` grows by 1.
- `seq` behind `s`: a backward record. It is dropped and `seq_backward` grows by 1. After `resync_backward`
  consecutive backward records, the source resyncs: its window is cleared, the last of those records is accepted
  as the new start, and `seq_resyncs` grows by 1. That `resync_backward`-th record still increments `seq_backward` by 1
  as well as `seq_resyncs` by 1 and `records_read` by 1.

The cases are tried in the order listed, so `seq = s + 2^31`, which is both ahead of `s + 1` and behind `s`, is a gap.
The run of backward records counts the backward records since the last accepted record; a duplicate does not end it.
The first record of a source is accepted whatever its `seq`. A host that restarts its frame count calls
`kcbs_end_source()` first. [design]

Dropped records (duplicate or backward, except the one that completes a resync) do not count in `records_read`.
[design]

### 3.3 Source flags

| Bit | Name | Meaning |
|---|---|---|
| 0 | `KCBS_META_CLOCK_SYNCED` | `rx_time_us` comes from a disciplined clock (NTP, the Network Time Protocol, or GPS, the Global Positioning System) |
| 1 | `KCBS_META_FROM_FILE` | the source is a recording |
| 2 | `KCBS_META_SEQ_NOT_FRAME_ACCURATE` | `seq` does not count lost frames reliably |

The first two bits are passed through. Rule B (`L1-FORMAT.md` section 5.4) does not apply to any three-record window
(`r0`, `r1`, `r2`) in which any of `r0`, `r1`, or `r2` has bit 2 set: rule B assigns none of the three records and does
not mark `counter(r0)` as a baseline group. Rules A and C still apply. Rule C is safe while the source delivers the
records of one count in broadcast order, because its two counters then fix the span of the window. Rule B is not: if a
host drops records without a gap in `seq`, phases 0 and 1 of one group and phase 2 of a later group look like one intact
group, and the phase-2 unit gets the wrong counter. A rule-C window can also span records dropped without a gap in `seq`
across a backward step of the source, as in each bundled dump (`L1-FORMAT.md` section 2.5), or across a restart
(section 4.4). It can then give a phase-1 or phase-2 record the counter of another group, or offer it late, and
bit 2 does not prevent that. Bits 3 to 31 must be 0; a set bit gives `KCBS_E_UNSUPPORTED`. [design]

### 3.4 Comparing counters and sequence numbers

Counters and sequence numbers are compared in unsigned arithmetic: `a` is ahead of `b` when
`d = (a - b) mod 2^32` satisfies `0 < d < 2^31`, and behind `b` when `d >= 2^31`. Equal values are neither.
Converting to a signed type is not used, because the result is implementation-defined in C99. [design]

## 4. Finality

A held group is a counter for which the pool holds something. A group becomes final once while the context remembers it
(below); after that its outcome is fixed. The events of a final group come out of `kcbs_poll` (section 7).
A counter c is closed when one of these holds:

1. horizon mode, H is set, and `(H - c) mod 2^32` is from W to 2^31, that is, c is W or more behind H
   (sections 3.4 and 4.3);
2. the context keeps a counter F from `kcbs_finalize_through()`, and c is at or before F in the order of section 4.5; in
   horizon mode with H set, `kcbs_flush()` makes that call with H (section 4.7);
3. the context keeps a tombstone for c (section 5.2);
4. c is in the old band, while the context keeps one (section 4.4).

Packets offered to a closed counter are late (section 5). [design]

These four rules are all the context knows of closed counters, so its memory stays bounded. A group made final by the
horizon, by `kcbs_finalize_through()` while H is set, or by `kcbs_flush()` while H is set and the group is at or
behind H, keeps its counter c closed by rule 1 or 2 until the next epoch, or until `(H - c) mod 2^32` is above 2^31
(after about 82 years at one group per 1.2 s, sooner when H jumps ahead). An epoch drops the tombstones of the groups it
makes final, except a few less than W behind the new H (section 4.4). A counter whose tombstone the epoch drops is then
closed by no tombstone: until H is W or more ahead of it again, only the old band, or F after a later `kcbs_flush()` or
`kcbs_finalize_through()`, closes it. [design]

A group's counter c is closed by its tombstone alone in these cases, each until H is W or more ahead of c, and while
neither the old band nor F (rule 2) closes c:

- the limit of held groups (section 4.6) made the group final while it was at H or less than W behind it;
- the limit or `kcbs_flush()` made it final while it was ahead of H;
- the group became final while H was unset;
- an epoch kept its tombstone (section 4.4);
- `(H - c) mod 2^32` was above 2^31 at some time after the group became final, as after a move of H by
  nearly 2^31 counters (section 4.3).

Once that tombstone is dropped (section 5.2), the context no longer knows the group: a later packet for it starts a new
held group, which becomes final and is handed out a second time. With the default T = 512 the packet has to come
after 512 more groups have become final, about 10 min at one group per 1.2 s; with `tombstone_groups` 0 the first such
packet is enough. In at-flush mode no group is final before `kcbs_flush()` and no push is taken after it (section 4.7),
so no group is handed out a second time. [design]

The library cannot count a group handed out a second time. A host sees it as a second GROUP event
(`KCBS_EV_GROUP`, section 7.1) with the same counter. After an epoch the new count uses the counters of the old one
again (section 4.4). While the lag conditions of section 4.4 hold, an EPOCH event (`KCBS_EV_EPOCH`, section 7.1) comes
between the GROUP events of an earlier count (the old count or a count before it) and of the new count at one counter,
so a host can tell the two apart. Under the same conditions, when an EPOCH event comes between two GROUP events with one
counter, no group of the broadcast has packets in the hand-outs of both, with two exceptions; this page calls that
statement the host rule. So a host that takes such GROUP events for different groups of the broadcast is wrong only in
those two exceptions. The two groups need not be of an earlier count and of the new count. At a false counter f
(section 4.4), confirmed or not, one hand-out can hold the packets of the records that went to f from a group with
another counter, the carrier, and the other those of a group whose own counter is f. A count begun by a restart that
starts no epoch can also reach a counter at which a group of an earlier count was handed out before the EPOCH event.
[design]

The first exception is a group that was final at or before an epoch and has one of the counters less than W behind the
epoch's counter that were ahead of H before the epoch (those whose tombstones the epoch keeps, section 4.4). Such
counters exist only when the epoch steps back by more than 2^31 - W + 1 counters. The group's first GROUP event comes
before the EPOCH event. If its tombstone is gone before H is W or more ahead of it, a later packet for it gives the
second GROUP event after the EPOCH event: with `tombstone_groups` 0 that packet is enough, and otherwise T more groups
must have become final after it, in the order of finality (section 5.2). [design]

The second exception is the carrier of a false counter f (section 4.4), confirmed or not. After an epoch, the old band
closes the counters that late copies of the old count carry (section 4.4). Counter f can lie outside the band: it comes
from the carrier's own packet 3, which the lag conditions do not bound. A record of the carrier that reads f can come
again after the epoch, from the same source or from another one, as when a source delivers the start of its recording
again (section 4.4) or sends records again after `kcbs_end_source()` (section 4.7). Rule A gives it counter f again
(`L1-FORMAT.md` section 5.3), and a push can then confirm f. When no rule of section 4 then closes counter f, the
record's packets go to a held group f, which the record starts or joins. That group is handed out a second time with the
EPOCH event between its two GROUP events, and both hand-outs hold packets of the carrier. [design]

After the epoch, no rule of section 4 closes counter f while all of these hold:

- no tombstone of f is kept (an epoch drops every tombstone but a few, section 4.4);
- f lies outside the old band;
- f is at H, less than W behind it, or ahead of it;
- no call of `kcbs_finalize_through()` or `kcbs_flush()` after the epoch has closed it.

Two examples, where L is E / 2 rounded down (section 4.4): an f that was L or more ahead of H before the epoch and is
still ahead of the epoch's counter; and an f that was more than L behind H before the epoch and is ahead of the
epoch's counter. The second can happen when every receiver loses reception for more than L groups: f lies just ahead of
the H that the loss left stale, and H then moves ahead to the broadcast's counter, more than L ahead of f. [design]

### 4.1 Two modes

- `KCBS_FINAL_AT_FLUSH`: no group is final before `kcbs_flush()`, and there is no limit of held groups
  (`max_held_groups` is 0, section 2). This is the batch mode; section 6 ties it to the vectors. The horizon,
  confirmation, epoch and limit rules below are off in this mode.
- `KCBS_FINAL_HORIZON`: groups become final by the horizon (4.3), at an epoch (4.4), by `kcbs_finalize_through()` (4.5),
  at the limit of held groups (4.6) and at `kcbs_flush()` (4.7).

### 4.2 Confirmed counters

A counter c is confirmed by a push when one of these holds:

1. the pushed record is intact (`L1-FORMAT.md` section 5.2), has phase 0 and has counter c, so its own unit CRC
   (cyclic redundancy check) is right;
2. the pushed record is assigned to (c, 0) by rule A, and the last record of the same source that rule A assigned had
   counter c - 1 (mod 2^32), with no gap, resync or end of source between them;
3. the pushed record is assigned to (c, 0) by rule A, and the last record that rule A assigned in another open source
   had counter c;
4. the push completes the four bodies of (c, 0) in the pool, the coordinate is not quarantined, and the assembled unit
   has a right unit CRC.

Only confirmed counters move the horizon or start an epoch. A packet 3 whose bytes were changed in transmission passes
the 16-bit CRC by chance about once in 65,536 (2^-16), and then carries an arbitrary counter. A ten-hour night
is 90,000 records; if a third of them have a packet 3 changed in transmission, about 0.46 false counters pass the CRC
each night (30,000 / 65,536), so over many nights and receivers they do occur. A push confirms no counter that is in the
old band (section 4.4), as the band and H stand before the step of section 4.8 that would move H (step 2 or 4).
Conditions 1 to 3 look at the record itself, so they work even when its packets are late. [design]

### 4.3 The horizon

In horizon mode the context keeps a horizon H, a counter. H starts unset. When a push confirms a counter c and H is
unset or c is ahead of H (section 3.4), H becomes c; when a push confirms several, H becomes the one furthest ahead.
While H is set, every counter c' with `(H - c') mod 2^32` from W to 2^31 is closed, where W is `horizon_groups`, and
each held group among them becomes final. A move of H also makes final each held group whose counter c' was at or behind
the H it left and now has `(H - c') mod 2^32` above 2^31: after a move of nearly 2^31 counters rule 1 no longer reaches
it, and the old band that the move sets closes it until the band's start passes it (section 4.4), and then its tombstone
alone (section 4). These groups become final in the order of section 7.2 with the others of the same step. A counter
exactly 2^31 from H is behind it (section 3.4), as in the order of sections 4.5 and 7.2. [design]

A group's last record arrives about 0.4 s before the first record of the next counter, so H reaches c + W
about `(W - 1) x 1.2 + 0.4` s after the last unit of c reached the first receiver, the receiver whose records come with
the shortest delay. W = 4 gives 4.0 s, the same as the playout deadline D = 4 s of the registered live receiver. A host
that applies D itself through `kcbs_finalize_through()` can set W larger (for example 8), so that the horizon only
bounds memory. [design]

A confirmed counter far ahead of H moves H at once. When it moves H ahead by more than L counters,
where L is E / 2 rounded down, the context also sets an old band around the H it left (section 4.4). An unconfirmed
counter far ahead of H is held like any other group and does not move H. It becomes final in the ways of section 4.1:
once H is W or more ahead of it, at an epoch, at a call of `kcbs_finalize_through()` with a counter at or after it in
the order of section 4.5, at the limit of held groups, or at flush. [design]

### 4.4 New epoch and the old band

In this section H_old is H before the push in question: one that starts an epoch, moves H or confirms a false counter.
When a push confirms a counter c that is behind H by more than E groups (`(H - c) mod 2^32` above E and at most 2^31,
where E is `epoch_backward`), the broadcast has restarted its counter. Before the record's packets are offered, every
held group becomes final (in the order of section 7.2), and the context drops F (section 4.5) and every tombstone, those
of the groups just made final included, except the tombstones of the counters x that are less than W behind c and were
ahead of H_old (`(c - x) mod 2^32` from 1 to W - 1, and `(x - H_old) mod 2^32` from 1 to 2^31 - 1). The context then
emits one `KCBS_EV_EPOCH` event with c, H becomes c, and `epochs` grows by 1. The record's packets are offered after
that as usual, so the record that starts the epoch is pooled. [design]

Counters less than W behind c that were ahead of H_old exist only when the epoch steps back by
more than 2^31 - W + 1 counters. A group there was held or made final ahead of H_old, such as one of the first groups of
a new count that were not confirmed; its kept tombstone closes the counter until the horizon does, and without it such a
group could be handed out a second time with the EPOCH event between its two GROUP events. The other counters
less than W behind c are W or more behind H_old, so rule 1 closed them and no group there was held. A tombstone there is
of an older group, not of the new count, and dropping it lets the copies of the new count's first groups that a lagging
receiver sends be pooled. [design]

An epoch sets the old band. So does a push that moves H ahead by more than L counters, where L is E / 2 rounded down.
That move is not an epoch: it makes groups final only as section 4.3 says, drops no tombstone, emits no event and does
not add to `epochs`; F is forgotten only by the rule of section 4.5. A new band replaces any band kept before. Let c be
the H after the epoch or the move, and p be `(H - c) mod 2^32`, the number of counters H has moved ahead since then. The
old band is the counters x with `(x - (H_old - L + p)) mod 2^32` below `2L - p`, except the counters
less than W behind H (`(H - x) mod 2^32` from 1 to W - 1). Without that exclusion, a band set by a move of
fewer than L + W - 1 counters would close counters that the horizon does not close. When the band is set, the formula
gives the 2L counters from L behind H_old to L - 1 ahead of it, and each counter that H moves ahead takes one counter
off its start. A counter in the band is closed (section 4), so its packets are late, and a push confirms no counter in
it (section 4.2). The context drops the band when the next band is set, and at the first change of H that makes p at
least 2L, when the band is empty. p is 0 when the band is set, so the step that sets a band never drops it. [design]

Receivers lag one another by seconds, so a receiver that has not yet seen the restart goes on sending groups of the old
count: from a few groups behind H_old, or a few ahead of it when the first receiver lost the last old groups. Without
the band, after an epoch such a group would be ahead of the new H by more than E and move H back to the old count; after
a restart that lands more than L counters ahead (section 3.4), for example from 2^32 - 1000 to 0, it could be
more than E behind the new H and start an epoch. Either way the next record of the new count would start another epoch,
and so on while the receiver lags. A lagging receiver sends a group of the old count at most the largest lag
(defined below) plus 1 group after the broadcast sent it, and H moves through the new count no faster than the
broadcast. Take the push in which the new count first moves H or starts an epoch. When that push sets a band (an epoch,
or a move of H ahead by more than L counters), the old count's groups that a lagging receiver sends from then on stay in
the band or less than W behind H. When it moves H ahead by L or fewer counters, which sets no band, they are at H or
behind it by fewer than 2L counters, which is E or fewer. Either way they neither move H nor start an epoch. This, and
the host rule of section 4, hold while the three lag conditions below hold. They use these terms:

- A count is a run of groups whose counters the broadcast steps by one per group. A restart is any other step of the
  broadcast's counter, back or forward, and starts a new count; its old count is the count before it.
- A push comes some delay after the broadcast sent its record. The lag of a push is that delay less the shortest delay
  of any push, and the time of a push is the time at which the broadcast sent its record plus its lag. Times are in
  groups of 1.2 s. H before a time is H after every push whose time is before it.
- The largest lag is the largest lag of any push, from any receiver at any time, rounded up to whole groups; a loss of
  reception does not change it.
- A restart comes at the time at which the broadcast sends the first group of the new count, whether or not a receiver
  gets it. Its push is the first push in which a counter of the new count moves H or starts an epoch; a restart whose
  new count never does either has no push.
- A false counter that a push confirms (section 4.2) comes at the time of that push, which is also its push.
- A break is a restart that comes after the first push of the context, or a false counter that a push confirms; a false
  counter that no push confirms is not a break. H_old is H before the push of the break.

1. The largest lag is below L: 256 groups, about 5 min, at the default E = 512.
2. Any two breaks are more than the largest lag apart, and the first push of the context comes more than the largest
   lag after the last restart at or before it.
3. H was set before each break. At a break that is a restart whose push starts an epoch, the last group of the old count
   is at H before the time of the restart, or ahead of it by at most E - W + 1 counters less the largest
   lag: 499 counters with the defaults and a largest lag of 10 groups. At the push of a break that is a restart, that
   group is at H_old or ahead of it by fewer than L counters, and, when that push sets no band, it is not ahead of the H
   that the push sets. At the push of a false counter, the group that the broadcast sends at that time is at H_old or
   ahead of it by fewer than L - 1 counters less the largest lag: fewer than 245 counters with the defaults and a
   largest lag of 10 groups. A break with no push needs only that H was set before it.

The library does not check these conditions, and a host cannot check them as it runs. It can estimate the largest lag
from the receive times of the copies of one group, from different sources or from one source that delivers it again
(`KCBS_META_CLOCK_SYNCED`, section 3.3), and it sees some restarts afterwards from EPOCH events and moves of H, but it
cannot see false counters.

Rule C can offer phases 1 and 2 of a group at the push of the next group's phase-0 record (`L1-FORMAT.md` section 5.5).
So the last copy of a group comes at most the largest lag plus 1 group after the broadcast sent it, and the last copy of
an old count at most the largest lag after its restart. With condition 2 that is before the next break: a push then
offers groups of at most two counts, and no push offers a group of a count that ended before the first push of the
context. A rule-C window that spans records which a host dropped without a gap in `seq` can offer phases 1 and 2 of a
group later than that, or give them the counter of another group (section 3.3). It can when the counter of the phase-0
record after the drop follows that of the phase-0 record before it: across a backward step of the source, or when a
restart lies inside the drop and the new count happens to reach the counter after the one before the drop. This page
makes no claim under the lag conditions for these cases.

Without condition 2:

- two restarts closer than the largest lag replace the band of the first by that of the second;
- a false counter close to a restart or to another false counter can take H more than E away from a count that a
  lagging receiver still sends;
- a context whose first push comes soon after a restart can set H in the new count while a lagging receiver still
  sends the old one.

Condition 3 asks that H is set before each break, and that at the push of the break H is not ahead of the broadcast. It
also asks that H is then behind the broadcast by less than about L counters at a restart, and by less than
about L counters less the largest lag at a false counter. At a restart whose push starts an epoch, it asks the same of H
before the time of the restart, with about E counters less the largest lag in place of L. It fails when H is unset at a
break, as when the context opens shortly before a restart and the first counter that a push confirms is of the new
count. It fails when H is stale at such a push or time:

- no counter was confirmed in the last groups before it while their records were still pooled;
- every receiver whose copies come before it lost those groups in a loss of reception;
- the old count began as a restart behind H that no push detected (the last paragraph of this section) and ended
  before it passed H.

A loss of reception by every receiver before a restart whose push starts no epoch does not fail condition 3 when H was
set before the restart and a lagging receiver's copies of the old count move H ahead to that count's last group before
the push (the paragraph that starts "A band set by a move of H ahead").

Condition 3 also fails while H is ahead of the broadcast after a false counter, until the true count passes it. Its
bound at a false counter makes every copy of a group held then come before the first push in which the true count leaves
the band.

At a restart whose push starts an epoch, condition 3 also bounds H before the time of the restart, not only at its push.
When the first receiver lost the end of the old count, H stays behind it, and the first receiver's copies of the new
count can come less than W behind that H. Such a group is then held, and a lagging receiver's copies of the old count
make it final as they move H ahead. The epoch at the push drops its tombstone, so a later copy of the group starts it
again, and it is handed out a second time with the EPOCH event between. With the bound, a copy of the new count that
comes before the push is at most the largest lag ahead of the counter that the push confirms, which is more than E
behind H_old. H at the push of that copy is at least H before the time of the restart, since H does not move back
without an epoch, and no push between the time of the restart and its push starts one: a false counter that would start
one there fails condition 3, at the restart's push or at a false counter's own push. So the copy is W or more behind H,
and rule 1 of section 4 closes it. No group of the new count is therefore held or final before that push, except, after
a step back of nearly 2^31 counters, groups ahead of H. The epoch keeps the tombstones of those less than W behind its
counter (the first exception to the host rule of section 4), and rule 1 closes the others. [design]

After an epoch, let J be `(H_old - c) mod 2^32`, which is above E. The band's start stays J - L counters ahead of H,
and J - L is more than L. The new count reaches the band only when H misses J - L - 1 or more counters in a row while
the band is kept. That takes a run of at least L groups (about 5 min at the defaults), each of which every receiver
loses or whose records confirm no counter, before H has moved 2L counters (about 10 min) since the epoch. Its packets
are then late until its counter passes the band's last counter, H_old + L - 1, so at most 2L - p groups are lost, 512 at
the defaults. A shorter run costs nothing beyond the groups of the run. [design]

A band set by a move of H ahead lies behind H, so the count that made the move does not reach it, but the new count of a
later restart can land in it. Such a move can end a loss of reception of at least L groups of the old count in a row by
every receiver: the first copy after those groups moves H ahead by more than L counters and sets a band around the H
that it left. The band is kept until H is 2L counters past that copy's counter, or until another band is set. So the new
count can land in it in two cases. In the first, that copy comes before the restart, and H before the time of the
restart is fewer than 2L counters past that copy's counter. This holds, for example, when the broadcast sent that copy's
group less than 2L groups before the restart, or when every receiver then loses reception again and H stays. In the
second, that copy comes after the restart, from a lagging receiver, and H before the time of the restart is the H that
the move left. Let d be the number of counters from the H that the move left to the furthest counter of the old count
that H reaches. The lag conditions do not limit d. A band set by another move of H ahead by more than L counters, such
as the push of a restart forward or of a confirmed false counter, can hold the new count of a later restart in the same
way. The bounds below hold for it too, with d counted from the H that this other move left. [design]

A push confirms no counter in a band (section 4.2), so a push of the new count there starts no epoch, and its packets
there are late. In the second case, the new count's copies that come before the move are pushed while H is stale: they
start no epoch when they are E or fewer behind it, and they are late when they are W or more behind it. The new count
loses its groups until it passes H, or until a push of it starts an epoch. A push starts one when the new count leaves
the band past the band's last counter, which is L - 1 ahead of the H that the move left, and the counter it confirms is
more than E behind H. That needs d to be more than E + L. In the second case such an epoch fails condition 3, since the
old count's last group is then more than E + L counters ahead of H before the time of the restart. A push also starts
one when the counter it confirms is behind the band's first counter and more than E behind H. The band's first counter
moves ahead with H, so a lagging receiver's copy of one of the new count's first groups can do so while the other
receivers' copies are still in the band; the new count has then lost about as many groups as that receiver lags.
[design]

The loss of the new count is counted from its first counter that a push confirms, or would confirm but for the band
(section 4.2), over every counter until the new count passes H, whether or not a receiver got its group. That first
counter is at most E behind the H that the move left, so the new count loses at most about d + E groups. If a later move
sets another band in place of the one that holds that first counter, d and the bounds of this paragraph still count from
the H that the earlier move left. The loss is smaller when a push of the new count confirms a counter whenever the new
count is outside the band and more than E behind H: the first such push starts an epoch. The new count then loses up to
about d + L groups, and up to the largest lag more in the second case, since it can then be that far behind the band's
first counter when the band is set. Over all d, that is at most about E + 2L groups plus the largest lag, so at most
about E + 3L groups, which is 1,280 groups at the defaults (about 26 min). When the new count's groups outside the band
and more than E behind H are each lost by every receiver or have records that confirm no counter, no push of it starts
an epoch. It is then late until it passes H, and its loss can reach about d + E groups, with no limit from the lag
conditions. Before the first counter from which the loss is counted, the new count can also lose groups whose records
meet none of the conditions of section 4.2, as after a restart that no push detects (the last paragraph of this
section). [design]

The bound of about d + E groups follows from the rules above. The smaller bounds, which hold only under that condition
on pushes, come from simulations by the independent verifiers of this specification, not from a proof (`PROVENANCE.md`,
section "Design advice weighed"). The largest such losses come with d near E + L. For example, in the second case at the
defaults with d = 768, the bound is about 1,034 groups (about 21 min) with a largest lag of 10 groups, and
about 1,279 groups (about 26 min) with a largest lag of 255 groups. The loss in the verifiers' runs of that case
reached 1,035 and 1,280 groups, 1 more than these bounds. In the bounds of this section, "about" allows
a group or two more. After a move of more than 2^31 - L, the band's first counters are more than 2^31 behind H and so
count as ahead of it (section 3.4), but H would reach them only after about 2^31 more counters, long after the band is
dropped. [design]

A false counter f (section 4.2) is confirmed only when a second check also passes by chance: the unit CRC, or a match
with the counter of an earlier rule-A record. Rule A gives the record that carries f the coordinate (f, 0); when that
record is intact, rule B also gives f to the next two records of its group when they are intact
(`L1-FORMAT.md` section 5.4). That group of the true count, the carrier, then confirms nothing, and the records that
went to f are lost to it; with one receiver the carrier is lost. Let t be the first counter of the true count that a
push confirms after f outside any band that f sets. With one receiver and no gap, t is the first counter after the
carrier's that no band holds, when the phase-0 record of the group there confirms its counter. When f sets no band, that
is the counter after the carrier's. Otherwise it is H_old + L, or f - W + 1 when f is ahead of H_old and that comes
first (the band does not close the counters less than W behind H), but never before the counter after the carrier's. The
carrier is H_old + 1 when the group before it confirmed its counter, and further on when one or more groups before it
confirmed nothing; with the carrier at H_old + 1, t is H_old + 2 without a band, and with one it
is H_old + L (H_old + 2 when L is 1), or f - W + 1 when that comes first. Each group from there on whose phase-0 record
confirms nothing moves t one counter on. The list gives the outcomes with one receiver, `max_held_groups` 0 or at
least 2, and no call of `kcbs_flush()` or `kcbs_finalize_through()`; the list after it says what damage at f, those
calls, a limit of 1 and other receivers change. [design]

By where f lies:

- Ahead of H_old by L counters or fewer: f moves H. The true count is late until it is less than W behind f, and at f
  its records quarantine the coordinates that hold the records that went to f: at most L groups are lost. In this case
  and the next, f can lie between H_old and the carrier when the groups before the carrier confirmed nothing; the true
  group f then came before the records that went to f. When the limit of held groups made it final before they came,
  which needs more than `max_held_groups` held groups ahead of H_old, those records are late, or start a new held group
  f once its tombstone is dropped, as in the last bullet of this list.
- Ahead by more than L: f moves H and sets a band, and the true count is late in the band. When t is more than E
  behind f, which with t at H_old + L means f is more than E + L ahead of H_old, t starts an epoch. The true count then
  loses the groups from the carrier to t - 1, fewer than L when t is H_old + L, though rule C can give t - 1 its
  phases 1 and 2 after the epoch (`L1-FORMAT.md` section 5.5). The epoch drops the tombstone of f, so
  the true group f is pooled and handed out after the EPOCH event. Otherwise the true count is late until it is
  less than W behind f, and at f its records quarantine as above: up to E + L groups, 768 at the defaults, when t is at
  or before H_old + L.
- Behind H_old by more than E: f starts an epoch and sets a band, and the true count is late in the band,
  fewer than L groups. At t it moves H ahead by more than L, which sets a band again, or, when t is behind f, it starts
  a second epoch; with t at H_old + L, that is so when f is 2^31 - L or more behind H_old.
- Behind by W to E: f moves nothing. Its packets, and those of the records that rule B gave f, are late; where the
  tombstone of f holds a different digest at their position, they are late conflicts with LATE events
  (`KCBS_EV_LATE`, section 7.1), and the others are classified as section 5.2 says.
- At H_old or behind it by less than W: f moves nothing either. While counter f is not closed, those packets are pooled
  into group f, like any packet whose body was changed in transmission, and quarantine its coordinates where they differ
  from what it holds. When counter f is closed (section 4; for example by a flush, by a call of
  `kcbs_finalize_through()` that reached f, by rule 1 once H is W or more ahead of f, or by the tombstone of a group f
  that the limit made final or that an epoch kept), they are late as in the case above. When the limit of held groups
  made the true group f final and its tombstone is dropped while counter f is not closed, as with a small T, the records
  that went to f start a new held group f, which is handed out a second time, with the carrier's units and no EPOCH
  event between (section 4).

What damage at f, a call of `kcbs_flush()` or `kcbs_finalize_through()`, a limit of 1 and other receivers change:

- Quarantine at f needs a record of the true group f that gets counter f. When packet 3 of the phase-0 record of the
  true group f is changed in every copy that comes while counter f is not closed, no record of it gets counter f
  (`L1-FORMAT.md` section 5): the context hands out counter f with the records that went to f, which are the
  carrier's units, with no CONFLICT event (`KCBS_EV_CONFLICT`, section 7.1) and no LATE event. A copy with an intact
  packet 3 that comes while counter f is closed (section 4) is late, with LATE events where the tombstone of f holds a
  different digest at its position (section 5.2). A copy that confirms f while f is more than E behind H starts an epoch
  instead and is pooled (the first paragraph of this section); that needs a lag of more than E groups.
- When f is ahead of H_old, a call of `kcbs_flush()`, or of `kcbs_finalize_through()` with a counter at or after f, that
  comes while H is still f (before the true count passes f or starts an epoch) sets F at or after f, so rule 2 closes f
  and the counters behind it (section 4.5). When t starts no epoch, the true records that come after the call are then
  late up to F, with LATE events at f where the tombstone of f holds a different digest at their position. The true
  count loses at most the groups from the carrier to F, and also f when f is behind the carrier; when F is behind the
  carrier, it loses only the carrier and f. Besides, as at any flush, a call of `kcbs_flush()` makes final every held
  group ahead of H, and data for such a group that comes after the call is late while its tombstone is kept
  (sections 4 and 4.7). The stall flush of `kcbsd` is such a call, and it comes while the true count is in the band,
  since pushes there confirm nothing (`KCBSD-CLI.md` section 6); with it, when t starts no epoch, the true count loses
  the groups from the carrier to f. When t starts an epoch after the call, the epoch drops F and the tombstone of f, and
  the true count loses the same groups as without the call. A call of `kcbs_finalize_through()` after that epoch, with a
  counter at or after f, closes the true count up to that counter like any count, and the true group f is then not
  handed out.
- When f is 2 or more counters ahead of the carrier and t starts no epoch, with `max_held_groups` 1 and W of 2 or more,
  group f is held alone, and the limit makes it final when the true count offers its first group less than W behind f
  (section 4.6). The true records at f are then late, with LATE events where the tombstone of f holds a different digest
  at their position, while that tombstone is kept; a T of W - 1 or more keeps it. With a smaller T, such as 0, they can
  come after that tombstone is dropped: they then start a new held group f, which is handed out a second time with no
  EPOCH event between (section 4). When f is the counter after the carrier's, the true records at f come while f is
  held, and they quarantine as in the first bullet of the list by where f lies.
- With several receivers, one that lags can confirm, after t, a counter u of the true count that the first receiver did
  not confirm. When u is more than E behind f, it starts the epoch in place of t. The true count then loses the groups
  from the carrier to u - 1, the carrier also when u is behind it. When the lagging receiver lags by
  more than W - 1 groups, so that its copy of a group's last record comes after the first receiver's first record of the
  group W counters on, the true count also loses about as many groups after u as the receiver lags; with a lag
  between W - 1 and W groups it loses only later records, of u or of the groups after it. The first receiver's copies of
  those groups came while H was f, and the lagging receiver's copies, or their later records, come W or more behind H
  once the first receiver moves H again.
- A receiver whose copy of the carrier's phase-0 record is intact confirms the carrier's counter, which can
  move H to W or more counters ahead of f before rule B gives f the carrier's other records; those are then late.

The loss bounds of the list by where f lies are for one receiver; this page states none for several. [design]

E is larger than the backward steps seen in the bundled dumps. Each of them steps back 66 to 243 counters and then
repeats 54 to 81 earlier groups, in which every packet that is good in both copies is equal
(`L1-FORMAT.md` section 2.5). With the defaults (W = 4, E = 512, T = 512) such repeats are late (section 5.2):
duplicates, or new where the tombstone holds nothing at that position, because the first copy, or a record next to it,
lacked a packet that the repeat holds (in the dump of recorded vector R05). In each dump the source delivers the start
of its recording again, and the broadcast does not step back (`L1-FORMAT.md` section 2.5). In the terms of the lag
conditions the repeated records are pushes whose lag is the time since their first copy: 70.7 to 248.3 groups in the
bundled dumps, so a largest lag of 249 groups, below L. With that largest lag the bound at a false counter in
condition 3 is fewer than 6 counters. A step back of the broadcast itself by E or fewer counters, like the steps in the
dumps, is a restart behind H that no push detects. When the broadcast steps forward again before the groups it sends
after the step back reach H, those groups are the old count of that second restart and end at or behind H_old. When they
end behind H_old, lag condition 3 fails there, and this page makes no claim under the lag conditions for it. E should be
at least twice the largest lag, a source's repeats included, plus 2 groups. Then L, which is E / 2 rounded down, is
above the largest lag (condition 1). The old band holds back only receivers that lag by fewer than L groups, and a
record from a receiver that lags by more than E groups starts an epoch. E is at least 2W (section 2), so L is
at least W: when a count leaves a band and starts an epoch, its new H is then W or more ahead of the groups at and just
behind the band's H_old, and rule 1 keeps them closed although the epoch drops their tombstones. A restart that
lands behind H is detected only when a push confirms a counter of the new count more than E behind H. When the first
counter of the new count that a push confirms is E or fewer behind H, or ahead of it, that push does not detect it. The
packets of the new count are then late while they are in a band or W or more behind H; at the last
W counters (H - W + 1 to H) they join the old count's groups that are still held there, and the conflicting copies
quarantine those coordinates. So the new count can lose its groups before that first confirmed counter, and from it on
until it passes H: up to E + 1 groups when no copy of the old count moves H ahead after that push. When the receivers
whose copies come before that push lost the old count's last groups, a lagging receiver's copies of the old count can
move H ahead after that push. They come at most the largest lag plus 1 group after the broadcast sent them. So when none
of them moves H ahead by more than L counters, they move it by at most about L counters plus the largest lag, and the
new count can lose up to about E + L groups plus the largest lag from that counter on. When one of them moves H ahead by
more than L counters, it sets a band. If a push of the new count confirms a counter whenever the new count is outside
that band and more than E behind H, the new count can lose up to about E + 2L groups plus the largest lag (the paragraph
that starts "A band set by a move of H ahead" and the three after it). Otherwise it can lose more, with no limit from
the lag conditions. The bounds of E + 1 groups and of about E + L groups plus the largest lag count every counter of the
new count from that first confirmed counter until it passes H, whether or not a receiver got its group. The bound
of E + 1 groups follows from the epoch rule. The bounds that add the largest lag come from the verifiers' simulations,
not from a proof. The old count can lose its last W groups. A receiver that lags can still confirm an earlier counter of
the new count more than E behind H and so start the epoch later; the groups lost stay within these bounds. [design]

### 4.5 Host-driven finality

`kcbs_finalize_through(ctx, c)` closes every counter x with `(x - B) mod 2^32 <= (c - B) mod 2^32`, and each held group
among them becomes final, in the order of section 7.2. B is `H - 2^31` when H is set and 0 when it is not, as in
section 7.2, so with H set the counters up to 2^31 behind H count as below it, and with H unset the comparison is
numeric. The context keeps F, the c of the last call that did something (rule 2 of section 4). Calls are monotonic:
while the context keeps F, a call whose c gives a smaller `(c - B) mod 2^32` than F does nothing. Any call not
ignored by this monotonicity check updates F to c (when F is unset or `(c - B) mod 2^32 >= (F - B) mod 2^32`), even
when no held group exists at or before c, and then runs the after-call forget check below. [design]

The context forgets F by these checks, made after each call and after each move of H. When H is first set, it forgets F,
since a call made while H was unset compares counters by number. After a call, it forgets F when `(H - F) mod 2^32` is
from W to 2^31, since rule 1 then closes every counter that F closes. After a move of H from H_old, it forgets F when
`(H - F) mod 2^32` is now at least W and either F was at or behind H_old or the move took H ahead of F; so a move of H
by nearly 2^31 counters cannot leave F looking ahead of H, which would make rule 2 close every counter. An epoch drops F
(section 4.4). [design]

A host may use `kcbs_finalize_through()` to apply a deadline of its own, for example from the receive times; `kcbsd`
uses `kcbs_flush()` instead ([`KCBSD-CLI.md`](KCBSD-CLI.md) section 6). `kcbs_finalize_through()` returns `KCBS_E_STATE`
in at-flush mode. [design]

### 4.6 The limit of held groups

When an offer in a push would make more than `max_held_groups` groups held, the held group that comes first in the order
of section 7.2 becomes final before the offer, with B = H - 2^31 for H as it stands then, or 0 when H is unset; that is
the group furthest behind H, else the one at H, else the one nearest ahead of H, and with H unset the smallest counter.
The group of that offer is not a candidate. `groups_final_by_limit` grows by 1 for each group made final this way. With
`max_held_groups` 0 there is no limit; at-flush mode always has 0 (section 2). Unconfirmed counters far ahead of H are
held in the same pool as the others and become final as section 4.3 says. The limit counts them, so a run of false
counters uses at most `max_held_groups` groups of memory. [design]

### 4.7 End of a source and flush

`kcbs_end_source(ctx, id)` clears that source's window and forgets its sequence state and its last rule-A counter. Its
records in the window that no window has assigned stay unassigned and are not counted anywhere. It makes no group final.
The source keeps its slot and its counters (section 3.1). For an id that holds no slot, or a source that has already
ended, it returns `KCBS_OK` and does nothing; for id 0 it returns `KCBS_E_ARG`. [design]

`kcbs_flush(ctx)` makes every held group final. In horizon mode with H set, it first does what
`kcbs_finalize_through(ctx, H)` does (section 4.5), so the counters at or behind H stay closed after the flush; the held
groups ahead of H then become final too, all in the order of section 7.2. In horizon mode a context takes pushes after a
flush, and data for a group already final is late while its counter is closed (section 4). In at-flush mode the flush
ends the batch: a later push with a valid context returns `KCBS_E_STATE`, whatever its other arguments, and changes
nothing, a later `kcbs_flush()` does nothing, and the host polls the last events and closes the context. [design]

### 4.8 Order of work in one push

A push of a record does, in order:

1. the sequence checks of section 3.2 (a dropped record stops here);
2. the epoch check of section 4.4, for a record that confirms by condition 1, 2 or 3;
3. the window rules of `L1-FORMAT.md` section 5, then the offer of the good packets of every assignment that the record
   completes, in the order of the records in the source, oldest first, and within a record from packet 0 to 3 (each
   packet is pooled or late; the limit of section 4.6 is checked at each offer, in that order);
4. confirmation (section 4.2) and the move of H, which may make groups final and may set or drop the old band
   (section 4.4).

So a rule-C window that the phase-0 record of c + 1 completes offers its records for c before the pushed record's own
packets, and before c + 1 moves H. In a push that starts an epoch, the events come out in this order: the groups that
the epoch made final (step 2), the EPOCH event, the LATE events of step 3, then the groups that
steps 3 and 4 made final. [design]

## 5. Late data

### 5.1 What is late

A packet offered (`L1-FORMAT.md` section 5.6) to a closed counter (section 4) is late. It is never pooled and never
changes an emitted event. A window can assign a record to a group that became final while the window waited for its
later records; its packets are then late too. Rule B marks a counter as a baseline group (`L1-FORMAT.md` section 6.5)
only when that counter is not closed at the time of the offer; the mark is kept on the held group and reflected in
`KCBS_EV_GROUP.group_flags` (`KCBS_GROUP_BASELINE`) and in `baseline_groups`, `extra_groups` and `missing_baseline`
when the final group is emitted by `kcbs_poll()` (section 8). When a rule-B window matches a counter that is already
closed, its packets are offered as late (section 5.2), and `baseline_groups`, `extra_groups` and `missing_baseline` are
unchanged. [design]

### 5.2 Tombstones

When a group becomes final, the context keeps a tombstone for it: per phase, the outcome (unit, row, conflict,
reassembly failure or nothing) and, per packet position, a 64-bit FNV-1a digest of the 179-byte body that was pooled, or
"empty". FNV-1a (Fowler-Noll-Vo, variant 1a) with 64 bits starts from `0xcbf29ce484222325` and, per byte, combines the
byte in by exclusive or (XOR) and multiplies by `0x100000001b3` modulo 2^64. Tombstones are kept for the last T final
groups (by order of finality); `tombstone_groups` = 0 keeps none. The order of finality follows the steps of
section 4.8: a group that the limit makes final in step 3 of a push comes before those that step 4 makes final, though
its GROUP event can come after theirs (section 7.2). [design]

A late packet at (c, p, k) is classified:

| Class | When | Counter |
|---|---|---|
| duplicate | the tombstone of c holds a digest at (p, k) equal to the packet's, or (c, p) was quarantined | `late_duplicate` |
| conflict | the tombstone holds a different digest at (p, k) | `late_conflict` |
| new | the tombstone of c exists and (p, k) was empty | `late_new` |
| unclassified | no tombstone of c is kept: c was closed without being held (by rule 1, 2 or 4 of section 4, for example after a flush or in the old band), or its tombstone was dropped while one of those rules still closes c | `late_unclassified` |

In this section and in section 6, the batch result is that of `L1-FORMAT.md` section 7 over the records of every push
that returned `KCBS_OK` (section 11). A late packet at a quarantined coordinate is a duplicate because in a batch run
nothing that arrives changes a quarantined coordinate (`L1-FORMAT.md` section 6.3). A duplicate never changes the batch
result, except where the tombstone digest that it matches, or the quarantine, came from a record that was pushed after a
`kcbs_end_source()` and whose packets a batch run does not pool at that coordinate (the two kinds of record below).
[design]

A late conflict also emits a `KCBS_EV_LATE` event with the coordinate, the position and the source. A packet that two
windows offer (`L1-FORMAT.md` section 5.6) is classified, counted and reported at each offer. Nothing emitted is
retracted: an EVS frame that has been played cannot be taken back. [design]

A late conflict is the one contradiction of the batch result that the library reports at its coordinate: in a batch run
the conflicting copy would have quarantined the coordinate (`L1-FORMAT.md` section 6.3). That need not hold where the
late copy, or the tombstone digest that it differs from, came from a record that was pushed after a `kcbs_end_source()`
and whose packets a batch run does not pool at that coordinate (the two kinds of record below). The event tells the host
that it happened. [design]

Live output can differ from the batch result in other ways, with no LATE event. A batch run pools packets that live
output does not pool: late new and late unclassified packets; the packets of records that a window would have assigned
across a `kcbs_end_source()` (section 4.7); after one, the packets of records that live output drops, and of records
that only a window holding such a dropped record assigns (below); and, with flag bit 2, the packets of records that only
rule B would assign (section 3.3). Such a packet can make the batch result differ from live output at its coordinate in
three ways:

- it fills a position that live output left empty, so live output lacks it;
- it differs from another body offered at its position, and the batch run quarantines the coordinate: a body that live
  output pooled, before or after the packet came, or another such packet;
- it completes the four bodies of a coordinate that live output handed out as a packet row, and the joined unit has a
  wrong unit CRC, so the batch result has neither a unit nor a row there (`L1-FORMAT.md` section 6.4).

Live output and a batch run can also accept different records after a `kcbs_end_source()`. The end forgets the source's
sequence state (section 4.7). Live output then accepts the source's next record whatever its `seq` (section 3.2), and
checks the records after that one against the records after the end. A batch run reads each source's records as one run.
It checks the records after the end against the `seq` of the last record that it accepted before the end, until it
accepts a record ahead of that `seq` or the source resyncs. Live output can then pool the packets of records that the
batch run drops as duplicate or backward records. The batch run can pool the packets of records that live output drops
as duplicate or backward records. The record that completes a resync of the batch run can be such a record, for example
when the first records after the end come out of order, or when a stale record comes first and the source then restarts
its `seq`. A window that holds a record that only one side accepts can assign the other records of that window on that
side only. Each side can then also pool the packets of records that both sides accept but only it assigns. Where one
side pools a packet that the other does not, that side can hold a unit, a larger packet row or a conflict that the other
lacks, or a reassembly failure where the other has a packet row, as in the three ways above. The counters `records_read`
and `records_assigned` can differ either way. [design]

Live output can also give two or more GROUP events with one counter, in two cases. In the first, a group is handed out
a second time (section 4); a false counter and a restart that starts no epoch are two causes (section 4.4). In the
second, after an epoch, the new count's group is handed out at a counter where a group of an earlier count was handed
out (section 4.4). A batch run pools the packets of every hand-out except those of two kinds of record: the records that
it drops as above, and the records that live output assigned only through a window that held such a dropped record. The
record that completes a resync of the batch run can be one of the second kind. The batch run quarantines the coordinates
at which the hand-outs hold different bodies at one position. Where one hand-out fills positions that another left
empty, the batch result can have a unit, a larger packet row or a reassembly failure that no hand-out gave
(`L1-FORMAT.md` section 6.4). While the lag conditions of section 4.4 hold, an EPOCH event comes between the GROUP
events in the second case. After an epoch, the old count gives no GROUP event at a counter where each of its packets
came late, and those packets are among the late packets above. Invariant 2 of section 6 gives the conditions under which
live output equals the batch result. [design]

## 6. Parity with the batch rules

These invariants tie the live interface to `L1-FORMAT.md` and its vectors. [design]

1. At-flush mode. Push a set of dump files with `seq` = record index, one `source_id` per file and no flag bit 2, in
   any interleaving of the files' records, with `max_sources` at least the number of files open at once, then call
   `kcbs_flush()` and drain `kcbs_poll()` until it returns `KCBS_OK`. Then the UNIT, ROW and CONFLICT events, sorted by
   counter and phase, give the batch result of
   `L1-FORMAT.md` section 7 for the same files: its units are the UNIT events; its packet rows are the ROW events plus
   one row with `ok = 15` per UNIT event; its conflicts are the CONFLICT events. These counters equal the report fields
   of the same names: `records_read`, `records_assigned`, `units`, `packet_rows`, `complete_groups`,
   `baseline_groups`, `extra_groups`, `reassembly_failures`, `rejected_bad_unit_crc` and
   `rejected_unexpected_header` (the two `rejected` fields), and `conflicts` and `missing_baseline` (the lengths of the
   two lists). The order of the poll calls does not matter.
2. Horizon mode. At the end of a run with a final `kcbs_flush()`, the set of UNIT, ROW and CONFLICT events equals the
   batch result of every push that returned `KCBS_OK`, the records that the sequence checks dropped included (a push
   that returns an error changes nothing, section 11), when all of these hold:
   - `late_new`, `late_conflict` and `late_unclassified` are 0;
   - `epochs` and `groups_final_by_limit` are 0;
   - no two GROUP events have the same counter;
   - no push set flag bit 2 (section 3.3);
   - no source pushed a record after a `kcbs_end_source()` for it (section 4.7: the end clears the source's window and
     forgets its sequence state, while a batch run reads each source's records as one run).

   Two GROUP events with one counter mean that a group was handed out a second time, which the library does not count
   (section 4; a false counter and a restart that starts no epoch are two causes, section 4.4), or that the new count of
   a restart used the counter again after an epoch (section 4.4).
3. Conservation. At any time, every offer of a packet to the pool is counted exactly once:
   `packets_offered = packets_pooled + packets_late`, where `packets_late` is the sum of the four late counters, and
   `packets_pooled` counts each offer to a group that was not final (identical re-offers included).

A harness that runs the vectors through the library (rather than through a separate batch path) checks invariant 1 on
every vector of `../vectors/l1/` and `../vectors/recorded/`.

## 7. Events

### 7.1 Event types

| Type | Value | When | Contents |
|---|---|---|---|
| `KCBS_EV_UNIT` | 1 | a final coordinate with a unit | counter, phase, `ok_mask` (always 15), the 716 bytes, `rules`, `n_sources` |
| `KCBS_EV_ROW` | 2 | a final coordinate with a packet row and no unit | counter, phase, `ok_mask`, 716 bytes with absent bodies zero, `rules`, `n_sources` |
| `KCBS_EV_CONFLICT` | 3 | a final quarantined coordinate | counter, phase |
| `KCBS_EV_GROUP` | 4 | after the coordinate events of each final group | counter, the 60 words, their states and known masks (`L1-FORMAT.md` section 9.1), `group_flags` |
| `KCBS_EV_LATE` | 5 | a late conflict (5.2) | counter, phase, position, `source_id` |
| `KCBS_EV_EPOCH` | 6 | a new epoch (4.4) | the new counter |

An event never names a counter that is not final, except EPOCH.

A coordinate that failed reassembly (`L1-FORMAT.md` section 6.4) gives no coordinate event; it is counted. `rules` has
bit 0 when rule A, bit 1 when rule B and bit 2 when rule C assigned a record whose packets were pooled at the
coordinate; other bits are reserved and 0. `n_sources` counts the sources that offered at least one packet pooled at
the coordinate, copies equal to a body already held included, so it does not depend on the order of arrival. To keep
memory bounded at `kcbs_open()` (section 1), each held coordinate tracks a `max_sources`-bit bitset (one bit per source
slot) plus a `departed_sources` counter. When a source slot is reused by another `source_id` before a coordinate is
polled (section 3.1), its bit is cleared on every held and not-yet-polled finalized coordinate where it was set and
`departed_sources` increases by 1. At event emission, `n_sources` equals the number of set bits in that bitset plus
`departed_sources`. When no contributing slot is reused before finality, `n_sources` is the exact count of distinct
sources; if a source whose slot was reused later reopens and contributes again to the same still-held coordinate, it is
counted as a new source lifetime. `group_flags` has bit 0 when the group is complete and bit 1 when it is a baseline
group. Hosts ignore event types they do not know. [design]

### 7.2 Order

Events come out in this order:

1. Events caused by a push come out after the events of earlier calls. A push queues its LATE events first, in the
   order of the records' packets, then the events of the groups it made final. A push that starts an epoch has the
   order given in section 4.8.
2. Groups made final by one call come out oldest first: in ascending order of `(c - B) mod 2^32`, where B is `H - 2^31`,
   with H as it was before the call made any of them final: for the groups of an epoch the H before the epoch, and for
   the other groups of a push the H before its step 4 (section 4.8). When H was unset then, B comes from the H that the
   call sets, and B is 0 when the call sets none. So with H unset, as in at-flush mode, the order is numeric, and after
   a move of H by nearly 2^31 counters the groups it leaves more than 2^31 behind come before those that rule 1 makes
   final (section 4.3).
3. Within a group: phase 0, 1, 2, each with at most one UNIT, ROW or CONFLICT event, then the GROUP event.
4. An EPOCH event comes after the events of the groups that the new epoch made final, and before any LATE event of
   the same push.

When `max_held_groups` is 0 (where event queues grow dynamically), the order of events does not depend on when the host
polls. When `max_held_groups` is above 0, the host drains `kcbs_poll()` until it returns `KCBS_OK` before calling
`kcbs_push_msc()`, `kcbs_push_unit()`, `kcbs_finalize_through()`, or `kcbs_flush()` (section 1). [design]

## 8. Counters

`kcbs_get_stats()` fills a `kcbs_stats` with the L1 counters of `L1-FORMAT.md` section 11 plus the following, all since
the context was opened. `kcbs_get_source_stats()` fills the per-source ones for one source. [design]

Update timing: `groups_held`, `groups_final`, `groups_final_by_limit`, `epochs`, `horizon`, `horizon_set`,
`counters_confirmed`, `packets_offered`, `packets_pooled`, `late_*`, `records_read`, `records_assigned`, `rejected_*`,
`records_odd_length`, `packets_good`, `packets_bad`, and per-source `records_read`, `records_assigned`, and `seq_*`
update during `kcbs_push_*()`, `kcbs_finalize_through()`, and `kcbs_flush()`. Assembly-derived finality counters
(`units`, `packet_rows`, `conflicts`, `reassembly_failures`, `complete_groups`, `baseline_groups`, `extra_groups`,
`missing_baseline`, `words_lost`, `words_masked_unknown`, `words_partial`, and per-source `units_contributed`) update as
`kcbs_poll()` assembles and emits each finalized group. [design]

| Counter | Meaning |
|---|---|
| `packets_offered`, `packets_pooled` | section 6, invariant 3 |
| `late_duplicate`, `late_conflict`, `late_new`, `late_unclassified` | section 5.2 |
| `groups_final`, `groups_held` | groups made final so far, and held now |
| `epochs`, `groups_final_by_limit` | sections 4.4 and 4.6 |
| `horizon`, `horizon_set` | H and whether it is set |
| `counters_confirmed` | pushes that confirmed at least one counter (section 4.2) |
| per source: `records_read`, `records_assigned`, `seq_gaps`, `seq_frames_lost`, `seq_duplicates`, `seq_backward`, `seq_resyncs`, `units_contributed` | section 3.2; when `kcbs_poll()` emits a `KCBS_EV_UNIT` event, only source slots whose contributor bit is still set for that coordinate (section 7.1) increment `units_contributed` (a source whose slot was reused and forgotten does not receive `units_contributed` for packets offered before reuse) |

## 9. Units instead of records

Some hosts hand over only reassembled units. `kcbs_push_unit(ctx, meta, du, ok_mask)` is exactly
`kcbs_push_msc(ctx, meta, rec, 728)` with the record built from the unit: packet k has the expected header of position k
(`L1-FORMAT.md` section 2.2), body k of `du`, and a right CRC when bit k of `ok_mask` is set, a wrong one when it is
clear. Phase and counter come from the body bytes, as always. [design]

The host must keep these conditions:

- `seq` counts DRM frames, including frames for which the host had no unit; otherwise it sets flag bit 2 (3.3).
- A set bit in `ok_mask` means that the packet's own CRC passed. A host that has no per-packet status sets 15 when the
  unit CRC passes and does not push the unit otherwise (the missing frame shows as a gap in `seq`).
- Bodies whose bit is clear are ignored; they may hold anything.
- Bits 4 to 31 of `ok_mask` are 0; a set bit gives `KCBS_E_ARG`.

Pool equality is over the 179 body bytes only, so a packet from a unit and the same packet from a record are one
copy. [design]

## 10. Detection

`kcbs_is_kcbs2(const kcbs_sdc_info *)` applies the match rule of `L1-FORMAT.md` section 4.2 and
returns 1 for a match and 0 otherwise, also for a NULL pointer, a `struct_size` below the v1 size or a set reserved
field. It keeps no state and may be called without a context. [design]

| Field of `kcbs_sdc_info` | Meaning |
|---|---|
| `service_id` | 24-bit service identifier from the FAC (fast access channel) |
| `short_id` | 0 to 3 |
| `packet_mode` | packet mode indicator of the SDC (service description channel) type 5 entity |
| `data_unit_indicator` | SDC type 5 |
| `packet_id` | SDC type 5 |
| `app_domain` | SDC type 5 application domain |
| `packet_len` | SDC type 5 packet length (bytes in a packet's data field) |
| `stream_len_a`, `stream_len_b` | SDC type 0 part A and part B lengths of the service's stream |
| `app_data`, `app_data_len` | SDC type 5 application data bytes |

The library does not parse raw FAC or SDC bytes: the host's DRM decoder already does, and passes the fields. [design]

### 10.1 Other helpers

- `kcbs_crc16(data, len)` returns the CRC-16 of `L1-FORMAT.md` section 2.1, so a host can check packets with the
  library's own code.
- `kcbs_source_id(name, len)` returns the source id of [`KCBX.md`](KCBX.md) section 4.
- `kcbs_version()` returns a fixed string `libkcbs-core <version>`, for example `libkcbs-core 1.0.0`.
- `kcbs_strerror(code)` returns a fixed English string for each return value of section 11, and `"unknown"` for any
  other value.

None of them needs a context. [design]

## 11. Return values

| Value | Name | Meaning |
|---|---|---|
| 0 | `KCBS_OK` | success (for `kcbs_poll`: no event) |
| 1 | `KCBS_EVENT` | `kcbs_poll` filled an event |
| -1 | `KCBS_E_ARG` | a null pointer, a record length of 0 or above 1,048,576, a `source_id` of 0 (also for `kcbs_end_source()`), an out-of-range limit, at-flush mode with `max_held_groups` other than 0, an `ok_mask` above 15, a `struct_size` below the v1 size of `kcbs_event`, `kcbs_stats` or `kcbs_source_stats` (section 2), an unknown id for `kcbs_get_source_stats()` |
| -2 | `KCBS_E_UNSUPPORTED` | an unknown ABI, flag (`kcbs_config.flags` or `kcbs_meta.flags` bits 3 to 31), finality mode or reserved field (`kcbs_config.reserved`, `kcbs_meta.reserved0` or `kcbs_meta.reserved1`), or a `kcbs_config` whose `struct_size` is below the v1 size |
| -3 | `KCBS_E_NOMEM` | memory could not be allocated (section 1) |
| -4 | `KCBS_E_LIMIT` | every source slot holds an open source (3.1) |
| -5 | `KCBS_E_STATE` | a call that the state or mode does not allow: `kcbs_finalize_through()` in at-flush mode (4.5), a push after `kcbs_flush()` in at-flush mode (4.7), or `kcbs_push_msc()`, `kcbs_push_unit()`, `kcbs_finalize_through()`, or `kcbs_flush()` while unpolled events wait and `max_held_groups` is above 0 (section 1) |

When multiple error conditions hold, checks run in this order:

1. NULL context pointer (`ctx == NULL`), or NULL `cfg` or `out` in `kcbs_open()` returns `KCBS_E_ARG` (`kcbs_close(NULL)`
   does nothing; `kcbs_is_kcbs2(NULL)` returns 0).
2. Context state checks on a valid `ctx` return `KCBS_E_STATE` (post-flush push in at-flush mode, `kcbs_finalize_through()`
   in at-flush mode, or `kcbs_push_msc()`, `kcbs_push_unit()`, `kcbs_finalize_through()`, or `kcbs_flush()` while
   unpolled events wait with `max_held_groups` above 0; takes precedence over all other arguments on a valid `ctx`).
3. Other required NULL pointer arguments (`meta`, `rec`, `du`, `ev`, `st`) return `KCBS_E_ARG`.
4. Unsupported ABI, `kcbs_config.struct_size` below v1 size, unknown flags, unknown finality mode, or non-zero
   reserved fields (`kcbs_config.reserved`, `kcbs_meta.reserved0`, `kcbs_meta.reserved1`) return `KCBS_E_UNSUPPORTED`.
5. Value or range errors (`struct_size` below v1 size for `kcbs_event`, `kcbs_stats`, or `kcbs_source_stats`,
   `source_id` 0, `len` 0 or above 1,048,576, `ok_mask` above 15, out-of-range limits, at-flush mode with
   `max_held_groups` other than 0, or an unknown `source_id` in `kcbs_get_source_stats()`) return `KCBS_E_ARG`.
6. Resource or capacity checks return `KCBS_E_LIMIT` (all source slots open) or `KCBS_E_NOMEM` (allocation failure).

A call that returns an error changes nothing. A record of any length from 1 to 1,048,576 is accepted; one whose length
is not 728 is unusable (`L1-FORMAT.md` section 5.2). [design]

## 12. Versioning

`KCBS_ABI_VERSION` is 1. A later version may add fields at the end of `kcbs_config`, `kcbs_stats`, `kcbs_source_stats`,
`kcbs_event` and `kcbs_sdc_info` (each has `struct_size` first), new event types, new counters and new flag bits. It
does not change the meaning of a v1 field. A frame clock (a counter for phases 1 and 2 inferred from a source's `seq`)
is not in v1; when it comes, it will be a new flag bit, and a packet placed by it must never quarantine a packet placed
by rules A to C. [design]
