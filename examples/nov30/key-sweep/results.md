# C results · weak-construction key sweep

**No hit.** No enumerated construction reproduces the revealed keystream bytes `ks[0..15]`.
- **Scale.**
  - About 5.0 × 10^12 (construction, key, encoding, extraction) tuples were checked across four cipher and generator families: 4,995,886,734,089 as enumerated, or 4,979,877,048,009 with the exhaustive family's overlapping key sets removed.
  - The 2^32 seed scan over 18 library generators compared a further 5.24 × 10^13 (generator, seed, extraction, stride, offset) windows as enumerated, each against nine real targets. About half of them repeat because of equivalent seeds, leaving roughly 2.7 × 10^13 distinct.
  - Stage 0 is not counted.
- **Known-answer tests.** Every primitive passed its known-answer tests.
  - Most of these use published vectors.
  - Some check only against the installed library: java.util.Random, CPython and NumPy seeding, libstdc++ distributions and `std::seed_seq`.
  - The MT GF(2) solver and the LCG lattice solver rest on planted controls.
  - The Delphi generator is checked against its documented constants, because no published output sequence exists.
- **Planted controls.** Every reviewed family found keys planted by its own construction, at the real counters where the construction uses them. The reviewers' independently built plants were also found. The seed scan found its planted key for 18 of 18 generators.
- **Review.** Each of the five families was reviewed adversarially by an independent reviewer, who re-ran parts with their own plants. All five reviews conclude that the null stands within the stated coverage, with these qualifications:
  - For the exhaustive family, AES-128 and the reverse role were reviewed first. SM4 was reviewed separately after it finished, and its null stands (see the exhaustive section).
  - For the stateful family, the null stands with one negative-control exception, described below.
  - For the seed scan, stride 3 and the Python `randrange` stream fall short of the registered offsets, and decoy targets replace the counter-derangement negative, which does not apply (see the seed-scan section).
  - Stage 0 has not been reviewed.

**Timeline.**
- The SM4 half of the exhaustive family finished at 08:42 UTC on 2026-11-30, with no match.
- The seed scan was interrupted twice when the session's container went away: at about 09:00 UTC on 2026-11-30 and at 01:54 UTC on 2026-12-01.
- Each time it resumed from the first unfinished generator, which restarted from seed 0. It finished at 04:38 UTC on 2026-12-01.

The run followed [protocol.md](protocol.md). Stage 0 ran before the protocol was committed, so it is exploratory.

**What this means for the roadmap:** C is closed with a null, so the A2 decision rules apply. For planning, the project treats the keystream as a sound cipher whose 27 hidden bytes per group cannot be derived from the counter or the trailer.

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
| seed scan | All 2^32 seeds of 18 library PRNGs (17 registered, plus `std::seed_seq` seeding added before the run), up to 8 extraction rules by output width, plain/complemented/bit-reversed keys and two trailer fragments. Offsets 0..64 at stride 1, and 0..38 at stride 3 (0..34 for 80-byte word streams); the Python `randrange` stream reaches 0..n−16 at stride 1 and, for about 22% of seeds, 0..n−46 at stride 3 | 5.24 × 10^13 windows as enumerated (about 2.7 × 10^13 distinct), each against 9 targets | 0 mismatches for all 18 generators: libc, CPython, NumPy, libstdc++, published values; Delphi against documented constants | 18/18 found; reviewer's 18 in-coverage plants found, 0 of 5 outside | n/a (counters unused); 12 decoy targets: no full match, real targets' candidate counts inside the decoy range | null stands | **null** |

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

The code is `seedscan.c` and `run_seedscan.py`, with KATs in `selftest.py`. The receipts are in [receipts/seedscan/](receipts/seedscan/):
- one result file per generator (`GEN.json`), with the hit logs (`GEN.txt.gz`) of the 13 generators run after the first resume;
- `summary.json`, from `run_seedscan.py summary`;
- the resume checks (`resume_check.json`, `resume_check_2.json`), the decoy negative (`decoy_negative.json`), the distinct-event counts (`events.json`, from `seedscan_events.py`) and the review records (`review_phase1.json`, `review_phase2.json`, `review.json`).

**Result: null.**
- All 18 generators ran the whole seed range: exit 0 and a `done GEN 0..4294967296` line.
- All 18 found their planted key at the planted seed, extraction and offset. For the five carried runs, the full-run test of that time matched seed and extraction only; the offset was checked in the windows of both resume checks.
- No real target is reproduced. The longest real-target match is 6 bytes, in one line (`glibc_random`); all 16 are needed.
- `summary.json` reads verdict `null`, complete, and controls all pass.

**Generators.**
- MSVC, ANSI C, Borland, Delphi
- xorshift32 and xorshift128
- glibc `rand_r` and `random`, `mrand48`
- MINSTD 16807 and 48271
- splitmix64, xoshiro256**
- java.util.Random (int seeds, sign-extended as `new Random(int)` does), .NET Random
- MT19937 (`init_genrand`, CPython seeding) and `std::mt19937` with `std::seed_seq`

The protocol registered 17 generators; `std::mt19937` with `std::seed_seq` was added before the scan started.

**Known-answer tests: 0 mismatches.**
- glibc, CPython and NumPy outputs are taken from the libraries on this machine.
- Ten generators are checked against published first outputs.
- `std::seed_seq` is checked against libstdc++.
- xoshiro256** and xorshift128 are checked against Python cores, which were themselves confirmed on published vectors: state [1, 2, 3, 4] for xoshiro256**, and Marsaglia's default state for xor128.
- Delphi is checked against its documented constants.

**What was compared.** Each seed gives 84 outputs per generator. Extraction rules turn them into byte streams by output width:
- every generator: low byte, byte 1 and top byte of each output (84 bytes each), and the low 16 bits of outputs 0..39, little-endian (80 bytes);
- 31-, 32- and 64-bit generators, also: byte 2 (84 bytes), and outputs 0..19 as little- and big-endian 32-bit words (80 bytes each). For splitmix64 and xoshiro256** the `le32`/`be32` streams are outputs 0..9 as 64-bit words, and the top byte is bits 56..63;
- 32-bit generators, also: Python's `randrange(256)` rule (`getrandbits(9)`, rejected at 256 or above), which keeps n ~ Bin(84, 1/2) bytes per seed.

Each stream is searched at offsets 0..64 at stride 1 and, at stride 3, as far as the stream allows: 0..38 for 84-byte streams, 0..34 for 80-byte streams, 0..n−46 for `randrange`.

That is 412 windows per seed for the 15-bit generators and 716 for the others, or 51,436,528,336,896 fixed-length (generator, seed, extraction, stride, offset) windows as enumerated. The `randrange` streams add about 9.5 × 10^11 more: 27.0 stride-1 and 0.70 stride-3 windows per seed on average. The total is about 5.24 × 10^13 windows as enumerated. Each is compared with all nine real targets in all 16 bytes.

About half of these windows repeat, leaving roughly 2.7 × 10^13 distinct (the review's estimate). Three things cause the repeats:
- **Reduced seed spaces.** Some generators use fewer than 2^32 distinct seeds:
  - glibc `rand_r` depends only on the seed modulo 2^27;
  - MSVC, ANSI C and Borland on the seed modulo 2^31;
  - .NET on the absolute value of the int32 seed (2^31 values);
  - MINSTD on the seed modulo 2^31−1.
- **Shift equivalence.** Where the state is the seed (the 2^32 LCGs, xorshift32, `rand_r`, MINSTD), a window at a later offset is the offset-0 window of another seed.
- **Low-bit periodicity.** Some low-bit streams depend only on part of the seed:
  - Delphi's and `mrand48`'s low byte, byte 1 and low 16 bits, on the seed modulo 2^8 or 2^16;
  - the 15-bit LCGs' and Java's low byte, on the seed modulo 2^24.

A chance 16-byte match anywhere in the scan has probability at most about 10^-24.

**Per generator.** In all, the generators took 19.6 hours with 3 threads. The five marked * ran before the first interruption. Their hit logs were not kept, and their rows are carried unchanged from the earlier `summary.json`.

| Generator | Minutes | Plant (seed, extraction, offset) | Plant found | Real-target candidates | Longest real match |
|---|---:|---|---|---:|---:|
| `msvc_rand` * | 64 | 4100226354, `low8`, 8 | yes | 1,874 | 4 |
| `ansi_rand` * | 67 | 2750106597, `top8/s3`, 2 | yes | 1,412 | 4 |
| `borland_rand` * | 69 | 3386977269, `low8/s3`, 2 | yes | 2,188 | 4 |
| `delphi_random` * | 107 | 2025076425, `le32/s3`, 0 | yes | 3,044 | 5 |
| `xorshift32` * | 72 | 1065190238, `low8/s3`, 1 | yes | 6,409 | 5 |
| `xorshift128` | 44 | 2180340536, `low8/s3`, 1 | yes | 6,879 | 5 |
| `glibc_rand_r` | 41 | 2400479885, `top8`, 4 | yes | 5,888 | 4 |
| `minstd16807` | 42 | 3367390373, `be32`, 12 | yes | 9,834 | 4 |
| `minstd48271` | 41 | 3932986570, `top8`, 41 | yes | 6,902 | 5 |
| `drand48_mrand` | 45 | 645794472, `le32`, 35 | yes | 4,016 | 5 |
| `splitmix64` | 33 | 545188879, `be32/s3`, 0 | yes | 6,461 | 5 |
| `xoshiro256ss` | 35 | 3340516402, `top8/s3`, 2 | yes | 6,386 | 5 |
| `java_random` | 46 | 1062372548, `low8/s3`, 1 | yes | 5,671 | 5 |
| `dotnet_random` | 54 | 1245400811, `top8`, 1 | yes | 6,680 | 5 |
| `glibc_random` | 69 | 3582884299, `low8`, 40 | yes | 6,470 | 6 |
| `mt19937_genrand` | 67 | 3113903375, `py_randrange`, 0 | yes | 6,643 | 5 |
| `mt19937_python` | 119 | 1014626113, `low8`, 26 | yes | 6,764 | 5 |
| `mt19937_seedseq` | 162 | 3784886501, `low8/s3`, 1 | yes | 6,664 | 5 |

**Match lengths.**
- Real-target lines in the 13 kept logs: 85,021 at 4 bytes, 236 at 5 bytes, 1 at 6 bytes.
- Lines are clumped, not independent events. A chance match in an LCG or xorshift stream reappears at shift-equivalent seeds and other offsets. The low-byte streams of the 15-bit LCGs repeat every 2^24 seeds, so one occurrence becomes 65 × 256 lines.
- If every window were independent, chance would give these lines:
  - per 15-bit generator, about 2,900 of 4 or more bytes and 10 of 5 or more;
  - per wider generator, about 6,400–6,700 and 25–26;
  - over all 18, about 1.65 lines of 6 bytes.

  Because lines clump, the observed counts scatter around these: 0 to 28 lines of 5 or more bytes per kept log. Grouped into distinct events (same target, same 16 stream bytes; [events.json](receipts/seedscan/events.json)), the kept logs hold 209 events of 5 or more bytes against about 221 expected, and 1 of 6 or more against about 0.87 (expected values conditional on the observed 4-byte events), which is chance.
- `glibc_rand_r` and `minstd16807` have no 5-byte line, because their lines are a few distinct events repeated many times.
  - `rand_r`'s output depends only on the seed modulo 2^27, and every state is a seed. Its 5,888 lines are 7 events, and one event can appear at 64 seeds × 39 offsets (byte 1 depends on the seed modulo 2^26).
  - In MINSTD 16807, multiplying by 2^8 mod 2^31−1 rotates the state. So one event appears in all four byte streams, at 2 seeds and 65 offsets (520 lines). Its 9,834 lines are 116 events.
  - Having no 5-byte event has probability 0.97 and 0.65 respectively.
- `mrand48`'s low byte, byte 1 and low 16 bits depend on the seed modulo 2^8 or 2^16. Those streams add no line unless a match occurs, and then a very large clump. Hence its lower count of 4,016 lines.
- The 6-byte line (`glibc_random`, `le16`, offset 34, seed 162,664,277, the complemented November key) was reproduced from glibc's `random()`: `b01399e93969` matches, and the 7th byte differs.

**Plants.** Several plants are found many times, for structural reasons:
- In LCGs that output state bits 16..30, the repeats come from the low seed bits:
  - `msvc_rand` (plant: low byte, stride 1) is found 16,640 times. The low output byte depends only on the low 24 seed bits, so 256 seeds match at each of the 65 offsets.
  - `ansi_rand` (plant: top byte, stride 3) is found 78 times. The top output byte depends on 31 seed bits, so 2 seeds match at each of the 39 stride-3 offsets (0..38).
- In the kept logs: `java_random` 9,984 (256 seeds × 39 offsets); `glibc_rand_r` 2,080 (32 seeds × 65 offsets); `minstd48271` 520; `minstd16807` 34; `dotnet_random` 2 (the seed and its negative); the other eight once.

**Negative control (decoys).** The protocol's counter-derangement negative does not apply here, because the scan never reads counters. The decoy control was added during the scan, after the phase-1 review, and is not in the registration.

Instead, `decoy_check.py` scans each generator over a 2^25-seed window twice: once with the nine real targets, and once with 12 decoy targets (SHA-256 of `seedscan-decoy-i`). Real keystream that is not PRNG output should collect prefix candidates like random strings do. Result ([receipts/seedscan/decoy_negative.json](receipts/seedscan/decoy_negative.json)):
- No decoy reached 16 bytes (0 full matches).
- Per-target candidate totals: real 69–104 (mean 84); decoys 58–216 (mean 101). All nine real totals lie inside the decoy range. The decoy mean is higher because two decoys each hit a 2^24-periodic Borland low-byte stream once: 130 lines at stride 1 and 78 at stride 3.
- The real-target lines found in the windows equal the full runs' logs there, line for line, for the 13 generators whose logs were kept.

**Interruptions and resumes.**
- **First interruption.** The scan stopped at about 09:00 UTC on 2026-11-30, when the session's container was reclaimed, part-way through `xorshift128`. It was resumed in a fresh container the same day, and `xorshift128` restarted from seed 0.
- **Checks before resuming.** `resume_check.py` confirmed:
  - the rebuilt corpus has the registered SHA-256, and the targets equal the committed `targets.json`;
  - `selftest.py` passes;
  - all 18 plants equal the committed ones, and each is found in a 2^20-seed window ([receipts/seedscan/resume_check.json](receipts/seedscan/resume_check.json)).
- **Second interruption.** The container restarted at 01:54 UTC on 2026-12-01, part-way through `mt19937_seedseq`. Its partial log was not kept; checked just before the relaunch, it had 4,796 candidate lines and no full match. The work directory survived, `resume_check.py` passed again ([receipts/seedscan/resume_check_2.json](receipts/seedscan/resume_check_2.json)), and `mt19937_seedseq` restarted from seed 0.
- **Binary.** The binary (SHA-256 `91bf6019…890d`) is byte-identical to a fresh build of the committed `seedscan.c`, which is unchanged since before the scan began. It was built at 13:12 UTC on 2026-11-30, before the resumed runs, and has the same SHA-256 in both resume checks and in the decoy run after the scan.
- **Disclosure.** The result files of 17 generators do not record the binary's SHA-256, the thread count or the range; the range is in their `done` line. `run_seedscan.py` now records all three, and the result file of `mt19937_seedseq` has them. The five runs from before the first interruption were built in the earlier container, and their binary is not recorded.

**Deviations from the registration and other limits (from review).**
- **Offsets.** The registration says offsets 0..64 at stride 1 and 3. Because the streams are 84 or 80 bytes, stride 3 reaches only 0..38 (0..34 for word streams). The `randrange` stream reaches 0..n−16 at stride 1, about 0..12 to 0..40 depending on the seed. At stride 3 it is reached for only about 22% of seeds, at 0..n−46.
  - So offset 44, a key drawn after the 44 audio-mask bytes, is not covered at stride 3 or in the `randrange` stream.
  - No other family covers 32-bit-seeded `randrange` keys at offset 44 either.
- **Idioms outside the streams:**
  - byte draws at stride 2: CPython `int(random()*256)`, and Python 2's `randrange`, `randint` and `choice`;
  - `getrandbits(128).to_bytes(16, 'big')`, which reverses the word order;
  - 32-bit halves of the 64-bit generators' outputs, for example Rust `rand`'s `next_u32`.

  These are listed under Not covered.
- **Java seeds.** Seeds given as positive longs in [2^31, 2^32) are not in this scan, which sign-extends int seeds. The stateful family's 48-bit LCG state recovery covers java.util.Random for any seed, so this is not a gap in the overall null.
- **Minor (no effect on these runs):**
  - The .NET seeding relies on signed overflow, which GCC 13 wraps as C# does.
  - `selftest.py` covers few seeds and no seed of 2^31 or above. The review checked 63 seeds, including the edges, against the libraries.
  - Targets beyond 12 would be dropped silently. The runs pass 10.
  - The built-in plants never reach the coverage edges or the `byte1`/`byte2` rules. The reviewer's own plants did.

**Review.** An independent reviewer checked the seed scan in two phases: the code and coverage while it ran, and the receipts and this text after all 18 generators finished ([review_phase1.json](receipts/seedscan/review_phase1.json), [review_phase2.json](receipts/seedscan/review_phase2.json), [review.json](receipts/seedscan/review.json)).
- **Generators and binary.** All 18 generators were reimplemented from library sources and specifications, and compared with glibc, CPython, NumPy, libstdc++ and the JVM over 63 seeds, including the edges: 0 mismatches. The binary is byte-identical to the committed source.
- **Plants.** The reviewer's own 18 plants inside the stated coverage were all found, and none of 5 outside it.
- **Logs and summary.** Every real-target line in the 13 kept hit logs (85,258) was re-derived with the reviewer's own generators, and re-scanned windows reproduce the logs exactly. `summary.json` was recomputed independently and agrees.
- **Statistics and decoys.** Grouped into distinct events, the 5- and 6-byte matches are at chance. The decoy negative is clean.
- **Verdict.** The null stands within the stated coverage. Its limits are disclosed above:
  - the stride-3 and Python `randrange` offsets fall short of the registration;
  - several byte-draw idioms are outside the streams;
  - the 5.24 × 10^13 windows are an enumerated count, and about half repeat;
  - the five earliest runs have no hit logs.

## Null statement

> None of the N = 4,995,886,734,089 enumerated (construction, key, encoding, extraction) tuples reproduces `ks[0..15]`. N per family, as each family's report counts it:
> - 3gpp: 1,443,130,123,680 (distinct; the zero key's duplicate was removed);
> - block: 89,335,115,696 (enumerated; its 1,770,298 dictionary hypotheses hold about 1.68 M distinct);
> - stateful: 371,045,041,593;
> - exhaustive, AES-128: 1,855,425,871,872 enumerated, 1,845,820,060,224 distinct;
> - exhaustive, SM4: 1,236,950,581,248 enumerated, 1,230,546,706,816 distinct.
>
> With the exhaustive family's key-set overlaps removed, N is 4,979,877,048,009.
>
> The seed scan is counted separately, because its unit differs. None of its 51,436,528,336,896 fixed-length (generator, seed, extraction, stride, offset) windows as enumerated, nor about 9.5 × 10^11 windows of the Python `randrange` streams (about 5.24 × 10^13 in all, roughly 2.7 × 10^13 distinct), matches any of its nine real targets in all 16 bytes.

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
  - per-group variable stream consumption;
  - in the seed scan's generators: byte draws at stride 2 (CPython `int(random()*256)`; Python 2 `randrange`, `randint` and `choice`), `getrandbits(128).to_bytes(16, 'big')`, and 32-bit halves of the 64-bit generators' outputs (for example Rust `rand`'s `next_u32`);
  - seed-scan keys at stride-3 offsets past 38 (past 34 in word streams), or in the `randrange` stream past its per-seed length. Offset 44, a key drawn after the 44 audio-mask bytes, is among them.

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
python examples/nov30/key-sweep/resume_check.py work/key-sweep/resume_check.json --threads 4
```

```bash
python examples/nov30/key-sweep/run_seedscan.py run work/key-sweep/scan-out --threads 3
```

```bash
python examples/nov30/key-sweep/run_seedscan.py summary work/key-sweep/scan-out
```

```bash
python examples/nov30/key-sweep/decoy_check.py work/key-sweep/decoy_negative.json --threads 4 --logs work/key-sweep/scan-out
```

```bash
python examples/nov30/key-sweep/seedscan_events.py work/key-sweep/events.json
```
