# Placement of a second registered block (2026-12-06): nothing placed tonight

Rule (SCOUT.md, frozen before any scout data): a registered block is placed on the hours at which at least one band at
least one site gave 30 percent or more of the possible data units in the nearest scout round; both bands and both sites
are recorded in the block regardless. Rounds are not extended or repeated to chase a result.

Scout round 4 (15:45:42 to 15:56 UTC, `scout-r4.csv`, development data, not registered). It is the last of the four
rounds (the scout's 40 minutes of connection are now used). Data-unit share of the possible 150 per minute:

| channel | seconds received | in-band power (dB over floor) | decode | share |
|---|---|---|---|---|
| edo-6140 | 594 | 14.5 to 14.6 | no lock | 0.00 |
| jl1edu-6140 | 574 | 10.2 to 12.0 | no lock | 0.00 |
| edo-3205 | 600 | 0.3 | no lock | 0.00 |
| jl1edu-3205 | 571 | -0.3 to -0.1 | no lock | 0.00 |

No channel reaches 0.30. The 3205 kHz channels show an empty band (in-band power at the floor). The 6140 kHz channels
show 10 to 15 dB in band at both sites, against 19 to 27 dB in round 3 when KCBS decoded; something occupies the
band but the receiver does not lock. It is not identified, and nothing was listened to (SCOUT.md measures numbers only).

Application of the rule. For every hour from 16:05 UTC today the nearest scout round is round 4, and no channel
qualifies in it, so **no block is placed tonight and none was started**. Round 2 (20:40 UTC on 2026-12-05) cannot place the
late evening hours: no segment of it was long enough to decode (about 50 s in total per Edogawa channel, the in-band
power at 3205 kHz was 27 dB there, and JL1EDU gave no file); it is also farther in time from tonight than round 4.
The last sentence of the rule (no round reaches 30 percent anywhere) does not apply: round 3 qualified.

Open for the owner (this note does not decide it). The rule says "the hours" and "the nearest scout round" without saying
whether nearness is counted in absolute time or in time of day. Block 1 (08:55 to 14:55 UTC on 2026-12-06) was placed on the
hours of round 3. A second block on the same hours of 2026-12-07 would be a second night, which the programme rule needs
(at least two sessions), and round 3 is the only round taken at those hours of the day; but by absolute time round 4 is
nearer to 08:55 UTC tomorrow than round 3 is. Which reading governs is a placement decision that changes what is registered.

Correction to `placement-block1-2026-12-06.md`: that note said round 4 was not run. It was run on 2026-12-06 at 15:45 UTC,
under the owner's answer of 2026-12-06 that covered scout rounds 3 and 4.

This note records a placement decision only and enters no reported number.
