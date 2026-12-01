# Eligibility census: how much of the broadcast could the handoff's pipeline reach?

**Answer.** The prerequisite of the pipeline the handoff demonstrated is that roles 1–3 each have at least K stationary `0xF8` HQ frames **and** at least one `0x74–0x77` SWB INACTIVE GSC frame. In every local archive, **89 of 7,212 complete groups (1.2%) meet it at K = 5.** The range is 62–118 groups (0.9–1.6%) for K = 8 down to K = 3. That is 107 s of audio in 4 h 08 min of recorded counter span (0.7%). With the text-derived `ks[0..15]` available, as in the Nov 25–26 contrib dumps, **59 of 3,517 keyed groups (1.7%)** qualify. 57 of those 59 are in the benchmark *dev* captures.

These groups sit at music boundaries: silence→music onsets, music→silence offsets, and pauses inside music. 54 of the 89 are isolated single groups. Only **14 of the 29 HQ-music segments** contain even one of them, and **5 of 29** contain a keyed one.

Dropping the GSC requirement gives the handoff's proposed, undemonstrated "Track A", which needs K `0xF8` frames per role and nothing else. That widens the reach to **1,880 groups (26.1% of complete groups, 15.2% of recorded time) at K = 5**, which is 27% of all hidden mask bytes. The proportion varies strongly with programme: per session it runs from 0% (speech) to 87%.

Every number below comes from clear mode bytes, counters and CRCs, so no hidden key byte is needed.

## Commands

```bash
cd work/handoff-check/census
python3 census.py          # -> census.json, groups.csv (one row per complete group), gsc_hq_K5_groups.csv, run.log (~2 s)
python3 decoder_check.py   # -> decoder_check.json, decoder_check.log  (role-0 decodes, 1 process, ~16 s)
python3 tables.py          # -> tables.md (the tables below) and summary.json (headline numbers), from the two JSON files
```

Repository HEAD `530daa7c874f91320da27244b847d2905e86d1bc`. Script SHA-256 values: all scripts are listed with full hashes in [Receipts](#receipts).

## Inputs and data handling

- **The seven Nov 25–26 Dream dumps** (`contrib/kcbsdrm/reference/sf_2026-11-2*.bin`). These are read with `pair_analyze.records/trim_loop/integrity/groups/counter`, plus a DU-CRC check. Their key archives are `contrib/kcbsdrm/keys/*.npz`. A group counts as "full ks" when all 16 `crc_supported` flags are True.
- **March 16.** This covers `dumps/*.msc.bin` (6 files, length-prefixed 728-byte records) and `sf_signon_3205_2026-03-16.bin`, whose 702 groups all duplicate the dumps. **These files form the benchmark's sealed *transfer* split.** The census reads only their counters, CRCs and clear mode bytes. It reads no keys, no text tail and no masked payload byte, and it reports the March results separately. The protocol allows TRANSFER "for checks… reported separately". The mode bytes are part of any method's inputs, not its truth.
- **Everything under `examples/` that carries complete groups.** This includes `data_units.npz`-type archives (`counters/phases/du`), `packets.npz`-type (`ticks/packets/packet_ok`), the group-boundary wire archives (`tick/ordinal/wire`), and every `*msc.bin`. Two synthetic transmissions are excluded: `receiver-control/phase-anchors/synthetic-native.msc.bin.gz` and `receiver-control/fixture/sender-msc.bin.gz`. The A1 impulse result files under `byte-sensitivity/` are excluded because they hold no data units.
- **Scope.** 94 files were scanned and 71 contributed at least one complete group. A group is complete when phases 0/1/2 are consecutive or coordinate-assigned, every packet CRC passes and every DU CRC passes. In total there were 9,069 group copies. Deduplicating by counter leaves **7,212 unique groups**. 1,231 counters had two or more copies, and **all copies agree byte for byte** (0 disagreements).
- **Times** come from a linear counter clock (1.2 s per count), anchored on the first group of the Nov 26 05:00 KST dump. At nine dated anchors, file names and README times from Mar 16 to Nov 27, the residuals are −311 s to +26 s.
- **Selection caveat.** Most example archives are contiguous windows cut for other experiments. One, `examples/nov28/hq-neighbors/eligible-data-units.npz`, was chosen for HQ content and alone contributes 27 groups. Excluding them changes nothing material: K = 5 gives GSC+HQ 88 and HQ-only 1,865 of 7,185. These figures are in `census.json → by_category.all_excl_hq_selected`.
- **Off limits.** The census never touched the benchmark tasks, the syn-test sources or the TEST truth files.

## Mode-byte families (13.2 kbps SWB signalling)

The first five bits of the mode byte are the ACELP signalling index from `acelp_sig_tbl` (`lib_com/rom_com.c`). Index 31 is MDCT. For index 31, `decision_matrix_dec.c` (lines 378–400) reads three more bits:
- bit 5 (`0x04`): HQ/TCX switch;
- bit 6 (`0x02`): ACELP→HQ `core_switching_flag`;
- bit 7 (`0x01`): for a non-switching HQ frame, the first bit of `hqswb_clas`. `hq_lr_dec.c` line 98 reads two bits at SWB 13.2 kbps.

| Family | Bytes | Meaning (from the reference source) |
|---|---|---|
| `HQ_F8` | `F8` | HQ LR-MDCT, `hqswb_clas` ∈ {NORMAL 0, TRANSIENT 1}. Transient iff payload byte 0 bit 7 is set |
| `HQ_F9` | `F9` | HQ, `hqswb_clas` ∈ {HARMONIC 2, HVQ 3} |
| `HQ_FA/FB` | `FA`,`FB` | **ACELP→HQ core-switching frame** (`L_frame` bit 0/1). The handoff calls `0xFA` "transient", but by the source it is the first HQ frame after ACELP/GSC. In 43752489 it sits exactly at the 0x53→HQ switch |
| `TCX20` | `FC–FF` | HQ/TCX bit = 1. `0xFC` is also TCX20, at 0.6% of frames |
| `GSC_INA_BWE` | `74–77` | idx 14 = SWB INACTIVE, next bit 1 = SWB BWE. This is the handoff's "GSC" |
| `GSC_INA_TBE`, `GSC_AUD` | `70–73`, `68–6F` | idx 14 with TBE, which never occurs; idx 13 = SWB AUDIO (GSC), at 0.1% |
| `ACELP_SWB` | `50–67`, `98–A7` | idx 10/11/12 (GENERIC/VOICED/TRANSITION) and 19/20 |

Two small errors in the handoff's description:
- It writes `hqswb_clas 3 = HQ_HARMONIC`. In `cnst.h`, 2 is HARMONIC and 3 is HVQ.
- It calls the 2-bit class "the first 2 payload bits". In fact the first of the two bits is the mode byte's LSB, which is why `F8` and `F9` differ.

**Decoder control.** I decoded the exact role-0 frames of all 3,517 full-keyed groups, with roles 1–3 erased, in the persistent reference decoder. The table shows the decoder's own `core/coder_type/bwidth/hq_core_type` against the family.
- `F8`, `F9`, `FA` → HQ, `hq_core_type = 1` (LOW_RATE).
- `74–77` → ACELP INACTIVE SWB.
- `FC–FF` → TCX20 in 16,609 of 16,620 frames. The decoder reports the other 11 as ACELP; the cause was not investigated.
- No TCX10 frames occur.
- `bfi_out = 0` holds for 52,738 of 52,755 frames. `BER_detect` fired on 13 `F8`, 2 TCX20 and 1 `FA` frame, which is decoder state after concealing three of every four frames and was not investigated.

The census uses **mode `0xF8` as the HQ-eligible frame**, as the handoff's pipeline does, since it is built on 22-band non-transient `hq_lr_dec`. The transient bit is masked for every role, but `ks[0]` and `ks[11]` are text-revealed, so it can be read for roles 0–1 of keyed groups. There only **35 of 12,244 role-0 and 34 of 12,214 role-1 `0xF8` frames (0.3%) are transient**. Counting `0xF8` frames is therefore a tight upper bound on the handoff's "stationary `0xF8`" count. Using the exact role-1 stationary count changes GSC+HQ at K = 5 from 59 to 57 keyed groups.

## Tier definitions

All tiers are evaluated per group. "≥ K" counts `0xF8` frames among the role's 15 frames.
- **GSC+HQ** (the demonstrated pipeline: Stage 2 needs GSC frames *of the same role* to prune that role's p12..p21): each of roles 1, 2, 3 has ≥ K `0xF8` frames and ≥ 1 `0x74–0x77` frame.
- **HQ-only** (Track A): each of roles 1, 2, 3 has ≥ K `0xF8` frames.
- **Partial**: at least one of roles 1–3 has ≥ K `0xF8` frames.

"% of groups" is relative to complete groups. It estimates the share of broadcast time if reception does not depend on content. "% of span" is eligible time divided by the recorded counter span, which includes reception gaps, so it is the share of wall-clock time that was actually reached.

## Positive control: the handoff's own group

Group 43752489 has `nF8` = 9/9/9/9 (cycles 6–14) and `nGSC` = 5/5/5/4. It is GSC+HQ for every K ≤ 9 and fails at K = 10. Under the claimed key, the `0xF8` frames with the TRANSIENT bit set are:
- role 0, cycle 13 (text-derived `ks[0]`, so independent of the claim);
- role 3, cycle 12 (claimed `ks[33]`).

These are the 8th and 7th `0xF8` frames of their roles. They match the handoff's "Role 0 transient f[7]" and "Role 3 HQ_TRANSIENT f[6]". The match is consistency, not independent evidence, for role 3.

## Results

### Sessions (deduplicated by counter)

| Session (est. start) | Source | Complete groups | Counter span (groups) | Full ks[0..15] | HQ / TCX20 / ACELP+GSC frames % | GSC+HQ K=3 / 5 / 8 | HQ-only K=3 / 5 / 8 | Partial K=5 | HQ-only K=5, % of span |
|---|---|---:|---:|---:|---|---|---|---:|---:|
| 2026-03-17 04:54 KST (19:54 UTC) | March dumps (7 files) | 865 | 955 | 0 | 10.6 / 47.3 / 42.1 | 5/1/0 | 141/96/65 | 116 | 10.1 |
| 2026-11-15 19:59 KST (10:59 UTC) | examples (1 files) | 1 | 1 | 0 | 90.0 / 0.0 / 10.0 | 0/0/0 | 1/1/1 | 1 | 100.0 |
| 2026-11-19 18:09 KST (09:09 UTC) | examples (1 files) | 1 | 1 | 0 | 31.7 / 68.3 / 0.0 | 0/0/0 | 0/0/0 | 0 | 0.0 |
| 2026-11-19 18:33 KST (09:33 UTC) | examples (14 files) | 132 | 163 | 0 | 7.0 / 16.9 / 76.1 | 2/1/0 | 13/8/4 | 12 | 4.9 |
| 2026-11-25 04:47 KST (19:47 UTC) | sf_2026-11-25_0448KST_3205_hik, sf_2026-11-25_0457KST_3205_hik | 1316 | 1369 | 1114 | 34.6 / 48.8 / 16.6 | 49/45/42 | 587/520/439 | 550 | 38.0 |
| 2026-11-25 12:46 KST (03:46 UTC) | sf_2026-11-25_1246KST_6140_merged | 679 | 681 | 586 | 26.9 / 24.5 / 48.5 | 29/22/9 | 283/233/152 | 262 | 34.2 |
| 2026-11-25 22:41 KST (13:41 UTC) | sf_2026-11-25_2242KST_3205_hl5ntr | 760 | 819 | 599 | 22.2 / 39.8 / 38.0 | 0/0/0 | 217/180/152 | 199 | 22.0 |
| 2026-11-26 05:00 KST (20:00 UTC) | sf_2026-11-26_0500KST_3205_hl5ntr | 379 | 781 | 221 | 41.6 / 32.0 / 26.3 | 5/4/3 | 221/192/152 | 202 | 24.6 |
| 2026-11-26 06:42 KST (21:42 UTC) | sf_2026-11-26_0642KST_merged | 518 | 755 | 387 | 17.4 / 18.6 / 64.0 | 5/3/2 | 140/108/80 | 120 | 14.3 |
| 2026-11-26 10:08 KST (01:08 UTC) | sf_2026-11-26_1008KST_merged | 760 | 767 | 610 | 0.3 / 0.9 / 98.8 | 1/0/0 | 2/0/0 | 0 | 0.0 |
| 2026-11-27 15:16 KST (06:16 UTC) | examples (1 files) | 24 | 24 | 0 | 22.7 / 77.3 / 0.0 | 0/0/0 | 10/6/4 | 7 | 25.0 |
| 2026-11-27 18:44 KST (09:44 UTC) | examples (1 files) | 3 | 152 | 0 | 40.6 / 59.4 / 0.0 | 0/0/0 | 2/1/1 | 1 | 0.7 |
| 2026-11-27 20:57 KST (11:57 UTC) | examples (13 files) | 229 | 1321 | 0 | 4.4 / 14.8 / 80.8 | 2/2/1 | 15/12/5 | 13 | 0.9 |
| 2026-11-27 22:19 KST (13:19 UTC) | examples (2 files) | 24 | 1078 | 0 | 54.1 / 40.5 / 5.4 | 1/1/0 | 20/14/10 | 18 | 1.3 |
| 2026-11-28 05:33 KST (20:33 UTC) | examples (2 files) | 1 | 1 | 0 | 0.0 / 100.0 / 0.0 | 0/0/0 | 0/0/0 | 0 | 0.0 |
| 2026-11-28 06:26 KST (21:26 UTC) | examples (3 files) | 68 | 144 | 0 | 40.1 / 54.4 / 5.5 | 0/0/0 | 44/33/21 | 35 | 22.9 |
| 2026-11-28 07:26 KST (22:26 UTC) | examples (3 files) | 54 | 145 | 0 | 80.7 / 11.2 / 8.1 | 0/0/0 | 50/47/44 | 48 | 32.4 |
| 2026-11-28 08:44 KST (23:44 UTC) | examples (9 files) | 1219 | 2297 | 0 | 26.1 / 38.4 / 35.5 | 17/8/4 | 450/374/289 | 408 | 16.3 |
| 2026-11-28 21:27 KST (12:27 UTC) | examples (7 files) | 118 | 293 | 0 | 38.9 / 48.3 / 12.8 | 2/2/1 | 73/55/34 | 69 | 18.8 |
| 2026-11-28 21:59 KST (12:59 UTC) | examples (3 files) | 61 | 635 | 0 | 1.1 / 5.3 / 93.6 | 0/0/0 | 1/0/0 | 1 | 0.0 |

### Tiers, pooled and by source category

| Set | Complete groups | Tier | K=3 | K=5 | K=8 |
|---|---:|---|---|---|---|
| All sources (pooled) | 7212 | GSC+HQ | 118 (1.6% of groups; 0.9% of span) | 89 (1.2% of groups; 0.7% of span) | 62 (0.9% of groups; 0.5% of span) |
| All sources (pooled) | 7212 | HQ-only (Track A) | 2270 (31.5% of groups; 18.3% of span) | 1880 (26.1% of groups; 15.2% of span) | 1453 (20.1% of groups; 11.7% of span) |
| All sources (pooled) | 7212 | Partial (≥1 of roles 1-3) | 2456 (34.0% of groups; 19.8% of span) | 2062 (28.6% of groups; 16.6% of span) | 1597 (22.1% of groups; 12.9% of span) |
| nov_dream | 4412 | GSC+HQ | 89 (2.0% of groups; 1.7% of span) | 74 (1.7% of groups; 1.4% of span) | 56 (1.3% of groups; 1.1% of span) |
| nov_dream | 4412 | HQ-only (Track A) | 1450 (32.9% of groups; 28.0% of span) | 1233 (27.9% of groups; 23.8% of span) | 975 (22.1% of groups; 18.9% of span) |
| nov_dream | 4412 | Partial (≥1 of roles 1-3) | 1571 (35.6% of groups; 30.4% of span) | 1333 (30.2% of groups; 25.8% of span) | 1060 (24.0% of groups; 20.5% of span) |
| example | 1935 | GSC+HQ | 24 (1.2% of groups; 0.4% of span) | 14 (0.7% of groups; 0.2% of span) | 6 (0.3% of groups; 0.1% of span) |
| example | 1935 | HQ-only (Track A) | 679 (35.1% of groups; 10.9% of span) | 551 (28.5% of groups; 8.8% of span) | 413 (21.3% of groups; 6.6% of span) |
| example | 1935 | Partial (≥1 of roles 1-3) | 730 (37.7% of groups; 11.7% of span) | 613 (31.7% of groups; 9.8% of span) | 467 (24.1% of groups; 7.5% of span) |
| march | 865 | GSC+HQ | 5 (0.6% of groups; 0.5% of span) | 1 (0.1% of groups; 0.1% of span) | 0 (0.0% of groups; 0.0% of span) |
| march | 865 | HQ-only (Track A) | 141 (16.3% of groups; 14.8% of span) | 96 (11.1% of groups; 10.1% of span) | 65 (7.5% of groups; 6.8% of span) |
| march | 865 | Partial (≥1 of roles 1-3) | 155 (17.9% of groups; 16.2% of span) | 116 (13.4% of groups; 12.2% of span) | 70 (8.1% of groups; 7.3% of span) |
| all_excl_hq_selected | 7185 | GSC+HQ | 117 (1.6% of groups; 0.9% of span) | 88 (1.2% of groups; 0.7% of span) | 62 (0.9% of groups; 0.5% of span) |
| all_excl_hq_selected | 7185 | HQ-only (Track A) | 2248 (31.3% of groups; 18.2% of span) | 1865 (26.0% of groups; 15.1% of span) | 1442 (20.1% of groups; 11.7% of span) |
| all_excl_hq_selected | 7185 | Partial (≥1 of roles 1-3) | 2432 (33.9% of groups; 19.7% of span) | 2043 (28.4% of groups; 16.5% of span) | 1585 (22.1% of groups; 12.8% of span) |
| Full ks[0..15] only (Nov 25-26 contrib) | 3517 | GSC+HQ | 69 (2.0%) | 59 (1.7%) | 44 (1.2%) |
| Full ks[0..15] only | 3517 | HQ-only | 1154 (32.8%) | 976 (27.8%) | 769 (21.9%) |
| Full ks[0..15] only | 3517 | Partial | 1257 (35.7%) | 1056 (30.0%) | 834 (23.7%) |
| Full ks[0..15] only | 3517 | GSC+HQ, role 1 counted by stationary (non-transient) 0xF8 | 69 | 57 | 44 |
| Full ks[0..15] only | 3517 | GSC+HQ and next group also full-keyed | 63 | 53 | 40 |

### Sensitivity variants (pooled)

| Variant | K=3 | K=5 | K=8 |
|---|---:|---:|---:|
| GSC+HQ, GSC = any SWB GSC index (INACTIVE 0x70-0x77 or AUDIO 0x68-0x6F) | 119 | 90 | 63 |
| HQ-only with the longest consecutive 0xF8 run ≥ K (instead of count) | 2053 | 1567 | 1098 |
| HQ-only and role 0 also ≥ K 0xF8 (the R0→R1→R2→R3 reference chain) | 2242 | 1866 | 1437 |
| Roles 1-3 eligible: 0 / 1 / 2 / 3 roles (HQ-only rule) | 4756 / 84 / 102 / 2270 | 5150 / 95 / 87 / 1880 | 5615 / 74 / 70 / 1453 |
| Roles 1-3 eligible: 0 / 1 / 2 / 3 roles (GSC+HQ rule) | 7066 / 14 / 14 / 118 | 7101 / 14 / 8 / 89 | 7134 / 7 / 9 / 62 |
| Share of the 27 hidden bytes in eligible roles, HQ-only rule | 32.8% | 27.3% | 21.1% |
| Share of the 27 hidden bytes in eligible roles, GSC+HQ rule | 1.8% | 1.4% | 1.0% |

### Mode bytes, pooled (432720 frames)

| Family | Mode bytes | Frames % |
|---|---|---:|
| HQ_F8 | F8 | 21.9 |
| HQ_F9 | F9 | 0.4 |
| HQ_FA | FA | 0.2 |
| HQ_FB | FB | 0.0 |
| TCX20 | FC-FF | 33.3 |
| GSC_INA_BWE | 74-77 | 12.8 |
| GSC_INA_TBE | 70-73 | 0.0 |
| GSC_AUD | 68-6F | 0.1 |
| ACELP_SWB | 50-67, 98-A7 | 31.2 |
| ACELP_other | other < E8 | 0.1 |
| LRMDCT_NB_WB | E8-F7 | 0.0 |

Top mode bytes: F8 21.9%, FE 16.5%, FF 15.5%, 76 8.9%, 53 5.3%, 58 4.4%, 51 3.9%, 59 3.8%, 52 3.5%, 50 3.3%, 74 1.9%, 5A 1.9%, 77 1.5%, 60 1.2%, 5B 1.0%, 61 1.0%

### Decoder cross-check (role-0 frames of 3517 full-keyed groups, 52755 frames)

| Mode family | Decoder core | coder_type | bwidth | hq_core_type | Frames |
|---|---|---|---:|---|---:|
| TCX20 | TCX20 | - | 2 | - | 16609 |
| HQ_F8 | HQ | - | 2 | 1 | 12244 |
| ACELP_SWB | ACELP | GENERIC | 2 | - | 9085 |
| ACELP_SWB | ACELP | VOICED | 2 | - | 6598 |
| GSC_INA_BWE | ACELP | INACTIVE | 2 | - | 6067 |
| ACELP_SWB | ACELP | TRANSITION | 2 | - | 1828 |
| HQ_F9 | HQ | - | 2 | 1 | 195 |
| HQ_FA | HQ | - | 2 | 1 | 78 |
| ACELP_other | ACELP | INACTIVE | 1 | - | 13 |
| ACELP_other | ACELP | VOICED | 1 | - | 11 |
| ACELP_other | ACELP | GENERIC | 1 | - | 10 |
| TCX20 | ACELP | VOICED | 2 | - | 9 |
| ACELP_other | ACELP | TRANSITION | 1 | - | 3 |
| LRMDCT_NB_WB | HQ | - | 1 | 1 | 3 |
| TCX20 | ACELP | GENERIC | 2 | - | 2 |


The four roles are content-equivalent, since they are interleaved 20 ms frames. At K = 5 the share of complete groups with ≥ 5 `0xF8` frames is 27.6% for role 0 and 27.3% for each of roles 1, 2 and 3. As a result, "Partial" (28.6%) adds almost nothing over "all three roles" (26.1%). Per-role GSC+HQ counts are 104/101/98/98.

### Comparison with A1 and with the handoff's frame shares

| Family share of frames | This census, pooled (7,212 groups) | Per session with ≥ 50 groups (14), min–max | A1 ("broadcast %") | Handoff |
|---|---:|---|---:|---:|
| TCX20 | 33.3% | 0.9–54.4% | 34.7% | "≈49%" |
| HQ (`F8–FB`) | 22.5% (`F8` 21.9%) | 0.3–80.7% | 26.5% | — |
| ACELP incl. INACTIVE/GSC | 44.1% (SWB ACELP 31.2%, GSC 12.9%) | 5.5–98.8% | 35.1% (GEN 16.1 + VOI 9.1 + INA 9.9) | — |

TCX20 agrees with A1. HQ is about 4 points lower and ACELP about 9 points higher. The pool includes the speech-only Nov 26 10:08 session, at 98.8% ACELP, and the speech-heavy Nov 19, Nov 27 20:57 KST and Nov 28 21:59 KST sessions. The handoff's "TCX ≈ 49%" is true of the Nov 25 04:47 hik session (48.8%) and of March (47.3%), but not of the pool.

### How eligible groups cluster in time

Runs and segments are computed inside sessions. A missing counter breaks a *strict* run. Only a complete, non-eligible group breaks a *bridged* run. A *segment* is a cluster of HQ-only eligible groups separated by at most 100 groups (120 s), standing in for a programme segment of music.

| K = 5 | Eligible groups | Strict runs: n, median, max; singletons | Bridged runs: n, median, max | Clusters (gap ≤ 30 s / ≤ 120 s) |
|---|---:|---|---|---|
| GSC+HQ | 89 | 66, 1, 4; **54 singletons** | 66, 1, 4 | 31 / 21 |
| HQ-only | 1,880 | 562, 2, 68; 242 singletons | 474, 2, 150 | 53 / 29 |

- **HQ-music segments.** There are 29 segments, with median span 109 s, p90 448 s and maximum 809 s. **14 contain ≥ 1 GSC+HQ group, 5 contain a keyed GSC+HQ group and 9 contain a keyed HQ-only group.** K = 3 gives the same 14/5/9. K = 8 gives 10/3/9 of 28 segments.
- **Where GSC+HQ groups fall.** They are onset, offset or pause groups, in patterns like `76…76 | 53 | FA | F8…F8` or `F8…F8 | 62 | 76…76`. Nearly half, 43 of 89, come from **one 632 s segment** in the Nov 25 04:47 KST hik recording (Nov 24 19:54 UTC). Its music repeatedly drops to INACTIVE between phrases.
- **Effect of one group on its neighbours.** Each group has its own 27 unknown bytes, and the key sweep (C) found no structure linking groups. A recovered GSC+HQ group therefore gives no help with the HQ-only groups around it. With the demonstrated pipeline alone, a programme segment yields at most a few isolated 1.2 s windows of full audio.
- **HQ-only eligibility within music.** It flickers. Bridged runs have median 2 groups, because the encoder alternates HQ and TCX20 frames within music. Covering a whole segment would need HQ-only and TCX20 recovery (Track A plus Track C) together.

`census.json` holds the run histograms (`clustering`) and every segment with its GSC+HQ counters (`segments`). `gsc_hq_K5_groups.csv` lists all 89 K = 5 GSC+HQ groups with benchmark split, full-ks flag, next-group-keyed flag, `nF8` and `nGSC` for roles 1–3, and source files.

## What this means for the next step

1. **As demonstrated, the pipeline is a rare-event tool, not a receiver.** Even if every claim holds, it reaches about 1–2% of groups and about 0.7% of recorded wall-clock time. Most of those are isolated onset or offset groups. Its practical value is producing full 43-byte keystream samples for Track B and validating codec-domain gates. It does not change what a listener hears.
2. **An independent replication has a ready target list.** There are **57 keyed GSC+HQ groups in the dev captures** (`gsc_hq_K5_groups.csv`, `benchmark_split = dev`, `full_ks = 1`); 50 of them also have a keyed next group for the cross-group gate. Before any run, the success criterion and a negative control should be frozen, for example running the same gates on wrong-group or role-shuffled frames. This tests whether 43752489 generalises. Only 2 keyed GSC+HQ groups lie in the TEST captures, and one of them is 43752489.
3. **The large blocks are HQ-only (26% of groups) and TCX20 (33% of frames).** Track A would multiply the reach by about 20, and it is unproven. Role 1 is the cheapest Track A target, since `p0..p12` are text-revealed and only `p15..p30` are unknown. Role 1 has ≥ 5 `0xF8` frames in 27.3% of complete groups, and in 1,019 of 3,517 keyed groups.

## Limitations

- Counts are of `0xF8` mode bytes. For roles 2–3, "stationary" cannot be checked without hidden bytes. The roles 0–1 measurement (0.3% transient) suggests the difference is negligible.
- The tiers are *necessary* conditions taken from the handoff's own description. They say nothing about whether the pipeline succeeds on an eligible group. The demonstrated success rate is 1 of 1 claimed. The census also ignores how many candidates each stage leaves, which the handoff reports for 43752489 only.
- Archive coverage is uneven. The examples are short windows, often with many reception gaps, so their "% of span" is low (8.8% HQ-only at K = 5) mostly because of reception rather than content. "% of groups" is the better content estimate.
- Programme content dominates the numbers. Among the 14 sessions with ≥ 50 groups, HQ shares run from 0.3% to 81% and HQ-only (K = 5) eligibility from 0% to 87%, so another day's schedule could move the pooled percentages substantially. The 20 sessions cover only about 4.1 h of counter span.
- Times are estimated from the counter clock, to ±5 min.

## Receipts

Outputs: `summary.json` (headline numbers), `census.json` (all numbers above), `groups.csv` (7,212 rows), `gsc_hq_K5_groups.csv` (89 rows), `decoder_check.json`, `tables.md`, `run.log`, `decoder_check.log`.

| Script / reference | SHA-256 |
|---|---|
| `work/handoff-check/census/sources.py` | `35a4c12e5816b7e2e3da3e4ca742dcf580ed9836c9b9f14628431bab1baee0d5` |
| `work/handoff-check/census/census.py` | `ec971688fc7ea656ff2ba2ea4e26c122f3cc1535df061bc7bfe79058947b6a01` |
| `work/handoff-check/census/decoder_check.py` | `49cae64319632954b6ab5da099e6beda755a1ed0d57e97a653cfe73065d1396e` |
| `work/handoff-check/census/tables.py` | `7b5326b22c9a57c802bd53b48eae71fdffba7b6a2821386d981d1ed12753a1cd` |
| `contrib/kcbsdrm/scripts/pair_analyze.py` | `e5fcefdd72f71bad4e3e17300ca35f564dbc4ae0de4221045dca1620bd7dcb1e` |
| `scripts/evs_candidates.py` | `1a9d83e747a531c13a23121de23aa5a524ecdcf20e447f42bad574b32a0c6e1d` |
| `work/evs_candidate/evs_candidate_decoder` | `085cae3062658f97409829ae0384b322e8747f3c2f482b14fd7a28683b2a7a6e` |
| `work/ref/evs/src/c-code/lib_dec/decision_matrix_dec.c` | `cc92e862709067f12898d36ca81d06287a16611ce852dceeb86b456d5a5f2c2e` |
| `work/ref/evs/src/c-code/lib_dec/hq_lr_dec.c` | `1bd289bf0d8cc9143207c4de04fb2561ce848a3c9661306b18371dc4d8f1bd35` |
| `work/ref/evs/src/c-code/lib_com/rom_com.c` | `fa30b288027e5172242c1fff5a743383bcdb544e4571ef3815352db54a0b27e5` |

| Key archive (full ks[0..15] = all `crc_supported`) | SHA-256 |
|---|---|
| `contrib/kcbsdrm/keys/keys_2026-11-25.npz` | `4f09ba2ddf55c9b03a39a5f634bcbbf2d415fcf257e2fcb350724fad38afece8` |
| `contrib/kcbsdrm/keys/keys_2026-11-25_1246KST_merged.npz` | `719f10b1570a56b4b32f588adade78e0be32d204e17eeea6ecec0e7f29d6cbe6` |
| `contrib/kcbsdrm/keys/keys_2026-11-25_2242KST_3205_hl5ntr.npz` | `3e17c8488351081f0d3e456d8050047e6da2f0d4c32fa729cde5febce02f9f3e` |
| `contrib/kcbsdrm/keys/keys_2026-11-26_0500KST_3205_hl5ntr.npz` | `f1d9407e5865696ccd1cc31b6259d6021ab42026e2bf32ed5ebc416018e59da8` |
| `contrib/kcbsdrm/keys/keys_2026-11-26_0642KST_merged.npz` | `1b137eefcedd87fc3ce21abfaf985db8c291a0d7cafd6e9bf97cf19a9af59052` |
| `contrib/kcbsdrm/keys/keys_2026-11-26_1008KST_merged.npz` | `1720a49b23a09e5e9617899fbc569859fd78cdf48a087702f8acad7a3b86c440` |

### Inputs contributing at least one complete group

| File | Category | Complete groups | Counters | SHA-256 |
|---|---|---:|---|---|
| `contrib/kcbsdrm/reference/sf_2026-11-25_0448KST_3205_hik.bin` | nov_dream | 472 | 43679422–43679904 | `5d1630fdeb585b343f1d7e6a7134741f39deef3f96ebc714777c348390740be0` |
| `contrib/kcbsdrm/reference/sf_2026-11-25_0457KST_3205_hik.bin` | nov_dream | 844 | 43679908–43680790 | `c0ff7cfb023c45e065ec3745d90a3accac35aa873f1fa5244906409da36a811e` |
| `contrib/kcbsdrm/reference/sf_2026-11-25_1246KST_6140_merged.bin` | nov_dream | 679 | 43703353–43704033 | `d25689296e129309890bd6e19518a30a5b3d25599d903c0470d9a38862ebd321` |
| `contrib/kcbsdrm/reference/sf_2026-11-25_2242KST_3205_hl5ntr.bin` | nov_dream | 760 | 43733132–43733950 | `983cee212789269f9634328d10bd91e2ebe51ae7a27904ce74f4552b75cb0682` |
| `contrib/kcbsdrm/reference/sf_2026-11-26_0500KST_3205_hl5ntr.bin` | nov_dream | 379 | 43752039–43752819 | `4eaa8c8e2119dd817cad676273f5b5c2eb1a66067c4447b550c85f6a248ca6a0` |
| `contrib/kcbsdrm/reference/sf_2026-11-26_0642KST_merged.bin` | nov_dream | 518 | 43757146–43757900 | `c037c2723e887808cb2167bff876b44869035c47d939123d221858a6acc9cc7a` |
| `contrib/kcbsdrm/reference/sf_2026-11-26_1008KST_merged.bin` | nov_dream | 760 | 43767451–43768217 | `203db4bc7a892b499f9dc3f45840b0a62174a900fa42d4aeded6307667871e56` |
| `contrib/kcbsdrm/reference/sf_signon_3205_2026-03-16.bin` | march_dream | 702 | 25463983–25464737 | `dc57ba0d81412281a3bebde4b6efa768dac6515f39730d0fa760c704938730cb` |
| `dumps/hl5ntr.ddns.net_2026-03-16T19_49_43Z_3205.000__c000.msc.bin` | march_msc | 69 | 25463783–25463852 | `e3b85c6538c9aaf9084edf3730ed2164e48bfc3f4634db944f693050ae1ce5a9` |
| `dumps/hl5ntr.ddns.net_2026-03-16T19_51_14Z_3205.000__c000.msc.bin` | march_msc | 88 | 25463859–25463947 | `425c1366475179195a193a28b8b3bde0eb2cdf43544344000274ff42e96712f5` |
| `dumps/hl5ntr.ddns.net_2026-03-16T19_53_42Z_3205.000__c000.msc.bin` | march_msc | 240 | 25463983–25464229 | `f25a3e9fbfb88bde3e80748638236982f8911ea6e1e27075dc263a8aacc0505b` |
| `dumps/hl5ntr.ddns.net_2026-03-16T19_53_42Z_3205.000__c001.msc.bin` | march_msc | 241 | 25464207–25464454 | `241d63a6fa5b3b62b6eb6aaafc4b242d12f4db12f089861e74199161da9c778d` |
| `dumps/hl5ntr.ddns.net_2026-03-16T19_53_42Z_3205.000__c002.msc.bin` | march_msc | 215 | 25464432–25464679 | `1abe947ad2a5d3db5b0b5cb6015edb0129ce176a9af0c0e78d3aeab8a85d799a` |
| `dumps/hl5ntr.ddns.net_2026-03-16T19_53_42Z_3205.000__c003.msc.bin` | march_msc | 80 | 25464657–25464737 | `73add720cfd7d1644a3cfa5d53d0abd208f87a4c5954916049b3ec0e4b34d465` |
| `examples/nov15/validation/field-check-43005013/data_units.npz` | example_npz | 1 | 43005013–43005013 | `67c05409a942b0b38a67747217c8a2acdec36c727a580f881cd08123ce9ba857` |
| `examples/nov27/jl1edu-3205-43897717.msc.bin` | example_msc | 1 | 43897717–43897717 | `bd12e292ca9d2cd1a36206faae2388339b69ffc76d59502743ff65146f1a3e7e` |
| `examples/nov27/receiver/packets.npz` | example_npz | 24 | 43854886–43854909 | `85986684749e84fb33434cccb39c9a994ddeb091ed01f20d62adfb2edc4f35ed` |
| `examples/nov27/validation/acelp-class-history/edogawa-data-units.npz` | example_npz | 52 | 43903388–43903532 | `7381e771cc4cb5e85c44c5c26a4075268b198ac143c5c808f923bb454d44b9af` |
| `examples/nov27/validation/frame-order/nov19-data-units.npz` | example_npz | 42 | 43288755–43288800 | `ea6fbedb2a0873f7eb877f92fa570aceeef7518d356d1908f9fb5593d13436b2` |
| `examples/nov27/validation/frame-order/nov19-msc.bin` | example_msc | 42 | 43288755–43288800 | `1560397536e007f73d7c5f3a54d2502d16157e0f894daaf481975b76f7505ae3` |
| `examples/nov27/validation/jl1edu-43897717/packets.npz` | example_npz | 1 | 43897717–43897717 | `3f5afece3781e2d7c32af5a61beca2f7824bca956eb4fcdd5012474c4598881f` |
| `examples/nov27/validation/late-payload/edogawa-data-units.npz` | example_npz | 81 | 43907255–43907397 | `15a3da86a9feca1fb6465cbeb7de442575363da7ef433c80e459cd77c148f8fb` |
| `examples/nov27/validation/rf-iterations/3205-added-data-units.npz` | example_npz | 2 | 43903493–43903524 | `8b0ba6380dc4365a9d84f24e7e6af4d7e1877fe6ae531e4ed286f5e5212761c6` |
| `examples/nov27/validation/swb-gsc/edogawa-data-units.npz` | example_npz | 85 | 43908156–43908302 | `99461ed346d48900aed781d6af9eb6ebac891af1a0302a85aecdfcf9a81ff7ac` |
| `examples/nov27/validation/swb-gsc/nov19/data_units.npz` | example_npz | 39 | 43288822–43288863 | `047767620d47bba9bc8450de279831f4b19fbe930b3c938cfc025af02c031205` |
| `examples/nov27/validation/tbe-tail-43900403/data_units.npz` | example_npz | 1 | 43900403–43900403 | `d7ee115d1eb719ed5bd484cfb4ac8b6de11e8f6fd2a2795c73fef70d03c54a68` |
| `examples/nov28/airspy-150-gap/blanked-msc.bin` | example_msc | 17 | 43288713–43288735 | `67040e48cf5998419179cce3f969a00b5e1111d04df58b3d4a95f8c6b9be713f` |
| `examples/nov28/airspy-150-gap/full-msc.bin` | example_msc | 20 | 43288713–43288735 | `e6f236a61a15cefa4930cf4ec1df51598f396c5682f82ba42250a049ce1b96fc` |
| `examples/nov28/airspy-150-gap/isolated-msc.bin` | example_msc | 1 | 43288730–43288730 | `b14cdf41ba056f0703a591010d6bbda77467493c66c997fabc420d87eef41073` |
| `examples/nov28/airspy-150-gap/target-43288730.msc.bin` | example_msc | 1 | 43288730–43288730 | `8de850b8fbfb251d7f7dab938f9f8ad30eeb55b4d6828ebd35544cadb36f220e` |
| `examples/nov28/airspy-150-gap/target-data-units.npz` | example_npz | 1 | 43288730–43288730 | `3d3e3252316941797b256dbd8f5bda8db1d1b3a7f6bd0eb7c7aeedef77732d77` |
| `examples/nov28/airspy-150-gap/target-packets.npz` | example_npz | 1 | 43288730–43288730 | `93d1b638d80079789830fb1e439261f2c3c81e6f9d6b8c2c05a7d390959a4b3f` |
| `examples/nov28/bit-evidence/43877110-data-units.npz` | example_npz | 1 | 43877110–43877110 | `792c12171b8987aeb86b209051527a1da2b55de2594882959012656b93d05f20` |
| `examples/nov28/bit-evidence/tail-msc.bin` | example_msc | 3 | 43288873–43288875 | `df3552c616b7ef22b538c6bd807ee0754b4be6eb0dd2b80c69bc9a3b76c9405d` |
| `examples/nov28/clear-evs-controls/iq-mlc4/mlc1-msc.bin` | example_msc | 6 | 43873081–43873117 | `67200f39f7a03e580c311910b29124ed4cccb19e6e90ef0af34cd8c9d4a6c2ed` |
| `examples/nov28/clear-evs-controls/iq-mlc4/mlc4-msc.bin` | example_msc | 8 | 43873081–43873117 | `e3d44c7da7d4c8e4001933aeb613e7aee3b6a98d70cadb311b221a56e064664f` |
| `examples/nov28/clear-evs-controls/iq/native.msc.bin` | example_msc | 22 | 43872973–43873066 | `000ed3e7333cf04b9b5ea733d8acf25fa567486e3e45a19d9ba70a64edf7cbc6` |
| `examples/nov28/clear-evs-controls/transport-mlc4/edogawa-mlc4-msc.bin` | example_msc | 18 | 43945659–43945713 | `08ff30e342446c25dd7b47d6009fb0ede1f6424df3888353b30aee2d393a1746` |
| `examples/nov28/dual-iq-1228/edogawa-packets.npz` | example_npz | 52 | 43945431–43945521 | `99c6a15310c00a1beaeb535ca05843ace641045627c45ea2a32511257134cf16` |
| `examples/nov28/group-boundary/dual-3205.npz` | example_npz | 113 | 43908156–43908303 | `7824c1146312aef97628da57d97e947036ce3b5312691c5376bbcff7e223293f` |
| `examples/nov28/group-boundary/dual-6140.npz` | example_npz | 85 | 43908156–43908302 | `05a4cc876e3f20c89d01e80eaa3fd3e4fb027f3d5ff920db34e1a9c6d008a90c` |
| `examples/nov28/group-boundary/reciprocal/3205.msc.bin` | example_msc | 3 | 43908167–43908181 | `1834a7db3a70b00616764ea993930fb19b88d579f2438a4afe15f3b564c858af` |
| `examples/nov28/group-boundary/reciprocal/6140.msc.bin` | example_msc | 1 | 43908168–43908168 | `e3fb11c3707bbcde2fee02fee7c7e33222c155a2ccf55d1e0318f782ab84d12b` |
| `examples/nov28/gsc-fields/data_units.npz` | example_npz | 32 | 43909460–43909551 | `4f95576e0ca67a0283b9cd7b0cf0b22a2595912cf0efea1531e222154e6e91b2` |
| `examples/nov28/hq-neighbors/airspy-gap/rf/msc.bin` | example_msc | 12 | 43288806–43288818 | `3dc5e9fb060ef145f211edd350752892eaa61d0f67b5ec15dce886a8858b0cd7` |
| `examples/nov28/hq-neighbors/airspy-gap/transport/data_units.npz` | example_npz | 12 | 43288806–43288818 | `50df803b43381dc89ef3291f19c810448d5885b62354c0b075513e4f3987059d` |
| `examples/nov28/hq-neighbors/eligible-data-units.npz` | example_npz | 29 | 43287515–43903482 | `cc822d722becfe618d964bcfc16cbae04576834f49d9fb7d409411dd90cba716` |
| `examples/nov28/iq-holdout/data_units.npz` | example_npz | 16 | 43288733–43288748 | `d2277e56146fbfac045790c95ff3d43481e686ff32f169b0312f19911902db03` |
| `examples/nov28/member-3205-20min/data_units.npz` | example_npz | 1 | 43907925–43907925 | `0fa947ffb7a15994c7923b8f7532d7d81429a4d9111900ba3d111977521e1311` |
| `examples/nov28/member-3205-20min/member-dus.npz` | example_npz | 1102 | 43907925–43909062 | `5be01db5e77f42b5b6ddd05fec8d0dee146f48356cdc7d89dd98edc8a04bae5f` |
| `examples/nov28/packet-bit-repair/field/native.msc.bin` | example_msc | 10 | 43873129–43873162 | `e05839ecfa06b44cd7cf5d8ecc293a54e079e76f3a3dcc05677fcae5b68b9b9b` |
| `examples/nov28/packet-bit-repair/peer-2126/primary.msc.bin` | example_msc | 11 | 43900392–43900487 | `b1c5bcb0d4c8bbf22841e75c1dea491a93f7ead03a402d04c82698a84ec9b9f9` |
| `examples/nov28/packet-bit-repair/peer-2126/witness.msc.bin` | example_msc | 64 | 43900344–43900486 | `c36d4f0763a02d87b28d4afb033140fae970666bcc73c8dfb50df1e1a107e7fc` |
| `examples/nov28/same-6140-1232/edogawa-msc.bin` | example_msc | 17 | 43945659–43945713 | `ffd62e982e8dbd4d415d0c1d51a81b10bb380244bc2fcab8248ce48a5ec86172` |
| `examples/nov28/same-6140-1232/edogawa-packets.npz` | example_npz | 17 | 43945659–43945713 | `8eb521c769f27344fb0b5b813de2d298e1b53ef03588a41540602daf775ff9be` |
| `examples/nov28/same-6140-1232/yokohama-msc.bin` | example_msc | 65 | 43945652–43945723 | `267261e04afc6f48ef05a547f7784feb4cc9cf39401bf518697992153bdb0c64` |
| `examples/nov28/same-6140-1232/yokohama-packets.npz` | example_npz | 65 | 43945652–43945723 | `ee0eb383de5fcf07121583752894e6226dba58dd5340bd37de983827fa7c39fd` |
| `examples/nov28/swb-transition/data_units.npz` | example_npz | 35 | 43872771–43872865 | `b92941d6409183de05cc71f5662955ef285326846ecb82eb960897ce7f0cb902` |
| `examples/nov28/swb-transition/msc.bin` | example_msc | 35 | 43872771–43872865 | `438da08f6b12251be405ef42dd8fb5c220106ae51d31ca41cccc84f0edd6e10d` |
| `examples/nov28/yokohama-1300/results/later/data_units.npz` | example_npz | 1 | 43947653–43947653 | `081bcd751de458dd5ecdefaa25f0d2893338c2d6953408e0890b2ab6f852b4b7` |
| `examples/nov28/yokohama-1300/results/peer/data_units.npz` | example_npz | 60 | 43947019–43947115 | `3f0707baf334c48a27bc5c8d68537647aa36f0c15bcdd15b9d2bd7dc1dc1a7f0` |
| `examples/nov28/yokohama-1300/results/peer/packets.npz` | example_npz | 60 | 43947019–43947115 | `425139fcbf46a0f79f3bfba8c4419492eddd4fe8d762d521adbbf2722c13348f` |
| `examples/receiver-control/agreed-bytes/field/linear4-msc.bin` | example_msc | 42 | 43872588–43872684 | `0eb2a63c7f0fc6482970c8aa3e3c3e140738a13308a9c645eb685b0b2379a87c` |
| `examples/receiver-control/agreed-bytes/field/wiener1-msc.bin` | example_msc | 42 | 43872587–43872680 | `24da9cfc61dfc4d593ba8f62d036bda3bc419de15f98c7397622a58426344e7b` |
| `examples/receiver-control/agreed-bytes/field/wiener4-msc.bin` | example_msc | 42 | 43872587–43872680 | `32f3963767428a2c65b86b0f130c97f154a1bbfbd4d5e94135f38288b614e6cf` |
| `examples/receiver-control/direct-octet/field/native.msc.bin` | example_msc | 25 | 43872873–43872962 | `6cdc6f61239c3bfbad2a0e16da314ab89f8bacc017fc89f74fbb3d599358a879` |
| `examples/receiver-control/disagreement/dev/edogawa-linear4-msc.bin` | example_msc | 20 | 43945659–43945712 | `0de1ec4f3718ae0898f4ca4e1c8def67c623c16376c8e3854f6f92b5e1b5ebeb` |
| `examples/receiver-control/known-field-checks/field-1158/receiver/msc.bin` | example_msc | 60 | 43871935–43872031 | `30aceedffc695ebb9d1bcd236d9280ac333aea132a291c1a1f380c077bf24614` |
| `examples/receiver-control/on-air/native.msc.bin` | example_msc | 7 | 43873173–43873200 | `5baede8e3dd42873fbf9ebe53fc16dce90a17f512947c1591f6dbf7de3f40af2` |
| `examples/receiver-control/phase-anchors/field/native.msc.bin` | example_msc | 10 | 43873223–43873255 | `4cb47a60c4374f8da611917f031ca5958e278957920b59f4f8a2d615feb46c2b` |
| `examples/receiver-control/sign-iq/field/odd-msc.bin` | example_msc | 17 | 43288735–43288751 | `623bde0dcfaac7e1e409894e6d60f9947046fcfc22f7d2ddcd33526a7a1977db` |

Scanned with no complete group (23): `examples/jun16/transport/june-3205.msc.bin`, `examples/jun16/transport/june-6140.msc.bin`, `examples/nov27/jl1edu-43897469-p0-msc.bin`, `examples/nov27/receiver/keys.npz`, `examples/nov28/dual-diversity-field/result/joint/msc.bin`, `examples/nov28/dual-diversity-field/result/observations/edogawa/msc.bin`, `examples/nov28/dual-diversity-field/result/observations/yokohama/msc.bin`, `examples/nov28/dual-iq-1228/yokohama-packets.npz`, `examples/nov28/edogawa-audio-branch/results/edogawa/msc.bin`, `examples/nov28/edogawa-audio-branch/results/edogawa/transport/data_units.npz`, `examples/nov28/edogawa-audio-branch/results/edogawa/transport/packets.npz`, `examples/nov28/edogawa-audio-branch/results/yokohama/msc.bin`, `examples/nov28/edogawa-audio-branch/results/yokohama/transport/packets.npz`, `examples/nov28/group-boundary/four-bits/3205-phase0.msc.bin`, `examples/nov28/group-boundary/four-bits/6140-phase0.msc.bin`, `examples/nov28/group-boundary/msc.bin`, `examples/nov28/member-3205-20min/extra-dus.npz`, `examples/nov28/member-3205-20min/partial-packets.npz`, `examples/nov28/same-6140-1232/diversity/fusion/original-witnesses.msc.bin`, `examples/nov28/same-6140-1232/diversity/fusion/recovered.msc.bin`, `examples/nov28/yokohama-1300/results/primary/msc.bin`, `examples/nov28/yokohama-1300/results/primary/transport/data_units.npz`, `examples/nov28/yokohama-1300/results/primary/transport/packets.npz`
