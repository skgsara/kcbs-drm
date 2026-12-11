<!-- SPDX-License-Identifier: MIT -->
# EVS plug-in ABI, version 1

Status: WIP (unreviewed).

This file specifies the interface between a host (`kcbsd`, or a receiver that embeds `libkcbs-core`) and an EVS
(Enhanced Voice Services) plug-in. The declarations are in [`kcbs_evs.h`](kcbs_evs.h). Both files are under the MIT
licence, so that a wrapper under any licence can implement them and a GPL host can load the result.

The plug-in is the only place where a 3GPP (3rd Generation Partnership Project) EVS decoder meets this project's code.
The user builds it from a wrapper and a 3GPP decoder they obtain themselves. No 3GPP file is in this repository's
upstream tree, and no plug-in, EVS source or EVS binary is distributed or proposed upstream (owner decision D7). A
host works without a plug-in: it then writes G.192 or MIME frames and no audio.

Evidence labels are as in [`README.md`](README.md), section "Evidence labels". The frame facts are [documented: 3GPP
TS 26.445 V19.1.0, clauses 4.1 and 7.1.2 and Annex A.2.1 Table A.1 (EVS works on 20 ms frames; a 13.2 kbit/s primary
frame has 264 bits), read for interface facts only, never the EVS reference code]. Everything else is [design].

## 1. Files and loading

- A plug-in is one shared library that exports exactly the four functions of `kcbs_evs.h`: `kcbs_evs_abi`,
  `kcbs_evs_open`, `kcbs_evs_frame` and `kcbs_evs_close`, with C linkage. It exports no other symbol.
- A host loads it from a path the user gives (a later spec names the option), with the platform's loader and local
  symbol binding (on POSIX systems `dlopen` with `RTLD_NOW | RTLD_LOCAL`), and looks the four names up. If a name is
  missing, or `kcbs_evs_abi()` does not return `KCBS_EVS_ABI_VERSION` (1), the host unloads the plug-in, reports it, and
  goes on without audio.
- A host loads at most one plug-in per process.

## 2. Frames

- One call of `kcbs_evs_frame()` decodes one 20 ms frame. A good frame is the 33 bytes of an exact word (L1-FORMAT
  section 9), which is one 13.2 kbit/s EVS primary frame of 264 bits, in the bit order of MIME storage: the first bit of
  the frame is the most significant bit of byte 0. The plug-in converts this to whatever form its 3GPP decoder takes.
- A lost frame is a call with `bfi` 1. Then `frame` may be NULL and `len` 0, and the plug-in has its decoder conceal
  the frame. With `bfi` 1 the plug-in ignores `frame` and `len`.
- With `bfi` 0, `len` must be `KCBS_EVS_FRAME_BYTES` (33) and `frame` must not be NULL; otherwise the call returns
  `KCBS_EVS_E_ARG` and changes no state.
- A host calls `kcbs_evs_frame()` once per 20 ms slot, in time order, with no slot left out: the frames of the host's
  G.192 output (L1-FORMAT section 10.1) are the calls, with a bad frame as `bfi` 1. Which words a host sends as good is
  a policy of a later spec; with L1 alone every word is sent as a lost frame.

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

- A handle belongs to one thread at a time. The plug-in never calls back into the host and never reads a clock, a
  file or the network.
- A host has at most one open handle per process at a time. The 3GPP decoder may keep state outside the handle, and v1
  does not ask the plug-in to say whether it does. Whether a later version may allow more handles is an open question
  ([`README.md`](README.md)).
- Calls are synchronous: each returns when its frame is decoded.

## 5. Return values

| Value | Name | Meaning |
|---:|---|---|
| 0 | `KCBS_EVS_OK` | success (`kcbs_evs_open`) |
| above 0 | | samples written (`kcbs_evs_frame`) |
| -1 | `KCBS_EVS_E_ARG` | a bad argument |
| -2 | `KCBS_EVS_E_UNSUPPORTED` | the rate is not offered by this plug-in |
| -3 | `KCBS_EVS_E_NOMEM` | out of memory |
| -4 | `KCBS_EVS_E_SPACE` | the output buffer is too small |
| -5 | `KCBS_EVS_E_DECODER` | the 3GPP decoder reported an error |

## 6. Reserved: the audit entry

The name `kcbs_evs_audit` is reserved for a later version. Accepting a key (layer L2) needs a check that only an
instrumented EVS decoder can make; its behaviour is specified with the L2 spec, not here. A version-1 plug-in does not
export `kcbs_evs_audit`, and a version-1 host does not look it up. A later version that defines it raises
`KCBS_EVS_ABI_VERSION`. [design, following the owner's answer on the EVS audit, plan section "Owner decisions on this
plan"]

## 7. Build rules for a plug-in

- Compile the wrapper and the 3GPP decoder with floating-point contraction off (`-ffp-contract=off` with GCC and
  Clang), so that the output does not change with the compiler's use of fused multiply-add.
- Hide every symbol except the four functions (`-fvisibility=hidden` and an export list), and link the 3GPP decoder
  into the plug-in, so that its symbols cannot clash with the host's.
- The wrapper declares the 3GPP functions it calls itself and includes no 3GPP header from this repository, because
  there is none.
- A plug-in has no global state of its own beyond what its 3GPP decoder keeps.

## 8. Tests

There are no output vectors in v1: the samples depend on the user's 3GPP decoder. A host tests the loading rules of
section 1 and the argument checks of section 3 with a stub plug-in that it builds itself, which returns silence. That
`kcbs_evs.h` compiles alone as C99 and as C++ is part of the spec's checks ([`README.md`](README.md)).
