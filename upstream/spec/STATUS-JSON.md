<!-- SPDX-License-Identifier: GPL-2.0-or-later -->
# The status JSON of kcbsd and kcbs-receiver

Status: reviewed and confirmed by the owner on 2026-12-13; accepted by the independent verifiers (rounds 29 and 30).

`kcbsd` and `kcbs-receiver` (see [`KCBSD-CLI.md`](KCBSD-CLI.md) and [`KCBS-RECEIVER.md`](KCBS-RECEIVER.md)) report their
state as JSON (JavaScript Object Notation) lines. The format is a superset of the status output of the Dream 2.2 fork
that OpenWebRX+ uses, so that OpenWebRX+'s DRM (Digital Radio Mondiale) panel can show a receiver of KCBS-2, the DRM
shortwave service of North Korea's Korean Central Broadcasting Station (KCBS), unchanged, and it adds one object,
`kcbs`, for everything specific to KCBS-2. The library `libkcbs-core` writes no JSON; it gives the counters through
`kcbs_get_stats()` ([`KCBS-ABI.md`](KCBS-ABI.md) section 8).

Evidence labels are as in [`README.md`](README.md) section 2. The key names of section 3 are [documented: the
Dream 2.2.4 fork `github.com/wwek/dream` at commit `fddf0cc6`, `src/util/StatusBroadcast.cpp`], the one host source that
the owner allowed, for its JSON key names. Facts about types, timing, sockets and OpenWebRX+ come from a wider reading
that the owner has not confirmed; they carry the label [documented beyond permission], and [`README.md`](README.md)
section 5.1, item 14, asks the owner about them. Everything under `kcbs` is [design].

## 1. Framing and transport

- Each status is one JSON object in UTF-8 (8-bit Unicode Transformation Format) on one line, ended by one line feed
  (LF). No other line feeds appear in it. [documented beyond permission: Dream writes one object per line; OpenWebRX+
  splits on LF and parses each line]
- Numbers are finite: a value that is not known is `null` or left out, never NaN or infinity. [design]
- With `--status-socket PATH`, the program is the server: it creates a Unix-domain stream socket at PATH (removing a
  stale file first), accepts any number of clients, sends every object to all of them, and removes the file when it
  exits. A client that cannot take a whole line is dropped, never sent a part of a line.
  [documented beyond permission: Dream's socket roles and stale-file handling] [design: whole lines only]
- With `--status-file FILE` the lines go to FILE, or to standard output for `-`. [design]

## 2. Cadence

- Real-time mode (`KCBSD-CLI.md` section 5, whatever the inputs are) and `kcbs-receiver`: one object every 500 ms by
  the host's monotonic clock, sent whether or not anything changed. A new client gets its first object within 500 ms.
  [documented beyond permission: Dream sends every 500 ms] [design: monotonic clock] The process contract sketched in
  `docs/upstream-hosts-2026-12-05.md` sends one object per second; this page follows Dream's 500 ms.
- Replay mode (`kcbsd --replay`): one object each time a group becomes final, plus one at the end of the run. The
  replay output therefore depends only on the input, not on the speed of the machine. [design]

The key `kcbs.cadence` says which applies: `"host-500ms"` or `"group"`.

## 3. Dream keys

| Key | Always present | In `kcbsd` |
|---|---|---|
| `timestamp` | yes | integer, host Unix time in seconds when the object was built; in replay, the receive time of the last record in seconds, or 0 when unknown |
| `drm_time` | yes | `{"valid": false}` unless the receiver passes the DRM time; then as Dream: `valid`, `year`, `month`, `day`, `hour`, `min`, `timestamp`, `has_local_offset`, `offset_min` |
| `status` | yes | `io`, `time`, `frame`, `fac`, `sdc`, `msc`: integers, 0 OK, 1 CRC (cyclic redundancy check) error, 2 data error, -1 not present |
| `signal` | yes | `if_level_db`, `snr_db` (numbers; 0.0 when no signal); `wmer_db`, `mer_db`, `doppler_hz`, `delay_min_ms`, `delay_max_ms` only when known |
| `frequency` | yes | `dc_offset_hz`, `sample_offset_hz` (numbers), `sample_offset_ppm` (integer) |
| `mode` | with signal | `robustness`, `bandwidth`, `bandwidth_khz`, `interleaver` |
| `coding` | with signal | `sdc_qam`, `msc_qam`, `protection_a`, `protection_b` |
| `services` | with signal | `audio`, `data`: counts |
| `service_list` | with signal | one object per service: `id` (hex string, upper case, no `0x`), `label`, `is_audio`, `bitrate_kbps`, and Dream's optional keys |
| `media` | yes | `program_guide`, `journaline`, `slideshow`: booleans |
| `media_content` | no | never sent by `kcbsd` |

[documented: the key names] [documented beyond permission: their types, which keys are always present, and that
`mode`, `coding`, `services` and `service_list` come only with a signal]

Rules for `kcbsd` [design]:

- `kcbs-receiver` runs a DRM demodulator; it passes that demodulator's values for these keys unchanged.
- `kcbsd` on dumps or KCBX input has no demodulator. It sends `status` with -1 for `io`, `time`, `frame`, `fac` and
  `sdc`; `signal` with `snr_db` the mean of the known `snr_cdb` values of the records pushed since the previous status
  object, in dB, or 0.0 when none is known; `if_level_db` 0.0; `frequency` with zeros; `media` with three `false`; and
  no `mode`, `coding`, `services` or `service_list`.
- `status.msc` in every case, by the first rule that holds: -1 when no group is final yet, or, in real-time mode only,
  when no record was pushed in the last 2.4 s of host time (two groups); 0 when the last final group has at least one
  unit; 1 otherwise (the last final group has packets but no unit). In replay mode the 2.4 s rule does not apply.
  Dream's `msc` is the status of an audio service; for KCBS-2 there is no audio service in L1, so the KCBS-2 meaning
  replaces it.
- When `service_list` is present, the KCBS-2 service has `id` the signalled service identifier (`"A00002"` observed,
  `L1-FORMAT.md` section 4.1), `is_audio` `false`, and the label from the signalling.

OpenWebRX+ renames `mode` to `drm_mode` and sets `mode` to `"DRM"` before its panel sees the object, and its panel
reads `status`, `signal` and `media` without checking that they exist. Both are why those three objects are always
sent. [documented beyond permission: OpenWebRX+ `github.com/luarvique/openwebrx` at commit `9bfc9212`,
`csdr/chain/drm.py` and `htdocs/lib/MetaPanel.js`]

## 4. The kcbs object

Always present. Keys:

| Key | Type | Meaning |
|---|---|---|
| `schema` | string | `"kcbs-status-1"` |
| `cadence` | string | section 2 |
| `build` | object | `library` (`kcbs_version()`), `program` (for example `"kcbsd 1.0.0"`), `git` (the `git describe` output of the build, or `null`), `keys`, `evs` and `demod` (booleans with the meaning of the `--version` line, `KCBSD-CLI.md` section 8: the build has the key layer; an EVS (Enhanced Voice Services) plug-in is configured and loads, never in v1; the build has the DRM demodulator) |
| `service` | object | `id` (string, as in `service_list`, or `null`), `label` (string or `null`), `detected` (`"signalling"` when `kcbs_is_kcbs2()` matched, `"bytes"` when a unit with a right unit CRC arrived, `"unconfirmed"` otherwise; `L1-FORMAT.md` section 4) |
| `stages` | array | one object per processing stage: `name`, `active` (boolean), `default` (boolean); section 4.1 |
| `horizon` | object | `set` (boolean), `counter` (integer or `null`) |
| `counters` | object | the counters of `kcbs_stats` by their names in `kcbs.h`, as integers: `records_read` to `words_partial` (the L1 counters) and `packets_offered` to `counters_confirmed` (the live counters); `struct_size`, `reserved0`, `horizon_set` and `horizon` are not in it |
| `words` | object | `exact`, `masked_unknown`, `partial`, `lost`, `estimated`: word counts over the groups handed out so far |
| `last_group` | object or `null` | `counter`, `complete` (boolean), `words` (the five counts for this group alone) |
| `keys` | object | section 4.2 |
| `latency_ms` | object | section 4.3 |
| `sources` | array | section 4.4 |
| `drops` | integer | records dropped by `kcbsd`'s input queues (section 4.4) |
| `rejected_input` | integer | records the library refused, which `kcbsd` dropped (`KCBSD-CLI.md` section 3.2), over all sources, listed or not |
| `inputs` | array | section 4.5 |

### 4.1 Stages

L1 defines two stages: `salvage` and `pool`, both active and on by default. Later specs add stage names (for the key
layer, L2, and for audio). A stage that the build lacks is listed with `active` `false`. A host shows the list as it
comes and does not assume names. [design]

### 4.2 Keys

Until the specification of layer L2 exists, `keys` is `{"enabled": false}` in a build without the key layer, and
`{"enabled": true, "candidates": [...]}` in a build with it, where each candidate is
`{"counter": c, "margin": m}` with `m` the margin of the best key candidate for that group. The status never says that a
key is accepted: there is no `accepted` key and no count of accepted keys in schema `kcbs-status-1`. [design, following
the owner's answer on the EVS audit, plan section "Owner decisions on this plan"]

### 4.3 Latency

`latency_ms` has `group_final` and `end_to_end`, each `{"p50": x, "p95": y, "max": z}` in milliseconds over the
groups that became final in the last 60 s, or `null` when there are none:

- `group_final`: from the receive time of the last record that `kcbsd` pooled for a group to the host time when its
  GROUP event was polled.
- `end_to_end`: from the receive time of the first record of a group to the host time when the last output for it
  was written.

Both use the host clock and `rx_time_us`; they are `null` in replay and when the sources' receive times are unknown.
Later specs add per-stage figures under the stage's name. [design]

### 4.4 Sources

One object per source, in the order the sources started. A source starts at its first record that the library accepts; a
`HELLO` alone gives no object. A source that ends and starts again under the same id keeps its object, and its `ended`
goes back to `null`. `kcbsd` keeps the object of a source whose slot the library has given to another source
(`KCBS-ABI.md` section 3.1), with the last counters it read. The array holds every open source and
at most 64 ended ones, those that ended most recently, so that senders that vary `source_id` cannot make the status grow
without bound.

| Key | Type | Meaning |
|---|---|---|
| `id` | string | `source_id` as 8 lower-case hex digits |
| `name` | string or `null` | from KCBX `HELLO`; `file:<name>` for a dump; `kcbs-receiver` in `kcbs-receiver` |
| `ended` | `null` or string | `null` while open; `"normal"`, `"disconnect"` or `"error"` after its end |
| `last_seq` | integer or `null` | the last accepted `seq` |
| `last_rx_time_us` | integer or `null` | its receive time; `null` when unknown |
| `freq_hz`, `snr_cdb` | integer or `null` | from the last record's metadata; `null` when unknown |
| `records_read`, `records_assigned`, `seq_gaps`, `seq_frames_lost`, `seq_duplicates`, `seq_backward`, `seq_resyncs`, `units_contributed` | integers | `kcbs_source_stats` |
| `drops` | integer | records of this source dropped from `kcbsd`'s input queue: the oldest record when the queue was full, and the records still queued at a signal (real-time mode only; `KCBSD-CLI.md` sections 5 and 8) |
| `rejected_input` | integer | records of this source that the library refused with an error, which `kcbsd` dropped (`KCBSD-CLI.md` section 3.2) |

`kcbsd` never drops records in replay: its input waits instead. [design]

### 4.5 KCBX inputs

One object per `--kcbx` input, in the order of the command line; `[]` when there is none.

| Key | Type | Meaning |
|---|---|---|
| `spec` | string | the SPEC as the command line gives it |
| `dropped_crc`, `dropped_datagrams`, `dropped_layout`, `skipped_unknown`, `truncated_bytes` | integers | the reader counters of `KCBX.md` section 2, summed over the byte streams or datagrams of this input; `skipped_unknown` also counts the `GROUP` records that `kcbsd` skips (`KCBSD-CLI.md` section 3.2) |
| `streams` | integer | byte streams opened on this input so far: 1 for a file or standard input, one per accepted connection on a listener, 0 for `udp:` |
| `streams_stopped` | integer | byte streams that the reader stopped with an error (`KCBX.md` section 2) |

[design]

## 5. Example

The last status line of `kcbsd --dump hl5ntr.ddns.net_2026-03-16T19_49_43Z_3205.000__c000.msc.bin --status-file -`,
a replay with the default at-flush finality, of the dump of recorded vector R01 (one line in the real output; wrapped
here):

```json
{"timestamp": 0, "drm_time": {"valid": false},
 "status": {"io": -1, "time": -1, "frame": -1, "fac": -1, "sdc": -1, "msc": 0},
 "signal": {"if_level_db": 0.0, "snr_db": 0.0},
 "frequency": {"dc_offset_hz": 0.0, "sample_offset_hz": 0.0, "sample_offset_ppm": 0},
 "media": {"program_guide": false, "journaline": false, "slideshow": false},
 "kcbs": {"schema": "kcbs-status-1", "cadence": "group",
  "build": {"library": "libkcbs-core 1.0.0", "program": "kcbsd 1.0.0", "git": null, "keys": false, "evs": false,
            "demod": false},
  "service": {"id": null, "label": null, "detected": "bytes"},
  "stages": [{"name": "salvage", "active": true, "default": true}, {"name": "pool", "active": true, "default": true}],
  "horizon": {"set": false, "counter": null},
  "counters": {"records_read": 388, "records_assigned": 373, "units": 210, "packet_rows": 211,
               "complete_groups": 69, "baseline_groups": 69, "...": 0},
  "words": {"exact": 0, "masked_unknown": 4214, "partial": 3, "lost": 43, "estimated": 0},
  "last_group": {"counter": 25463853, "complete": false,
                 "words": {"exact": 0, "masked_unknown": 20, "partial": 0, "lost": 40, "estimated": 0}},
  "keys": {"enabled": false}, "latency_ms": {"group_final": null, "end_to_end": null},
  "sources": [{"id": "dd0b4217", "name": "file:hl5ntr.ddns.net_2026-03-16T19_49_43Z_3205.000__c000.msc.bin",
               "ended": "normal", "last_seq": 387, "last_rx_time_us": null, "freq_hz": null, "snr_cdb": null,
               "records_read": 388, "records_assigned": 373, "seq_gaps": 0, "seq_frames_lost": 0,
               "seq_duplicates": 0, "seq_backward": 0, "seq_resyncs": 0, "units_contributed": 210, "drops": 0,
               "rejected_input": 0}],
  "drops": 0, "rejected_input": 0, "inputs": []}}
```

The counts are those of R01: 388 records, 373 of them assigned, 210 units, 211 packet rows and 69 complete groups; the
run hands out 71 groups (4,260 words), and in at-flush mode they come out in counter order, so the last is the highest
counter, which holds only a phase-0 unit. `"...": 0` stands for the other counters, which are left out here.
