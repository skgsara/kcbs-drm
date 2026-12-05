# Soft combining across receivers on December 4 — plan (committed before any December-4 cell trace exists)

Development study, descriptive, decides nothing registered. Written 2026-12-05 **before** the two December-4
receivers' MSC cell traces were produced, and before any soft-combined output on December-4 data was seen.
Listener v3 stays frozen. Sealed `contrib/kcbsdrm/reference|keys` are not touched; no stream audio or raw
recording enters the repository.

## Question and kill

[`iq-only-roadmap.md`](../../../docs/iq-only-roadmap.md) item 1 and the
[Mythos next-direction memo](../../../docs/consult/mythos-next-direction.md) (section C, step 2): the data-unit
union across two receivers is measured (+51 % complete groups). **Does combining the two receivers' equalized
MSC cells before the channel decoder recover CRC-valid data units that neither receiver decodes alone and that
the union does not already hold?**

**Kill (fixed in advance, from the roadmap):** soft combining is dropped as a coverage lever for the live path if
it adds **fewer than +10 % data units over the union**, measured as below. (The DU-level union stays the live
default either way.)

**Prior, written down before the data** (so the result can be read against it): on the one real pair measured so
far (Nov 28 12:32 UTC, 73 witnessed row pairs) cell combining gave 73/73 data units against 71/73 for pooling
intact packets (+2.8 %), on rows selected for having a packet both sites decoded. December 4 is weaker reception
and the rows are not pre-selected, so I expect a larger relative gain than +2.8 % but, because both receivers sit
in the Tokyo area and fade together, **more likely below +10 % than above**. This is a guess, not a bound.

## Frozen pieces (not tuned on December 4)

- **Observer and combiner:** the pinned Dream (`895658c5…`) with `examples/nov28/same-6140-1232/diversity/observer/dream-msc-observer.patch`;
  the combining rule is `scripts/drm_msc_cells.combine` (weights = block SNR × channel gain², cell shift 0);
  the channel decoder is the stock 16-QAM harness built from `fusion/harness.mk`. The rebuilt chain reproduces
  the published Nov-28 result byte for byte (trace hashes, `metrics.json`, `proof.json`, both `.msc.bin`).
- **Receiver configuration for the cell traces:** the published cold pass, `Dream.ini` `freqint=2 timeint=1
  modmetric=0 mlciter=1`, `-c 6 --sigsrate 48000 -m 1 --mlciter 1`, one pass per recording.
- **Acceptance rule for a soft-gained unit:** the existing `drm_diversity.resolve_row` rule — a soft packet counts only if the
  pooled whole data unit passes its own transmitted CRC; any conflict with an already CRC-valid packet rejects
  the row's soft candidates; no existing CRC-valid left packet may change.

## Data

The five 6140 kHz recordings of the probe that overlap 22:00–22:30 UTC (restored from `data-dec04-streams`, PCM
SHA-256 equal to the recorder receipts): JL1EDU `220059Z`, `222105Z`; Edogawa `214752Z`, `220757Z`, `222802Z`.
Receiver pairs with overlapping coverage (UTC): JL1EDU 22:00:59 × Edogawa 21:47:52 (22:00:59–22:07:52),
JL1EDU 22:00:59 × Edogawa 22:07:57 (22:07:57–22:20:59), JL1EDU 22:21:05 × Edogawa 22:07:57 (22:21:05–22:27:57),
JL1EDU 22:21:05 × Edogawa 22:28:02 (22:28:02–22:30:00): about 1,725 s with both receivers recording.

**Both-covered counters.** Counter *c* is placed by the counter clock `T(c) = 1795934381.232 + (c − 44,000,000)·1.2 s`
(`analyse_probe.py`). A group counts as *both-covered* if both recordings' sample spans (receipt start +
sample count / 48,000) contain `[T(c)+2.0, T(c)+5.0]` s. Every count below is restricted to both-covered
counters, so stretches where only one receiver recorded do not dilute or inflate anything.

## Baselines (all on both-covered counters)

| name | what | role |
|---|---|---|
| **U1** | DU-level union, by (counter, phase), of both receivers' **full** transports (`keyed_listen.py` reruns: multi-profile receive, fade/narrow-line passes) — the live default | **primary baseline** (the roadmap's "union") |
| **U1c** | the same union built only from the two receivers' **cold single-pass** observer dumps (`msc.bin`, salvaged by `salvage_msc_packets.py`) | same-pass control: isolates what soft combining adds to *one* pass |
| **U2** | packet-level hard pool on aligned rows (`drm_diversity.resolve_row` without the soft candidate) | what pooling intact packets already gives |
| **SOFT** | U1 ∪ every complete CRC-valid DU produced by soft combining, coordinates assigned by salvage of the combined left-chronology MSC dump | candidate |

**Unit.** A *unit* is a complete 716-byte data unit with a valid transmitted DU CRC and an assigned
(counter, phase). The headline is **units**; **complete groups** (all three phases) are reported beside it because
a group is what the key solver and the listener use.

**Primary statistic (the kill):** `(|SOFT| − |U1|) / |U1|`, both on both-covered counters, pooled over the four
pairs and also per pair. A soft-gained unit is one whose (counter, phase) is absent from U1 (a coordinate
already in U1 must carry identical bytes, else the unit is a **conflict**, reported, not credited).
**Secondary:** the same against U1c; complete groups gained over U1; units gained over U2.
Symmetric runs: every pair is combined with each site as the reference chronology (left), the two runs are
unioned, and the per-run counts are also reported.

## Alignment

- **A0 (published):** `drm_row_alignment.witnessed_pairs` — rows paired only through a unique, identical,
  CRC-valid packet at the same ordinal at both sites. This needs a packet valid at both sites, so it excludes
  rows one receiver lost entirely, exactly where cell combining could help most.
- **A1 (added here, labelled as such):** between two consecutive A0 pairs `(i1, j1)`, `(i2, j2)` with
  `i2 − i1 == j2 − j1` (both receivers kept lock and emitted one row per frame in between) the intermediate
  rows are paired at constant offset; nothing is extrapolated outside the anchors. A wrong A1 pairing cannot
  create a unit (the DU CRC fails); it can only waste an attempt. **Validation before use:** leave-one-out over
  interior A0 pairs — remove each, predict it from its neighbours, report the hit rate; report how many extra
  row pairs A1 adds and the share of both-covered airtime they represent.
- The headline is reported twice: A0 only, and A0 + A1.

## Controls

- **Shifted peer:** each pair is re-combined with the peer shifted by ±1 block and by ±1 cell; the number of
  soft-gained units must be **0** (the Nov-28 calibration showed a shifted block can return a whole DU that is
  merely the displaced peer row, which is not new content: it is counted only if its bytes are absent from both
  receivers' own transports).
- **False-accept arithmetic:** every soft candidate must pass a packet CRC16 and then the whole-DU CRC16
  (≈ 2⁻³² per attempt); the number of attempts is reported so the expected false-accept count is stated.
- **Hard decisions preserved:** every CRC-valid packet of the reference receiver survives unchanged (the driver already raises otherwise).
- **No tuning:** nothing in the combiner, weights, rule or windows is changed after seeing December-4 output. A defect in the driver
  (not in the rule) is fixed and re-run, with the fix and both outputs recorded.

## Report

Per pair and pooled: rows per receiver, rows paired (A0, A1), rows where both receivers decoded ≥ 1 packet,
packets and DUs (U1c, U2, soft), units and complete groups against U1, the kill ratio with a 60-second-block
bootstrap interval, controls, skip reasons from `soft_candidates`. State plainly whether the +10 % kill is met,
and the A0-only versus A0+A1 difference.

## What follows

- **Survives (≥ +10 % units):** wire cell combining into the realtime path after the DU union (a Dream cell-trace
  mode in the live receiver; both receivers' cells must reach one place, which is a heavier requirement than shipping data units).
- **Killed (< +10 %):** keep the DU union as the coverage lever; record the number; the remaining coverage options are partial-group
  keying and receiver placement. Soft combining stays a possible later add-on, not part of M1.
