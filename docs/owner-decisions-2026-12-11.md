# Owner decisions, 2026-12-11

Decisions the owner made on 2026-12-11, recorded with the owner's words. Each entry says what it changes. Items not
listed here are still open (see the M1 Registered Report, section 10).

## 1. Licence of the shared decoder (M1 report D6)

- **Decided:** new shared code `libkcbs-core`, `libkcbs-keys` and `kcbsd` under **GPL-2.0-or-later**; the EVS plug-in
  wrapper (the one file that links against the user-built 3GPP EVS decoder) and the KCBX wire-format header and spec
  under **MIT**; the existing research code in this repository stays **GPL-3.0-only** for now.
- **Owner's words:** "yes, I agree with you" and "I agree with your recommandation" (answering the recommendation
  above).
- **Why (from the recommendation):** every upstream host on the list accepts GPL-2.0-or-later code (Dream GPL-2+,
  KiwiSDR's embedded Dream GPL-2+, DecDRM GPL-2+, SDRangel GPL-3+, OpenWebRX+ AGPL-3 glue with the decoder behind a
  pipe), and it keeps improvements to the decoder open; MIT at the two boundaries avoids a GPL linking exception for
  EVS and lets any program interoperate with KCBX.
- **What it does not change:** code from KoryoFront (no licence) and martynw (`contrib/kcbsdrm`, GPL-3.0) is not
  relicensed and stays out of the new core (two-person clean room); EVS and FDK-AAC are never distributed; licences of
  model weights and training data are separate decisions. Not legal advice.
- **Still open:** a GPL-2.0-or-later grant on `scripts/group_text_keys.py` through a separate notice file (the file is
  frozen and hash-pinned and is not edited).

## 2. PWxDev/kcbs2-drm-player crediting this project

- **Owner's words (relevant part):** "I'm fine with their credit of our project".
- **Effect:** no action on their attribution. Their numbers on our registered blocks are still not independent
  confirmations (they used those blocks and our masks in development), and no agent on our side reads their
  `core/*.cpp` or embedded data headers (clean room).

## 3. Upstream care with EVS and FDK-AAC

- **Owner's words:** "it's their project, we want to make our contribution to upstream so we will have to be careful
  with upstream policy and 3gpp evs, fdk-aac license".
- **Effect:** confirms the desk study's rule: no EVS source or binary in anything we distribute or propose upstream
  (users build EVS themselves through the MIT plug-in wrapper), and no FDK-AAC (not needed for KCBS).
