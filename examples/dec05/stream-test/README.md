# Registered-capture probe prep (2026-12-05)

Prep tools for the registered-capture / alignment probe (the paused 07:00 KST test). The probe itself is
time-gated — it needs a live KCBS HLS stream recorded over a chosen window and a simultaneous IQ capture to
register against — so this directory holds only the two **reference/alignment tools**, validated and ready for
when a recording exists. No stream audio or IQ is committed here (raw recordings stay off `main`, per the data
policy); these scripts take paths as arguments.

## Tools

- [`ref_runs.py`](ref_runs.py) — decode one recorded HLS stream (`hls_record.py` layout) into a mono WAV on its
  **program-date-time (PDT) clock**, like [`../reflabel/ref_audio.py`](../reflabel/ref_audio.py) but **tolerating
  sequence gaps**: each unbroken run of segments is decoded on its own and placed at its first segment's PDT, with
  zeros between runs so no spurious alignment forms across a gap. `OUT.json` records `t0` (PDT epoch of sample 0),
  the runs, and each run's decoded length vs its PDT span. With a single gap-free run its samples equal
  `ref_audio.py`'s output for the same span (so it is a strict generalisation).

      python ref_runs.py STREAM_DIR FROM_UTC TO_UTC OUT.wav [--rate 32000]

- [`align_fast.py`](align_fast.py) — [`../reflabel/align.py`](../reflabel/align.py) with the masked cross-correlation
  computed by **FFT**, so wide lag ranges (whole-minute search spans) are tractable. Same features, windows, mask,
  peak pick, parabolic refinement and output fields as `align.py`; only the per-lag correlation is done with FFT
  sums. Lags whose reference span leaves the reference get `r = -1`, as in `align.py`.

      python align_fast.py KEYED_DIR REF.wav OUT.json [--lmin 0 --lmax 400 --win 480 --hop 240]

## Validation

`align_fast.masked_corr_fft` is **numerically equal** to `align.masked_corr` (the trusted loop): a synthetic check
over 5 random (window, bands, lag-range) trials gives max absolute difference ~5e-8 (float rounding), well under
1e-4. `ref_runs.py` reduces to `ref_audio.py` on a gap-free span by construction. Both scripts parse and import
against the live `../reflabel` modules.

## How these fit the probe

The registered-capture probe tests whether the hidden-key timeline recovered from a **raw-IQ** capture aligns to
the independently recorded broadcast audio — the end-to-end "decode from IQ" check the roadmap's top goal needs.
`ref_runs.py` builds the broadcast reference on the PDT clock (gap-tolerant, because a live HLS pull drops
segments); `align_fast.py` registers the IQ-derived keyed timeline against that reference over a wide lag search.
When a recording window is available, run `ref_runs.py` over it, then `align_fast.py` with the keyed-timeline
directory, and read the lag stability (`L`, `r`, `r2`) across windows.

**Status:** prep committed and validated; the live probe remains pending (needs a recorded stream window + IQ
capture, which is time-gated).
