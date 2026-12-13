<!-- SPDX-License-Identifier: MIT -->
# EVS plug-in ABI, version 1

Status: version-1 core reviewed and confirmed by the owner on 2026-12-13 (rounds 29 and 30); layer-L2 audit
additions accepted by the independent verifier (L2 rounds 1 and 2); awaiting owner review.

This file specifies the application binary interface (ABI) between a host (`kcbsd`, or a receiver that embeds
`libkcbs-core`) and an EVS (Enhanced Voice Services) plug-in. The declarations are in [`kcbs_evs.h`](kcbs_evs.h). Both
files are under the MIT licence, so that a wrapper under any licence can implement them and a host under the GNU
General Public License (GPL) can load the result.

The plug-in is the only place where a 3GPP (3rd Generation Partnership Project) EVS decoder meets this project's code.
The user builds it from a wrapper and a 3GPP decoder they obtain themselves. No 3GPP file is in this repository's
upstream tree, and no plug-in, EVS source or EVS binary is distributed or proposed upstream (owner decision D7). A host
works without a plug-in: it then writes G.192 frames, or frames in the storage format for MIME
(Multipurpose Internet Mail Extensions) type `audio/evs`, and no audio.

Evidence labels are as in [`README.md`](README.md) section 2. The frame facts are [documented: 3GPP TS
(technical specification) 26.445 V19.1.0, clauses 4.1 and 7.1.2 and Annex A.2.1 Table A.1 (EVS works on 20 ms frames;
a 13.2 kbit/s primary frame has 264 bits), read for interface facts only, never the EVS reference code]. The audit flags
(`bfi` and `BER_detect`) are [documented: `examples/dec05/m1-capture/ROLE1-TRUTH-SPEC.md` section 4.5 and the `--help`
text of `scripts/group_key_audit.py`]. Everything else is [design].

## 1. Files and loading

- A plug-in is one shared library that exports the four required functions of `kcbs_evs.h`: `kcbs_evs_abi`,
  `kcbs_evs_open`, `kcbs_evs_frame` and `kcbs_evs_close`, with C linkage. It exports no other symbol, except the
  optional audit entry `kcbs_evs_audit` (section 6).
- A host loads it from a path the user gives (see [`KCBSD-CLI.md`](KCBSD-CLI.md) section 10), with the platform's
  loader and local symbol binding (on POSIX (Portable Operating System Interface) systems `dlopen` with
  `RTLD_NOW | RTLD_LOCAL`), and looks up the four required names. If a required name is missing, or `kcbs_evs_abi()`
  returns less than the `KCBS_EVS_ABI_VERSION` the host was built with (1 for a version-1 host), the host unloads the
  plug-in, reports it, and goes on without the plug-in.
- After checking `kcbs_evs_abi()`, a layer-L2 host looks up `kcbs_evs_audit` (`KCBS_EVS_SYM_AUDIT`). Exporting
  `kcbs_evs_audit` keeps `kcbs_evs_abi()` equal to 1, so version-1 hosts continue to load the plug-in and ignore the
  fifth symbol. If `kcbs_evs_audit` is absent, a layer-L2 host works without key acceptance: it still runs key solving
  and reports candidates with their margins, or decodes audio if layer L3 is present, while accepting no key
  ([`L2-FORMAT.md`](L2-FORMAT.md) section 5).
- A later version keeps these functions and their meaning; it only adds optional entries, which a host looks up only
  when it knows them. So a version-1 host loads a plug-in of any later version.
- A host loads at most one plug-in per process.

## 2. Frames

- One call of `kcbs_evs_frame()` decodes one 20 ms frame. A good frame is the 33 bytes of an exact word
  (`L1-FORMAT.md` section 9), which is one 13.2 kbit/s EVS primary frame of 264 bits, in the bit order of MIME storage:
  the first bit of the frame is the most significant bit of byte 0. The plug-in converts this to whatever form its 3GPP
  decoder takes.
- A bad frame is a call with `bfi` (the bad frame indicator) 1. Then `frame` may be NULL and `len` 0, and the plug-in
  has its decoder conceal the frame. With `bfi` 1 the plug-in ignores `frame` and `len`.
- With `bfi` 0, `len` must be `KCBS_EVS_FRAME_BYTES` (33) and `frame` must not be NULL; otherwise the call returns
  `KCBS_EVS_E_ARG` and changes no state.
- A host calls `kcbs_evs_frame()` once for each frame of its G.192 output (`L1-FORMAT.md` section 10.1), in that order,
  with a bad frame as `bfi` 1. That output fills a gap of up to 64 groups with bad frames, so the calls keep time across
  such a gap; after a larger gap, a step backward, a new epoch (`KCBS-ABI.md` section 4.4) or a group handed out a
  second time (`KCBS-ABI.md` section 4), they do not. Which words a host sends as good is a policy of later specs; with
  L1 alone every word is sent as a bad frame.

## 3. Functions

### 3.1 kcbs_evs_abi

`int kcbs_evs_abi(void)` returns `KCBS_EVS_ABI_VERSION`, 1. It has no side effect and may be called at any time.

### 3.2 kcbs_evs_open

`int kcbs_evs_open(uint32_t out_hz, kcbs_evs **out)` creates a decoder whose output sampling rate is `out_hz`. A host
may ask for 8000, 16000, 32000 or 48000. On success it stores a handle in `*out` and returns `KCBS_EVS_OK`. It returns
`KCBS_EVS_E_ARG` when `out` is NULL or `out_hz` is not one of the four, `KCBS_EVS_E_UNSUPPORTED` when the plug-in's
decoder does not offer that rate, and `KCBS_EVS_E_NOMEM` when it cannot allocate. On failure `*out` is set to NULL when
`out` is not NULL.

### 3.3 kcbs_evs_frame

`int kcbs_evs_frame(kcbs_evs *h, const uint8_t *frame, size_t len, int bfi, int16_t *pcm, size_t cap)` decodes one
frame into `pcm`, a buffer of `cap` samples. It writes exactly `out_hz / 50` mono samples (160, 320, 640 or 960) and
returns that number. When `cap` is smaller, it returns `KCBS_EVS_E_SPACE`, writes nothing and changes no state. When
the 3GPP decoder reports an error, it returns `KCBS_EVS_E_DECODER`; the host then treats the slot as silence and may go
on calling with the next frame. `h` NULL or `pcm` NULL is `KCBS_EVS_E_ARG`.

### 3.4 kcbs_evs_close

`void kcbs_evs_close(kcbs_evs *h)` frees the decoder. NULL is allowed and does nothing.

## 4. Threads and state

- Calls into the loaded plug-in are serialised by the host: at most one thread calls any plug-in function at a time, and
  a host never calls `kcbs_evs_audit()` concurrently with `kcbs_evs_open()`, `kcbs_evs_frame()` or `kcbs_evs_close()`.
  The plug-in never calls back into the host and never reads a clock, a file or the network.
- A host has at most one open playback handle per process at a time. The 3GPP decoder may keep state outside the handle,
  and v1 does not ask the plug-in to say whether `kcbs_evs_open()` does. A plug-in that exports `kcbs_evs_audit()`
  must keep `kcbs_evs_audit()` state-isolated from any open playback handle and from earlier `kcbs_evs_audit()` calls
  (section 6); if its 3GPP decoder uses process-global mutable state that cannot be isolated from an open playback
  handle, the plug-in must not export `kcbs_evs_audit()`. Whether a later version may allow multiple playback handles is
  an open question ([`README.md`](README.md) section 5.1, item 13).
- Calls are synchronous: each returns when its decoding is finished.

## 5. Return values

| Value | Name | Meaning |
|---:|---|---|
| 0 | `KCBS_EVS_OK` | success (`kcbs_evs_open`), or 0 flagged frames (`kcbs_evs_audit`) |
| above 0 | | samples written (`kcbs_evs_frame`), or flagged non-erased slots (`kcbs_evs_audit`) |
| -1 | `KCBS_EVS_E_ARG` | a bad argument |
| -2 | `KCBS_EVS_E_UNSUPPORTED` | the rate is not offered by this plug-in, or audit setup rate is unavailable |
| -3 | `KCBS_EVS_E_NOMEM` | out of memory |
| -4 | `KCBS_EVS_E_SPACE` | the output buffer is too small |
| -5 | `KCBS_EVS_E_DECODER` | the 3GPP decoder reported an internal or unrecoverable error |

## 6. Optional entry: `kcbs_evs_audit`

```c
int kcbs_evs_audit(const uint8_t *frames, const uint8_t *bfi_in,
                   size_t count, uint8_t *flags_out);
```

Accepting a key in layer L2 requires an isolated per-candidate syntax audit of role-0 EVS frames (`L2-FORMAT.md` section
5). A plug-in that supports this check exports `kcbs_evs_audit` while still returning 1 from `kcbs_evs_abi()`
(`KCBS_EVS_SYM_AUDIT`). Exporting `kcbs_evs_audit` is optional; a plug-in may omit it and remain valid for L1, L3 audio,
and key-candidate reporting without acceptance. [design]

Arguments and validation:

- `bfi_in` points to `count` bytes, one per 20 ms slot in chronological order. Each entry must be `0` (frame present in
  `frames`) or `1` (erased slot). Any value above `1` is invalid.
- `count` must satisfy `1 <= count <= KCBS_EVS_AUDIT_MAX_SLOTS` (256). For the L2 role-0 group audit, `count` is
  `KCBS_EVS_AUDIT_GROUP_SLOTS` (60), with `bfi_in[w] = 0` for `w % 4 == 0` and `bfi_in[w] = 1` otherwise.
- `frames` holds `count * 33` bytes in the MIME storage bit order of section 2 (only the 33-byte slice
  `frames + 33 * i` at indices where `bfi_in[i] == 0` is read; slices with `bfi_in[i] == 1` are ignored).
- `flags_out`, when not NULL, points to a caller buffer of `count` bytes.
- Validation precedence: if `bfi_in == NULL`, `count == 0`, `count > KCBS_EVS_AUDIT_MAX_SLOTS`, any `bfi_in[i] > 1`,
  or `frames == NULL` while any `bfi_in[i] == 0`, `kcbs_evs_audit()` returns `KCBS_EVS_E_ARG`, allocates nothing,
  decodes nothing and modifies nothing in `flags_out`. [design]

Isolation and decoding semantics:

1. On every valid call, the plug-in allocates and initialises a fresh, isolated 3GPP EVS decoder instance (with no state
   carried from any previous `kcbs_evs_audit()` call and no state shared with or mutating any open `kcbs_evs` playback
   handle). An internal synthesis rate supporting 13.2 kbit/s primary frames (16,000 Hz recommended) is used, and the
   synthesised audio samples are discarded.
2. For `i = 0` to `count - 1`, the isolated decoder processes slot `i` as a bad frame when `bfi_in[i] == 1`, or as a
   good 13.2 kbit/s frame (`frames + 33 * i`, 33 bytes) when `bfi_in[i] == 0`.
3. A non-erased slot (`bfi_in[i] == 0`) is flagged (`flag = 1`) iff the 3GPP decoder signals either an internal
   bad-frame indication (`bfi != 0` after decoding the frame) or a bit-error detection (`BER_detect != 0`, which fires
   in ACELP, TCX arithmetic-coder termination checks, and HQ envelope/lattice checks) ([documented:
   `examples/dec05/m1-capture/ROLE1-TRUTH-SPEC.md` section 4.5]). Erased slots (`bfi_in[i] == 1`) are never flagged
   (`flag = 0`), because concealment of intentional erasures is expected.
4. Before returning, the plug-in closes and frees the temporary decoder instance cleanly so no memory leaks across
   repeated candidate audits.
5. On normal completion of all `count` slots, if `flags_out != NULL`, the plug-in writes each slot's flag (`0` or `1`)
   to `flags_out[i]`, and returns the total number of flagged non-erased slots (`0` to `count`). A frame-level syntax
   failure (flagging a corrupted candidate key) is a normal return with a positive count, NOT `KCBS_EVS_E_DECODER`.
6. If creating or closing the temporary instance fails (out of memory, missing decoder rate, or an unrecoverable
   non-frame error in the decoder API itself), the plug-in frees any temporary resources, leaves `flags_out` untouched
   (or unchanged if an error arises mid-call) and returns `KCBS_EVS_E_NOMEM`, `KCBS_EVS_E_UNSUPPORTED` or
   `KCBS_EVS_E_DECODER`. [design]

## 7. Build rules for a plug-in

- Compile the wrapper and the 3GPP decoder with floating-point contraction off (`-ffp-contract=off` with GCC, the GNU
  Compiler Collection, and Clang), so that the output does not change with the compiler's use of fused multiply-add.
- Hide every symbol except the exported functions (`-fvisibility=hidden` and an export list), and link the 3GPP decoder
  into the plug-in, so that its symbols cannot clash with the host's.
- The wrapper declares the 3GPP functions it calls itself and includes no 3GPP header from this repository, because
  there is none.
- If the plug-in exports `kcbs_evs_audit()`, audit calls must leave any open `kcbs_evs` playback handle completely
  untouched (verified by test or by using a re-entrant 3GPP decoder wrapper with no mutable globals outside the handle).
  When a host has only a single-instance playback plug-in and still wants both playback and key audit, the host must run
  the audit plug-in in a helper process or accept no keys in that configuration.
- A plug-in has no global state of its own beyond what its 3GPP decoder keeps.

## 8. Tests

There are no audio output vectors in this spec: the decoded samples and exact syntax flags depend on the user's 3GPP
decoder. A host tests the loading rules of section 1 and the argument checks of sections 3 and 6 with stub plug-ins
that it builds itself: one exporting all five symbols (where the stub `kcbs_evs_frame()` returns silence and the stub
`kcbs_evs_audit()` implements the argument validation of section 6 and flags configurable slots), and one exporting only
the four version-1 symbols (to verify clean degradation when `kcbs_evs_audit` is absent). `kcbs_evs.h` compiles alone
with `-std=c99` and `-std=c++11`, each with `-Wall -Wextra -pedantic -Werror`, without including any other repository
header (`PROVENANCE.md`, section "Checks").
