"""Direct acoustic parameters in 13.2 kb/s EVS primary SWB/TBE ACELP words."""
import numpy as np


# TS 26.443 lib_com/rom_com.c, Es_pred_qua_{4,5}b. These dB values describe
# predicted residual excitation energy in gain_enc.c, not output PCM level.
ENERGY_DB_4BIT = np.array([
    -8.0, -0.1400, 7.1397, 12.8276, 17.9064, 22.4280, 26.6441, 30.6032,
    34.2916, 37.8937, 41.4441, 45.0174, 48.7769, 52.9669, 58.0552, 65.0,
], dtype=np.float32)
ENERGY_DB_5BIT = np.array([
    -8.0, -2.0519, 2.5095, 6.5923, 9.9507, 12.9923, 15.7251, 18.1521,
    20.3552, 22.4218, 24.3014, 26.0214, 27.6040, 29.0898, 30.5291, 31.9154,
    33.2749, 34.6277, 35.9525, 37.3081, 38.7173, 40.1734, 41.6751, 43.2697,
    44.9559, 46.7826, 48.7749, 50.9729, 53.4967, 56.3814, 59.9748, 65.0,
], dtype=np.float32)


def _observations(direct_octets, direct_octet_mask):
    words = np.asarray(direct_octets)
    mask = np.asarray(direct_octet_mask)
    if (words.ndim == 0 or words.shape[-1] != 33 or mask.shape != words.shape
            or words.dtype != np.uint8 or mask.dtype != np.bool_):
        raise ValueError('expected uint8 word octets and matching boolean mask of shape (..., 33)')
    return words, mask


def scaled_innovation_energy(direct_octets, direct_octet_mask):
    """Read Es_pred for eligible 33-octet words; return (index, dB), or (-1, NaN).

    Input values and boolean evidence masks have shape (..., 33), as returned
    by project_evs_group.projected_octets. Word bit zero is the mode MSB.
    Use only for 13.2 kb/s primary EVS. This is one parameter per 20 ms frame.
    """
    words, mask = _observations(direct_octets, direct_octet_mask)
    index = np.full(words.shape[:-1], -1, dtype=np.int8)
    energy = np.full(index.shape, np.nan, dtype=np.float32)
    mode = words[..., 0]

    # 5 signalling + 1 TBE + 37 end-LSF bits. Generic then has 5 mid-LSF
    # and 2 FEC class bits. Voiced has 4 mid-LSF bits and no FEC class.
    # The fixed budgets in rom_com.c select the energy read in acelp_core_dec.c
    # independently of the decoded LSF values or the previous frame.
    generic = mask[..., 0] & ((mode >> 2) == 0x14) & mask[..., 6]
    index[generic] = (words[..., 6][generic] >> 2) & 15       # word bits [50, 54)
    energy[generic] = ENERGY_DB_4BIT[index[generic]]

    voiced = mask[..., 0] & ((mode >> 2) == 0x16) & mask[..., 5] & mask[..., 6]
    index[voiced] = ((words[..., 5][voiced] & 1) << 4) | (words[..., 6][voiced] >> 4)
    energy[voiced] = ENERGY_DB_5BIT[index[voiced]]            # word bits [47, 52)
    return index, energy


def generic_midframe_pitch(direct_octets, direct_octet_mask):
    """Return (9-bit pitch index, lag in 12.8 kHz samples, frequency in Hz).

    Applies to subframe 2 (samples 128..191) in 0x50..0x53 GENERIC words.
    A negative index denotes unavailable input. NaN lag/frequency denotes an
    unavailable or ambiguous period. Frequency describes the adaptive-codebook
    pitch period for that subframe, which can differ from the speaker's F0.
    """
    words, mask = _observations(direct_octets, direct_octet_mask)
    observed = mask[..., 0] & ((words[..., 0] >> 2) == 0x14) & mask[..., 17] & mask[..., 18]
    index = np.full(words.shape[:-1], -1, dtype=np.int16)
    index[observed] = ((words[..., 17][observed].astype(np.int16) & 15) << 5) | (words[..., 18][observed] >> 3)

    # In pit_dec.c the prior pitch can select either range at this subframe.
    # For indices >= 440 both abs_pit_dec() 9-bit quantizers are in their
    # unit-resolution segment and return index - 280. Below 440 they differ.
    common = index >= 440
    lag = np.full(index.shape, np.nan)
    lag[common] = index[common] - 280

    # The first absolute index is 10 bits at [54,64). If its first two
    # bits are nonzero, the first lag is >= 20 + 256/4 = 84. The stock
    # range-error fallback sets it to 64. limit_T0() rounds the lag, then
    # subtracts 8 for the next relative index (upper clamp yields 216).
    # Thus even with the smallest relative index the second lag is >= 56.
    # pit_decode() selects the restrained range when its integer lag > 49.
    # For a zero prefix, first lags 20 and 83.75 straddle this threshold
    # even if the entire relative index is known. Leave that case ambiguous.
    restrained = observed & mask[..., 6] & ((words[..., 6] & 3) != 0)
    quarter = restrained & (index < 376)
    half = restrained & (index >= 376) & (index < 440)
    lag[quarter] = 34 + index[quarter] / 4
    lag[half] = 128 + (index[half] - 376) / 2
    return index, lag, 12800.0 / lag
