# C results · weak-construction key sweep

**No hit.** No enumerated construction reproduces the revealed keystream bytes `ks[0..15]` of any March group.
- About 3.7 × 10^12 (construction, key, encoding, extraction) tuples were checked across four cipher and generator families and Stage 0.
- Every primitive passed known-answer tests against published vectors.
- Every family found keys planted by its own construction at the real counters.
- Each family's null was then reviewed adversarially by an independent reviewer, who re-ran parts with their own plants. All four nulls stand.

**Two long scans are still running and are reported as partial:**
- the 2^32 seed scan over 18 library generators (2 complete at the time of writing);
- the SM4 half of the exhaustive 32-bit-key family.

The run followed [protocol.md](protocol.md). Stage 0 ran before the protocol was committed, so it is exploratory.

**What this means for the roadmap:** under the registered rule, C stays null, so the A2 decision rules apply. For planning, the project treats the keystream as a sound cipher whose 27 hidden bytes per group cannot be derived from the counter or the trailer.

## Summary by family

All screening used the 865 March 16 idle keys, which have exact labels. November keys are confirm-only. No family had a candidate to confirm, so none used them. The exceptions are the seed scan, which carries one November key among its targets, and the exhaustive family's reverse role.

| Family | What was enumerated | Tuples | Known-answer tests | Planted control | Negative control | Review | Verdict |
|---|---|---:|---|---|---|---|---|
| Stage 0 (exploratory) | Key expansion, T-function, additive lags, trailer as an affine function at lags −2..2, hash/AES chains, counter derivatives | n/a | n/a | fires in every test | n/a | none | null |
| 3gpp | 128-EEA1/2/3, KASUMI f8 and SRTP AES-CM under a 472-key dictionary; 128-EEA2 under every 32-bit integer key | 1.443 × 10^12 | 15 primitives, all pass | 5/5 found | clean | null stands | **null** |
| block | 42 block-cipher configs, 21 hashes, 4 HMACs and RC4 under a key dictionary and counter-derived keys; AES with 1–10-digit and SM4 with 1–8-digit numeric keys; trailer windows decrypted | 8.9 × 10^10 | 71 primitives, all pass | 14/14 found (reviewer's own plants) | clean | null stands | **null** |
| stateful | MT19937 and MT19937-64 continuous streams (GF(2) solve), 48-bit LCG state recovery, time seeds wider than 32 bits | 3.7 × 10^11 | 16, all pass | all found | one flag in 11 derangements (see below) | null stands | **null** |
| exhaustive, AES-128 | All 2^32 keys in 9 key encodings, 8 counter plaintext forms, both directions, 3 output conventions; counter-derived keys with a fixed plaintext | 1.855 × 10^12 | 571 + 570 vectors | all found | clean | null stands | **null** |
| exhaustive, SM4 | As AES, 9 key encodings | in progress | 579 + 578 vectors | o0 control passes | | | *running* |
| seed scan | All 2^32 seeds of 18 library PRNGs, 8 extraction rules, offsets 0..64, strides 1 and 3, plain/complemented/bit-reversed keys and two trailer fragments | 2 of 18 generators done | 0 mismatches against libc, CPython, NumPy and published values | found for both finished generators | | | *running* |

The tuple counts add unlike units:
- Dictionary hypotheses are scored on all 865 groups with near-miss statistics.
- The exhaustive integer-key screens are exact 128-bit comparisons on one or two groups.

Both kinds are valid tests for a null. A true key must reproduce every group.

## Stage 0 (exploratory)

The receipt is [receipts/stage0.json](receipts/stage0.json). Every test's planted positive fired, and none fired on real data.

| Test | Real data | Planted positive |
|---|---|---|
| Hidden bytes as a simple function of the 16 known bytes (on 468 labelled hidden bytes from November 27) | best pairwise relation 3/20, chance maximum 4 | period-16 map 468/468 |
| T-function (low m bits of ks depend only on low m bits of the counter), m = 1..9 | 0 consistent classes | 256/256 |
| Additive lag `ks[c] = a·ks[c−d1] + b·ks[c−d2] + e` | best 75 of 4,078 rows, Bonferroni p = 1 | 3,469/3,469 |
| Key as an affine function of the trailer (768 bits) and counter (32 bits), lags −2..2 | 0 of 128 key bits solved (rank 787 of 801) | 8/8 bits |
| Bytewise trailer relation, lags −8..8 | best 41 of 4,382, Bonferroni p = 1 | n/a |
| Hash and AES chains between consecutive keys (73 constructions) | none flagged | 4,078/4,078 |
| XOR cosets and finite differences of the key over counters | at chance | linear second difference found |

**Content falsifier: inconclusive.** No two March groups have identical clear content, so a mask computed only from content could not be ruled out this way.

**Trailer public-key checks.** These ran in the same session.
- The trailer's top bytes show no RSA-768 modulus bound.
- No 32- or 48-byte window is a point on P-256, secp256k1, SM2, brainpoolP256r1 or P-384.
- An apparent brainpool "bias" is an artefact of its prime being about 0.66 · 2^256.

## 3gpp family

The receipts are in [receipts/3gpp/](receipts/3gpp/).

**Dictionary sweep: 21,112,560 hypotheses.**
- Constructions: 128-EEA1 (SNOW 3G), 128-EEA2 (AES-CTR), 128-EEA3 (ZUC), UEA1 (KASUMI f8) and SRTP AES-CM.
- Keys: 472 distinct 16-byte keys. They are station and project strings in three encodings and six fittings, plus every key in the test documents, each also word-byte-swapped.
- Variants: COUNT ∈ {c, c−1, c+1, 3c, 3c+1, 3c+2, bswap32(c)}, BEARER 0..31 (or 33 SSRCs), both directions, three output conventions and six extractions (including offset 44 and stride 3).
- Result: no group was reproduced. The strongest near miss is p_raw 5.4e-10, against a Bonferroni threshold of 1.6e-12, which is what chance gives at this family size.

**Integer-key screen.**
- 128-EEA2 under every 32-bit key in four zero-padded placements: 2^33 − 1 distinct keys × 168 parameter tuples.
- The family scanned March group c = 25463783. The reviewer independently scanned a second group, c = 25464333, with their own plants.
- Neither scan found a match.

**Corrections from review.**
- The distinct tuple total is 1,443,130,123,680; the zero key had been counted twice.
- SRTP's SSRC and index placement is checked only against the RFC 3711 formula, because no published vector exercises it.

## block family

The receipts are in [receipts/block/](receipts/block/).

**Scored hypotheses: 1,770,298, about 1.68 M distinct on the March counters.**

Ciphers and hashes:
- AES-128/192/256, SM4, SEED, Camellia, Kuznyechik, DES/3DES, Blowfish, CAST5, IDEA, TEA/XTEA, and GOST 28147-89/Magma under 8 S-box sets and both byte layouts.
- 21 hash variants (MD5 to SHAKE256, SM3, BLAKE2), HMAC-MD5/SHA1/SHA256/SM3, and RC4 with drop-N.

Keys:
- A dictionary of 37 seed strings and constants, each fitted to every key length.
- Counter-derived keys with constant plaintexts.

Encodings and forms:
- The counter in 28 (128-bit) or 15 (64-bit) encodings.
- Block-index, stride, CTR-offset-44 and chain forms.

Result: zero exact 16-byte rows in every sweep, and no Bonferroni-significant near miss.

**Numeric keys: 89,333,333,320 (key, target) tuples, no match.**
- AES-128 with every ASCII digit string of 1–10 digits; SM4 with 1–8 digits.
- Tested on the first March group.
- The reviewer reran the full 10-digit length with six planted keys of their own, and all six were found.

**Trailer.** Every 16-byte (or 8-byte) window of every March trailer was decrypted under 6,039 dictionary keys in ECB and zero-IV CBC.
- No 8-byte fragment of any March key appears.
- Counter values appear at chance: 39 against 44.9 expected.

**Corrections from review.**
- The strongest near miss has an uncapped Bonferroni value of about 1.7, not 1.7e3.
- The dict8 chain form tested is X(b(c)) ‖ X(X(b(c))).
- The report's `flagged` fields only look at the 25 lowest p-values. The empty exact-row lists are the operative hit check, and they are empty.

## stateful family

The receipts are in [receipts/stateful/](receipts/stateful/).

**MT continuous stream.** 290 GF(2) layouts were tested:
- B ∈ {16, 32, 44, 48, 64, 88, 96, 128, 132, 176} bytes per group;
- every byte alignment;
- le/be words, low8, top8 and two outputs per byte.

Results:
- Real keys contradict 48.7–51.8% of at least 4,096 dependent rows in every layout. Planted CPython streams contradict none.
- 0 flags. The direct twist-recurrence check passes 0 of 15,174 on real keys and all 15,174 on planted keys.

**48-bit LCG (drand48, java.util.Random).** 41 extraction classes at strides 1–3: 0 within-key recoveries out of 865 per class. Planted OpenJDK and glibc streams recover 865/865.

**Time seeds wider than 32 bits.**
- Generators: java.util.Random, std::mt19937_64, CPython `random.seed(int)`, NumPy PCG64 and NumPy MT19937.
- Seeds: Unix, NTP, GPS and counter-epoch time in ms (±2 h) and in s (±1 day), Unix × 256, and the raw counter.
- Coverage: 3.35 × 10^8 seeds and 3.71 × 10^11 window positions.
- Result: 0 exact matches. There were three 6-byte matches against 3.4 expected.

**Negative-control exception, on the record.**
- In 1 of 11 counter derangements of the LCG test, one hypothesis flagged (byte 10 equal in 19 rows against 3.4 expected; Bonferroni p 4.5e-4).
- It does not flag on the true counter order.
- It shows no shared structure.
- 200–300 further derangements of that hypothesis peak at 13.
- It reads as a chance extreme, but the registered requirement that the negative never flags was not strictly met.

**Corrections from review.**
- The py_randrange stream reaches only offsets of about 0..40, 0..25 and 0..10 at strides 1, 2 and 3.
- 19 MT layouts stop before full rank, and 64 MT19937-64 layouts have no held-out groups. Their null rests on the dependent-row test.

## exhaustive family

The receipts are in [receipts/exhaustive/](receipts/exhaustive/).

**AES-128 forward role: complete, null.**
- All 2^32 keys in 9 key encodings: the counter-sized integer at offsets 0, 4, 8 and 12, repeated, and four hex-ASCII forms.
- Tested against March groups c0 and c0 + 1, with 8 counter plaintext forms × 2 directions × 3 output conventions: 1,855,425,871,872 exact-form tuples.
- The same runs exclude two broader cases for those keys:
  - any plaintext with ≤ 7 nonzero bytes;
  - any plaintext of the form fixed nonce ⊕ f(c), where f changes ≤ 7 bytes.
- The largest zero/FF count in a recovered block was 6 of 16, at chance.

**Reverse role: complete, null.**
- The key is derived from the counter (17 encodings), with a fixed plaintext.
- AES and SM4, on all 865 March rows and 6 November captures.
- 0 of 204 flagged; planted 4/4.

**SM4 forward role: running.** The KATs, the control and a 2^22 smoke run pass. Each full key set takes about 40 minutes under the current load.

**Caveat from review.** The forward role's in-run derangement only exercises the final exact comparison, so the reverse role carries the family's true derangement negative.

## Seed scan (2^32 seeds × 18 generators)

The code is `seedscan.c` and `run_seedscan.py`, with KATs in `selftest.py`.

**Generators.** MSVC, ANSI C, Borland, Delphi, xorshift32 and xorshift128, glibc `rand_r` and `random`, MINSTD 16807 and 48271, `mrand48`, splitmix64, xoshiro256**, java.util.Random, .NET Random, MT19937 (`init_genrand`, CPython seeding) and `std::mt19937` with `std::seed_seq`.

**Targets.** Two March keys and one November key, the complemented and bit-reversed forms of one March and one November key, and two 16-byte trailer fragments.

**Finished so far: `msvc_rand` and `ansi_rand`.**
- Both found their planted key.
- The longest real match was 4 bytes.
- 15-bit generators repeat their low-byte stream every 2^24 seeds, so each planted key is found 16,640 times, at every offset.

The remaining 16 generators are running at low priority. This section will be updated with the summary from `python run_seedscan.py summary work/key-sweep/scan-out`.

## Null statement

> None of the enumerated tuples reproduces `ks[0..15]`. These cover:
> - the 3gpp family: 1,443,130,123,680 distinct tuples;
> - the block family: 89,335,115,696;
> - the stateful family: 371,045,041,593;
> - the AES-128 exhaustive family: 1,855,425,871,872, plus 204 reverse-role hypotheses;
> - Stage 0.

**Not covered**, beyond the families' own lists in the receipts:
- properly keyed standard ciphers with a full secret key;
- keys outside the dictionaries and 32-bit integer spaces;
- KDF- or password-derived keys;
- AES-192/256 and other ciphers under integer keys;
- domestic ciphers (for example Pilsung);
- modes other than those listed (OFB, CFB, non-zero IVs);
- 256-bit 3GPP variants;
- time seeds at µs or ns resolution, or in KST local time at ms;
- generators other than those listed;
- per-group variable stream consumption.

Until their runs finish, the SM4 forward role and 16 of the 18 seed-scan generators are also not covered.

## Reproduce

Each family directory has a `REPRODUCE.md` with its full command sequence and timings: [3gpp](3gpp/REPRODUCE.md), [block](block/REPRODUCE.md), [stateful](stateful/REPRODUCE.md), [exhaustive](exhaustive/REPRODUCE.md). In each family:
- Known-answer tests are in `kat.py`, which exits nonzero on failure.
- The summary comes from `report.py`.

The corpus, Stage 0 and the seed scan:

```bash
python examples/nov30/key-sweep/corpus.py work/key-sweep/corpus.npz
```

```bash
python examples/nov30/key-sweep/stage0.py work/key-sweep/stage0.json
```

```bash
gcc -O3 -march=native -pthread examples/nov30/key-sweep/seedscan.c -o work/key-sweep/seedscan
```

```bash
python examples/nov30/key-sweep/selftest.py work/key-sweep/seedscan
```

```bash
python examples/nov30/key-sweep/run_seedscan.py run work/key-sweep/scan-out --threads 3
```

```bash
python examples/nov30/key-sweep/run_seedscan.py summary work/key-sweep/scan-out
```
