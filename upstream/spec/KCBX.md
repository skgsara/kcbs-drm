<!-- SPDX-License-Identifier: MIT -->
# KCBX: a wire format for KCBS-2 records

Status: version-1 core reviewed and confirmed by the owner on 2026-12-13 (rounds 29 and 30); layer-L2 additions
(`GROUP` flags and kind 8 `TEXT`) accepted by the independent verifier (L2 rounds 1 and 2); awaiting owner review.

KCBX carries the records of KCBS-2, the Digital Radio Mondiale (DRM) shortwave service of North Korea's Korean Central
Broadcasting Station, between programs: over pipes, TCP (Transmission Control Protocol) connections, UDP
(User Datagram Protocol) or files. A receiver adapter writes KCBX, and `kcbsd` reads it; `kcbsd` can also forward what
it receives. This page and [`kcbx.h`](kcbx.h) are under the MIT licence, so that any host project can read and write
KCBX whatever its own licence. The page is self-contained: it needs no other file of this folder. Where `kcbs.h` or
`kcbs_keys.h` shares a field with KCBX, those headers follow this page.

Every rule on this page is [design] (see [`README.md`](README.md) section 2); KCBX has no older
implementation to observe. Its vectors are in [`../vectors/kcbx/`](../vectors/kcbx/).

Terms: a record in KCBX is one header and one payload. An MSC (main service channel) record is the 728 bytes that a DRM
receiver takes from the MSC for one 400 ms frame of the KCBS-2 data stream. A unit is the 716-byte data unit carried by
four packets. A source is one receiver, file or stream of records.

## 1. Byte order and framing

All integers are little-endian. Signed integers are two's complement.

- On a byte stream (a pipe, a TCP connection, a file), records follow each other with no gap and no stream header.
- On UDP, each datagram holds exactly one record.

A KCBX file has no required extension; `.kcbx` is suggested.

## 2. Header

Every record starts with a 32-byte header:

| Offset | Size | Field | Value |
|---:|---:|---|---|
| 0 | 4 | `magic` | the ASCII (American Standard Code for Information Interchange) bytes `KCBX` (`4b 43 42 58`) |
| 4 | 1 | `version` | 1 |
| 5 | 1 | `kind` | section 3 |
| 6 | 2 | `header_bytes` | 32 in version 1 |
| 8 | 4 | `payload_bytes` | the length of the payload that follows the header |
| 12 | 4 | `source_id` | section 4; 0 only in records that belong to no source |
| 16 | 4 | `seq` | in `MSC` and `UNIT` records, the frame number at the source: +1 per 400 ms DRM frame, counting lost frames; in other kinds, see below |
| 20 | 8 | `rx_time_us` | signed; in `MSC` and `UNIT` records, the receive time in microseconds since 1970-01-01 00:00 UTC (Coordinated Universal Time); 0 when unknown |
| 28 | 4 | `crc32` | section 5 |

`seq` and `rx_time_us` have the meaning above in `MSC` and `UNIT` records only. In a `GROUP` record, `seq` counts the
`GROUP` records that the same source produced before it, sent or not, from 0, so that a gap shows records a reader did
not get, and `rx_time_us` is the receive time of the group's last record, or 0. In a `TEXT` record, `seq` counts the
`TEXT` records that the same source produced before it, sent or not, from 0, and `rx_time_us` is the receive time of
the last record of the group that completed the text record, or 0. In `SERVICE`, `HELLO` and `END` records both are 0 or
the values of the source's latest `MSC` or `UNIT` record; a reader does not use them.

A reader of version 1 takes each record through these steps, in order:

1. Header. A datagram shorter than 32 bytes is dropped and counted in `dropped_datagrams`. Otherwise, once the
   first 32 bytes of a record are there, the reader checks `magic`, `version` (1), `header_bytes` (at least 32) and
   `payload_bytes` (at most 1,048,592, the largest `MSC` payload: 16 + 1,048,576, sections 3 and 3.2). On a byte stream
   a failed check stops the reader with the error `bad_magic`, `bad_version`, `bad_header_bytes` or `bad_payload_bytes`,
   because the record boundaries are lost. On a datagram transport the datagram is dropped and counted in
   `dropped_datagrams`, and the reader goes on. Header bytes beyond 32 are skipped: later versions may add fields there,
   and the CRC (cyclic redundancy check, section 5) covers them.
2. Length, on a datagram transport only. A datagram whose length is not `header_bytes + payload_bytes` is dropped and
   counted in `dropped_datagrams`.
3. CRC. A record whose CRC is wrong is counted in `dropped_crc`. On a datagram transport it is dropped and the reader
   goes on. On a byte stream the reader stops with the error `bad_crc`, because the length fields of such a record
   cannot be trusted.
4. Kind. A record of an unknown kind is skipped by its `payload_bytes` and counted in `skipped_unknown`.
5. Layout. A record of a known kind whose `payload_bytes` does not fit its layout (section 3) is dropped and counted in
   `dropped_layout`: `MSC` below 17 bytes; `UNIT` other than 736; `SERVICE` below 22, or below 22 plus its
   `app_data_len`; `END` other than 4; `GROUP` other than 2,528; `TEXT` below 16, or other than 16 plus its
   `utf8_bytes`. `HELLO` has no length rule.
6. Otherwise the record is delivered.

A byte stream that ends inside a record, with fewer than 32 bytes or fewer than `header_bytes + payload_bytes` bytes of
it left, ends there without an error. The partial record is dropped, its bytes are counted in `truncated_bytes`, and the
stream's sources end as section 3.6 says.

The vectors in [`../vectors/kcbx/`](../vectors/kcbx/) give a reader's result as the records delivered, the error
(or none) and the five counters named above.

## 3. Kinds and payloads

| Kind | Name | Payload |
|---:|---|---|
| 0 | | reserved; a reader treats it as unknown |
| 1 | `MSC` | meta block, then one MSC record of 1 to 1,048,576 bytes |
| 2 | `UNIT` | meta block, then the packet mask and the unit |
| 3 | `SERVICE` | the DRM signalling of the service |
| 4 | `HELLO` | the source's name and description |
| 5 | `END` | the end of a source |
| 6 | `GROUP` | the 60 words of one group and their states |
| 7 | | reserved; kept unassigned in layer L2 so version-1 reader vector `R08-unknown-kind` stays unknown |
| 8 | `TEXT` | one decoded scrolling text record (section 3.8) |
| 9 to 127 | | reserved for later versions of this page |
| 128 to 255 | | private use; never sent between projects |

### 3.1 The meta block

`MSC` and `UNIT` payloads start with a 16-byte meta block. Together with the header it carries every field of a
`kcbs_meta`, so a record that goes from `kcbs.h` to KCBX and back keeps its metadata.

| Offset | Size | Field | Value |
|---:|---:|---|---|
| 0 | 4 | `freq_hz` | tuned frequency in Hz; 0 when unknown |
| 4 | 2 | `snr_cdb` | signal-to-noise ratio in hundredths of a dB, signed; -32768 when unknown |
| 6 | 1 | `robustness` | DRM robustness mode, 0 to 3 for A to D; 255 when unknown |
| 7 | 1 | reserved | 0 |
| 8 | 4 | `flags` | bit 0: the receive time comes from a disciplined clock (NTP, the Network Time Protocol, or GPS, the Global Positioning System); bit 1: the source is a recording; bit 2: `seq` does not count lost frames reliably; bits 3 to 31: 0 |
| 12 | 4 | reserved | 0 |

A reader ignores the reserved fields and flag bits 3 to 31.

### 3.2 MSC

The meta block, then the MSC record exactly as received, normally 728 bytes. A record of another length is carried
unchanged; the receiver of the record decides what to do with it. `payload_bytes` is 16 plus the record length,
so 17 to 1,048,592.

### 3.3 UNIT

For a host that has only reassembled units:

| Offset | Size | Field | Value |
|---:|---:|---|---|
| 0 | 16 | meta block | section 3.1 |
| 16 | 1 | `ok_mask` | bit k set when packet k of the unit passed its own CRC, k = 0 to 3; bits 4 to 7: 0 |
| 17 | 3 | reserved | 0 |
| 20 | 716 | `unit` | the four 179-byte packet bodies joined; a body whose bit is clear may hold anything |

`payload_bytes` is 736.

### 3.4 SERVICE

The signalling of the service, so that a reader can check that the stream is KCBS-2 without its own DRM decoder. A
source sends it at its start and whenever the signalling changes.

| Offset | Size | Field | Value |
|---:|---:|---|---|
| 0 | 4 | `service_id` | the 24-bit service identifier from the fast access channel (FAC); bits 24 to 31: 0 |
| 4 | 1 | `short_id` | 0 to 3 |
| 5 | 1 | `packet_mode` | from the application-information entity (SDC type 5) of the service description channel |
| 6 | 1 | `data_unit_indicator` | SDC type 5 |
| 7 | 1 | `packet_id` | SDC type 5 |
| 8 | 1 | `app_domain` | SDC type 5 |
| 9 | 1 | reserved | 0 |
| 10 | 2 | `packet_len` | SDC type 5, bytes in a packet's data field |
| 12 | 4 | `stream_len_a` | SDC type 0, part A bytes of the service's stream |
| 16 | 4 | `stream_len_b` | SDC type 0, part B bytes |
| 20 | 2 | `app_data_len` | n |
| 22 | n | `app_data` | the application data bytes of SDC type 5 |
| 22 + n | rest | `label` | the service label in UTF-8 (8-bit Unicode Transformation Format), not terminated; may be empty |

### 3.5 HELLO

A UTF-8 JSON (JavaScript Object Notation) object, not terminated, that describes the source of the header's `source_id`.
A source sends it at its start and at the start of every new connection. A source that runs in real time on a datagram
transport also sends it again from time to time (for example every 10 s), because a reader can start late or lose a
datagram. A reader keeps the latest name for each `source_id`; it may bound the number of names it keeps. Keys:

| Key | Type | Meaning |
|---|---|---|
| `name` | string | the source name; `source_id` is computed from it (section 4) |
| `host` | string | the program that produced the records and its version, for example `"Dream 2.2.4"` |
| `freq_hz` | integer | the tuned frequency, or 0 |
| `clock` | string | `"ntp"`, `"gps"` or `"none"`: what disciplines `rx_time_us` |

A reader ignores keys it does not know.

### 3.6 END

Four bytes: the reason, an unsigned 32-bit integer. 0: the stream ended normally (for example the end of a file); 1: the
connection was lost; 2: the source stopped with an error. A reader that gets END for a source ends that source. A reader
also ends every source of a byte stream when the stream ends; then the reason is 0 for a file and 1 for a connection.

### 3.7 GROUP

The words of one group, for hosts that want them without running the library:

| Offset | Size | Field | Value |
|---:|---:|---|---|
| 0 | 4 | `counter` | the group counter |
| 4 | 4 | `group_flags` | bit 0: complete; bit 1: baseline group; bit 2 (L2): key accepted; bit 3 (L2): eight-column margin usable (`M8-usable`); bit 4 (L2): idle-message provenance; bits 5 to 31: 0 |
| 8 | 60 x 42 | words | for each word w = 0 to 59: 1 byte state, 33 bytes word, 8 bytes known mask |

The word states are 0 lost, 1 exact, 2 masked-unknown, 3 partial and 4 estimated. Bit i of the known mask is set when
byte i of the word is known. `payload_bytes` is 2,528. The header's `source_id` is that of the program that formed
the group: a program that merges several sources, such as `kcbsd`, sends the groups under its own id and announces
that id with `HELLO`. When bit 2 is clear, bits 3 and 4 are 0; when bit 3 is set, bit 2 is set as well.

### 3.8 TEXT

One CRC-verified scrolling text record produced by layer L2:

| Offset | Size | Field | Value |
|---:|---:|---|---|
| 0 | 4 | `start_counter` | group counter of the first 16-byte block of the record |
| 4 | 1 | `start_phase` | phase (0 to 2) of the first block within `start_counter` |
| 5 | 1 | `block_count` | number of consecutive 16-byte blocks spanned by the record (1 to 10) |
| 6 | 1 | `header0` | first header byte `b0` |
| 7 | 1 | `header1` | second header byte `b1` |
| 8 | 1 | `flags` | bit 0: `item_toggle` (`b0` bit 7); bit 1: `final` (`b0` bit 5); bit 2: `charset_gated`; bits 3 to 7: 0 |
| 9 | 1 | `sequence` | sequence nibble `(b1 >> 4) & 0x0F` |
| 10 | 2 | `body_length` | byte count of the UTF-16LE (16-bit UTF, little-endian) body (0 to 126, even) |
| 12 | 2 | `utf8_bytes` | length in bytes of `text` (0 to 189) |
| 14 | 2 | reserved | 0; a reader ignores it |
| 16 | `utf8_bytes` | `text` | UTF-8 text payload, not terminated |

`payload_bytes` is `16 + utf8_bytes`. When bit 2 of `flags` is set, the record passed the L2 charset gate (and
`body_length` is at least 2); when clear, it was parsed without that gate.

## 4. Source id

`source_id` is the 32-bit FNV-1a (Fowler-Noll-Vo, variant 1a) hash of the source name, taken as UTF-8 bytes: start
from `0x811C9DC5`; for each byte, combine the byte into the hash by exclusive or (XOR) and multiply by `0x01000193`
modulo 2^32. A result of 0 becomes 1, since 0 means "no source".

A source name should say where the records come from. Suggested forms: `kiwi:<host>:<port>/<kHz>`,
`ubersdr:<site>/<kHz>`, `dream:<host>/<kHz>`, `file:<file name>`. Two sources with the same name are one source to a
reader, and two names with the same hash are a collision that the reader cannot see; a host that runs many sources
checks its names for collisions when it starts them.

## 5. CRC

`crc32` is the CRC-32 of IEEE (Institute of Electrical and Electronics Engineers) 802.3: reflected
polynomial `0xEDB88320`, initial value `0xFFFFFFFF`, final XOR `0xFFFFFFFF`. It is computed over the header with the
`crc32` field set to zero, followed by the payload. The CRC of the nine ASCII bytes `123456789` is `0xCBF43926`.

## 6. Mapping to kcbs.h and kcbs_keys.h

| KCBX | C ABI |
|---|---|
| `MSC` record | `kcbs_push_msc()` with the record bytes (`kcbs.h`) |
| `UNIT` record | `kcbs_push_unit()` with `unit` and `ok_mask` (`kcbs.h`) |
| header and meta block | the fields of `kcbs_meta` with the same names; `kcbs_meta`'s reserved fields are 0 (`kcbs.h`) |
| `SERVICE` record | the fields of `kcbs_sdc_info` with the same names; `service_id` masked to its low 24 bits; `kcbs_sdc_info`'s reserved field is 0 (`kcbs.h`) |
| `END` record | `kcbs_end_source()` (`kcbs.h`) |
| `GROUP` record | a `KCBS_EV_GROUP` event (`kcbs.h`), with L2 flag bits when `kcbs_keys.h` runs |
| `TEXT` record | a `kcbs_text_event` from `kcbs_keys_poll_text()` (`kcbs_keys.h`) |

`HELLO` has no counterpart in `kcbs.h`: the library knows sources only by id.

## 7. Versions

A later version that keeps the meaning of every version-1 field keeps `version` 1 and may lengthen the header
(section 2, step 1), add kinds from 7 to 127, and add keys to `HELLO`. Any other change sets `version` to 2. Layer L2
keeps `version` 1, uses kind 8 for `TEXT` (keeping kind 7 reserved), and adds flag bits 2 to 4 on `GROUP`.
