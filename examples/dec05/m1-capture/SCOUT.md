# Scout for the M1 registered capture (development data, nothing registered)

Written 2026-12-05 before any scout data exists. Approved by the owner the same day ("about 1 h in total",
JL1EDU and Edogawa only, 3205 and 6140 kHz). Purpose: place the registered blocks (docs/M1-capture-plan-2026-12-05.md §2,
§9). It decides nothing that is reported as an M1 number and it is never pooled with registered blocks.

## Probes
- Four I/Q channels at once (JL1EDU and Edogawa × 6140 and 3205 kHz), `scripts/record_ubersdr_iq.py` as the
  registered grid recorder uses it, 600 s per round, `--packet-timing`.
- Four rounds, **at most 40 min of connection in total** (inside the approved hour): two in the late Korean
  night (from about 18:40 UTC) and two at the start of the first full night (from about 08:30 UTC next day).
  Each round is started by `scout.sh`; rounds are not extended and no round is repeated to chase a good result.
- Hosts are only the two the owner already approved; the User-Agent is the recorder's usual one.

## What is measured (frozen now)
Per channel and round, from the file alone:
1. receipt fields: sample count, packet-timing jumps, whether the target length was reached;
2. in-band power of the 10 kHz DRM band against the median of the out-of-band floor (Welch, 48 kHz, in dB);
3. after one cold receiver pass (`scripts/keyed_listen.py`): CRC-valid data units per minute out of the 150 possible,
   complete groups, groups keyed, and the clear mode-byte mix (`mode_mix.py`, 60 s windows).
No audio is listened to and nothing is tuned: the numbers only say which band is open at which hour.

## Placement rule (frozen now)
A registered block is placed on the hours at which at least one band at least one site gave ≥ 30 % of possible data
units in the nearest scout round; both bands and both sites are recorded in that block regardless. If neither band
reaches 30 % in any scout round, the first block starts at the start of the night and the plan reports that.

## Hygiene
Raw I/Q stays in `work/` (gitignored, never committed). Only the small report CSV and this note are committed.
