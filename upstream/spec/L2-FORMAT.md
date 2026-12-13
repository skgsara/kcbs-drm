<!-- SPDX-License-Identifier: GPL-2.0-or-later -->
# Layer L2 format: text tails, keys, unmasking and scrolling text

Status: reviewed and confirmed by the owner on 2026-12-13; accepted by the independent verifier (L2 rounds 1 and 2).
Written by agent A on 2026-12-13.

This page specifies layer L2 for KCBS-2, the Digital Radio Mondiale (DRM) shortwave service of North Korea's Korean
Central Broadcasting Station (KCBS). Layer L1 ([`L1-FORMAT.md`](L1-FORMAT.md)) recovers 716-byte data units and
hands out 60 words per 1.2 s group with masked payloads. Layer L2 uses the encrypted 16-byte text tail at the end of
each unit to recover the 16-byte group key, decides key acceptance under rule LA and rule RF, unmasks role-0 words (and
optionally partial role-1 words behind an explicit opt-in switch), and parses CRC-verified (cyclic redundancy check)
scrolling text records into UTF-8 (8-bit Unicode Transformation Format) text events.

Evidence labels follow [`README.md`](README.md) section 2: [documented: where], [observed behaviour: run], and [design].
Terms follow [`L1-FORMAT.md`](L1-FORMAT.md) section 1.2 and [`../../docs/glossary.md`](../../docs/glossary.md).

## 1. Scope, exclusions and role-1 fill policy

Specified here:

- the 16-byte text tail layout and stream indexing across consecutive groups (section 2);
- exact idle-message key recovery and verification (section 3);
- the portable binary text-key model container (`KMTK` version 1), the three-time-pad Viterbi solver, and causal
  previous-unit context `R_complete` (section 4);
- key acceptance under rule LA, the eight-column role-1 margin gate rule RF, and the role-0 EVS (Enhanced Voice
  Services) syntax audit contract (section 5);
- role-0 and opt-in partial role-1 word unmasking (section 6);
- the base scrolling text-record grammar, deterministic C99 charset gate, and incremental text-event parser (section 7);
- the layer-L2 status counters (section 8).

Explicit exclusions ([design], owner decisions D2, D6 and D7, and
[`../../docs/upstream-koryofront-licence-2026-12-05.md`](../../docs/upstream-koryofront-licence-2026-12-05.md)):

- No 3GPP (3rd Generation Partnership Project) EVS source code, binary, or trained acoustic table belongs to layer L2.
- No key model array is compiled into source code; models travel as separate data files under their own licences.
- Hidden-role estimators (`ks[16..42]`), audio synthesis (layer L3), and role-1 `j5..j10` fill policies remain outside
  this specification.
- The three grammar extensions enabled by `--extended` in `scripts/parse_text_records.py` (CJK (Chinese, Japanese,
  and Korean) ideographic space `U+3000`, trailing fill blocks after item-final records, and checked `0x45 0xFC`
  item-opening records) are ported from `KoryoFront/kcbs2-drm-decode`, carry no compatible licence under D6, and are
  excluded from layer L2.

Role-1 fill policy (owner decision D2): wherever role-1 fill is described in this repository, both sentences of rule
RR1 from the M1 (milestone 1) Registered Report (`examples/dec05/m1-capture/results/role1/role1_report_3205.txt` and
`role1_report_6140.txt`, line 15) are printed verbatim, and role-1 fill is never called supported:

> The audit does not support default-on role-1 fill from M8HI groups at 3205 kHz (rule RR1, reason: F_ge_1): at least one failure, or the group-level bound above 2.00 percent, which at zero failures happens for n_crc <= 148. The protocol section 1 policy row for role-1 fill is unchanged until the owner amends it (contract C-8).

> The audit does not support default-on role-1 fill from M8HI groups at 6140 kHz (rule RR1, reason: F_ge_1): at least one failure, or the group-level bound above 2.00 percent, which at zero failures happens for n_crc <= 148. The protocol section 1 policy row for role-1 fill is unchanged until the owner amends it (contract C-8).

Layer L2 therefore leaves all 15 role-1 words `KCBS_WORD_MASKED_UNKNOWN` (value 2) by default. Even when a host sets
the explicit opt-in switch to unmask the five recoverable role-1 payload offsets (`ks[11..15]`) on `M8-usable` groups
(section 5.2), payload offsets `j = 5..10` (`ks[16..21]`) stay masked and hidden, so no role-1 word is ever marked
`KCBS_WORD_EXACT` (value 1) by layer L2. [design]

## 2. Text tails and stream coordinates

Each 716-byte data unit `du` (`L1-FORMAT.md` section 2.4) carries a 16-byte encrypted text tail at byte offsets 698 to
713 inclusive (`du[698:714]`), covered by the unit CRC-16 at offsets 714 to 715. In one group with counter `c` and
phases `p = 0, 1, 2`, the three 16-byte text tails share one 16-byte XOR (exclusive or) keystream `ks[0..15]`:

```
plain_tail[p][i] = tail[p][i] ^ ks[i],    p in {0, 1, 2},    i in {0 .. 15}.
```

The plaintext 16-byte blocks sit in a linear stream indexed by block index `s = 3 * c + p` (as consecutive 16-byte
blocks). Within each 16-byte block, bytes `(2 * u, 2 * u + 1)` for `u = 0..7` form one little-endian unsigned 16-bit
UTF-16LE (16-bit UTF, little-endian) code unit `plain_unit[p][u] = plain_tail[p][2*u] | (plain_tail[p][2*u + 1] << 8)`.
Correspondingly, the 16-byte key `ks` splits into eight 16-bit column keys `key16[u] = ks[2*u] | (ks[2*u + 1] << 8)`.
[documented: `scripts/group_text_keys.py` and `examples/dec05/m1-capture/ROLE1-TRUTH-SPEC.md` section 1.1]

When live output delivers consecutive groups within a single broadcast count, counter progression wraps modulo 2^32, so
`(0xFFFFFFFF, 2)` is immediately followed by `(0, 0)`. Across any non-consecutive counter step, an epoch boundary, or
any group that fails key acceptance (section 5), the decrypted plaintext block stream breaks (section 7.6). [design]

## 3. Idle message

During idle periods without scrolling bulletin text (observed across the bundled March 2026 dumps in run `R1-idle`),
complete groups carry a fixed idle message across their three tails ([documented: `scripts/group_text_keys.py`
`IDLE_MESSAGE` and `idle_key()`]):

1. Phase 0 plaintext is all `0xFF` bytes, so the implied candidate key is `k[i] = tail[0][i] ^ 0xFF` for `i = 0..15`.
2. Let `msg[0..31]` be the 32 bytes formed by decrypting phases 1 and 2 with `k`:
   `msg[0..15] = tail[1][0..15] ^ k[0..15]` and `msg[16..31] = tail[2][0..15] ^ k[0..15]`.
3. Define the 27-byte fixed prefix `IDLE_MESSAGE` as header `68 f0` followed by the 25 ASCII (American Standard Code for
   Information Interchange) bytes `TextMessage is sending...`:

   ```
   68 f0 54 65 78 74 4d 65 73 73 61 67 65 20 69 73
   20 73 65 6e 64 69 6e 67 2e 2e 2e
   ```

4. Compute the big-endian CRC-16 over `msg[0..26]` (`kcbs_crc16(msg, 27)` using polynomial `0x1021`, initial `0xFFFF`,
   final XOR `0xFFFF`, giving `0x9DCE` when the prefix matches). The two bytes `msg[27..28]` must equal `0x9D 0xCE`.
5. The trailing three bytes `msg[29..31]` are not checked by the idle detector (they were `00 00 00` in all 69 idle
   groups of the first bundled March dump in run `R1-idle`). [documented: `scripts/group_text_keys.py` lines 62-70;
   observed behaviour: `R1-idle`]

An idle match holds only when all three phases (`0..2`) of the group are present. A candidate returned by `idle_key()`
still undergoes the isolated role-0 EVS syntax audit (section 5.1) before acceptance. [documented:
`examples/dec05/m1-capture/ROLE1-TRUTH-SPEC.md` section 3.9 and `ANALYSIS-SPEC.md` line 1275]

## 4. Text-key model and solver

### 4.1 Portable binary model container (`KMTK` v1)

The reference training script (`scripts/group_text_keys.py`) saves Python NumPy `.npz` archives containing
`lp_unit[65536]` (`float32`), `lp_unit0[65536]` (`float32`), `pmi[V, V]` (`float32`), and `vocab_index[65536]`
(`int32`). For `V = 6000` in `models/kcbs-text-keys-v1.npz` (SHA-256 (Secure Hash Algorithm, 256 bits)
`a8bce147e6e51d7f3a2000868b2d01f0604cea92efeb19e109d4f4f1d28f8321`), the dense `pmi` matrix is 144,000,000 bytes, while
99.48 percent of entries equal their per-row default (`nnz = 187,826` entries differ from each row's mode). To keep
`libkcbs-keys` plain C99 with zero zlib/ZIP dependency and small memory use, runtime loading uses the `KMTK` version 1
little-endian binary format ([design]):

| Offset | Size | Field | Value |
|---:|---:|---|---|
| 0 | 4 | `magic` | ASCII `KMTK` (`4b 4d 54 4b`) |
| 4 | 2 | `version` | `1` (unsigned 16-bit integer, `uint16_t`) |
| 6 | 2 | `flags` | `0` (reserved; non-zero fails with `KCBS_E_FORMAT`) |
| 8 | 2 | `vocab_size` | `V`, `3 <= V <= 65535` |
| 10 | 2 | `fill_idx` | vocabulary index of fill unit `0xBBBB` (`1 <= fill_idx < V`) |
| 12 | 2 | `pad_idx` | vocabulary index of padding unit `0x0000` (`1 <= pad_idx < V`, `pad_idx != fill_idx`) |
| 14 | 2 | `reserved0` | `0` (non-zero fails with `KCBS_E_FORMAT`) |
| 16 | 4 | `nnz` | count of explicit sparse CSR (compressed sparse row) entries across `pmi` (`0 <= nnz <= V * V`) |
| 20 | 4 | `reserved1` | `0` (non-zero fails with `KCBS_E_FORMAT`) |
| 24 | 32 | `pmi_sha256` | SHA-256 of the uncompressed row-major `(V, V)` `float32` little-endian `pmi` array |
| 56 | 4 | `crc32` | IEEE 802.3 CRC-32 (`KCBX.md` section 5) over the entire file with bytes 56..59 zeroed |
| 60 | 4 | `reserved2` | `0` (non-zero fails with `KCBS_E_FORMAT`) |

Immediately following the 64-byte header, the payload holds seven packed little-endian arrays in exact order:

| Order | Element type | Count | Meaning |
|---:|---|---:|---|
| 1 | `float32` (IEEE 754 binary32) | 65,536 | `lp_unit`: unigram mixture log-likelihood for columns 1 to 7 |
| 2 | `float32` | 65,536 | `lp_unit0`: unigram mixture log-likelihood for column 0 |
| 3 | `uint16_t` | 65,536 | `vocab_index`: maps code unit `0..65535` to `0..V-1` (0 = OOV, out of vocabulary) |
| 4 | `float32` | `V` | `row_default`: default `pmi(r, c)` when `(r, c)` is absent from CSR row `r` |
| 5 | `uint32_t` | `V + 1` | `row_ptr`: CSR row offsets (`row_ptr[0] = 0`, non-decreasing, `row_ptr[V] = nnz`) |
| 6 | `uint16_t` | `nnz` | `col_idx`: target vocabulary column (`< V`), strictly ascending within each row |
| 7 | `float32` | `nnz` | `vals`: CSR value `pmi(r, col_idx[k])` matching `row_ptr[r] <= k < row_ptr[r + 1]` |

Total file size in bytes is exact: `655428 + 8 * V + 6 * nnz` (computed in 64-bit unsigned integer arithmetic, since
`V <= 65535` and `nnz <= V * V` can exceed 32-bit `uint32_t`; 1,830,384 bytes for `models/kcbs-text-keys-v1.npz`, where
`V = 6000`, `fill_idx = 1`, `pad_idx = 2`, `nnz = 187826`, and `pmi_sha256` is
`45d877719cbabf7c1e76c7f7b8f4cf50f261c31ee2f14eb28a2a2a5f956c01c3`). On load, the decoder validates every field: exact
byte length (`655428 + 8 * V + 6 * nnz`), header constants, reserved fields all 0, `CRC-32`, all floats finite (no NaN,
not a number, or Inf, infinity), `vocab_index[u] < V` for all `u`, `vocab_index[0xBBBB] == fill_idx`,
`vocab_index[0] == pad_idx`, `row_ptr[0] == 0`, monotonic `row_ptr[r] <= row_ptr[r + 1]`, `row_ptr[V] == nnz`, and
strictly ascending `col_idx` below `V` within every row. Any failure returns `KCBS_E_FORMAT`. [design]

Runtime PMI (pointwise mutual information) lookups use two accessors:

- `pmi_at(r, c)`: binary search `c` inside `col_idx[row_ptr[r] .. row_ptr[r + 1] - 1]`; return `vals[k]` if found,
  otherwise `row_default[r]`.
- `cross_pmi_at(r, c)`: return `0.0f` whenever `r == fill_idx || r == pad_idx || c == fill_idx || c == pad_idx`, and
  otherwise `pmi_at(r, c)`. This reproduces `TextModel.cross_pmi()` (`scripts/group_text_keys.py` lines 173-182) with
  no second matrix in memory. [documented: `scripts/group_text_keys.py`; design: CSR storage]

### 4.2 Single-group three-time-pad solver

Given up to three tails (`present_mask` in `0x1..0x7`, with at least one phase bit set), optional `prev_unit` (the last
UTF-16LE unit of the prior group's phase 2), optional `next_unit` (unused in live L2), `beam` (`2 <= beam <= 1024`,
default `KCBS_KEYS_DEFAULT_BEAM = 192`), and `cycle_beam` (`2 <= cycle_beam <= beam`, `KCBS_KEYS_MIN_CYCLE_BEAM = 2`,
default `KCBS_KEYS_DEFAULT_CYCLE_BEAM = 32`) ([documented: `scripts/group_text_keys.py` `solve_group()`]):

1. Idle check: if `present_mask == 0x7u` and `idle_key(tails)` matches (section 3), return that key immediately with
   `provenance = KCBS_KEY_PROV_IDLE`, `score = +inf`, `margin5 = +inf`, `margin8 = +inf`, all eight
   `column_margin[u] = +inf`, and stop.
2. Column emissions (`float32`): for each column `u = 0..7`:
   - Select `lp = (u == 0) ? lp_unit0 : lp_unit`.
   - For every 16-bit candidate key `k` (`0..65535`), accumulate `s[k] = 0.0f`, then for each phase `p = 0, 1, 2` with
     `(present_mask >> p) & 1`, add `s[k] += lp[k ^ tails_unit[p][u]]`.
   - If `u == 0`, `has_prev_unit != 0`, and phase 0 is present (`present_mask & 0x1u`), add
     `s[k] += cross_pmi_at(vocab_index[prev_unit], vocab_index[k ^ tails_unit[0][0]])`.
   - If `u == 7`, `has_next_unit != 0`, and phase 2 is present (`present_mask & 0x4u`), add
     `s[k] += cross_pmi_at(vocab_index[k ^ tails_unit[2][7]], vocab_index[next_unit])`.
   - Keep the top `beam` keys sorted by descending `float32` score `s[k]`, breaking exact ties by ascending key `k`.
     Store candidate keys in `cand[u][0..beam-1]` (`uint16_t`) and cast emissions to `double`:
     `emis[u][i] = (double)s[cand[u][i]]`.
3. Within-block and cross-phase transitions (`double`):
   - For `u = 1..7` and `i, j` in `0..beam-1`, set `trans[u-1][i][j]` to the sum over present phases `p` of
     `(double)pmi_at(vocab_index[tails_unit[p][u-1] ^ cand[u-1][i]], vocab_index[tails_unit[p][u] ^ cand[u][j]])`.
   - Set `cross[i][j] = 0.0`, then for `p = 0, 1`, when both phase `p` and phase `p + 1` are present, add
     `(double)cross_pmi_at(vocab_index[tails_unit[p][7] ^ cand[7][i]], vocab_index[tails_unit[p+1][0] ^ cand[0][j]])`.
4. Cycle-start selection via chain max-marginals:
   - Initialise `bwd[i] = 0.0` for `i = 0..beam-1`.
   - For `u = 7` down to `1`, update `new_bwd[i] = max_{j} (trans[u-1][i][j] + emis[u][j] + bwd[j])`.
   - Compute `chain0[j] = emis[0][j] + bwd[j] + max_{i} cross[i][j]`.
   - Pick the `cycle_beam` column-0 candidate indices `starts[0..cycle_beam-1]` with largest `chain0[j]`, breaking
     exact ties by ascending index `j`.
5. Exact cycle Viterbi and DP (dynamic programming) max-marginals:
   - Initialise `maxmarg[u][i] = -inf` for all `u = 0..7` and `i = 0..beam-1`.
   - For each start `i0` in `starts`:
     - Set `fwd[0][k] = (k == i0) ? emis[0][i0] : -inf`. For `u = 1..7` and `j = 0..beam-1`, compute
       `fwd[u][j] = max_{i} (fwd[u-1][i] + trans[u-1][i][j]) + emis[u][j]`, recording argmax `arg[u-1][j]` (tie-break
       smaller `i`).
     - Set `bw[7][i] = cross[i][i0]`. For `u = 6` down to `0` and `i = 0..beam-1`, compute
       `bw[u][i] = max_{j} (trans[u][i][j] + emis[u+1][j] + bw[u+1][j])`.
     - For all `u = 0..7` and `i = 0..beam-1`, set `maxmarg[u][i] = max(maxmarg[u][i], fwd[u][i] + bw[u][i])`.
     - Evaluate closing scores `last[i] = fwd[7][i] + cross[i][i0]`; let `end = argmax_{i} last[i]` (tie-break smaller
       `i`) and `total = last[end]`. Keep the cycle with strictly highest `total`, backtracking `idx[0..7]` through
       `arg`.
6. Margins and key bytes (`provenance = KCBS_KEY_PROV_TEXT`):
   - Output `ks[2*u] = cand[u][idx[u]] & 0xFF` and `ks[2*u + 1] = cand[u][idx[u]] >> 8` for `u = 0..7`.
   - For `u = 0..7`, let `second[u] = max_{j != idx[u]} maxmarg[u][j]` and
     `column_margin[u] = (float)(maxmarg[u][idx[u]] - second[u])` (finite and non-negative, since `cycle_beam >= 2`
     ensures `second[u]` exists and comes from a finite path).
   - Set `margin5 = min_{u in 0..5} column_margin[u]` (`float32`, governing `ks[0..11]`) and
     `margin8 = min_{u in 0..7} column_margin[u]` (`float32`, governing `ks[0..15]`). [documented:
     `scripts/group_text_keys.py` and `examples/dec05/m1-capture/ANALYSIS-SPEC.md` section 3.6]

Tie-breaking note: `scripts/group_text_keys.py` breaks equal `float32` column scores inside NumPy `argpartition` before
`argsort`; this spec prescribes deterministic ascending-key tie breaking. Both implementations agree strictly whenever
the top-`beam` boundary has no floating-point tie ([design]).

### 4.3 Causal previous-unit context (`R_complete`)

On the live causal path (`libkcbs-keys` context and `kcbsd`), each complete group (`present_mask == 0x7u`) uses at most
one neighbour hint under rule `R_complete` ([documented: `examples/dec05/m1-capture/ANALYSIS-SPEC.md`
sections 3.4-3.5]):

- Pass 1 solves group `g` with no neighbour hint (`has_prev_unit = 0`, `has_next_unit = 0`), yielding key `ks_pass1`.
- When group `g` is complete (`present_mask == 0x7u`), record
  `prev_unit(g) = (tails[2][14] ^ ks_pass1[14]) | ((tails[2][15] ^ ks_pass1[15]) << 8)` (code unit 7 of phase 2 under
  pass 1), regardless of whether `g` is later accepted.
- Pass 2 solves the next group `c` using `prev_unit(g)` when all four hold: (a) `prev_unit` context is enabled,
  (b) no epoch event occurred after `g`, (c) `g` was complete (`present_mask == 0x7u`), and (d) `c == (g + 1) mod 2^32`.
- Context is never chained from pass 2 of `g` to pass 2 of `c`; it always uses pass 1 of `g`. `next_unit` is never used
  on the causal path.

The M1 offline replay also checked a receiver deadline guard `t_complete(c - 1) + 150 ms <= t_complete(c)`. Because
`libkcbs-keys` has no clock and receives groups in finality order from `libkcbs-core` (`KCBS-ABI.md` section 7.2), no
wall-clock check runs in `libkcbs-keys` ([design], adapting `R_complete` to the clock-free library model).

## 5. Key acceptance (rule LA and rule RF)

Constants ([documented: `scripts/group_text_keys.py` lines 40 and 372]):

- `KCBS_ACCEPT_MARGIN_F = 5.0f` (`ACCEPT_MARGIN`, IEEE 754 `float32`)
- `min_phases = 3` (all three phases present: `present_mask == 0x7u`)

### 5.1 Live acceptance (rule LA)

A group is accepted (`KCBS_KEY_DEC_ACCEPTED`) iff ALL of the following hold ([documented:
`examples/dec05/m1-capture/ANALYSIS-SPEC.md` section 3.6 and `ROLE1-TRUTH-SPEC.md` section 1.2]):

1. All three phases are present (`present_mask == 0x7u`).
2. Only the top-ranked candidate `ks` is audited; there is no fallback to any alternative candidate.
3. The isolated per-candidate role-0 EVS syntax audit ran (`audit_flags >= 0`) and returned zero flagged frames
   (`audit_flags == 0`). This holds for idle provenance as well as text provenance. If no EVS audit function is
   available (`audit_flags < 0`), no key is ever accepted.
4. Either `provenance == KCBS_KEY_PROV_IDLE` or `(float)margin5 >= accept_margin` (where `accept_margin` defaults to
   `KCBS_ACCEPT_MARGIN_F = 5.0f`, compared in single precision `float32` so `5.0f` passes and `4.999999f` fails).

Audit claim note ([documented: `examples/dec05/m1-capture/ANALYSIS-SPEC.md` section 3.6 verbatim]):

> Outputs say isolated per-candidate role-0 audit. The 0.17 percent bound of protocol 7 (0 errors in 1,782 labelled
> sealed-TEST groups) was measured with the batch harness (shared decoder state, alternative-candidate fallback,
> neighbour pass); the live gate is a different decision function; on 757 development groups it differs on 1; no bound
> is claimed for the live gate until a registered capture measures its own error rate.

Decision precedence ([design], matching `ROLE1-TRUTH-SPEC.md` 1.2):

| Condition (first match wins) | Decision code | Accepted |
|---|---|---|
| `present_mask != 0x7u` | `KCBS_KEY_DEC_INCOMPLETE` | no |
| audit ran and returned error (`< -1`) | `KCBS_KEY_DEC_AUDIT_ERROR` | no |
| audit ran and returned flags `> 0` | `KCBS_KEY_DEC_AUDIT_FAILED` | no |
| `provenance == KCBS_KEY_PROV_TEXT` and `margin5 < accept_margin` (default `5.0f`, or `margin5` is `NaN`) | `KCBS_KEY_DEC_LOW_MARGIN` | no |
| audit unavailable (`audit_flags == -1`) | `KCBS_KEY_DEC_NO_AUDIT` | no |
| otherwise (`audit_flags == 0` and idle or `margin5 >= accept_margin`) | `KCBS_KEY_DEC_ACCEPTED` | yes |

### 5.2 Eight-column role-1 gate (rule RF) and strata

Rule LA audits `ks[0..10]` and tests `margin5` (`ks[0..11]`), neither of which verifies `ks[12..15]` ([documented:
`examples/dec05/m1-capture/ROLE1-TRUTH-SPEC.md` sections 1.2 and 1.5]). A group satisfies rule RF (`m8_usable = 1`) iff:

1. `accepted == 1` (rule LA passed), AND
2. either `provenance == KCBS_KEY_PROV_IDLE` or `(float)margin8 >= 5.0f` (tested on `float32`).

This defines three accepted group strata: idle provenance (`I`, `m8_usable = 1`), `M8HI` (`accepted`, non-idle,
`margin8 >= 5.0f`, `m8_usable = 1`), and `M8LO` (`accepted`, non-idle, `margin8 < 5.0f`, `m8_usable = 0`). Opt-in role-1
partial unmasking (section 6) is permitted ONLY on `M8-usable` groups (`I` or `M8HI`) and never on `M8LO` groups. The
role-1 fill policy itself remains unchanged as recorded by both RR1 sentences in section 1.

## 6. Unmasking and audit frame preparation

Each group contains 60 words (`w = 0..59`), each 33 bytes: `word[0]` is the clear mode byte and `word[1..32]` are the 32
payload bytes (`L1-FORMAT.md` section 9). Word role is `r = w % 4` (`0..3`, 15 words per role). Every word masks payload
indices `3 * j` for `j = 0..10` (word byte offsets `1 + 3 * j`, i.e., `1, 4, 7, ..., 31`) with `ks[11 * r + j]`
([documented: `examples/dec05/m1-capture/ROLE1-TRUTH-SPEC.md` section 1.1]).

### 6.1 Role-0 unmasking and isolated audit frames

1. To run the isolated role-0 EVS audit on any complete group with candidate `ks`:
   - Build 60 frame slots (`KCBS_EVS_AUDIT_GROUP_SLOTS = 60`), each 33 bytes:
   - If `w % 4 == 0`: set `bfi_in[w] = 0`, copy `words[w]` to slot `w`, and XOR bytes `1 + 3 * j` with `ks[j]` for
     `j = 0..10`.
   - If `w % 4 != 0`: set `bfi_in[w] = 1` and zero-fill the 33 bytes of slot `w`.
   - Pass `(frames, bfi_in, 60, NULL)` to `kcbs_evs_audit()` (`EVS-PLUGIN.md` section 6).
2. When rule LA accepts the group (`KCBS_KEY_DEC_ACCEPTED`):
   - For each word `w` with `w % 4 == 0`, if every byte of word `w` is known (`known_masks[w] == 0x1FFFFFFFFu`, which
     always holds for a complete group from L1), XOR `words[w][1 + 3 * j] ^= ks[j]` for `j = 0..10`, and set
     `word_states[w] = KCBS_WORD_EXACT` (value 1). [documented: `ROLE1-TRUTH-SPEC.md` section 1.1; design]

### 6.2 Opt-in partial role-1 unmasking

If and only if BOTH the host configuration enables `KCBS_KEYS_CFG_ENABLE_ROLE1_PARTIAL` AND rule RF holds
(`m8_usable == 1`), for each word `w` with `w % 4 == 1`:

- For each `j = 0..4` (payload indices `0, 3, 6, 9, 12`, word byte offsets `1, 4, 7, 10, 13`): if bit `1 + 3 * j` of
  `known_masks[w]` is set, XOR `words[w][1 + 3 * j] ^= ks[11 + j]`.
- Payload indices `j = 5..10` (`ks[16..21]`) stay masked, and `word_states[w]` stays unchanged
  (`KCBS_WORD_MASKED_UNKNOWN`, never `KCBS_WORD_EXACT`). [documented: `ROLE1-TRUTH-SPEC.md` section 1.1; design]

Roles 2 and 3 (`w % 4 == 2, 3`) use `ks[22..42]`, which never appear in text tails; layer L2 never modifies roles
2 or 3.

## 7. Scrolling text-record grammar and `TEXT` events

The rules below specify the base text-record grammar confirmed by black-box runs `T1` to `T6` on
`scripts/parse_text_records.py` without `--extended`.

### 7.1 Fill block and block alignment

A fill block `F` is 16 bytes all equal to `0xBB`. Candidate records start only on 16-byte boundaries
(`offset % 16 == 0`, relative to the start of a contiguous plaintext byte segment). [documented: `ROLE1-TRUTH-SPEC.md`
section 3.3; observed behaviour: `T1`, `parse_text_records.py --help`]

### 7.2 Header fields and record sizes

Let `(b0, b1)` be the first two bytes of block `offset`:

- `item_toggle = (b0 >> 7) & 1` (toggles on carousel repeats; [documented: `ROLE1-TRUTH-SPEC.md` section 3.3]).
- `final = (b0 >> 5) & 1` (`1` for item-final record, `0` for non-final record; [observed behaviour: `T1`, `T2`]).
- `sequence = (b1 >> 4) & 0x0F` (4-bit per-item record sequence index `0..15`).
- `L = ((b0 & 7) << 4) | (b1 & 0x0F)` (UTF-16LE body byte length). `L` must be even (`L % 2 == 0`), giving
  `0 <= L <= 126`. (Note: observed Korean broadcast records also satisfy `b0 & 0x58 == 0` and `2 <= L <= 92` in
  `ROLE1-TRUTH-SPEC.md` section 3.3, whereas the base parser admits `b0` bits 3, 4, 6 arbitrary and even `L <= 126`;
  both L2 and `TEXT` events preserve `header0` and `header1` verbatim so hosts may filter further if needed.) [observed
  behaviour: `T1`, `T2`]

Let `base_size = ((L + 4 + 15) / 16) * 16` bytes (`16` to `144` bytes, covering the 2-byte header, `L`-byte UTF-16LE
text body, and 2-byte big-endian CRC-16). Let `trail_blocks = final ? 0 : 1`. Then `record_size = base_size + 16 *
trail_blocks` bytes (`16` to `160` bytes, i.e., `1` to `10` blocks). [observed behaviour: `T1`, `T3`]

### 7.3 Structural, CRC and trailing-fill checks

For a candidate at `offset` in a byte buffer of `buf_len` bytes (with optional per-byte known map `known`, where absent
means all bytes known):

1. Bounds and known check: `offset + record_size <= buf_len`, and if `known != NULL`, `known[i] != 0` for all `i` in
   `offset .. offset + record_size - 1`. (For `final == 1`, a trailing 16-byte fill check runs separately in step 4.)
2. Zero padding check: all bytes from `offset + L + 4` to `offset + base_size - 1` inclusive must equal `0x00`.
3. CRC check: `kcbs_crc16(buf + offset, 2 + L)` must equal the big-endian 16-bit integer
   `(buf[offset + L + 2] << 8) | buf[offset + L + 3]`.
4. Trailing fill check (`[observed behaviour: T1, T3]`):
   - When `final == 0`: the trailing 16-byte block `[offset + base_size .. offset + base_size + 15]` (already verified
     in bounds and known in step 1) MUST equal `F` (all 16 bytes `0xBB`). Thus `record_size` consumes the record blocks
     plus that trailing fill block.
   - When `final == 1`: no fill block is consumed (`record_size = base_size`), and IF
     `offset + base_size + 16 <= buf_len` AND (either `known == NULL` or all 16 bytes
     `known[offset + base_size .. offset + base_size + 15]` are non-zero), those 16 bytes MUST NOT equal `F`. (If fewer
     than 16 bytes remain or any of those 16 bytes is unknown, an item-final record still passes.)

### 7.4 UTF-16LE decoding and deterministic C99 charset gate

The `L` body bytes `buf[offset + 2 .. offset + 2 + L - 1]` are decoded as strict UTF-16LE into Unicode scalar values
and encoded into UTF-8 (at most `3 * (L / 2) <= 189` UTF-8 bytes; [documented: UTF-8 encoding of BMP code units uses at
most 3 bytes per 2-byte UTF-16 code unit, and a valid surrogate pair uses 4 UTF-8 bytes from 4 UTF-16 bytes]). Unpaired
UTF-16 surrogates (`0xD800..0xDBFF` not followed by `0xDC00..0xDFFF`, or lone `0xDC00..0xDFFF`) fail validation.
[observed behaviour: `T4`, `T5`]

When the charset gate is active (the default; disabled when `KCBS_TEXT_NO_CHARSET_GATE` is set, matching
`--no-charset-gate`):

1. `L >= 2` (an empty `L == 0` body fails the charset gate and passes only with `KCBS_TEXT_NO_CHARSET_GATE`).
2. Every decoded Unicode scalar value `cp` must lie in the explicit allowed BMP (Basic Multilingual Plane) table below
   (which is a verified subset of Python 3.12 `ch in "\r\n\t" or ch.isprintable()` observed in runs `T4` and `T5`, so
   C99 requires no OS locale or large Unicode database):
   - Controls allowed: `0x0009..0x000A` (`\t`, `\n`), `0x000D` (`\r`).
   - Printable ASCII and Latin-1 (without `U+00A0` non-breaking space or `U+00AD` soft hyphen): `0x0020..0x007E`,
     `0x00A1..0x00AC`, `0x00AE..0x00FF`.
   - Hangul Jamo: `0x1100..0x11FF`.
   - General Punctuation, Letterlike Symbols, Number Forms, Enclosed Alphanumerics, Box/Block/Geometric/Misc Symbols:
     `0x2010..0x2027`, `0x2030..0x205E`, `0x2100..0x2189`, `0x2460..0x26FF`.
   - CJK Symbols and Punctuation (explicitly excluding `U+3000` ideographic space), Hiragana, Katakana, Hangul
     Compatibility Jamo, Enclosed CJK Letters and Months (`U+321F` excluded), CJK Compatibility: `0x3001..0x303F`,
     `0x3041..0x3096`, `0x3099..0x30FF`, `0x3131..0x318E`, `0x3200..0x321E`, `0x3220..0x33FF`.
   - CJK Unified Ideographs Extension A, CJK Unified Ideographs, Hangul Syllables, CJK Compatibility Ideographs:
     `0x3400..0x4DBF`, `0x4E00..0x9FFF`, `0xAC00..0xD7A3`, `0xF900..0xFA6D`, `0xFA70..0xFAD9`.
   - Fullwidth ASCII variants and Halfwidth Hangul compatibility forms: `0xFF01..0xFF5E`, `0xFF61..0xFFBE`,
     `0xFFC2..0xFFC7`, `0xFFCA..0xFFCF`, `0xFFD2..0xFFD7`, `0xFFDA..0xFFDC`.
3. At least one decoded Unicode scalar value `cp` must lie in the explicit alphanumeric table below AND satisfy
   `cp != 0xBBBB` (a record with only `0xBBBB`, spaces, or punctuation is rejected, whereas `0xBBBB` paired with an
   alphanumeric character passes; [observed behaviour: `T5`, `T6`]):
   - `0x0030..0x0039`, `0x0041..0x005A`, `0x0061..0x007A` (ASCII digits and Latin letters);
   - `0x1100..0x115E`, `0x1161..0x11FF` (Hangul Jamo letters);
   - `0x3041..0x3096`, `0x30A1..0x30FA` (Hiragana and Katakana letters);
   - `0x3131..0x318E` (Hangul Compatibility Jamo);
   - `0x3400..0x4DBF`, `0x4E00..0x9FFF`, `0xF900..0xFA6D`, `0xFA70..0xFAD9` (CJK Unified and Compatibility Ideographs);
   - `0xAC00..0xBBBA`, `0xBBBC..0xD7A3` (Hangul Syllables other than `0xBBBB`);
   - `0xFF10..0xFF19`, `0xFF21..0xFF3A`, `0xFF41..0xFF5A` (Fullwidth digits and Latin letters).

Note: `0x321F` (`Cn`) and `0x3000` (`Zs`) are excluded by range endpoints above. Every range in both tables matches
Python 3.12 (`0` non-printable and `0` non-alnum false positives verified across all entries). Supplementary-plane
UTF-16 surrogate pairs (`U+10000..U+10FFFF`) require `KCBS_TEXT_NO_CHARSET_GATE`. [design]

### 7.5 Buffer scanning rule

Scanning a byte buffer proceeds from `offset = 0` while `offset + 16 <= buf_len`:

- If a valid record starts at `offset` (passing sections 7.2 to 7.4), emit a record event with `offset`, `size =
  record_size`, `block_count = record_size / 16`, `header0 = b0`, `header1 = b1`, `item_toggle`, `final`, `sequence`,
  `body_length = L`, `utf8_bytes`, and `text`, then advance `offset += record_size`.
- Otherwise advance `offset += 16` to the next 16-byte block. [observed behaviour: `T3`, `T5`]

Note: when `final == 0`, advancing by `record_size` skips the trailing `F` block (`base_size` .. `base_size + 15`), so a
following non-final or final record starting immediately after `F` is parsed at `offset + record_size`, while a record
starting with no leading `F` is also parsed (`T3`, `T6`).

### 7.6 Incremental streaming parser in `libkcbs-keys`

Live groups arrive one at a time via `kcbs_keys_finish_group()`. An incremental text parser keeps a small sliding FIFO
(first-in, first-out) window of decrypted 16-byte blocks (capacity 16 blocks; with `L <= 126`, `base_size <= 144` bytes
or at most 9 blocks, so `final == 0` spans at most 10 blocks and `final == 1` spans at most 9 blocks plus 1 lookahead
block = 10 blocks):

1. When a group `c` is NOT accepted, or its counter is not `(last_accepted_counter + 1) mod 2^32`, or an epoch/flush
   occurs: flush any buffered blocks with end-of-segment semantics (meaning an unaccepted group or stream break allows a
   pending `final == 1` record at the boundary to commit without a trailing fill check), then reset the sliding window.
   An accepted group whose `provenance == KCBS_KEY_PROV_IDLE` carries idle message blocks (`0xFF...`, `68 f0 ...`)
   rather than scrolling bulletin text; when an idle group arrives, the parser performs the same end-of-segment flush
   for any preceding non-idle text run and pushes no idle blocks of its own (`IDLE_MESSAGE` is reported through
   `KCBS_GROUP_KEY_IDLE` instead). [design]
2. When an accepted non-idle group `c` continues the current consecutive run (or starts a new run): append its 3
   decrypted 16-byte blocks (`(c, 0)`, `(c, 1)`, `(c, 2)`), each tagged with `(c, p)`, into the sliding FIFO.
3. While buffered blocks exist, evaluate block 0 (`(b0, b1)`):
   - If `L` is odd, consume 1 block (16 bytes) and continue.
   - Let `base_blocks = ((L + 4 + 15) / 16)` (`1..9`) and `req_blocks = final ? base_blocks : base_blocks + 1`
     (`1..10`). If fewer than `req_blocks` blocks are buffered: when NOT ending/flushing, stop and wait for more blocks
     (leaving at most `9` blocks waiting); when ending/flushing, consume 1 block (16 bytes) and continue.
   - Check zero padding, CRC, and (when `final == 0`) trailing fill `F` across `req_blocks` blocks (sections 7.2
     and 7.3). If any check fails, consume 1 block and continue.
   - When `final == 1`: if lookahead block `base_blocks` is buffered (`>= base_blocks + 1` blocks) and equals `F`,
     consume 1 block and continue; if lookahead block `base_blocks` has not arrived and segment is NOT ending, stop and
     wait for the next block (at most `9` blocks wait).
   - Check UTF-16LE decoding and charset gate (section 7.4). If valid, queue one `kcbs_text_event` with `start_counter`
     and `start_phase` from block 0 and `block_count = req_blocks`, and consume `req_blocks` blocks; otherwise consume
     1 block and continue.

Because at most 9 blocks wait uncommitted for trailing fill or `final == 1` lookahead, appending the next 3-block
group reaches a peak occupancy of at most 12 blocks inside the 16-block FIFO, keeping memory fixed at `kcbs_keys_open()`
and bounded per call. [design]

## 8. Layer-L2 counters

`kcbs_keys_get_stats()` reports cumulative unsigned 64-bit counters since `kcbs_keys_open()` (all zero at open). The six
decision counters partition `groups_seen` 1-to-1 by the group's final Rule LA decision (`KCBS_KEY_DEC_*`):

| Counter | Meaning |
|---|---|
| `groups_seen` | total `kcbs_keys_finish_group()` calls |
| `groups_incomplete` | calls with final decision `KCBS_KEY_DEC_INCOMPLETE` (`present_mask != 0x7u`) |
| `groups_idle` | complete groups whose key came from `IDLE_MESSAGE` (before audit verdict) |
| `groups_accepted` | calls with final decision `KCBS_KEY_DEC_ACCEPTED` (rule LA accepted) |
| `groups_accepted_idle` | accepted groups with `provenance == KCBS_KEY_PROV_IDLE` |
| `groups_m8_hi` | accepted non-idle groups with `margin8 >= accept_margin` (`M8HI`) |
| `groups_m8_lo` | accepted non-idle groups with `margin8 < accept_margin` (`M8LO`) |
| `groups_no_audit` | calls with final decision `KCBS_KEY_DEC_NO_AUDIT` |
| `groups_audit_failed` | calls with final decision `KCBS_KEY_DEC_AUDIT_FAILED` |
| `groups_audit_error` | calls with final decision `KCBS_KEY_DEC_AUDIT_ERROR` |
| `groups_low_margin` | calls with final decision `KCBS_KEY_DEC_LOW_MARGIN` |
| `role0_words_exact` | role-0 words unmasked and promoted to `KCBS_WORD_EXACT` |
| `role1_words_partial` | role-1 words partially unmasked (`j = 0..4`) under rule RF opt-in |
| `text_records_emitted` | scrolling text records queued as `kcbs_text_event` items |
| `text_events_dropped` | text events dropped only when the bounded output ring overflowed |
| `prev_unit_hints_used` | pass-2 solves that used a causal `prev_unit` hint under rule `R_complete` |

Two invariants always hold:

```
groups_seen == groups_incomplete + groups_audit_error + groups_audit_failed
             + groups_low_margin + groups_no_audit + groups_accepted
groups_accepted == groups_accepted_idle + groups_m8_hi + groups_m8_lo
```

All counters except `text_records_emitted` and `text_events_dropped` update during `kcbs_keys_finish_group()`.
`text_records_emitted` and `text_events_dropped` update whenever `kcbs_text_event` items are queued or overflow
during `kcbs_keys_finish_group()`, `kcbs_keys_epoch()`, or `kcbs_keys_flush()`. [design]
