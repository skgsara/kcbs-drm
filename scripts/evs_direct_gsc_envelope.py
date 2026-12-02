"""Direct spectral gain targets on two stock 13.2 kb/s SWB GSC branches."""
from pathlib import Path

import numpy as np

from evs_direct_acoustics import _observations
from evs_gsc_codebooks import (
    BAND_MEANS, HIGH_SHAPE_1, HIGH_SHAPE_2, LOW_SHAPE_1, LOW_SHAPE_2, MEAN_CODEBOOK, MEAN_OFFSET,
)

# 256 DCT bins at 12.8 kHz; TS 26.443 rom_com.c mfreq_bindiv_loc.
BAND_EDGES_HZ = np.cumsum([0, 8, 8, *([16] * 13), 32]) * 25


def gsc_envelope(direct_octets, direct_octet_mask):
    """Return stock relative shape and absolute target per band, with NaN for unavailable values.

    Shape is old_y_gain from the normal (good-frame) gsc_gaindec branch.
    Its coordinate is log10 excitation amplitude. Absolute is the complete
    stock y_gainQ target, including the transmitted mean and INACTIVE tilt.
    """
    word, known = _observations(direct_octets, direct_octet_mask)
    relative = np.full((*word.shape[:-1], 16), np.nan, np.float32)
    absolute = np.full_like(relative, np.nan)
    fields = word[..., 5]
    eligible = known[..., 0] & known[..., 5]
    mode = word[..., 0] & 0xfc

    # Noisy SWB AUDIO/TBE with pitch: four noisy-speech adaptive subframes.
    # The mean occupies [156,162). Shape indices at [162,168) and [168,173)
    # are independent of the mean and the other codebook indices.
    band = (fields >> 3) & 15
    noisy = eligible & (mode == 0x68) & ((fields & 128) != 0) & (band >= 1) & (band <= 10)
    for start, present, index, codebook in (
        (0, noisy & known[..., 20], word[..., 20] & 63, LOW_SHAPE_1),
        (4, noisy & known[..., 21], word[..., 21] >> 3, LOW_SHAPE_2),
    ):
        relative[..., start:start+4][present] = codebook[index[present]] + BAND_MEANS[start:start+4]

    # SWB INACTIVE/BWE transmits the mean at bit 48 with no pitch or at bit
    # 72 after two adaptive subframes. The following two low-shape indices
    # touch a hidden octet. The final two 4-band vectors are directly carried.
    band = fields & 15
    inactive = eligible & (mode == 0x74)
    for first, layout in (
        (6, inactive & (band == 0)),
        (9, inactive & (band >= 1) & (band <= 10) & ((fields & 16) == 0)),
    ):
        octet = word[..., first+2]
        for start, present, index, codebook in (
            (8, layout & known[..., first+2], (octet >> 2) & 31, HIGH_SHAPE_1),
            (12, layout & known[..., first+2] & known[..., first+3],
             ((octet & 3) << 2) | (word[..., first+3] >> 6), HIGH_SHAPE_2),
        ):
            relative[..., start:start+4][present] = codebook[index[present]] + BAND_MEANS[start:start+4]
            full = present & known[..., first]
            mean = MEAN_OFFSET[0] + MEAN_CODEBOOK[word[..., first][full] >> 2]
            # 11.6 kb/s core: Gain_off = 3.5 in gs_gains.c.
            tilt = np.arange(start, start+4, dtype=np.float32) * np.float32(3.5/20) / 16
            absolute[..., start:start+4][full] = relative[..., start:start+4][full] + (mean[:, None] - tilt)
    return relative, absolute


def export_gsc_envelope(projection, output):
    with np.load(projection, allow_pickle=False) as source:
        ticks, words, known = (source[k] for k in ("ticks", "direct_octets", "direct_octet_mask"))
    if words.shape != (len(ticks), 20, 33):
        raise ValueError("inconsistent direct-slot dimensions")
    relative, absolute = gsc_envelope(words, known)
    row, slot = np.nonzero(np.isfinite(relative).any(axis=-1))
    relative, absolute = relative[row, slot], absolute[row, slot]
    rel_mask, abs_mask = np.isfinite(relative), np.isfinite(absolute)
    with Path(output).open("xb") as archive:
        np.savez_compressed(archive, ticks=ticks[row], slots=slot.astype(np.uint8),
                            band_edges_hz=BAND_EDGES_HZ, relative_log10=relative, absolute_log10=absolute,
                            relative_mask=rel_mask, absolute_mask=abs_mask)
    return dict(format="kcbs-direct-gsc-envelope-v1", slots_with_shape=len(slot),
                relative_values_by_band=rel_mask.sum(axis=0).tolist(), absolute_values_by_band=abs_mask.sum(axis=0).tolist(),
                slots_with_all_low_relative=int(rel_mask[:, :8].all(axis=1).sum()),
                slots_with_all_low_absolute=int(abs_mask[:, :8].all(axis=1).sum()),
                slots_with_all_upper_absolute=int(abs_mask[:, 8:].all(axis=1).sum()),
                layout="ticks = 3*counter + phase, slots = 4*cycle + zero-based role. Band b spans "
                       "band_edges_hz[b:b+2]. Each mask marks the available values in its own array.",
                quantity="Stock good-frame GSC excitation spectral targets in log10 amplitude. "
                         "relative_log10 is the dequantized shape before adding the frame mean. "
                         "absolute_log10 includes that mean and the INACTIVE band correction.")
