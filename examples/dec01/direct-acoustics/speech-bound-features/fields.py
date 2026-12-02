"""Public physical features of one ordered, 22-direct-octet speech projection.

feature_extractor returns only the additions to the existing 315 features. Each
row is one 20 ms word. Call once per independent source, with the native word
coordinates whenever rows can be missing. Endpoint memory resets at coordinate
gaps and unsupported modes according to the production endpoint reader.
"""
from hashlib import sha256
import json
from pathlib import Path
import sys

import numpy as np

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
sys.path.insert(0, str(ROOT / 'scripts'))

from evs_direct_gain_bounds import joint_gain_bounds
from evs_direct_lsf_residual import lsf_residual
from evs_generic_pitch import exact_pair_change, generic_pitch_pairs
from evs_lsf_endpoint_bounds import endpoint_bounds

DIRECT = np.arange(33) % 3 != 1
PITCH = tuple(f'generic_{branch}_sf{sf}_lag_samples'
              for branch in ('extended', 'restrained') for sf in (2, 3)) + ('generic_exact_sf3_minus_sf2_samples',)
GAIN_STATS = ('pitch_min', 'pitch_max', 'pitch_mean', 'correction_min', 'correction_max', 'correction_mean')
GAIN = tuple(f'gain_sf{sf}_{name}' for sf in range(4) for name in (*GAIN_STATS, 'visible_bits'))
ENDPOINT = tuple(f'lsf_{measure}_{i:02d}_hz' for measure in ('center', 'width') for i in range(16))
ORIGINS = ('lsf_origin_safety_net', 'lsf_origin_consecutive_generic', 'lsf_origin_autoregressive_predecessor')
RESIDUAL = ('residual_scale', 'residual_squared_norm', 'residual_leader',
            *(f'residual_sign_{i}' for i in range(8)))


def flags(names):
    return tuple(name + '_available' for name in names)


FEATURE_NAMES = (*PITCH, *flags(PITCH), *GAIN, *ENDPOINT, *ORIGINS, *RESIDUAL, *flags(RESIDUAL))
GROUPS = {'pitch': slice(0, 10), 'gain': slice(10, 38), 'lsf': slice(38, 73), 'residual': slice(73, 95)}
FEATURE_DIM = len(FEATURE_NAMES)

# A numeric field is usable when any of its listed indicators is nonzero.
# Indicators are always defined: zero visible bits, false presence, or an all-zero
# origin vector explicitly signal absence. Zero may also be a genuine *value*.
AVAILABILITY_NAMES = {
    **{key: (key + '_available',) for key in (*PITCH, *RESIDUAL)},
    **{f'gain_sf{sf}_{key}': (f'gain_sf{sf}_visible_bits',) for sf in range(4) for key in GAIN_STATS},
    **{key: ORIGINS for key in ENDPOINT},
}


def feature_extractor(words, coordinates=None):
    """Extract N×95 float32 values in FEATURE_NAMES order. Unavailable values are zero.

    Lags and changes are 12.8 kHz samples. The extended and restrained rows each
    describe a coupled two-subframe alternative. Gain bounds and equal-public-row
    means are linear and dimensionless. Each inclusive absolute LSF interval is
    represented by its arithmetic center and full width in Hz. Residual fields
    use stock scale, squared norm and leader numbering (including -1 if known to
    be the zero vector) and signs ±1 in stock order. No per-source normalization.
    """
    words = np.asarray(words)
    if (words.ndim != 2 or words.shape[1] != 33 or words.dtype != np.uint8
            or words[:, ~DIRECT].any()):
        raise ValueError('expected uint8[N,33] with the 11 unavailable octets zeroed')
    if coordinates is None:
        coordinates = np.arange(len(words), dtype=np.int64)
    known = np.broadcast_to(DIRECT, words.shape)
    alternatives = generic_pitch_pairs(words, known)
    pitch = np.column_stack((alternatives.reshape(len(words), 4), exact_pair_change(alternatives)))
    gains = joint_gain_bounds(words, known)
    gain = np.stack([getattr(gains, name) for name in (*GAIN_STATS, 'visible_bits')], axis=-1)
    lo, hi, origin = endpoint_bounds(words, known, coordinates)
    lattice = lsf_residual(words, known)
    residual = np.column_stack([lattice[key] for key in ('scale', 'squared_norm', 'leader', 'coordinate_sign')])
    residual_known = np.column_stack([lattice[key + '_mask'] for key in ('scale', 'squared_norm', 'leader', 'coordinate_sign')])
    result = np.column_stack((np.nan_to_num(pitch), np.isfinite(pitch),
                              np.nan_to_num(gain).reshape(len(words), 28),
                              np.nan_to_num((lo + hi) / 2), np.nan_to_num(hi - lo),
                              origin[:, None] == (1, 2, 3),
                              np.where(residual_known, residual, 0), residual_known))
    return result.astype(np.float32, copy=False)


def digest(path):
    return sha256(path.read_bytes()).hexdigest()


def audit():
    """Exercise masks, physical identities, state boundaries and one pinned open donor."""
    study = HERE.parent
    public = study / 'speech-generalization'
    sys.path.insert(0, str(public))
    from physical_features import FEATURE_DIM as original_dim, FEATURE_GROUPS, physical_features
    from prepare_korean import direct_words

    donor = 'librivox-en-spc160-duringmusic'
    stream = ROOT / 'work/dec01-iq/issue4-acelp/run1' / donor / 'speech.192'
    pins = {'pitch': study/'generic-pitch/result.json', 'gain': study/'gain-bounds/stock.json',
            'lsf': study/'lsf-trajectory/portable.json', 'residual': study/'endpoint-acoustics/receiver.json',
            'residual_stock': study/'endpoint-acoustics/physical.json'}
    previous = {key: json.loads(path.read_bytes()) for key, path in pins.items()}
    stock_pitch = next(r for r in previous['pitch']['sources'] if r['name'] == donor)
    stock_gain = previous['gain']['controls'][donor]
    stock_lsf = next(r for r in previous['lsf']['development'] if r['source'] == donor)['direct']
    stock_residual = previous['residual_stock']['development'][donor]
    assert digest(stream) == stock_pitch['stream_sha256'] == stock_gain['stream_sha256'] == stock_residual['stream_sha256']
    assert previous['residual']['development'][donor]['full_and_direct_match']
    readers = {
        'evs_generic_pitch.py': previous['pitch']['reader_sha256'],
        'evs_direct_gain_bounds.py': previous['gain']['hashes']['scripts/evs_direct_gain_bounds.py'],
        'evs_lsf_endpoint_bounds.py': previous['lsf']['sha256']['scripts/evs_lsf_endpoint_bounds.py'],
        'evs_lsf_endpoint_limits.npz': previous['lsf']['sha256']['scripts/evs_lsf_endpoint_limits.npz'],
        'evs_direct_lsf_residual.py': previous['residual']['reader_sha256'],
    }
    assert all(digest(ROOT/'scripts'/name) == value for name, value in readers.items())
    words = direct_words(stream)
    n = len(words)
    x = feature_extractor(words)
    assert n == stock_gain['frames'] and x.dtype == np.float32 and x.shape == (n, 95) and np.isfinite(x).all()
    assert len(set(FEATURE_NAMES)) == FEATURE_DIM
    columns = dict(zip(FEATURE_NAMES, x.T, strict=True))
    counts = {key: int(np.logical_or.reduce([columns[flag] != 0 for flag in indicators]).sum())
              for key, indicators in AVAILABILITY_NAMES.items()}
    for name, indicators in AVAILABILITY_NAMES.items():
        absent = ~np.logical_or.reduce([columns[flag] != 0 for flag in indicators])
        assert not columns[name][absent].any()
    pitch_flags = x[:, 5:9].astype(bool).reshape(n, 2, 2)
    assert pitch_flags.any(axis=1).all(axis=1).sum() == stock_pitch['stock_matched_pairs']
    assert counts[PITCH[4]] == stock_pitch['exact_changes']
    bits = np.column_stack([columns[f'gain_sf{sf}_visible_bits'] for sf in range(4)])
    by_count = {str(b): int((bits == b).sum()) for b in range(1, 7) if (bits == b).any()}
    assert by_count == {key: value['subframes'] for key, value in stock_gain['by_visible_bits'].items()}
    for sf in range(4):
        for field in ('pitch', 'correction'):
            low, high, mean = [columns[f'gain_sf{sf}_{field}_{key}'] for key in ('min', 'max', 'mean')]
            assert np.all((low <= mean) & (mean <= high))
    origins = [int(columns[col].sum()) for col in ORIGINS]
    assert origins == stock_lsf['origin_counts'] and 16 * sum(origins) == stock_lsf['checked_coordinates']
    known = x[:, 70:73].any(axis=1)
    widths = x[known, 54:70]
    lo = x[known, 38:54] - widths / 2
    hi = lo + widths
    assert np.all(lo >= 70) and np.all(hi <= 6330) and np.all(widths >= 0)
    assert np.all(np.diff(lo, axis=1) >= 70) and np.all(np.diff(hi, axis=1) >= 70)
    stock_fields = stock_residual['direct_fields']
    assert [counts[k] for k in RESIDUAL[:3]] == [stock_fields[k] for k in ('scale', 'norm2', 'leader')]
    assert [counts[k] for k in RESIDUAL[3:]] == stock_fields['coordinate_sign_by_dimension']

    # A real cut inside a predecessor-supported run must agree with two independent calls.
    cut = int(np.flatnonzero((columns[ORIGINS[1]] != 0) | (columns[ORIGINS[2]] != 0))[0])
    coordinates = np.arange(n, dtype=np.int64)
    coordinates[cut:] += 1
    gapped = feature_extractor(words, coordinates)
    np.testing.assert_array_equal(gapped, np.vstack((feature_extractor(words[:cut]), feature_extractor(words[cut:]))))
    assert not gapped[cut, 70:73].any() and x[cut, 70:73].any()
    assert feature_extractor(words[:0]).shape == (0, 95)
    poisoned = words[:1].copy()
    poisoned[:, ~DIRECT] = 255
    try:
        feature_extractor(poisoned)
    except ValueError:
        pass
    else:
        raise AssertionError('unmasked input accepted')

    old = physical_features(words, np.broadcast_to(DIRECT, words.shape))
    assert old.shape == (n, original_dim) and original_dim == 315
    return dict(donor=donor, frames=n, stock_encoded_donor_sha256=digest(stream),
                direct_octets_sha256=sha256(words[:, DIRECT].tobytes()).hexdigest(),
                existing_feature_groups=FEATURE_GROUPS, existing_features=original_dim,
                additional_columns=FEATURE_DIM, combined_columns=original_dim+FEATURE_DIM,
                original_315_float32_sha256=sha256(old.tobytes()).hexdigest(),
                additional_95_float32_sha256=sha256(x.tobytes()).hexdigest(),
                feature_names=FEATURE_NAMES, availability_names=AVAILABILITY_NAMES,
                populated_value_counts=counts, gain_subframes_by_observed_bits=by_count,
                endpoint_frames_by_origin=origins, contiguous_cut_test_word=cut,
                gap_reproduces_separate_calls=True, nonzero_unobserved_rejected=True,
                empty_timeline_shape=[0, 95], reader_pins=readers, extractor_sha256=digest(Path(__file__)),
                stock_receipts={str(p.relative_to(ROOT)):digest(p) for p in pins.values()})


if __name__ == '__main__':
    import argparse
    parser = argparse.ArgumentParser(description='Audit the fixed feature layout using one named open A1 donor.')
    parser.add_argument('output', type=Path)
    args = parser.parse_args()
    receipt = audit()
    with args.output.open('x') as target:
        json.dump(receipt, target, indent=2, allow_nan=False)
        target.write('\n')
