# Catalogue identification with stable music

The +90° single-IQ output identified the 40-second duet *Longing Is My Happiness* and the 110-second solo *Mother’s Voice* in a blind twenty-track Chromaprint search. The fixed 40-second duet search picked the correct recording at 3.838 s, 0.122 s from the previously determined 3.960 s clock. It searched 26,599 placements. The full solo picked 147.952 s, 0.002 s from its predicted time, over 15,299 placements. Each full recording beat all 99 two-second block-order controls. [Native queries, gaps and signed hashes](queries.json) · [Twenty-track placements, independent integer verification and shuffled controls](fingerprint-results.json)

| Native query | Best catalogue result | Registered clock and controls |
| --- | --- | --- |
| November 19 duet, 40 s | Correct duet at 3.838 s | Passed |
| November 19 solo, 110 s | Correct solo at 147.952 s | Passed |
| First 55 s of solo | Track 12 | Failed |
| Second 55 s of solo | Correct solo at 202.924 s | Passed |
| Adjacent 15 s of solo | Correct solo at 257.895 s | Failed the shuffled-block control |
| November 27 instrumental, 26.4 s | Track 03 | Failed |
| November 27 first and second 12 s | Duet and track 03 | Both failed |

The default listener had identified both solo halves independently. The stable music option missed that first-half result. All eight telephone-band positive controls retained their expected track and time. The recorded programme and its signed carrier remain estimates. The catalogue supplies a post-reception identification check. [Default listener comparison](../../fingerprint-results.json)

To reproduce, use the native projection hashes and frozen catalogue from the parent music fingerprint study. The verifier renders each complete natural radio run through the optional production branch. It verifies native coordinates, gap masks, and the complete 110-second solo production digest before writing search queries and opening the catalogue.

```sh
study=examples/dec01/direct-acoustics/music-donor-spectrum/artist-diversity/half-hop/bass-phase-origin
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 python -B "$study/catalogue/verify.py"
```
