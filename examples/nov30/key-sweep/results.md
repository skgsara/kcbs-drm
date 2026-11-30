# C results · weak-construction key sweep

**No hit so far.** No enumerated construction reproduces the revealed keystream bytes `ks[0..15]`.
- **Scale.** About 5.0 × 10^12 (construction, key, encoding, extraction) tuples were checked across four cipher and generator families: 4,995,886,734,089 as enumerated, or 4,979,877,048,009 with the exhaustive family's overlapping key sets removed. Stage 0 and the unfinished seed scan are not counted.
- **Known-answer tests.** Every primitive passed its known-answer tests.
  - Most of these use published vectors.
  - Some check only against the installed library: java.util.Random, CPython and NumPy seeding, libstdc++ distributions and `std::seed_seq`.
  - The MT GF(2) solver and the LCG lattice solver rest on planted controls.
  - The Delphi generator is checked against its documented constants, because no published output sequence exists.
- **Planted controls.** Every reviewed family found keys planted by its own construction at the real counters. The reviewers' independently built plants were also found. The seed scan finds one planted key per finished generator.
- **Review.** Each of the four families was reviewed adversarially by an independent reviewer, who re-ran parts with their own plants. All four reviews conclude that the null stands within the stated coverage, with two qualifications:
  - For the exhaustive family, AES-128 and the reverse role were reviewed first. SM4 was reviewed separately after it finished, and its null stands (see the exhaustive section).
  - For the stateful family, the null stands with one negative-control exception, described below.
  - Stage 0 and the seed scan have not been reviewed.

**One long scan is unfinished and is reported as partial:** the 2^32 seed scan over 18 library generators. 5 generators are complete, none matching. The scan stopped at about 09:00 UTC, when the session's container was reclaimed, and resumes from the next generator (see [Seed scan](#seed-scan-232-seeds--18-generators)). The SM4 half of the exhaustive family finished at 08:42 UTC with no match.

The run followed [protocol.md](protocol.md). Stage 0 ran before the protocol was committed, so it is exploratory.

**What this means for the roadmap:** C is null so far, so the A2 decision rules apply. For planning, the project treats the keystream as a sound cipher whose 27 hidden bytes per group cannot be derived from the counter or the trailer.

## Summary by family

**Screening sets.**
- The dictionary and stateful screens used the 865 March 16 idle keys, which have exact labels.
- The integer-key and numeric-key screens used one or two March groups (see each section). A true key must reproduce every group, so one group suffices for a null.
- November keys are confirm-only, and no family had a candidate to confirm.
- As registered, the corpus includes keys from the benchmark TEST captures and from the transfer split (the March dumps). The sweep reads keys, counters, trailers and text tails, never audio frames. A hit would have ended those sets' use as held-out data for mask methods; with no hit, their status is unchanged.

**Exceptions.**
- Stage 0 (exploratory) ran on the whole 4,406-row corpus, which is mostly November.
- The seed scan carries one November key, in plain, complemented and bit-reversed form, among its nine real targets.
- The exhaustive family's reverse role screened six November captures as well as March.

| Family | What was enumerated | Tuples | Known-answer tests | Planted control | Negative control | Review | Verdict |
|---|---|---:|---|---|---|---|---|
| Stage 0 (exploratory) | Key expansion, T-function, additive lags, trailer as an affine function at lags −2..2, hash/AES chains, counter derivatives | n/a | n/a | fires where planted (5 of 7 tests) | n/a | none | null |
| 3gpp | 128-EEA1/2/3, KASUMI f8 and SRTP AES-CM under a 472-key dictionary; 128-EEA2 under every 32-bit integer key | 1.443 × 10^12 | 15 primitives, all pass | 5/5 found; reviewer's own plants found | clean | null stands | **null** |
| block | 42 block-cipher configs, 21 hashes, 4 HMACs and RC4 under a key dictionary and counter-derived keys; AES with 1–10-digit and SM4 with 1–8-digit numeric keys; trailer windows decrypted | 8.9 × 10^10 | 71 primitives, all pass | all found; 14/14 reviewer plants found | clean | null stands | **null** |
| stateful | MT19937 and MT19937-64 continuous streams (GF(2) solve), 48-bit LCG state recovery, time seeds wider than 32 bits | 3.7 × 10^11 | 16, all pass (several against the installed library only) | all found; reviewer's own plants found | one flag in 11 LCG derangements (see below) | null stands | **null** |
| exhaustive, AES-128 | All 2^32 keys in 9 key encodings, 8 counter plaintext forms, both directions, 3 output conventions; counter-derived keys with a fixed plaintext | 1.855 × 10^12 (1.846 × 10^12 distinct) | 571 + 570 vectors | all found | clean (the forward negative is weak; the reverse role carries it) | null stands | **null** |
| exhaustive, SM4 | As AES, but with 2 output conventions (no whole-block reversal), 9 key encodings | 1.237 × 10^12 (1.231 × 10^12 distinct) | 579 + 578 vectors, GB/T 32907 included | 36/36 planted plaintexts in the full runs; 9/9 control windows; 9/9 reviewer plants | clean (forward negative weak, as for AES) | null stands | **null** |
| seed scan | All 2^32 seeds of 18 library PRNGs (17 registered, plus `std::seed_seq` seeding added before the run), up to 8 extraction rules by output width, plain/complemented/bit-reversed keys and two trailer fragments. Offsets 0..64 at stride 1 and 0..38 at stride 3 (0..34 for word streams); the Python `randrange` stream reaches about 0..26 at stride 1 and is not reached at stride 3 | 5 of 18 generators done | 0 mismatches for all 18 generators: libc, CPython, NumPy, libstdc++, published values; Delphi against documented constants | found for all 5 finished generators | | none | *paused, 13 to go* |

The tuple counts add unlike units:
- Dictionary hypotheses are scored on all 865 groups with near-miss statistics.
- The exhaustive integer-key screens are exact 128-bit comparisons on one or two groups.

## Stage 0 (exploratory)

The receipt is [receipts/stage0.json](receipts/stage0.json). Every test that has a planted positive fired on it, and none fired on real data. The bytewise trailer test and the content falsifier have no planted positive.

| Test | Real data | Planted positive |
|---|---|---|
| Hidden bytes as a simple function of the 16 known bytes (on 468 labelled hidden bytes from November 27) | best pairwise relation 3/20, chance maximum 4 | period-16 map 468/468 |
| T-function (low m bits of ks depend only on low m bits of the counter), m = 1..9 | 0 consistent classes | 256/256 |
| Additive lag `ks[c] = a·ks[c−d1] + b·ks[c−d2] + e` | best 75 of 4,078 rows, Bonferroni p = 1 | 3,469/3,469 |
| Key as an affine function of the trailer (768 bits) and counter (32 bits), lags −2..2 | 0 of 128 key bits solved (rank 787 of 801) | 8/8 bits |
| Bytewise trailer relation, lags −8..8 | best 41 of 4,382, Bonferroni p = 1 | none |
| Hash and AES chains between consecutive keys (73 constructions) | none flagged | 4,078/4,078 |
| XOR cosets and finite differences of the key over counters | at chance | linear second difference found |

**Content falsifier: inconclusive.** No two March groups have identical clear content, so a mask computed only from content could not be ruled out this way.

**Trailer public-key checks (no receipt).** An ad-hoc check in the same session found:
- no RSA-768 modulus bound in the trailer's top bytes;
- no 32- or 48-byte window that is a point on P-256, secp256k1, SM2, brainpoolP256r1 or P-384.

This check has no script or receipt in the repository, and it is not part of the null statement.

## 3gpp family

The receipts are in [receipts/3gpp/](receipts/3gpp/).

**Dictionary sweep: 21,112,560 hypotheses on the 865 March groups.**
- Constructions: 128-EEA1 (SNOW 3G), 128-EEA2 (AES-CTR), 128-EEA3 (ZUC), UEA1 (KASUMI f8) and SRTP AES-CM.
- Keys: 472 distinct 16-byte keys. They are station and project strings in three encodings and six fittings, plus every key in the test documents, each also word-byte-swapped.
- Variants: COUNT ∈ {c, c−1, c+1, 3c, 3c+1, 3c+2, bswap32(c)}, BEARER 0..31 (or 33 SSRCs), both directions, three output conventions and six extractions (including offset 44 and stride 3).
- Result: no group was reproduced. The strongest near miss is p_raw 5.4e-10, against a Bonferroni threshold of 1.6e-12, which is what chance gives at this family size.

**Integer-key screen.**
- 128-EEA2 under every 32-bit key in four zero-padded placements: 2^33 − 1 distinct keys × 168 parameter tuples, compared for exact 128-bit equality.
- The family scanned March group c = 25463783. The reviewer independently scanned a second group, c = 25464333, with their own plants.
- Neither scan found a match.

**Corrections from review.**
- The distinct tuple total is 1,443,130,123,680; the zero key had been counted twice.
- SRTP's SSRC and index placement is checked only against the RFC 3711 formula, because no published vector exercises it.
- SNOW 3G's test vectors come from two independent transcriptions and the SAGE reference listing, because the official test-data document could not be downloaded.

## block family

The receipts are in [receipts/block/](receipts/block/).

**Scored hypotheses: 1,770,298 on the 865 March groups, about 1.68 M distinct.**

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
- The family's own 10-digit run has no planted key in range. The reviewer reran the full 10-digit length with six planted keys of their own, and all six were found.

**Trailer.** Every 16-byte (or 8-byte) window of every March trailer was decrypted under 6,039 dictionary keys in ECB and zero-IV CBC.
- No 8-byte fragment of any March key appears.
- Counter values appear at chance: 39 against 44.9 expected.

**Corrections from review.**
- The strongest near miss has an uncapped Bonferroni value of about 1.7, not 1.7e3.
- The dict8 chain form tested is X(b(c)) ‖ X(X(b(c))).
- The report's `flagged` fields only look at the 25 lowest p-values. The empty exact-row lists are the operative hit check, and they are empty.
- Seven of the eight GOST S-box sets in the big-endian layout, and TEA/XTEA little-endian, are validated only by byte-reversing the vectors for the other layout.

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
- 200 further derangements of that hypothesis peak at 13.
- It reads as a chance extreme, but the registered requirement that the negative never flags was not strictly met.

**Corrections from review.**
- The py_randrange stream reaches only offsets of about 0..40, 0..25 and 0..10 at strides 1, 2 and 3.
- 19 MT layouts stop before full rank, and 64 MT19937-64 layouts have no held-out groups. Their null rests on the dependent-row test.
- The time-seed counter-derangement check is vacuous as a negative, because the scan ignores counters. The effective negative is the displaced-window run (+30 days, 0 exact matches).
- The family report says one 6-byte near miss; the run outputs hold three, against 3.4 expected.

## exhaustive family

The receipts are in [receipts/exhaustive/](receipts/exhaustive/).

**AES-128 forward role: complete, null.**
- All 2^32 keys in 9 key encodings: the counter-sized integer at offsets 0, 4, 8 and 12, repeated, and four hex-ASCII forms.
- Tested against March groups c0 and c0 + 1, with 8 counter plaintext forms × 2 directions × 3 output conventions: 1,855,425,871,872 exact-form tuples as enumerated. The nine key sets overlap (hexl and hexu agree when all digits are 0–9, as do hexl2 and hexu2; the zero key is in five sets; 121,072 doubled-hex keys are also r4 keys), so 1,845,820,060,224 are distinct.
- The same runs exclude two broader cases for those keys:
  - any plaintext with ≤ 7 nonzero bytes;
  - any plaintext of the form fixed nonce ⊕ f(c), where f changes ≤ 7 bytes between c0 and c0 + 1.
- The largest zero/FF count in a recovered block was 6 of 16, at chance.

**Reverse role: complete, null.**
- The key is derived from the counter (17 encodings), with a fixed plaintext.
- AES and SM4, on all 865 March rows and 6 November captures.
- 0 of 204 flagged; planted 4/4.

**SM4 forward role: complete, null.**
- All 2^32 keys in the same 9 encodings, against the same groups and plaintext forms, under two output conventions (as-is and word-byte-swapped), not three: 1,236,950,581,248 exact-form tuples as enumerated, 1,230,546,706,816 distinct.
- All 9 runs finished (complete=True, 16–33 minutes each), with no real-target line. The largest zero/FF and consistency counts were 5–6 of 16, at chance.
- **Positive controls.** Over the full range, each run carries 4 planted plaintexts, and all 36 were found. The exact-form hit path, the deranged negative and the nonce-consistency path are tested in one 2^24-key control window per key set (9/9 pass), not over the full range. The code path does not depend on the range.
- **Independent review: the null stands.**
  - The reviewer confirmed the KATs against GB/T 32907-2016, including the 1,000,000-fold vector, and the S-box against an independent source. A 20,000-pair differential test against the `cryptography` library found 0 mismatches.
  - The binary's SHA-256 in all 9 run files equals the KAT'd binary.
  - The reviewer planted 9 keys of their own, one per key set, and all were found. Whole-block-reversed plants were missed, as disclosed.
- The review record is [receipts/exhaustive/sm4_review.json](receipts/exhaustive/sm4_review.json).
- **Disclosure.** The control files do not record the binary's SHA-256. They are tied to the KAT'd binary by file times and by the unchanged SHA that the interleaved run files record. The AES controls have the same gap.

**Caveat from review.** The forward role's in-run derangement only exercises the final exact comparison, so the reverse role carries the family's true derangement negative.

## Seed scan (2^32 seeds × 18 generators)

The code is `seedscan.c` and `run_seedscan.py`, with KATs in `selftest.py`.

**Generators.**
- MSVC, ANSI C, Borland, Delphi
- xorshift32 and xorshift128
- glibc `rand_r` and `random`, `mrand48`
- MINSTD 16807 and 48271
- splitmix64, xoshiro256**
- java.util.Random, .NET Random
- MT19937 (`init_genrand`, CPython seeding) and `std::mt19937` with `std::seed_seq`

The protocol registered 17 generators; `std::mt19937` with `std::seed_seq` was added before the scan started.

**Known-answer tests: 0 mismatches.**
- glibc, CPython and NumPy outputs are taken from the libraries on this machine.
- Ten generators are checked against published first outputs.
- `std::seed_seq` is checked against libstdc++.
- xoshiro256** and xorshift128 are checked against Python cores, which were themselves confirmed on published vectors: state [1, 2, 3, 4] for xoshiro256**, and Marsaglia's default state for xor128.
- Delphi is checked against its documented constants.

**Finished: `msvc_rand`, `ansi_rand`, `borland_rand`, `delphi_random` and `xorshift32`.**
- All five found their planted key at the planted seed, extraction and offset.
- None reproduces a real target. The longest real-target match is 4 bytes, and 5 for Delphi and xorshift32; all 16 are needed. Matches of 5 bytes are expected by chance at this scale (about 2^32 seeds × up to 8 extractions × about 100 offsets × 9 targets, each matching 5 given bytes with probability 2^-40).
- Each plant is found many times. This is expected for a 2^32-modulus LCG that outputs state bits 16..30:
  - `msvc_rand` (plant: low byte, stride 1) is found 16,640 times. The low output byte depends only on the low 24 seed bits, so 256 seeds match at each of the 65 offsets.
  - `ansi_rand` (plant: top byte, stride 3) is found 78 times. The top output byte depends on 31 seed bits, so 2 seeds match at each of the 39 stride-3 offsets (0..38).

**Paused.** The scan stopped at about 09:00 UTC, when the session's container was reclaimed, part-way through `xorshift128`. The remaining 13 generators take about 1–2 hours each.
- `run_seedscan.py run` skips every generator that already has a result file in its output directory. Resuming means rebuilding `seedscan` and the corpus as under [Reproduce](#reproduce), copying [receipts/seedscan/](receipts/seedscan/) into `work/key-sweep/scan-out/`, and re-running the `run` command; `xorshift128` restarts from the beginning.
- This section will then be updated with the summary from `python run_seedscan.py summary work/key-sweep/scan-out`, and the seed scan reviewed.

## Null statement

> None of the N = 4,995,886,734,089 enumerated (construction, key, encoding, extraction) tuples reproduces `ks[0..15]`. N per family, as each family's report counts it:
> - 3gpp: 1,443,130,123,680 (distinct; the zero key's duplicate was removed);
> - block: 89,335,115,696 (enumerated; its 1,770,298 dictionary hypotheses hold about 1.68 M distinct);
> - stateful: 371,045,041,593;
> - exhaustive, AES-128: 1,855,425,871,872 enumerated, 1,845,820,060,224 distinct;
> - exhaustive, SM4: 1,236,950,581,248 enumerated, 1,230,546,706,816 distinct.
>
> With the exhaustive family's key-set overlaps removed, N is 4,979,877,048,009.

Stage 0 (exploratory) and the 204 reverse-role hypotheses are statistical tests, not counted in N; none flagged.

**Not covered.** Each family's REPRODUCE.md and report list further gaps.
- **Keys and ciphers:**
  - properly keyed standard ciphers with a full secret key;
  - keys outside the dictionaries and 32-bit integer spaces;
  - KDF- or password-derived keys;
  - AES-192/256 and other ciphers under integer keys;
  - domestic ciphers (for example Pilsung);
  - 256-bit 3GPP variants.
- **Modes and integer-key variants:**
  - modes other than those listed (OFB, CFB, non-zero IVs);
  - SNOW 3G, ZUC, KASUMI and SRTP under integer keys;
  - 128-EEA2 integer keys with BEARER above 1, or with the offset-44 and stride-3 extractions;
  - SM4 with whole-block-reversed or word-order-reversed output (the final reversal R omitted, with little- or big-endian word I/O) under integer keys.
- **Generators and seeds:**
  - time seeds at µs or ns resolution, or in KST local time at ms;
  - NumPy `RandomState` legacy seeding with wide seeds;
  - Java `nextLong` at byte alignments other than 0 and 4;
  - generators other than those listed;
  - per-group variable stream consumption.

Until the scan is resumed and finishes, this is also not covered: 13 of the 18 seed-scan generators.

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
