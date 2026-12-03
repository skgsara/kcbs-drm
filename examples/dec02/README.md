# December 2–3: per-group text-tail keys and exact role-0 audio from one IQ

**From one IQ recording, the receiver now recovers `ks[0..15]` for about 94% of complete groups
and decodes the exact role-0 EVS words.** Speech scores **0.411 / 0.411 eSTOI** on the two
primary November 28 passages, against **0.306 / 0.269** for the shipped estimator in the same
harness. Music does not improve: role-0 words alone measure 14.28 dB on the November 27 passage,
past A1's 75% erasure point and worse than the stable-music estimator's 8.92 dB. The 27 hidden key
bytes per group (`ks[16..42]`) are still unrecovered, and the speech target of 0.60 is still open.

## 1. Per-group key solver ([group-text-keys](group-text-keys/))

[`scripts/group_text_keys.py`](../../scripts/group_text_keys.py) solves one group from its own three
text tails. The tails share `ks[0..15]`, so the three plaintexts must all read as valid KCBS text
records under one key. The solver uses:
- a character model trained on general Korean plus the two DEV captures ([`models/kcbs-text-keys-v1.npz`](../../models/kcbs-text-keys-v1.npz));
- an exact eight-column cycle over 16-bit key columns;
- a second pass that conditions on the neighbouring groups' solutions.

A key is accepted when the stock decoder raises no flag on the group's fifteen role-0 words and the
Viterbi margin over key bytes 0–11 is at least 5 nats. No carousel repeat, bulletin template or
text from the recording being solved is used. The method was frozen in
[protocol.md](group-text-keys/protocol.md) (commit `404e485`) before its one sealed TEST run.

| TEST capture | complete groups | accepted | agree with label | disagree (all label errors on adjudication) |
|---|---:|---:|---:|---:|
| 2026-11-25 22:42 | 761 | 729 (95.8%) | 596 | 1 |
| 2026-11-26 05:00 | 384 | 363 (94.5%) | 220 | 0 |
| 2026-11-26 06:42 | 518 | 497 (95.9%) | 384 | 1 |
| 2026-11-26 10:08 | 760 | 683 (89.9%) | 572 | 8 |
| **total** | **2,423** | **2,272 (93.8%)** | **1,772** | **10** |

**Adjudication:** in all ten disagreements the label key decodes the tails to broken Hangul, while
the solver key reads as fluent Korean. Example: `아름다우며 잘 / 변형되지 않고` against
`곘름다우며q잘 / 한형되지 씛고`. Under the protocol's rule that is 0 solver errors in 2,272 accepted
groups. The strict carousel gates reach 30–55% coverage live.

**Independent check on November 27:** on both 06:17 UTC IQ files, all **285 of 285** exact role-0
words the keyed listener emitted match the published programme stream octet for octet. That
stream's keys came from the published masks, not from this solver.
([scores-keyed.json](keyed-music/scores-keyed.json)).

[`run_test.py`](group-text-keys/run_test.py) and [`test-report.json`](group-text-keys/test-report.json)
hold the TEST run, with every disagreement's text printed. [`member-keys.npz`](group-text-keys/member-keys.npz)
holds the solved keys of the 22:48 member capture.

## 2. Keyed listening from one IQ ([`scripts/keyed_listen.py`](../../scripts/keyed_listen.py))

```sh
work/venv311/bin/python scripts/keyed_listen.py recording.wav work/keyed-out
work/venv311/bin/python scripts/keyed_listen.py --transport work/rx/transport work/keyed-out
```

The script runs four steps:
1. it runs the receiver;
2. it solves keys;
3. it writes one G.192 stream: exact role-0 words, ACELP role-1 words with j0–j4 exact and j5–j10
   copied from the preceding role-0 word (A1's best no-hidden-byte fill), and everything else erased;
4. it decodes the stream at 32 kHz with the stock decoder.

`report.json` counts each class of slot. Run it with Python 3.11 and NumPy 1.x
([handoff](../../docs/handoff-2026-12-03.md#environment)).

### Speech: November 28 6140 kHz against the 6100 kHz AM simulcast ([keyed-speech](keyed-speech/))

[`score_am.py`](keyed-speech/score_am.py) is the AM eSTOI harness. Its primary panels are 57–76 s and
95–114 s. The lag (−40…40 ms) is chosen on the secondary panels only. A 5 s shift serves as a
control.

| render | primary 57–76 / 95–114 (lag chosen on secondary) | same, fixed alignment | 5 s shift control |
|---|---:|---:|---:|
| keyed, role-1 fill (default) | **0.411 / 0.411** | 0.400 / 0.403 | 0.028 / −0.029 |
| keyed, role 1 concealed | 0.297 / 0.290 | | |
| keyed, roles 2 (r2) or 2–3 (r23) also filled from neighbours | 0.330 / 0.344 · 0.317 / 0.338 | | |
| shipped estimator (`--bundled-pitch --station-speech`) | 0.306 / 0.269 | | |

229 of 247 complete groups were keyed. Across the 297.6 s timeline, 3,435 slots carry exact role-0
words and 2,854 carry role-1 partial fills; the rest are concealed. Filling hidden roles from
neighbouring words ([fill_variants.py](keyed-speech/fill_variants.py)) is worse on every secondary
panel as well as on the primary panels, so the listener keeps concealing roles 2–3.

### Music: November 27 *My Happy Country* passage ([keyed-music](keyed-music/))

[`score_music.py`](keyed-music/score_music.py) applies A1's low-band LSD to reference slots 260–859
of the published programme stream. The erasure curve is recomputed with full decoder history:
3.516 dB at 25% and 10.488 dB at 75%.

| render (both IQ files give the same numbers) | LSD | equivalent erasure |
|---|---:|---:|
| keyed (19 of 22 groups; 120 of the passage's 150 role-0 slots exact) | 14.28 dB | >75% |
| programme's own role-0 words in the same slots (control) | 14.28 dB | >75% |
| hidden roles filled by repeating the cycle's role-0 word | 14.10 dB | >75% |
| hidden roles' masked octets filled from role 0 | 16.16 dB | >75% |
| stable-music estimator (December 1, for comparison) | 8.92 dB | 65.9% |

The music passage has no ACELP words, so role 1 gets no fill. One exact word in four, with three
concealed, is worse than the estimator. The fill variants were chosen on this passage, so they are
exploratory, and none of them helps. For music, the hidden bytes or the estimator remain the only
routes.

## 3. Keystream rechecks ([keystream-recheck](keystream-recheck/))

These screens ask whether the 27 hidden bytes can be derived from known material:
- [`fullkeys.py`](keystream-recheck/fullkeys.py) assembles the 14 November 27 groups whose 43 mask
  bytes are all measured.
- [`intra.py`](keystream-recheck/intra.py) tests whether `ks[16..42]` follows from `ks[0..15]`, the
  counter or the trailer. It tries AES and SM4 in several modes, RC4, ten hashes, SM3 and HMAC.
- [`chain.py`](keystream-recheck/chain.py) tests whether a group's trailer is ciphertext under a
  nearby group's key.

All three are null, consistent with the closed key sweep (C).
