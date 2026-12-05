# Music (TCX20 and HQ) coverage · December 5 development notes

Development work toward covering the transform words (TCX20 `0xFC–0xFF`, HQ `0xF8–0xFA`) of the hidden roles.
Nothing here is registered. Data status: the December 4 streams recordings are development data.

## Cross-airing byte identity: refuted (approach 2 of the music map)

**Question.**
- The DRM aired a roughly 7-minute item twice on December 4, at about 21:18 and 22:15 UTC
  ([probe notes](../../dec04/streams/probe-2000.md)).
- If the DRM played stored EVS bitstreams, the two airings' words would be byte-identical.
- The role phase (slot mod 4) differs between airings, so an exact role-0 word in one airing would then be
  the plaintext of a hidden-role word in the other. That would give exact keys for every re-aired item.

**Test** ([`airing_identity.py`](airing_identity.py), [result](airing-identity.json)). No key is needed.
- It compares the 22 octets that are never masked: the mode byte and the 21 payload octets off the
  `j0..j10` grid.
- First airing: the good frames of the keyed-listener streams of four recordings, 21:00–21:47 UTC
  (`data-dec04-streams` `keyed/`), 3,113 frames.
- Second airing: every received word of three receiver transports, 22:00–22:30 UTC, 43,700 words.
- Lags scanned: 3,451.9 ± 150 s.

**Result.**
- **No byte identity.**
  - 0 non-trivial frames match on all 22 octets at any lag.
  - At no lag do any pairs match on 20 or more of the 22.
  - Kill criterion met: "no lag with more than 50% of words matching on at least 20 of 22 clear octets".
- **The same content was re-encoded.**
  - Mean octet agreement peaks at exactly 3,451.88 s (172,594 slots): 2.9%, against 0.87% for random pairs.
  - Inside the item, the mode byte agrees in 37–54% of pairs per 30 s bin. Outside it agrees in 0–13%.
  - The item is speech (ACELP modes).
- **So the DRM encodes PCM afresh at each airing.**
  - Repeats cannot give keys.
  - They remain usable as content references for reference labelling (approach 7), aligned by content to
    within one frame.
