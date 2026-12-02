"""Direct glottal onset from 13.2 kb/s primary SWB/TBE TRANSITION words."""
import numpy as np

from evs_direct_acoustics import _observations


# TS 26.443 lib_com/rom_com.c, tbl_gain_trans_tc and glottal_cdbk.
_GAINS = np.array([35.8449, 86.7884, 150.0926, 233.3001, 346.0286,
                   511.5196, 819.6746, 1500.0], dtype=np.float32)
_PROTOTYPES = np.array([
    [-0.0873, -0.2063, -0.3544, -0.2126, -0.1581, -0.5208,
     -0.5973, 0.2106, 1.0000, 0.7095, -0.0767, -0.2388,
     0.0709, 0.1143, -0.0099, 0.1015, 0.1852],
    [-0.2646, -0.1655, -0.0493, -0.3314, -0.5455, -0.2641,
     -0.2661, -0.9837, -1.1157, 0.1420, 1.2626, 0.8151,
     -0.2146, -0.3466, 0.0460, 0.0398, -0.0598],
    [0.0440, 0.0685, 0.5108, 0.3092, -0.4060, -0.3111,
     0.2513, -0.2578, -1.1648, -0.7488, 0.1596, 0.0151,
     -0.4176, -0.1788, 0.0580, -0.1082, -0.1541],
    [-0.1579, -0.0873, -0.0224, -0.1885, -0.2000, -0.0267,
     -0.4276, -1.1485, -0.9711, -0.1718, -0.0348, -0.3044,
     0.0372, 0.5686, 0.4015, 0.0141, 0.1816],
    [0.1022, 0.3080, 0.2984, 0.3270, 0.7278, 0.8466,
     -0.1128, -1.2094, -0.9235, 0.0785, 0.1648, -0.3146,
     -0.2563, -0.0338, -0.1887, -0.2782, -0.1077],
    [-0.0510, -0.1082, -0.0058, -0.0603, -0.2891, -0.2515,
     -0.1505, -0.6434, -1.2732, -0.8490, 0.4029, 0.9251,
     0.3172, -0.2032, -0.0563, 0.0897, -0.0221],
    [-0.0570, -0.2277, -0.1776, -0.0155, -0.2296, -0.4609,
     0.1004, 1.0174, 1.0000, 0.1053, -0.3371, -0.0458,
     0.0924, -0.0681, -0.0348, 0.0797, 0.0183],
    [0.1327, 0.0575, -0.0754, 0.0862, 0.1887, -0.1959,
     -0.3975, 0.2925, 0.9839, 0.6334, -0.0121, -0.0045,
     0.1349, -0.0815, -0.1751, -0.0072, -0.0099],
], dtype=np.float32)


def transition_glottal(direct_octets, direct_octet_mask):
    """Return observed TC_0_0 first impulses for a frame-major (N,33) array.

    Each row is one 64-sample, 12.8 kHz excitation vector immediately before
    stock tc_dec() calls pred_lt4_tc(). The 17-sample shape is centered at
    position, clipped at the subframe edges and scaled in codec units. Sign
    bit zero denotes negative gain. source_row maps back to the supplied grid.
    """
    words, mask = _observations(direct_octets, direct_octet_mask)
    if words.ndim != 2:
        raise ValueError("expected frame-major arrays of shape (N, 33)")
    # First five bits signal SWB TRANSITION, bit 5 TBE, bit 6 TC_0_0.
    eligible = ((words[:, 0] & 0xfe) == 0x62) & mask[:, [0, 8, 9]].all(axis=1)
    rows = np.flatnonzero(eligible)
    byte8, byte9 = words[rows, 8], words[rows, 9]
    shape = byte8 >> 5                                 # [64,67)
    position = ((byte8 & 31) << 1) | (byte9 >> 7)      # [67,73)
    sign = (byte9 >> 6) & 1                            # [73,74)
    gain_index = (byte9 >> 3) & 7                      # [74,77)
    gain = np.where(sign == 0, -_GAINS[gain_index], _GAINS[gain_index])
    taps = np.arange(64) - position[:, None] + 8
    inside = (taps >= 0) & (taps < 17)
    offset = np.clip(taps, 0, 16)
    prototype = np.where(inside, _PROTOTYPES[shape[:, None], offset] * gain[:, None], np.float32(0))
    return dict(source_row=rows, shape_index=shape, position=position, sign_bit=sign,
                gain_index=gain_index, prototype=prototype)
