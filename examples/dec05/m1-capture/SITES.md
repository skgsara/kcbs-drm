# Receiver survey for the M1 capture (2026-12-05)

Public listings only; nothing was connected to. Compiled by a research subagent from the kiwisdr.com listing mirror
(`rx.linkfanel.net`, snapshot 2026-12-05 17:49 GMT), Receiverbook, the UberSDR directory API and the WebSDR.org list.
**I recomputed the distances (haversine to Pyongyang, 39.04N 125.76E) and checked that this container cannot reach the
candidate hosts; everything else below is the subagent's report and is unverified by me.** Tags: (L) listed, (I) inferred.

| receiver | where | km to Pyongyang | note |
|---|---|---|---|
| **JL1EDU, 7L4IOU** (UberSDR, in use) | Yokohama, Edogawa | 1,290 / 1,299 | the only UberSDR instances in East Asia (L); 48 kHz I/Q |
| DS1TUW (KiwiSDR v1.808) | Seoul | 204 | closest; "DigiSkimmer running" in its name; Receiverbook only, status uncertain |
| **HL5NTR "8ch"** (KiwiSDR v1.902) | Daegu | 429 | the March receiver; DRM-tagged, best listed SNR in the region; 8 slots, listed full (8/8); ⏳ time limits |
| HL5NTR "4ch" | Daegu | 429 | same site, 4/8 in use, ⏳ limits |
| HL3AMO #1, #2 | Daejeon | 325 | 6 and 3 slots, both full; ⏳ limits |
| Oita, JH4SBD, JK4FBX, JA4YUF, JQ3JPN | W. Japan | 785–985 | ~1.3–1.6× nearer than Tokyo; most ⏳ limits; JH4SBD lists no limit flag |

- No UberSDR, KiwiSDR, WebSDR or OpenWebRX is listed in Primorye, Khabarovsk, NE China or Mongolia on the four directories read
  (absence from public listings only). OpenWebRX Daejeon (6K0FM), Shanghai and Irkutsk WebSDR do not cover 3.2/6.1 MHz (L).
- **KiwiSDR I/Q is 12 kHz per channel (about ±6 kHz) (L, source).** A ~10 kHz DRM signal fits but sits near the filter
  edges (I). The March HL5NTR dumps in this repo were decoded from such a recording, so it has worked.
- ⏳ means the owner set an inactivity and/or a 24-hour per-IP time limit; the numbers are not listed (L). An all-night
  recording may be cut off; a "user exemption password" exists that only the receiver's owner can grant (L). Asking an
  owner is a personal contact, the owner's call.
- **Blocked here:** this container cannot reach `hl5ntr*`, `ds1tuw`, `hik.iptime.org` (connection refused/blocked by the network
  policy); the listing mirror `rx.linkfanel.net` is reachable. Using any of them needs (1) an allowlist change you approve,
  (2) a Kiwi I/Q client, which this repo does not contain (the public `kiwiclient` would have to be added), (3) the owner's
  yes per host, and (4) a decision about time limits. **Nothing has been connected to or requested.**
