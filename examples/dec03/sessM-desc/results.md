# Session M, descriptive v3 run · results (development evidence; 2026-12-03)

Session M is opened, so nothing here could pass or fail v3. [`run.sh`](run.sh) applies the frozen capture
harness (`examples/dec03/capture`), unchanged, to two session-M segments with valid speech passages:
seg01 (2026-11-28 20:27 UTC, 673 s) and seg02 (20:43 UTC, 3,500 s). The AM reference is the 6100 kHz
channel at −22 kHz in the same Edogawa recording.

**Result: no evaluation. The frozen alignment check voids both segments.**

| segment | AM reference | coarse peak correlation | runner-up beyond 0.5 s | void? |
|---|---|---|---|---|
| seg01 | `am_envelope.py` (frozen) | 0.130 at −15.17 s | 0.092 at −5.23 s | yes (< 0.30) |
| seg01 | same, 87 Hz beat notched | 0.131 at −15.17 s | 0.090 at −5.23 s | yes |
| seg01 | `am_sync.py` (coherent, carrier at 0 Hz) | 0.128 at −15.17 s | 0.117 at +23.07 s | yes |
| seg01 | coherent on the −87 Hz carrier | 0.142 at −15.17 s | 0.098 at −5.23 s | yes |
| seg02 | `am_envelope.py` (frozen) | 0.082 at +5.55 s | 0.080 at +29.42 s | yes |
| seg02 | same, 88.2 Hz beat notched | 0.084 at +29.42 s | 0.080 at +5.55 s | yes |

On November 28 the same search gave 0.686 against a runner-up of 0.202.

Both full runs ended "alignment void: nothing scored" (seg02 at about 15:10 UTC, as its pre-check said).

**Later diagnosis ([capture amendment 2](../capture/amend2/amendment.md), section 2).** KCBS's own 6100 kHz
carrier sits about 55 Hz low (−54 Hz in the November 28 file, −57 Hz in session 1). In session M's
recordings no line near −55 Hz shows: it is at least 40 dB below the strongest line. The two carriers
analysed below belong to other stations, whose programmes differ from the DRM's. So the void verdicts
are correct. Separately, run.sh's `--centre 0` ignores a late first group. seg01's first group starts
about 3.6 s into its recording, and seg02's up to 46 s in. Neither changes the verdict, because the
programme carrier is absent.

**What the AM channel holds.** It has two carriers of similar strength:
- one at the tuned 6100 kHz;
- one 87 to 89 Hz below it, 1.3 dB stronger in seg01 (`am_sync.py`'s receipt). This second carrier
  drifts.

Envelope detection leaves an 87 to 89 Hz beat holding 30 to 47% of the in-band power.

**Neither carrier carries audio that tracks the DRM programme closely enough to align.** Notching
and coherent detection on either carrier leave the correlation at 0.08–0.14. The likely causes are:
- co-channel interference that swamps the simulcast at Edogawa in those hours;
- or a 6100 kHz programme that is not the DRM programme then.

The alignment check exists for this case. It voids the run before any listener output is scored.

**Consequences.**
- **The frozen capture protocol is not amended.** `am_sync.py` was tried on this development data and
  does not fix it, so it is kept only as an exploratory script.
- **Session 2 covers the same morning hours.** It records JL1EDU's 6100 kHz as well as Edogawa's, and
  the frozen rules decide as registered: a void alignment means no evaluation.
- The v3/v1 listener outputs for seg01 exist (`work/sessM-desc/seg01/{v3,v1}`) and were used only for
  listening clips, not for scores.
