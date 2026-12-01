"""Frame-local features from the 22 universally direct octets of primary 13.2 kb/s EVS.

physical_features() accepts uint8 (frames,33) words and a same-shaped boolean
receipt mask. All scalings are fixed constants, independent of the recording.

Column groups follow FEATURE_GROUPS in order. Raw bits are MSB first, in
BIT_OCTETS order, followed by one presence flag per octet. The first four
octets expose the mode and directly carried low-band spectral word bits.
A missing octet has zero in both its bits and flag. Mode features are a
one-hot vector for the 32 stock acelp_sig_tbl entries at 13.2 kb/s plus HQ
and TCX20 indicators for MDCT entries. Missing mode sets all 34 to zero.

For subframe features, each four-column vector runs in transmitted order.
Pitch indices use their own signalled bit width. A separate observation flag
marks each exactly determined period. Joint gains include their index, adaptive
pitch gain and fixed-codebook correction; the latter is dimensionless.
Pulse statistics use only fully observed tracks of the unshaped algebraic
codebook. The 16 track flags are subframe-major, then track-major. Occupancy
is nonzero sample count per observed track, energy is squared pulse sum per
observed track, and time is the energy centroid within the 64-sample subframe.
The signed pulse sum divided by absolute pulse sum supplies polarity balance.
The superhigh-band group contains the shape and frame indices, four linear
subgains, log10 frame gain, the two presence flags, and the first lower
prototype LSF in cycles/sample (scaled by 10) with its own presence flag.
"""
from pathlib import Path
import sys

import numpy as np

ROOT = Path(__file__).resolve().parents[4]
sys.path.insert(0, str(ROOT / "scripts"))
from check_evs_origin import PROJECTED_OCTETS
from evs_direct_acoustics import scaled_innovation_energy
from evs_direct_gains import joint_gains
from evs_direct_pulses import fixed_codebook_pulses
from evs_direct_subframe_pitch import subframe_pitch
from evs_direct_tbe import superhighband_first_lsf, superhighband_gains
from received_acoustic_fields import gsc_parameters


SPECTRAL_OCTETS = (0, 2, 3, 5)
BIT_OCTETS = SPECTRAL_OCTETS + tuple(i for i in PROJECTED_OCTETS if i not in SPECTRAL_OCTETS)
DIRECT = np.isin(np.arange(33), BIT_OCTETS)
FEATURE_GROUPS = {
    "word_bits": 8 * len(BIT_OCTETS), "octet_present": len(BIT_OCTETS),
    "mode": 34, "es_pred_db_and_flag": 2, "gsc": 6,
    "pitch": 16, "joint_gains": 16, "innovation": 32, "superhighband": 11,
}
FEATURE_DIM = sum(FEATURE_GROUPS.values())


def physical_features(direct, mask):
    words = np.asarray(direct)
    mask = np.asarray(mask)
    if (words.ndim != 2 or words.shape[1] != 33 or words.shape != mask.shape
            or words.dtype != np.uint8 or mask.dtype != np.bool_):
        raise ValueError("expected (frames,33) uint8 words and matching boolean receipt mask")
    n = len(words)
    known = mask & DIRECT
    words = np.where(known, words, np.uint8(0))
    bits = np.unpackbits(words[:, BIT_OCTETS], axis=1, bitorder="big")

    mode = words[:, 0]
    index = mode >> 3
    categories = known[:, :1] & (index[:, None] == np.arange(32))
    mdct = known[:, 0] & (index >= 29)
    blocks = [bits, known[:, BIT_OCTETS], categories, mdct & ((mode & 4) == 0), mdct & ((mode & 4) != 0)]

    energy_index, energy = scaled_innovation_energy(words, known)
    blocks.extend((np.nan_to_num(energy) / 64, energy_index >= 0))

    # Three GSC observations, each immediately followed by its availability.
    gsc = np.zeros((n, 6), dtype=np.float32)
    gsc_mode = np.isin(mode & 0xfc, (0x68, 0x74))
    for i in np.flatnonzero(known[:, 0] & gsc_mode):
        fields = gsc_parameters(words[i], known[i])
        for j, (name, scale) in enumerate((("pitch_band_index", 10), ("mean_gain_index", 63),
                                            ("scaled_innovation_energy_db", 64))):
            if name in fields:
                gsc[i, 2*j:2*j+2] = (fields[name] / scale, 1)
    blocks.append(gsc)

    pitch, lag, _ = subframe_pitch(words, known)
    generic = (mode & 0xfc) == 0x50
    max_pitch_index = np.where(generic[:, None], (1023, 63, 511, 63), (1023, 31, 31, 31))
    blocks.extend((np.maximum(pitch, 0) / max_pitch_index, pitch >= 0,
                   np.nan_to_num(lag) / 232, np.isfinite(lag)))

    gain_index, pitch_gain, correction = joint_gains(words, known)
    blocks.extend((np.maximum(gain_index, 0) / 63, np.nan_to_num(pitch_gain),
                   np.nan_to_num(correction) / 4, gain_index >= 0))

    pulses, tracks = fixed_codebook_pulses(words, known)
    squared = pulses.astype(np.float32) ** 2
    count = np.maximum(tracks.sum(axis=2), 1)
    energy_sum = squared.sum(axis=2)
    abs_sum = np.abs(pulses).sum(axis=2)
    blocks.extend((tracks.reshape(n, 16), np.count_nonzero(pulses, axis=2) / (2*count),
                   energy_sum / (4*count), (squared @ np.arange(64)) / (63*np.maximum(energy_sum, 1)),
                   pulses.sum(axis=2) / np.maximum(abs_sum, 1)))
    shape_idx, frame_idx, subgains, frame_gain = superhighband_gains(words, known)
    lsf_idx, first_lsf = superhighband_first_lsf(words, known)
    blocks.extend((np.maximum(shape_idx, 0) / 31, np.maximum(frame_idx, 0) / 31,
                   np.nan_to_num(subgains), np.log10(np.where(frame_idx >= 0, frame_gain, 1)) / 4,
                   shape_idx >= 0, frame_idx >= 0, 10*np.nan_to_num(first_lsf), lsf_idx >= 0))
    result = np.column_stack(blocks).astype(np.float32, copy=False)
    if result.shape != (n, FEATURE_DIM):
        raise RuntimeError("feature layout disagrees with FEATURE_GROUPS")
    return result


def _selftest():
    rng = np.random.default_rng(101)
    words = rng.integers(0, 256, (256, 33), dtype=np.uint8)
    words[:, 0] = np.arange(256, dtype=np.uint8)
    mask = rng.random(words.shape) > 0.2
    mask[0, :] = False
    mask[-1, :] = True
    features = physical_features(words, mask)
    assert features.shape == (len(words), FEATURE_DIM) and features.dtype == np.float32
    assert np.isfinite(features).all() and not features[0].any()
    poisoned = words.copy()
    poisoned[~(mask & DIRECT)] ^= 255
    np.testing.assert_array_equal(physical_features(poisoned, mask), features)
    np.testing.assert_array_equal(physical_features(words[::-1], mask[::-1]), features[::-1])
    np.testing.assert_array_equal(features[-1, :32], np.unpackbits(words[-1, SPECTRAL_OCTETS]))
    assert physical_features(words[:0], mask[:0]).shape == (0, FEATURE_DIM)

    # Shape needs octet 29, frame gain needs 29+30, first LSF needs only 30.
    tbe = np.zeros((3, 33), np.uint8)
    tbe[:, 0] = 0x50
    receipts = np.zeros_like(tbe, bool)
    receipts[:, 0] = True
    receipts[:2, 29] = True
    receipts[1:, 30] = True
    high = physical_features(tbe, receipts)[:, -11:]
    np.testing.assert_array_equal(high[:, 7], [1, 1, 0])
    np.testing.assert_array_equal(high[:, 8], [0, 1, 0])
    np.testing.assert_array_equal(high[:, 10], [0, 1, 1])
    assert high[0, 2:6].min() > 0 and high[1, 6] < 0 and high[2, 9] > 0


if __name__ == "__main__":
    _selftest()
    print(f"Passed direct feature shape, mask, row independence and bit-order checks ({FEATURE_DIM} columns).")
