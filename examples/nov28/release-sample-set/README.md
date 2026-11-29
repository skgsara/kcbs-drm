# Release-sample set (`s28-new`), class A

This folder holds the seal manifest of a small out-of-time label set. The labels come from the public release samples published on 2026-11-28. The set was built and sealed before any mask-byte method read it. The label files stay in the working tree (`work/s28new/`); only the manifest [`seal.json`](seal.json) is committed.

- Seal (v4): `seal.json`, SHA-256 `129f73db2182ec6384b929941f803efe5c5d92419ab0f3d593a7a53c9c9fc295`. The copy in this folder is byte-identical to `work/s28new/seal.json`.
- Keys digest: `932ff5a34e77f4c062101ba58daf6fd810180c20f26886c6280d11234257daca`, computed as `sha256(counters.astype('<u4').tobytes() + ks.tobytes())`.
- Methods run on the set: none. The set is scored only by the frozen mask methods (see Scoring rules).
- Three earlier seals were superseded before any method read them: v1 (`f6fc2d1e…cc24`), v2 (`fd7fdf60…e172`) and v3 (`0ec4979d…1ccc`). See [Reseal history](#reseal-history).

## What the set is

The 2026-11-28 release has 23 recordings. A census ran Dream on each one. Five recordings now contribute groups that no earlier archive in the repository holds. They fall into three time sessions:

| time session (label in `seal.json`) | recordings | captures | groups | labelled | T1 items |
|---|---|---:|---:|---:|---:|
| `2026-11-19T09:35Z..09:35Z` | `onair_drm_6.140MHz_0.912Msps_20261119-173139.cs8` | 1 | 6 | 1 | 5 |
| `2026-11-27T07:55Z..08:03Z` | `8min-6140drm-mono.wav` | 1 | 383 | 106 | 530 |
| `2026-11-27T12:00Z..12:25Z` | three KiwiSDR IQ files, 6140 and 3205 kHz | 3 | 191 | 56 | 280 |
| **total** | 5 | 5 | **580** | **163** | **815** |

- A session label gives the first and last labelled counter, in UTC from the counter clock. Each row also counts the unlabelled context within 750 counters, which can lie outside those minutes. For example, the context of the 19 November capture spans 09:34:37–09:36:58.
- These are the `per_session` labels in `seal.json`; the K5 table below uses the same labels.

One capture is one recording. The UTC span covers all groups of the capture, labelled and context:

| capture | recording | groups | labelled | T1 items | groups span (UTC) |
|---|---|---:|---:|---:|---|
| `s28-cs8-173139-s01` | `onair_drm_6.140MHz_0.912Msps_20261119-173139.cs8` | 6 | 1 | 5 | 2026-11-19 09:34:37–09:36:58 |
| `s28-f8min-s01` | `8min-6140drm-mono.wav` | 383 | 106 | 530 | 2026-11-27 07:55:52–08:03:51 |
| `s28-kiwi-120034-6140-s01` | `2026-11-27T12_00_34Z_6140.00_iq.wav` | 163 | 48 | 240 | 2026-11-27 12:00:32–12:03:48 |
| `s28-kiwi-121122-3205-s01` | `2026-11-27T12_11_22Z_3205.00_iq.wav` | 21 | 6 | 30 | 2026-11-27 12:13:22–12:14:21 |
| `s28-kiwi-121502-3205-10min-s01` | `10min-2026-11-27T12_15_02Z_3205.00_iq.wav` | 7 | 2 | 10 | 2026-11-27 12:18:56–12:25:01 |

- Since v3 the recording `2026-11-27T11_58_16Z_6140.00_iq.wav` (capture `s28-kiwi-115816-6140-s01`) is dropped entirely: 85 groups, 22 labelled. Its packets are in an archive on `origin/main` (rule k).
- v4 drops two groups of `s28-kiwi-120034-6140-s01`: labelled 43872048 and context 43872052 (rule k3).
- A seventh recording, `2026-11-27T12_09_09Z_3205.00_iq.wav`, falls inside the 12:00–12:25 session. It was parsed for the conflict check. None of its groups survived the exclusions.
- The times come from the counter clock (1.2 s per counter). The `.cs8` file name carries 17:31:39 with no stated time zone.
- Each labelled group has 5 T1 items (key bytes 11–15). Unlabelled groups are context only.

## Procedure

The build follows registration item 5 (`item5_live_set_rule` in [`registration.json`](../blind-mask-benchmark/method-panel/registration/registration.json)) as implemented by the stage-C live-set builder `work/catchup/next/C/build_live.py`. The builder imports that code; it does not copy it. The import is checked against the hash in stage C's seal.

- **Data units.** Each data unit must pass all four packet CRCs and its own CRC within one Dream record. There is no repair. No packet is taken from another record.
- **Groups.** A group needs CRC-valid data units for phases 0, 1 and 2.
- **Conflicts.** If one (counter, phase) appears with different bytes in any two dumps, the counter is dropped. There were none.
- **Labels.** The text fill crib labels a group when the best phase scores at least 15 of 16. A second phase with a different key at 15 or more makes the group ambiguous; it is dropped. Label = 16 key bytes. Bytes 0–10 are visible; bytes 11–15 are the T1 targets.
- **Context.** Unlabelled complete groups within 750 counters of a labelled session are kept as context.

### Deviations from `build_live.py`

1. The sources are the census `msc.bin` dumps of each recording (38 dumps). They are not registered `live_source` archives. Each dump is hashed and tied to its census manifest and to the release sample hash in `samples.json`.
2. A group must be complete within one recording. Stage C pooled all archives.
3. Captures are formed per recording. Stage C formed sessions over all archives.
4. The K5 decoder check pairs groups within time sessions pooled over all recordings, as `build_live.py` does. See K5 below.
5. Exclusions e–k3 extend stage C's rules a–d (next section).
6. The decoder check runs one process at a time. This does not change its result.
7. Neighbour-key and carousel diagnostics were added. They do not change admission.

## Exclusions and distances

The recordings yield 1,157 complete groups. The exclusions remove 577, leaving 580.

| rule | source | complete groups hit | removed only by this rule |
|---|---|---:|---:|
| a–d | DEV inputs, contrib key ranges ±1500, sealed windows from `split.json`, nov27-dev | 0 | 0 |
| e | live set C counters | 192 | 0 |
| f | session M: counters 43,967,982–43,980,017 from the [prospective README](../prospective-acquisition/README.md), plus counter fields in its committed `seal-M/*.json` | 0 | 0 |
| g | registered `live_source` archives | 216 | 0 |
| h | census inventories (counters only, read only near the S28 recordings) | 477 | 30 |
| i | search of `examples/` and `work/` archives (counter members) | 268 | 0 |
| j | KoryoFront quarantine (counter members) | 0 | 0 |
| k | packet bodies in public archives: working tree and, new in v3, every git object | 437 | 0 |
| k2 | fill-phase tail or derived key in any encoding (new in v3) | 480 | 0 |
| k3 | digests of data units, packets, tail or key; frames printed with masked octets (new in v4) | 115 | 2 |

- Another 98 groups are removed only by rules of the k family together: 94 by k and k2, 3 by k, k2 and k3, and 1 by k and k3.
- Rule h alone removed 93 groups in v3. 63 of them, from 19 November, are now also hit by rule k3 through the data-unit hashes in `dumps/nov19-measured-masks.json`.
- Rule h uses counter sets the census computed over all tracked files. Those files include key archives such as `contrib/kcbsdrm/keys/*.npz`. Only counters are used, and only within ±1500 counters of the S28 recordings. No sealed window or contrib range lies there.

### Rule k: packets in public archives

Rule k drops a complete group if any of its 12 CRC-good packet bodies appears byte-identical in an archive outside the census. It reads Dream `msc.bin` records (only packets whose CRC passes), raw 716-byte data units, and npz `du`/`packets`/`wire` members, also inside gzip or zip. Files are recognised by content, not only by name.

- **v2** searched only the working tree under `examples/` and `work/`.
- **v3** also searches the whole checkout, the `.claude/worktrees` checkouts, and every git blob reachable from any ref: all branches including `origin/main` and `origin/data-*`, all history, and the tag. That is 10 refs, 165 commits and 1,362 blobs; 1,249 blobs were read.
- **v4** also parses pickles. The opcode arguments are read with `pickletools`; nothing is unpickled. Their byte strings are searched for packet bodies at any offset. `work/understand/keystream/groups.pkl` holds 716-byte data units of 155 complete groups as pickle bytes. Rule k did not parse it in v3; rule k2 found 150 fill-phase tails there. All 155 groups were already excluded by other rules, and rule k now hits them too. `work/understand/keystream/K.pkl` names 63 complete-group counters as pickle integers; all 63 are excluded by other rules.
- **Skipped blobs.** 113 blobs were skipped by name, before any read: 14 at `split.json` sealed paths, 16 named after TEST/transfer captures, 9 prediction files, 12 method-panel results, 4 mask-method scripts, 2 score-M files and 56 audio files. A blob that appears at a sealed path is skipped under every path it has.
- **Hits.** 154 working-tree files and 27 git blobs hold packets of complete groups. Only two blobs touch groups of the v2 set, and both exist only on `origin/main`:
  - `examples/receiver-control/known-field-checks/field-1158/receiver/msc.bin` holds packets of all 85 groups of `s28-kiwi-115816-6140-s01`, 22 of them labelled.
  - `examples/receiver-control/sign-iq/field/odd-msc.bin` holds packets of 43288750–43288752; 43288752 is labelled.
- **Why rules g and i missed the ten v1 groups that v2 dropped.** Both rules need the counter, which is carried by packet 3 of the phase-0 data unit. In those archives the counter never reached them:
  - 43288804 and 43288872: the archive had no phase-0 packet at all.
  - 43288805, 43873056 and 43873151: packet 3 was missing.
  - 43872994, 43873062, 43873085 and 43873267: packet 0 failed CRC.
  - 43872866: only packets 1 and 2 of phase 0 are public. Packet 0 failed CRC, and packet 3 was missing as well.

### Rule k2: tail or key in any encoding

Rule k2 drops a complete group if any of the following appears in any working-tree file or git blob:

- its fill-phase tail packet body (packet 3 of the gate's fill phase);
- its 16-byte fill-phase tail (data-unit bytes 698–713);
- its derived 16-byte key;
- key bytes 8–15, which hold every T1 target.

The forms searched are:

- raw bytes and hex (upper and lower case);
- base64 at all three byte alignments, standard and URL-safe;
- integer and float arrays;
- decimal and hex-byte lists;
- bit-unpacked bytes and `0`/`1` characters, and bit-shifted packings;
- gzip and zip/npz members, and JSON strings.

Three places are not searched:

- the quarantine;
- this set's own folder `work/s28new`;
- the sources listed in `seal.json`: the 38 census `msc.bin` dumps, the 7 census merged `data_units.npz` files and the release samples. These hold every tail by construction.

The search code is `work/s28new/s28_patterns.py`, ported from the quarantine verifier's `content4.py`. Nothing derived is printed or written.

- **Positive controls.** The `seal.json` sources hold the fill-phase tail of all 1,157 complete groups. The v2 keys file holds all 187 v2 keys, both raw and as int16.
- **Hits.** 480 groups are hit in 203 files and blobs. Every hit is in raw form: tails or packet bodies, the full key of 17 groups, and key bytes 8–15 of 23 groups. No hex, base64, list, array or bit form was found. Every hit group is also excluded by another rule, so k2 alone removes nothing. The 17 full keys come from census fill-audit files of the 12:09 recording, whose groups are all excluded.

### Rule k3: digests and printed frames (new in v4)

Rule k3 drops a complete group if either of the following appears in any working-tree file or git blob. It uses the same walk and the same exemptions as rule k2.

- **(a) A digest.** The SHA-256, SHA-1 or MD5 of any of the group's data units (716 bytes, and the 714 bytes before the data-unit CRC), its 12 packet bodies, its 12 wire packets (header, body and CRC), its 3 `msc.bin` records, its fill-phase tail, its derived key, or key bytes 8–15. The forms searched are hex in upper and lower case, base64 of the digest (standard and URL-safe), raw digest bytes, and the first 16 hex digits of the SHA-256.
- **(b) Printed frames.** At least 4 distinct frames of the group, printed as rows of 33 octets (mode octet and 32 payload octets) with masked positions. A row may use hex pairs with `??`, `--`, `xx`, `**` or `__` for masked octets, separated by spaces, tabs, commas or colons or not at all, or be a JSON list of 33 items. A row needs at least 16 known octets, and every known octet must equal the frame. A row that fits frames of two groups would count for none. No such row occurred: all 69,420 frames of the 1,157 groups differ in their clear octets.

The row matcher is ported from the v3 rederive verifier's `maskedhex.py`, and the digest forms from the exposure verifier's `xpatterns.py`. That verifier indexed only labelled groups; rule k3 indexes all 1,157 complete groups (767,091 digest patterns).

- **Self-tests,** in memory. A data-unit SHA-1 in upper-case hex, a wire-packet MD5 in base64 and a raw fill-tail SHA-256 are found; the same digests with one byte changed are not. Five masked text rows and five JSON rows match their groups; the same rows with one clear octet changed match nothing. Pickled data units, as protocol-4 bytes and as a protocol-2 numpy array, give all 12 packet bodies to rule k.
- **Hits.** 115 complete groups are hit in 113 files and blobs: 85 working-tree files (39 in the main checkout, the rest in `.claude/worktrees` copies) and 28 git blobs. 111 groups are hit by a digest and 17 by printed frames. Every digest hit is a SHA-256 in hex (or its 16-digit prefix) of data units; a few files also hold SHA-256 hashes of wire packets or `msc.bin` records. No SHA-1, MD5, base64 or raw digest was found, and no digest of a tail or key.
- **Newly removed: 2 groups, from one blob.** `origin/main:examples/receiver-control/sign-iq/field/original-fields.json.gz` (blob `2e4b0eeebe`) holds the data-unit SHA-256 of labelled group 43872048 and prints 60 of its frames. It also prints frames of context group 43872052; 55 of them match with at least 16 known octets (the v3 verifier counted 56). The other 113 hit groups were already excluded by rules e–k2.

### Census quarantines

The census quarantines hold the census's own keys for these same groups. They are reported, not excluded.

### Distances

| distance (counters) | value |
|---|---:|
| nearest sealed TEST/transfer window (from `split.json` metadata) | 85,194 |
| nearest contrib key range ±1500 | 90,099 |
| nearest nov27-dev band | 3,406 |
| nearest session-M counter | 94,709 |
| nearest live-set-C counter | 1 |

### Same hour as live set C

Live set C comes from other recordings made during two of the same broadcast hours. No S28 counter equals a live-set-C counter. Several are close:

- All 6 groups of the 19 November capture (1 labelled) lie inside the span of C session `live-s01-43288719`.
- 1 group of the 12:00–12:25 session (unlabelled) lies inside the span of C session `live-s03-43872777`. 191 groups of that session (56 labelled) lie within 750 counters of the span.

The two sets therefore share broadcast content and timing. Their results must not be read as independent samples of the same hour.

### The receiver workstream on `origin/main`

The other workstream on `origin/main` publicly uses the 2026-11-27 KiwiSDR recordings. Its field test of the 11:58:16 recording names counter `43871935` as its public field-test counter. The receiver output and the sealed radio forecasts of that workstream name many S28 counters, with target bytes masked as `??`.

- **Excluded because of it.** The receiver `msc.bin` of that field test holds the packets of every group of the 11:58:16 recording, so rule k drops that capture: 85 groups, 22 labelled. Its sign-iq `odd-msc.bin` holds 43288750–43288752, which rule k also drops; 43288752 was labelled.
- **Excluded in v4.** Its sign-iq `original-fields.json.gz` holds the SHA-256 of all three data units of labelled group 43872048 and prints the clear octets of its frames and of context group 43872052, with the encrypted positions masked as `??`. It also holds a peer receiver's rule forecasts for word bits 8–9 at four slots of 43872048. None of this gives the target bytes, but rule k3 drops both groups.
- **Files that name S28 counters.** Four files, all only on `origin/main`, name v4 groups by counter. They hold counters, hashes and masked fields only. Rules k2 and k3 searched them, decompressed. Apart from the two groups that rule k3 drops, they hold no tail, key, data-unit digest or printed frame of any complete group.

  | file on `origin/main` | v4 groups named | labelled |
  |---|---:|---:|
  | `examples/receiver-control/sign-iq/field/inputs-and-exposure.json` | 226 | 67 |
  | `examples/receiver-control/sign-iq/field/original-fields.json.gz` | 161 | 47 |
  | `examples/receiver-control/sign-iq/field/sign-comparison.json` | 161 | 47 |
  | `examples/receiver-control/real-if/historical.json` | 2 | 0 |

  - `inputs-and-exposure.json` names 161 groups of the 12:00:34 recording and 65 of the f8min recording. The f8min ones are among the counters 43859816–43859888 that it lists as `additional_development_ids`.
  - `historical.json` names the f8min context groups 43859816 and 43859888, as counters only.
  - Together, all committed files name 227 of the 580 v4 groups (67 labelled). A fifth blob, a timing CSV on `origin/data-nov28-1300-iq`, matches two counters only as sample offsets.
- **Public IQ of the 12:15:02 recording.** `origin/main` holds 12 kHz IQ FLAC slices of `10min-2026-11-27T12_15_02Z_3205.00_iq.wav`: `examples/receiver-control/direct-octet/field/` (120–240 s), `examples/nov28/clear-evs-controls/iq/` (240–360 s) and `iq-mlc4/` (360–420 s), `examples/receiver-control/on-air/` (480–540 s), `examples/receiver-control/phase-anchors/field/` (540–600 s), and `examples/nov28/packet-bit-repair/field-3205-iq12.flac`. Their input files declare PCM byte-identical to the release sample. Both labelled groups of `s28-kiwi-121502-3205-10min-s01` lie in the phase-anchors slice. The slices are copies of a release sample, which is this set's own public source, so they are documented and not excluded.
- **Scoring.** The S28 set is scored only by the frozen mask methods. It must not be used to score that receiver, which has already seen these recordings.

## K5 decoder check

Each labelled group's 15 role-0 frames are decoded alone with key bytes 0–10 by the traced decoder. The wrong-key control uses the key of the labelled group half the time-session list away.

| time session | labelled | role-0 frames | flags with true key | control flags |
|---|---:|---:|---:|---:|
| `2026-11-19T09:35Z..09:35Z` | 1 | 15 | 0 | no control: one labelled group, no partner |
| `2026-11-27T07:55Z..08:03Z` | 106 | 1,590 | 0 | 303 of 1,590 (19.1%) |
| `2026-11-27T12:00Z..12:25Z` | 56 | 840 | 0 | 103 of 840 (12.3%) |
| **pooled** | 163 | 2,445 | **0** | **406 of 2,430 (16.7%)** |

- `stage_c_rule`: PASS. The registered rule needs a true-key flag rate of at most 1% and a pooled control rate of at least 10%.
- `zero_label_flags`: true.
- `verdict`: PASS. As in the session-M class-A seal, it requires both of the above.

### Diagnostics

These do not change admission.

- **Neighbour keys, gate.** Each key was scored on the tails of groups 1–3 counters away in the same recording (932 trials) and on every other labelled group (26,406 pairs). No trial reached the gate; the highest score was 11 of 16.
- **Neighbour keys, decoder.** The key of the next or previous labelled group raised flags on 15.1% and 13.5% of role-0 frames.
- **Duplicate keys.** None among the 163 labelled groups.
- **Carousel text repeats.** 154 groups have an informative block of bytes 8–15. In 130 of them, at least one decrypted block recurs at a counter at least 20 away. Two null tests gave no recurrences:
  - the key of the next labelled group: 0 in 324 trials;
  - the true key with one byte (byte 14) changed: 0 in 260 trials.

## Reseal history

### v3 → v4

The v3 seal (SHA-256 `0ec4979d…1ccc`) held 582 groups, 164 labelled and 820 T1 items. v3 was superseded on 2026-11-29, before any method read it. Two verifiers returned SEAL_WITH_NOTES:

1. **Data-unit hashes and printed frames (N1).** `origin/main:examples/receiver-control/sign-iq/field/original-fields.json.gz` holds the SHA-256 of the three data units of labelled group 43872048 and prints the clear octets of the frames of 43872048 and of context group 43872052. These do not give the target bytes, but no rule covered them. New rule k3 drops both groups.
2. **README fixes (N2–N5).** The README now gives the missing phase-0 packet 3 of 43872866; names the four `origin/main` files that name S28 counters, with per-file counts; says that `groups.pkl` holds packet bodies in a pickle, which rule k now parses; and documents the public IQ slices of the 12:15:02 recording.

The result is 2 groups dropped and none added, both of `s28-kiwi-120034-6140-s01`: 43872048 (labelled) and 43872052 (context). Rule k3 hits 113 other groups, all already excluded. All v3 files are kept as `work/s28new/*.v3.*`, with their v3 hashes listed in `seal.json` (`superseded_v3`); the quarantine-scan files did not change.

### v2 → v3

The v2 seal (SHA-256 `fd7fdf60…e172`) held 670 groups, 187 labelled and 935 T1 items. v2 was superseded on 2026-11-29, before any method read it. Two independent verifiers returned DO_NOT_SEAL, for these reasons:

1. **Tick-addressed tail plaintext (B1).** Two census files, `widerate/f8min/decode/keys/segments.json` and `widerate/f8min/keys-phrases/segments.json`, held tail plaintext addressed by tick (tick // 3 = counter). That gives the key of labelled group 43859898. The v2 quarantine scan matched only 8-digit counters. Both files are now quarantined, and the scan was extended (see Quarantine move).
2. **Packets on `origin/main` (B2).** Committed archives on git ref `origin/main`, not in the working tree, held fill-phase tail packets of labelled groups. Rule k had walked only the working tree. It now walks every git object.
3. **New rule k2.** It covers tail and key content in any other encoding.

The result is 88 groups dropped and none added:

- all 85 groups of `s28-kiwi-115816-6140-s01` (22 labelled);
- 43288750, 43288751 and 43288752 (43288752 labelled).

All 88 are hit by both rule k and rule k2. All v2 files are kept as `work/s28new/*.v2.*`, with their v2 hashes listed in `seal.json` (`superseded_v2`).

### v1 → v2

A first seal (v1, SHA-256 `f6fc2d1e…cc24`) held 680 groups, 191 labelled and 955 T1 items. v1 was superseded on 2026-11-29, before any method read it. The reasons:

1. Ten included groups had packet bodies byte-identical in tracked or registered archives: labelled 43288804, 43288872, 43872866, 43872994; context 43288805, 43873056, 43873062, 43873085, 43873151, 43873267. Rule k removed exactly these ten.
2. The K5 control paired groups within per-recording sessions. v2 pairs within time sessions, as registered. v1's pooled control rate was 19.5%.
3. Census files with candidate keys for the S28 counters were still in the work tree. They were quarantined.
4. The session-M exclusion read the session-M label folder. v2 uses only the committed README range and seal manifests.
5. Documentation gaps: the rule-h description, a rule-h name check that could never match, the list of imported functions, and the missing conventions block.

The v1 builder had also been edited and re-run once after the diagnostics were added. The v1 seal hashes that edited builder. All v1 files are kept as `work/s28new/*.v1.*`, with their v1 hashes listed in `seal.json` (`superseded_v1`).

## Quarantine move

131 census files are in `/home/user/quarantine/census-s28-keys/`, with their paths kept:

- **v2: 77 files.** 56 `groups.npz` files and 21 `tail_fill_audit/candidates.json` files. They held fill-crib candidate keys, candidate masks, idle keys or tail plaintext for S28 counters.
- **v3: 54 files.**
  - the two tick-addressed f8min `segments.json` files (B1);
  - 52 census salvage copies of the S28 recordings' data units: 20 `data_units.npz` and 20 `packets.npz` from the Kiwi census runs, 4 merged `packets.npz`, and 8 `data_units.npz` from the widerate decode and pass folders of f8min and cs8_173139. They hold the fill-phase tails, which equal the key XOR 0xBB, and are not `seal.json` sources.

What the v3 scan (`work/s28new/quarantine_scan.py`) reads:

- **npz:** member names, and the counter or tick members.
- **JSON:** field names, integers, and numbers inside strings and keys. It also checks hex and base64 runs in string values, except fields named like hashes.
- **Text:** 8–9 digit numbers, and hex and base64 runs.
- **`msc.bin`:** the phase-0 counter field of each record.
- **pkl:** the opcode stream only; nothing is unpickled.
- **npy:** the header only.

A number addresses a group when it equals the counter, or when it has 9 digits and number // 3 equals the counter (a tick). The scan also searches every file, in memory only, for each covered group's derived key, fill-phase tail, tail packet body and tail plaintext, in the encodings of rule k2.

- **Coverage.** The scan covers the 680 counters of the v1 set, a superset of the v4 set. It reads all of `examples/` and `work/` except the benchmark tree, method and prediction outputs, the session-M label and scoring folders, session E, the EVS reference source and this set's own folder. Audio files are not read.
- **Move rule.** A file is moved when it holds a covered key, or a covered tail or plaintext together with that group's counter or tick. A file is also moved when it has key or plaintext fields, or hex or base64 runs, and covers an S28 counter.
- **After the move.** A re-scan finds nothing more to move.
- **Not moved.** The `seal.json` sources and the files the builder reads stay in place. Tracked `examples/**/msc.bin` archives and three `msc.bin` dumps of another workstream under `work/catchup` also stay; rules k and k2 drop their groups. 40 files only repeat carousel plaintext without addressing an S28 group. They are reported, not moved.
- **This set's own key files** stay in `work/s28new/`, which no method reads: the truth file, the keys sidecar, and their v1, v2 and v3 copies.
- **Records.** No moved file is a sealed source of this set, and none is tracked by git. `work/s28new/quarantine_moves.json` lists each original path with its SHA-256. The quarantine `MANIFEST.json` adds sizes, member names and reasons. The v2 manifest is kept beside it as `MANIFEST.v2.json`.

## Scoring rules

These rules are fixed before any score exists.

- Score each frozen mask method once on `s28-new`, with the thresholds already registered. No tuning on this set.
- Use the set only for the frozen mask methods. Do not use it to score the `origin/main` receiver workstream.
- Report results per capture and per time session, with the pooled total beside them.
- Run each method's wrong-group control as registered.
- Never pool `s28-new` with any other set (DEV, live set C, `pro-M-A`, `pro-M-B`).
- Before scoring, check that the label files still match the hashes in `seal.json`.

## Scoring results

- The four frozen mask methods were scored once on this set on 2026-11-29, under the run plan [`score/run_plan.json`](score/run_plan.json) (`dea1e3ab…af7c`, committed in `09efef1`). This updates "Methods run on the set: none" above. Full results: [`score/results.md`](score/results.md).
- All 17 jobs finished with rc=0 between 07:01:46Z and 08:19:00Z. The 17 sealed files matched `seal.json` before the run, after it and after scoring. Truth was first read after every prediction file was hashed. An adversarial review re-derived the numbers: results stand, with corrections.
- **R1 is retracted.** Params top-1 is 0.292 [0.252, 0.334], below the 0.40 line. Part of the drop is composition: 68% of the groups are 0x5x groups, where params scores 0.216 as on earlier sets. Outside them it scores 0.454, against 0.64–0.73 on earlier sets, on 52 groups mostly from one capture.
- R2 is not evaluable for any method (params 39/39, CP95 lower 0.910). R3 holds for rule-prior, params and learned-disc; acoustic's is retracted on 10/11 bits. R4 raises no flag (highest control 0.025). The label check found no label that looks wrong.
- Results are reported per capture and per time session, with the pooled total beside them. The set was not pooled with any other set, and the `origin/main` receiver workstream was not scored on it.
