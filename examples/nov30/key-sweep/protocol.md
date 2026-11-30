# C · Weak-construction key sweep (time box: 3 working days from 2026-11-30)

**Question.** Is the per-group keystream `ks` a weak or trivially keyed standard construction of the counter (and possibly the trailer)? If it is, the 27 hidden mask bytes follow from the counter. If not, the project treats the keystream as cryptographically sound.

**Registration status.** The corpus builder, the scorer (`match.py`) and Stage 0 (`stage0.py`) ran before this file was committed, so Stage 0 is reported as exploratory. The 2^32 seed scan and the family sweeps started minutes before this commit; their hit criterion and controls were fixed in their code before they ran. The design follows the advisor review of the first draft.

## Data

`work/key-sweep/corpus.npz` is built by `corpus.py`. Its SHA-256 is `dc96366119f4d9cf9edc5cc18d92953c172511388df6e4a596b2a175ad5934bf`.

- **Rows.** 4,406 distinct verified `ks[0..15]` with their counters.
- **Trailers.** 4,382 of the rows also carry the 96-byte trailer.
- **March screening set.** The 865 March 16 idle keys are exact labels and serve as the screening set.
- **November set.** November keys are confirm-only, because about 0.5% may be CRC-16 collisions.
- **What is read.** The sweep reads counters, keys, trailers and text tails, and never audio frames. The corpus includes keys from the benchmark TEST captures and from the transfer split. A hit would therefore end their use as held-out sets for mask methods. Any continuation of a hit into the hidden bytes is checked on November 27 development labels and DEV groups only.

## Hit criterion

**Detection.** A construction reproduces all 16 bytes exactly for ≥ 2 March groups. A chance match has probability ~2^-128 per row, so no multiple-testing correction is needed.

**Confirmation.**
- At least 98% of all March keys and at least 97% of each November capture's keys must match. Anything lower is a partial or layout-dependent hit, to be investigated.
- The construction's continuation must predict the hidden bytes. It is checked against the November 27 inferred masks (development labels) and against DEV decoder flags.

**Statistical tests** (near misses). These use `match.score`, with Bonferroni correction over the registered family, a counter-derangement null and replication in a second capture.

## Families

| Stage | Family | Script |
|---|---|---|
| 0 | Key expansion, T-function, additive lags, trailer at lags −2..2 (affine over all 768 trailer bits + 32 counter bits) and −8..8 (bytewise), hash/AES chains, content falsifier, counter derivatives | `stage0.py` |
| C2 | All 2^32 seeds of 17 library PRNGs through their seeding routines. Each is checked under 8 byte-extraction rules, at offsets 0..64, with stride 1 and 3, on plain, complemented and bit-reversed targets | `seedscan.c`, `run_seedscan.py` |
| 3gpp | 128-EEA1/2/3 (SNOW 3G, AES-CTR, ZUC), KASUMI f8 and SRTP AES-CM, with COUNT derived from the counter | `3gpp/` |
| block | Block ciphers (incl. SM4, SEED, Camellia, GOST Magma/Kuznyechik, TEA/XTEA), hashes, HMAC and RC4 under a key dictionary; trailer-window decryption with substring search | `block/` |
| exhaustive | All 2^32 integer keys for AES-128 (then SM4) under fixed key and plaintext encodings | `exhaustive/` |
| stateful | MT19937 continuous-stream recurrence and symbolic solve; 48-bit LCG state recovery; time seeds wider than 32 bits | `stateful/` |

**Validity requirements.**
- **Known-answer tests.** Every primitive must pass a known-answer test against an independent published vector. A family whose test fails is reported as *not tested*, not as null.
- **Positive control.** Every family must find a key planted by its own construction at real counters.
- **Negative control.** Every family runs a counter-derangement negative, which must not flag.
- **Review.** Each family's result is then reviewed adversarially by an independent reviewer.

## Null statement (fixed in advance)

> None of the N enumerated (construction, key, encoding, extraction) tuples reproduces `ks[0..15]`.

The report lists N per family and what was not covered. Not covered are, at least:
- properly keyed standard ciphers;
- keys outside the enumerated spaces;
- unlisted generators;
- domestic ciphers (for example Pilsung).

A null from C does not by itself retire the bit-exact milestone; that decision needs A1 and A2.
