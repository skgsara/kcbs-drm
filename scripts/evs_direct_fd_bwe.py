"""Direct SWB FD-BWE fields, zero-based MSB-first, for the 11.6k GSC core."""
from functools import lru_cache
from pathlib import Path

import numpy as np

BWE_CLASS = ("noise", "transient", "normal", "harmonic")
# 32 kHz length-640 MDCT bins (25 Hz) with six-bin offset for 12.8k core.
BANDS_HZ = ((6150,6550),(7150,7550),(8150,8550))
LUT_FILE = Path(__file__).with_name("evs_fd_bwe_levels.npz")


@lru_cache(maxsize=1)
def load_levels():
    with np.load(LUT_FILE, allow_pickle=False) as data:
        return data["q1"]


def fd_bwe_fields(words, mask, levels_q1=None):
    """One record per input slot; -1 marks each unavailable field independently."""
    if words.dtype != np.uint8 or mask.dtype != bool or words.shape != mask.shape or words.shape[-1] != 33:
        raise ValueError("expected equal word/mask arrays ending in 33 octets")
    eligible = mask[...,0] & np.isin(words[...,0] & 0xfc, [0x6c,0x74])
    has_class = eligible & mask[...,29]
    # Signed copies of octets 29 and 30, so that np.where can pair them with -1 (absent field).
    # On uint8, NumPy 1 widened the result to int16, but NumPy 2 keeps uint8 and rejects -1.
    o29 = words[...,29].astype(np.int16)
    o30 = words[...,30].astype(np.int16)
    spectral_class = np.where(has_class, (o29 >> 5) & 3, -1).astype(np.int8)
    transient = spectral_class == 1
    stationary = (spectral_class >= 0) & ~transient
    has_both = stationary & mask[...,30]
    cb0 = np.where(stationary, (words[...,29] & 31).astype(np.int16), -1)
    cb1 = np.where(has_both, (words[...,30] >> 1).astype(np.int16), -1)
    band_levels = np.full((*eligible.shape, 3), -1, np.int16)
    if has_both.any():
        if levels_q1 is None:
            levels_q1 = load_levels()
        band_levels[has_both] = levels_q1[cb0[has_both], cb1[has_both]]
    # [235,239), [239,243), [243,247); the fourth includes unavailable octet 31.
    time_indices = np.stack((
        np.where(transient, (o29 >> 1) & 15, -1),
        np.where(transient & mask[...,30], ((o29 & 1) << 3) | (o30 >> 5), -1),
        np.where(transient & mask[...,30], (o30 >> 1) & 15, -1),
    ), axis=-1).astype(np.int8)
    return dict(eligible=eligible, bwe_class=spectral_class, codebook0=cb0,
                codebook1=cb1, spectral_levels_q1=band_levels, time_indices=time_indices)
