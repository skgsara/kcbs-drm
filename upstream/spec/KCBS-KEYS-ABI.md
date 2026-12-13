<!-- SPDX-License-Identifier: GPL-2.0-or-later -->
# libkcbs-keys C ABI, version 1

Status: reviewed and confirmed by the owner on 2026-12-13; accepted by the independent verifier (L2 rounds 1 and 2).
Written by agent A on 2026-12-13.

This file defines the C99 (ISO/IEC 9899:1999) application binary interface (ABI) of `libkcbs-keys`, layer L2. The
declarations are in [`kcbs_keys.h`](kcbs_keys.h). The binary formats and mathematical rules behind every function live
in [`L2-FORMAT.md`](L2-FORMAT.md). Where `kcbs_keys.h` and this file differ, this file wins. Both files carry the GNU
General Public License version 2 or later (`GPL-2.0-or-later`) and sit behind the `KCBS_ENABLE_KEYS` build switch
([`README.md`](README.md) section 4).

Evidence labels follow [`README.md`](README.md) section 2. All API mechanics on this page are [design], layered onto the
L1 rules of [`KCBS-ABI.md`](KCBS-ABI.md).

## 1. Platform model and host loop

`libkcbs-keys` obeys the same platform rules as `libkcbs-core` (`KCBS-ABI.md` section 1):

- Plain C99 with no dependency beyond `<stddef.h>`, `<stdint.h>`, the C standard library, and `libkcbs-core` (`kcbs.h`).
- No threads, atomics, signals, clocks, files, sockets, dynamic loading (`dlopen`), or global mutable state. The host
  reads the `KMTK` model file into memory, loads the optional EVS (Enhanced Voice Services) plug-in (`kcbs_evs.h`), and
  serialises calls on any one `kcbs_keys_ctx`.
- An opened `kcbs_keys_model` is immutable after `kcbs_keys_model_open()` succeeds, so several contexts across threads
  may share one read-only `const kcbs_keys_model *`.
- All working scratch buffers for `kcbs_keys_ctx` (the top-`beam` arrays, transition matrices, DP (dynamic programming)
  vectors, 16-block text FIFO, and `text_queue_cap` event ring) are allocated once in `kcbs_keys_open()` and freed in
  `kcbs_keys_close()`. Solving, finishing, flushing, and polling perform zero heap allocations.
- `struct_size` rule (identical to `KCBS-ABI.md` section 2): callers set `s->struct_size = sizeof(*s)` before calling
  any function taking a versioned struct (`kcbs_keys_config`, `kcbs_keys_model_info`, `kcbs_key_solve_opts`,
  `kcbs_key_result`, `kcbs_text_event`, `kcbs_keys_stats`). If `struct_size` is smaller than the version-1 struct size,
  the call returns `KCBS_E_ARG`. If larger, the function fills only version-1 fields.

The host drives layer L1 (`kcbs_ctx`) and layer L2 (`kcbs_keys_ctx`) via a two-step callback-free loop so `libkcbs-keys`
never invokes the EVS plug-in or `dlopen` itself:

1. While polling `kcbs_poll(l1, &ev)` from `libkcbs-core` (`KCBS-ABI.md` section 7.2):
   - On `KCBS_EV_EPOCH`: call `kcbs_keys_epoch(kctx)` and drain `kcbs_keys_poll_text(kctx, &tev)`.
   - On `KCBS_EV_UNIT`: save the 16-byte tail `ev.du + KCBS_TAIL_OFFSET` (`du[698:714]`) for `(ev.counter, ev.phase)`.
     Because `KCBS-ABI.md` section 7.2 guarantees all `UNIT` events for one group arrive right before its
     `KCBS_EV_GROUP` event, retaining one counter and three phase tails per pending group suffices.
   - On `KCBS_EV_GROUP`: assemble `present_mask` and `tails[3][16]` from the saved phase tails matching `ev.counter`
     (zeroing absent tails), copy `words`, `word_states`, and `known_masks` into mutable arrays, then:
     1. Call `kcbs_keys_begin_group(kctx, ev.counter, present_mask, tails, &solve_res)`.
     2. `kcbs_keys_begin_group()` sets `solve_res.needs_audit = 1` on every complete group (`present_mask == 0x7u`).
        When `kcbs_evs_audit` is loaded, the host calls `kcbs_keys_prepare_role0_audit(words, solve_res.ks, frames,
        bfi)` and `audit_flags = evs_audit(frames, bfi, 60, NULL)`; otherwise the host passes `audit_flags = -1` (so
        rule LA yields `KCBS_KEY_DEC_LOW_MARGIN` if `margin5 < accept_margin`, or `KCBS_KEY_DEC_NO_AUDIT` otherwise).
     3. Call `kcbs_keys_finish_group(kctx, ev.counter, present_mask, tails, &solve_res, audit_flags, words, word_states,
        known_masks, &final_res)`.
     4. Drain `kcbs_keys_poll_text(kctx, &tev)` until `KCBS_OK` before calling `begin_group`, `epoch` or `flush` again.
2. At end of input, flush L1 (`kcbs_flush(l1)`), process any remaining events as above, call `kcbs_keys_flush(kctx)`,
   and drain the final `kcbs_keys_poll_text(kctx, &tev)` events. [design]

## 2. Immutable model lifecycle

- `int kcbs_keys_model_open(const uint8_t *kmtk_bytes, size_t kmtk_len, kcbs_keys_model **out)`:
  Validates and loads a `KMTK` version 1 container from memory (`L2-FORMAT.md` section 4.1). Computes the SHA-256
  (Secure Hash Algorithm, 256 bits) digest of `kmtk_bytes` (`kmtk_sha256`), checks the header, `CRC-32`, array bounds,
  monotonic `row_ptr`, strictly ascending `col_idx`, finite floats, and fill/pad indices. On success stores `*out` and
  returns `KCBS_OK`. On failure sets `*out = NULL` (if `out != NULL`) and returns `KCBS_E_ARG` (`kmtk_bytes == NULL` or
  `out == NULL`), `KCBS_E_FORMAT` (any container rule violation, even if `kmtk_len < 64`), or `KCBS_E_NOMEM`.
- `void kcbs_keys_model_close(kcbs_keys_model *model)`: frees `model`; `NULL` is allowed and does nothing.
- `int kcbs_keys_model_get_info(const kcbs_keys_model *model, kcbs_keys_model_info *info)`: fills `version`,
  `vocab_size`, `fill_idx`, `pad_idx`, `nnz`, `pmi_sha256`, and `kmtk_sha256` in `*info`. Returns `KCBS_E_ARG` on `NULL`
  pointers or undersized `info->struct_size`. [design]

## 3. Configuration and context lifecycle

`void kcbs_keys_config_default(kcbs_keys_config *cfg)`: when `cfg != NULL`, writes `struct_size = sizeof(*cfg)`,
`abi = KCBS_KEYS_ABI_VERSION` (1), `flags = 0`, `beam = KCBS_KEYS_DEFAULT_BEAM` (192),
`cycle_beam = KCBS_KEYS_DEFAULT_CYCLE_BEAM` (32), `accept_margin = KCBS_ACCEPT_MARGIN_F` (`5.0f`),
`text_queue_cap = 0` (which opens a queue of 64 events), and `reserved[0..5] = 0`.

`int kcbs_keys_open(const kcbs_keys_config *cfg, const kcbs_keys_model *model, kcbs_keys_ctx **out)`:

- Checks `cfg != NULL`, `model != NULL`, `out != NULL`, `cfg->struct_size >= sizeof(*cfg)`,
  `cfg->abi == KCBS_KEYS_ABI_VERSION`, unknown bits of `cfg->flags` all 0 (`cfg->flags & ~7u == 0`), every
  `cfg->reserved[i] == 0`, `2 <= cfg->beam <= 1024`, `2 <= cfg->cycle_beam <= cfg->beam`
  (`KCBS_KEYS_MIN_CYCLE_BEAM = 2`), `cfg->text_queue_cap == 0 || cfg->text_queue_cap <= 4096`, and `cfg->accept_margin`
  finite (`0.0f <= cfg->accept_margin` when finite; negative or NaN returns `KCBS_E_ARG`). Failure sets `*out = NULL`
  when `out != NULL` and returns `KCBS_E_ARG` or `KCBS_E_NOMEM`.
- Allocates all fixed scratch arrays and the `text_queue_cap` (default 64 when `text_queue_cap == 0`; bounded
  `1..4096`) ring buffer once. Stores the non-owning `model` pointer (`model` must outlive `ctx`). [design]

`void kcbs_keys_close(kcbs_keys_ctx *ctx)`: frees `ctx`; `NULL` is allowed and does nothing.

## 4. State machine and group calls

Each context maintains a small explicit state (`IDLE`, `IN_GROUP`, `CLOSED`) to guard two-step calls:

- Context opens in `IDLE` state with `text_queue` empty and `has_stored_prev = 0`.
- `kcbs_keys_begin_group()` requires state `IDLE` and `text_queue` empty (must have drained `kcbs_keys_poll_text()`);
  calling it in `IN_GROUP`, in `CLOSED`, or with undrained text events returns `KCBS_E_STATE` without changing state.
  - Validates non-NULL `ctx`, `tails`, `out`, `out->struct_size >= sizeof(*out)`, and `present_mask <= 7`.
  - When `present_mask == 0x7u` (complete group): runs pass 1 (no `prev_unit`), extracts `next_prev_unit` from pass 1
    phase 2 unit 7 (`L2-FORMAT.md` section 4.3), and if `(flags & KCBS_KEYS_CFG_NO_PREV_UNIT) == 0` and
    `has_stored_prev && counter == (prev_counter + 1u)` (modulo 2^32), runs pass 2 with `stored_prev_unit` (setting
    `prev_unit_used = 1`). Sets `out->needs_audit = 1`, `out->audit_flags = -1`, `out->decision =
    KCBS_KEY_DEC_NO_AUDIT`, `out->accepted = 0`, `out->m8_usable = 0`.
  - When `present_mask != 0x7u` (incomplete group): does NOT run the Viterbi solver; sets `out->counter = counter`,
    `out->present_mask = present_mask`, zeros `ks`, `margin5`, `margin8`, `column_margin` and `score`, and sets
    `out->provenance = 0`, `out->decision = KCBS_KEY_DEC_INCOMPLETE`, `out->needs_audit = 0`, `out->accepted = 0`,
    `out->m8_usable = 0`, `out->prev_unit_used = 0` and `out->audit_flags = -1`. Callers needing a diagnostic partial
    solve call `kcbs_keys_solve_group()`.
  - Transitions context to `IN_GROUP` and records expected `(counter, present_mask, needs_audit)` for verification.
  - Note: `begin_group` updates NO `kcbs_keys_stats` counters and mutates NO stored `prev_unit` yet; all context state
    and statistics commit in `finish_group`.
- `kcbs_keys_finish_group()` requires state `IN_GROUP` and matching `(counter, present_mask)` against the open
  `begin_group` call (mismatch returns `KCBS_E_STATE`).
  - Validates non-NULL `ctx`, `tails`, `begin_res`, `words`, `word_states`, `known_masks`, `out`, and sufficient
    `struct_size` on `begin_res` and `out`. Accepts `audit_flags == -1` (audit not run), `audit_flags >= 0` (number of
    flagged frames), or `audit_flags < -1` (an EVS audit error `KCBS_EVS_E_*`); when `present_mask != 0x7u`,
    `audit_flags` is ignored.
  - Evaluates rule LA and rule RF (`L2-FORMAT.md` section 5). Note: if `begin_res->provenance == KCBS_KEY_PROV_IDLE`
    and `audit_flags == 0`, `accepted = 1` and `m8_usable = 1`; if `margin5` was computed at `begin_group`, uses
    `cfg->accept_margin` (`5.0f`).
  - Updates `stored_prev_unit` ONLY when `present_mask == 0x7u`: saves `next_prev_unit` and `prev_counter = counter`,
    `has_stored_prev = 1` (`R_complete`); when `present_mask != 0x7u`, clears `has_stored_prev = 0`.
  - If `accepted == 1`: calls role-0 unmasking on `words`, `word_states`, `known_masks` using `ks`, incrementing
    `role0_words_exact`. If `m8_usable == 1` and `(cfg->flags & KCBS_KEYS_CFG_ENABLE_ROLE1_PARTIAL) != 0`, calls partial
    role-1 unmasking on `words` and `known_masks`, incrementing `role1_words_partial`.
  - Advances the incremental scrolling text parser (`L2-FORMAT.md` section 7.6): if accepted non-idle and continuing
    (`has_text_stream && counter == expected_next_counter`), feeds `(ks[i] ^ tails[p][i])` blocks for `(c, 0..2)`; if
    accepted non-idle starting after a break, flushes any prior pending text lookahead and starts a new run at `c`; if
    incomplete, rejected, or idle, flushes any prior pending text lookahead and clears `has_text_stream`. If any single
    group or flush produces more events than `text_queue_cap`, the first `text_queue_cap` events stay in FIFO order and
    excess newest events are dropped, each incrementing `text_events_dropped`.
  - Updates `kcbs_keys_stats`, populates `*out` (copying solved key/margins and setting final `audit_flags`, `decision`,
    `accepted`, `m8_usable`), and transitions back to `IDLE`.
- `kcbs_keys_epoch()`: allowed only in `IDLE` state with `text_queue` empty (returns `KCBS_E_STATE` in `IN_GROUP` or
  `CLOSED` or if text events await polling). Clears `has_stored_prev = 0`, flushes any pending `final == 1` text record
  at the stream break, and stays in `IDLE`. Caller drains `kcbs_keys_poll_text()` afterwards.
- `kcbs_keys_flush()`: returns `KCBS_E_STATE` in `IN_GROUP` or when called in `IDLE` with undrained `text_queue` events.
  In `IDLE` with `text_queue` empty, clears `has_stored_prev = 0`, flushes any remaining buffered text lookahead to the
  queue, and transitions to `CLOSED`. In `CLOSED`, it is idempotent and returns `KCBS_OK` without modifying the queue.
  Calling `begin_group()` or `epoch()` after `kcbs_keys_flush()` returns `KCBS_E_STATE`. [design]

## 5. Polling events and counters

- `int kcbs_keys_poll_text(kcbs_keys_ctx *ctx, kcbs_text_event *out)`: returns `KCBS_EVENT` (1) when one queued text
  event is written to `*out`, or `KCBS_OK` (0) when the queue is empty. Returns `KCBS_E_ARG` on NULL arguments or
  `out->struct_size < sizeof(*out)`. Bytes inside `out->text` are inline in the caller's struct and NUL-terminated.
- `int kcbs_keys_get_stats(const kcbs_keys_ctx *ctx, kcbs_keys_stats *st)`: fills `st` (`L2-FORMAT.md` section 8);
  returns `KCBS_E_ARG` on NULL arguments or undersized `st->struct_size`. [design]

## 6. Stateless helpers

All stateless helpers obey the platform model, accept NULL safely by returning `KCBS_E_ARG`, and change no global state:

- `int kcbs_keys_idle_key(const uint8_t tails[3][16], uint8_t ks_out[16])`: returns `1` and writes `ks_out` when `tails`
  match `IDLE_MESSAGE` + CRC-16 (`L2-FORMAT.md` section 3), `0` if not idle, or `KCBS_E_ARG` if either pointer is NULL.
- Solve one group without a context (`L2-FORMAT.md` section 4.2):

  ```c
  int kcbs_keys_solve_group(const kcbs_keys_model *model,
                            const uint8_t tails[3][16], uint8_t present_mask,
                            const kcbs_key_solve_opts *opts,
                            kcbs_key_result *out);
  ```

  When `opts == NULL`, uses `beam = 192`, `cycle_beam = 32`, and no neighbour units. When `opts != NULL`,
  `opts->beam == 0` selects `192` and `opts->cycle_beam == 0` selects `32`; resolved widths must satisfy
  `2 <= beam <= 1024` and `2 <= cycle_beam <= beam` (`KCBS_E_ARG` otherwise), and `opts->reserved0` plus all
  `opts->reserved[3]` must be `0`. Non-zero `opts->has_prev_unit` / `opts->has_next_unit` pass `opts->prev_unit` /
  `opts->next_unit` to `L2-FORMAT.md` section 4.2 step 2. On return, sets `out->counter = 0`, `out->prev_unit_used = 1`
  iff non-idle with `opts != NULL && opts->has_prev_unit != 0 && (present_mask & 0x1u) != 0`,
  `out->decision = KCBS_KEY_DEC_INCOMPLETE` if `present_mask != 0x7u` else `KCBS_KEY_DEC_NO_AUDIT`, `accepted = 0`,
  `m8_usable = 0`, `audit_flags = -1`. Returns `KCBS_OK`, `KCBS_E_ARG` (NULL, `present_mask == 0 || present_mask > 7`,
  bad `opts->struct_size` / reserved fields / beam range), or `KCBS_E_NOMEM` (if temporary solver scratch exceeds stack
  budget and cannot allocate).
- Pure acceptance predicate encoding rule LA and rule RF (`L2-FORMAT.md` section 5):

  ```c
  int kcbs_keys_evaluate_accept(uint8_t present_mask, uint8_t provenance,
                                float margin5, float margin8,
                                float accept_margin, int32_t audit_flags,
                                uint8_t *decision_out, uint8_t *accepted_out,
                                uint8_t *m8_usable_out);
  ```

  Output pointers may be NULL if unneeded; returns `KCBS_E_ARG` when `present_mask > 7`,
  `provenance > KCBS_KEY_PROV_IDLE`, `(present_mask == 0x7u && provenance == 0)`, or `accept_margin` is negative or
  non-finite (`NaN` or `inf`).
- Prepare the 60 EVS audit slots (`L2-FORMAT.md` section 6.1) for `kcbs_evs_audit()`:

  ```c
  int kcbs_keys_prepare_role0_audit(const uint8_t words[60][33],
                                    const uint8_t ks[16],
                                    uint8_t frames_out[60 * 33],
                                    uint8_t bfi_out[60]);
  ```

- Role-0 unmasking and opt-in partial role-1 unmasking (`L2-FORMAT.md` section 6):

  ```c
  int kcbs_keys_unmask_role0(
      uint8_t words[KCBS_WORDS_PER_GROUP][KCBS_WORD_BYTES],
      uint8_t word_states[KCBS_WORDS_PER_GROUP],
      const uint64_t known_masks[KCBS_WORDS_PER_GROUP],
      const uint8_t ks[KCBS_KEY_BYTES]);

  int kcbs_keys_unmask_role1_partial(
      uint8_t words[KCBS_WORDS_PER_GROUP][KCBS_WORD_BYTES],
      const uint64_t known_masks[KCBS_WORDS_PER_GROUP],
      const uint8_t ks[KCBS_KEY_BYTES]);
  ```

  `kcbs_keys_unmask_role0()` returns `0..15`, count of role-0 words promoted to `KCBS_WORD_EXACT`;
  `kcbs_keys_unmask_role1_partial()` returns `0..15`, count of role-1 words in which at least one `j = 0..4` masked byte
  was unmasked, matching the `role1_words_partial` counter.
- Stateless scan of a plaintext buffer (`L2-FORMAT.md` section 7.5):

  ```c
  int kcbs_text_parse_buffer(const uint8_t *buf, const uint8_t *known,
                             size_t len, uint32_t flags,
                             kcbs_text_event *events_out, size_t max_events,
                             size_t *total_found);
  ```

  Writes `events_out[i].struct_size = sizeof(kcbs_text_event)` for every populated element (callers do not need to
  pre-fill array elements), sets `offset` to the byte offset in `buf` while setting `start_counter = 0` and
  `start_phase = 0`, writes up to `max_events` events into `events_out` when `events_out != NULL && max_events > 0`, and
  when `total_found != NULL` always records the total number of valid records found in `buf` (even if above
  `max_events`), enabling lossless sizing or vector testing. Returns `KCBS_E_ARG` if `buf == NULL` while `len > 0`,
  `(flags & ~KCBS_TEXT_NO_CHARSET_GATE) != 0`, or (`events_out == NULL` while `max_events > 0`).
- `const char *kcbs_keys_strerror(int code)` and `const char *kcbs_keys_version(void)`:
  Return non-NULL constant ASCII strings (`"libkcbs-keys 1.0.0"` or implementation version).

## 7. Validation and return codes

Validation checks pointers and struct sizes before parameter bounds, and bounds before context state (`KCBS_E_ARG`
before `KCBS_E_STATE`), matching `KCBS-ABI.md` section 11. `KCBS_E_FORMAT` (`-6`) is added exclusively for malformed
`KMTK` containers in `kcbs_keys_model_open()`. [design]
