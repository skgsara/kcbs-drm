# Per-group text-tail keys · frozen protocol (2026-12-02)

This freezes a method that recovers `ks[0..15]` for one group from that group's own three text
tails, its role-0 words and, optionally, its neighbours' solutions. It needs no carousel
repetition, no bulletin template and no text from the recording being solved. Written before any
run on the sealed TEST captures.

## Method (frozen)

- Code: [`scripts/group_text_keys.py`](../../../scripts/group_text_keys.py) (`solve_and_audit`,
  defaults) and [`scripts/group_key_audit.py`](../../../scripts/group_key_audit.py). The file hashes
  are recorded in the commit that adds this protocol.
- Character model: [`models/kcbs-text-keys-v1.npz`](../../../models/kcbs-text-keys-v1.npz),
  SHA-256 `a8bce147e6e51d7f3a2000868b2d01f0604cea92efeb19e109d4f4f1d28f8321`. Trained on
  - 30.8 MB of general Korean: the public konlpy `kolaw` and `kobill` corpora and the first 16 MB of
    the 2026-12-01 Korean Wikipedia `pages-articles1` dump, cleaned of markup (SHA-256
    `554f1b94…92c95d`, weight 1);
  - decoded tails of the two DEV captures only: 2026-11-25 04:48 KST hik (`3b3fe94a…`, weight 150)
    and 2026-11-25 12:46 KST merged (`7ce35b99…`, weight 300).
  No TEST, transfer (March) or November 27 text was read.
- Solver: beam 192 per 16-bit column, exact cycle over the eight columns for the 32 best first-column
  keys, two passes (the second uses the solved neighbours' adjacent units), five alternatives.
- Acceptance (frozen on DEV): the first of the best key and its alternatives whose fifteen role-0
  words raise no `bfi`/`BER_detect` flag in the traced stock decoder, and a Viterbi margin of at
  least **5.0** nats over columns 0–5 (key bytes 0–11). The idle message is accepted on its exact
  match and CRC.

## DEV results that set the threshold

Each DEV capture was solved with a model trained on general Korean plus the *other* DEV capture.

| DEV capture | complete groups | labelled | exact `ks[0..10]` (best, before audit) | accepted (labelled) | disagreements with label among accepted |
|---|---:|---:|---:|---:|---:|
| 2026-11-25 04:48 | 1,319 | 1,114 | 98.0% | 94.3% | 8 |
| 2026-11-25 12:46 | 679 | 586 | 99.0% | 96.8% | 2 |

All ten disagreements are label errors. In each, the label key decodes the tails to broken Hangul
while the solver key reads as fluent Korean (for example `종들에 비하여 / 단백질,칼시움, / 칼리움이 비교적`
against `높들에일비퀠여 / 쯿백질읰칼잤움, / 띫리움( 물교적`), and in eight of the ten the label key's own
role-0 words raise 1–7 decoder flags while the solver key raises none. Repeated carousel copies
carry the same label error, which is the failure mode `recover_carousel_keys.py` documents.

## TEST evaluation (to run once)

Captures: 2026-11-25 22:42 KST hl5ntr, 2026-11-26 05:00 KST hl5ntr, 2026-11-26 06:42 KST merged and
2026-11-26 10:08 KST merged (Martyn's `sf_*.bin`, complete CRC-good groups).

Report per capture:
1. complete groups and the fraction accepted;
2. against the contributed `verified` labels: accepted groups whose `ks[0..10]` agrees, and
   disagreements;
3. each disagreement adjudicated by role-0 decoder flags of both keys and by printing both
   decoded tails. A disagreement where the label key is flag-free and its text reads as Korean is
   counted as a solver error.

Success: at most one adjudicated solver error per 300 accepted groups, and acceptance above the
30–55% live coverage the roadmap records for the strict carousel gates.
