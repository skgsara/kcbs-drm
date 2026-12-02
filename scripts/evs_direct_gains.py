"""Direct ACELP joint gain indices in 13.2 kb/s EVS primary SWB/TBE words."""
import numpy as np

from evs_direct_acoustics import _observations


# TS 26.443 lib_com/rom_com.c gain_qua_mless_6b, indexed by the transmitted
# six bits. Entries are (adaptive pitch gain, fixed-codebook correction).
_GAIN_TABLE = np.array([
    (0.1023, 0.1385), (0.1299, 0.3865), (0.1415, 0.9587), (0.1433, 0.6630),
    (0.1708, 1.2210), (0.1766, 1.5334), (0.2387, 2.1457), (0.2917, 0.4762),
    (0.2918, 0.8337), (0.3122, 1.8254), (0.3231, 2.9468), (0.3520, 0.2219),
    (0.3673, 1.0612), (0.3755, 0.6540), (0.3787, 1.3191), (0.3805, 3.5578),
    (0.4114, 2.4443), (0.4293, 1.5662), (0.4750, 0.8475), (0.4886, 0.4489),
    (0.5635, 1.2143), (0.5699, 0.6556), (0.5730, 1.0155), (0.5963, 2.0279),
    (0.6021, 1.4337), (0.6240, 1.7159), (0.6480, 0.2310), (0.6577, 0.8326),
    (0.7030, 0.4858), (0.7146, 2.7331), (0.7351, 1.1471), (0.7489, 0.9787),
    (0.7493, 0.6800), (0.7628, 1.3365), (0.7947, 1.5351), (0.7994, 2.3357),
    (0.8258, 0.8233), (0.8434, 1.7918), (0.8620, 0.5667), (0.8850, 2.0286),
    (0.8873, 1.2422), (0.8933, 1.0855), (0.8952, 0.9457), (0.9113, 0.7066),
    (0.9189, 0.4096), (0.9554, 3.1133), (0.9662, 3.6596), (0.9685, 1.4001),
    (0.9703, 1.6178), (0.9859, 0.8469), (1.0095, 0.5734), (1.0299, 1.1866),
    (1.0337, 1.0014), (1.0487, 0.7284), (1.0769, 2.6107), (1.0801, 0.2455),
    (1.1195, 2.1906), (1.1268, 1.8445), (1.1591, 0.4730), (1.1666, 1.5523),
    (1.1711, 1.3167), (1.1753, 0.8763), (1.1893, 1.0872), (1.1911, 0.6722),
], dtype=np.float32)


def joint_gains(direct_octets, direct_octet_mask):
    """Return (joint gain index, pitch gain, fixed-codebook correction factor).

    Each output has shape (..., 4) for four consecutive 5 ms subframes.
    Unknown entries have index -1 and NaN gains. The fixed-codebook factor
    is dimensionless. Stock gain_dec_mless() multiplies it by a scale derived
    from predicted innovation energy and the energy of the shaped pulse vector.
    """
    words, mask = _observations(direct_octets, direct_octet_mask)
    shape = (*words.shape[:-1], 4)
    index = np.full(shape, -1, dtype=np.int8)
    pitch_gain = np.full(shape, np.nan, dtype=np.float32)
    innovation_factor = np.full(shape, np.nan, dtype=np.float32)

    # Each gain follows that subframe's fixed-codebook index. The mode and
    # all bits of an index must be direct; earlier gain indices are independent.
    for mode, starts in ((0x50, (93,134,178,227)), (0x58, (91,139,179,227))):
        eligible = mask[..., 0] & ((words[..., 0] & 0xfc) == mode)
        for sub, start in enumerate(starts):
            octet, offset = divmod(start, 8)
            last = (start + 5) // 8
            direct = eligible & mask[..., octet] & mask[..., last]
            if not direct.any():
                continue
            # Join the containing octets into a big-endian window. When
            # the six bits lie in just one octet, its lower copy is unused.
            high = words[..., octet][direct].astype(np.uint16) << 8
            window = high | words[..., last][direct]
            codes = ((window >> (10-offset)) & 63).astype(np.int8)
            index[..., sub][direct] = codes
            pitch_gain[..., sub][direct] = _GAIN_TABLE[codes, 0]
            innovation_factor[..., sub][direct] = _GAIN_TABLE[codes, 1]
    return index, pitch_gain, innovation_factor
