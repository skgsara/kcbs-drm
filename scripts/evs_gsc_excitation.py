"""Direct pitch, gain and signed innovation in noisy SWB AUDIO/TBE GSC words."""
import numpy as np

from evs_direct_acoustics import _observations
from evs_direct_gains import _GAIN_TABLE as _GAIN_6BIT
from evs_direct_subframe_pitch import _index_bounds


# TS 26.443 lib_com/rom_com.c gain_qua_mless_7b, (pitch gain, innovation correction).
_GAIN_7BIT = np.array([
    (0.0256, 0.0555), (0.0915, 1.1847), (0.0968, 0.6282), (0.0996, 0.2821),
    (0.1029, 0.4465), (0.1065, 0.9677), (0.1332, 0.7997), (0.1535, 1.3985),
    (0.1692, 1.6101), (0.1873, 2.0886), (0.1960, 1.8291), (0.1964, 0.1732),
    (0.2122, 2.4304), (0.2292, 0.5306), (0.2359, 1.0716), (0.2369, 0.6796),
    (0.2546, 0.3544), (0.2694, 1.2247), (0.2697, 0.9217), (0.2996, 2.7903),
    (0.3197, 0.7881), (0.3199, 3.2249), (0.3492, 0.1667), (0.3560, 0.4883),
    (0.3568, 1.3541), (0.3599, 0.6346), (0.3684, 1.0620), (0.3716, 1.5223),
    (0.3942, 3.6890), (0.4059, 0.3064), (0.4076, 0.9021), (0.4149, 1.7170),
    (0.4225, 1.9400), (0.4229, 2.2074), (0.4487, 1.2106), (0.4554, 0.7548),
    (0.4800, 0.4531), (0.4882, 0.6140), (0.4966, 1.0464), (0.5126, 1.3905),
    (0.5298, 0.8967), (0.5369, 2.4926), (0.5521, 1.5735), (0.5614, 0.1682),
    (0.5758, 0.7770), (0.5939, 1.1468), (0.5942, 0.5222), (0.5946, 0.3409),
    (0.6053, 1.7908), (0.6129, 0.9937), (0.6136, 1.2784), (0.6184, 2.0111),
    (0.6249, 0.6626), (0.6527, 3.0463), (0.6602, 0.8724), (0.6692, 1.4121),
    (0.6961, 2.2440), (0.7035, 1.0724), (0.7069, 0.7548), (0.7081, 1.5445),
    (0.7091, 0.5579), (0.7253, 1.6832), (0.7296, 1.1850), (0.7359, 0.4175),
    (0.7388, 0.9680), (0.7428, 2.7283), (0.7591, 1.3040), (0.7700, 0.6550),
    (0.7732, 1.8595), (0.7742, 0.8500), (0.7924, 0.2178), (0.8078, 1.4486),
    (0.8178, 1.0725), (0.8255, 0.7421), (0.8256, 0.5278), (0.8316, 2.0390),
    (0.8382, 0.9422), (0.8435, 1.2053), (0.8567, 1.5952), (0.8570, 2.4549),
    (0.8725, 0.8299), (0.8756, 1.3365), (0.8769, 0.6222), (0.8799, 0.3881),
    (0.8938, 1.7540), (0.9121, 1.0122), (0.9210, 0.7117), (0.9249, 1.1285),
    (0.9344, 0.9022), (0.9375, 3.7762), (0.9376, 1.4769), (0.9388, 0.5124),
    (0.9501, 2.2014), (0.9582, 1.2478), (0.9646, 0.8003), (0.9815, 0.6165),
    (0.9864, 1.9390), (0.9985, 1.3694), (1.0041, 1.6163), (1.0071, 1.0599),
    (1.0095, 0.9596), (1.0142, 3.3774), (1.0150, 0.3827), (1.0223, 0.7201),
    (1.0351, 2.9891), (1.0393, 0.8629), (1.0461, 1.1773), (1.0601, 1.7548),
    (1.0616, 0.5225), (1.0969, 1.4899), (1.0977, 2.6574), (1.0996, 0.6500),
    (1.1006, 1.3029), (1.1129, 0.7923), (1.1151, 0.2047), (1.1169, 1.0829),
    (1.1195, 0.9526), (1.1442, 2.3570), (1.1613, 2.0960), (1.1920, 0.4212),
    (1.1942, 1.8806), (1.2055, 1.6309), (1.2081, 1.2005), (1.2091, 0.5825),
    (1.2200, 1.3871), (1.2201, 0.8762), (1.2210, 0.7314), (1.2298, 1.0376),
], dtype=np.float32)


def gsc_excitation(direct_octets, direct_octet_mask):
    """Extract acoustic components from frame-major (N,33) noisy GSC words.

    lag_bounds gives inclusive core-sample endpoints for sf0..3. gain_indices,
    pitch_gains and innovation_factors describe sf0..2. pulse_positions and
    pulse_signs describe the sf2 odd track followed by sf3 tracks 2 and 3.
    Floats use NaN for unavailable. Indices/positions use -1, signs use 0.
    """
    words, mask = _observations(direct_octets, direct_octet_mask)
    if words.ndim != 2:
        raise ValueError("expected frame-major arrays of shape (N, 33)")
    p4 = words[:, 5]
    band = (p4 >> 3) & 15
    active = (mask[:, 0] & mask[:, 5] & ((words[:, 0] & 0xfc) == 0x68)
              & ((p4 & 128) != 0) & (band >= 1) & (band <= 10))
    rows = np.flatnonzero(active)
    words, mask = words[rows], mask[rows]
    size = len(rows)
    lags = np.full((size, 4, 2), np.nan, np.float32)
    # The auxiliary pitch path is GENERIC at 7.2 kb/s, with restrained range
    # fixed at sf0. Sf0/2 use absolute 8-bit indices, sf1/3 use delta 5-bit.
    for sf, (start, width) in enumerate(((49, 8), (76, 5), (99, 8), (125, 5))):
        bounds = np.column_stack(_index_bounds(words, mask, start, width))
        present = mask[:, start // 8]  # Need the directly observed most significant bits.
        if sf % 2 == 0:
            candidate = np.where(bounds < 116, 34 + bounds / 2, bounds - 24)
        else:
            origin = np.clip(np.floor(lags[:, sf-1] + 0.5) - 8, 34, 216)
            candidate = origin + bounds / 2
        lags[present, sf] = candidate[present]

    gain_idx = np.full((size, 3), -1, np.int16)
    pitch_gains = np.full((size, 3), np.nan, np.float32)
    factors = np.full_like(pitch_gains, np.nan)
    for sf, (start, width, table) in enumerate(((69, 7, _GAIN_7BIT), (93, 6, _GAIN_6BIT),
                                               (119, 6, _GAIN_6BIT))):
        lo, hi = _index_bounds(words, mask, start, width)
        exact = lo == hi
        gain_idx[exact, sf] = lo[exact]
        pitch_gains[exact, sf], factors[exact, sf] = table[lo[exact]].T

    positions = np.full((size, 3), -1, np.int8)
    signs = np.zeros((size, 3), np.int8)
    # dec2t32.c: odd pulse, one sign followed by five position bits.
    index = (words[:, 14] >> 1) & 63
    exact = mask[:, 14]
    positions[exact, 0] = (index[exact] & 31) * 2 + 1
    signs[exact, 0] = np.where(index[exact] & 32, -1, 1)
    # dec4t64.c + dec_acelp.c: four 1-pulse tracks, ranks packed in low
    # 16 bits then high 4. Tracks 2/3 each have a complete 5-bit rank here.
    for col, start, track in ((1, 136, 2), (2, 141, 3)):
        lo, hi = _index_bounds(words, mask, start, 5)
        exact = lo == hi
        positions[exact, col] = (lo[exact] >> 1) * 4 + track
        signs[exact, col] = np.where(lo[exact] & 1, -1, 1)
    supplied = np.isfinite(lags[:, :, 0]).any(axis=1) | (gain_idx >= 0).any(axis=1) | (signs != 0).any(axis=1)
    return dict(source_row=rows[supplied], lag_bounds=lags[supplied], gain_indices=gain_idx[supplied],
                pitch_gains=pitch_gains[supplied], innovation_factors=factors[supplied],
                pulse_positions=positions[supplied], pulse_signs=signs[supplied])
