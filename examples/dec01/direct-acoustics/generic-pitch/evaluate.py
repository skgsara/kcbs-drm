"""Score both GENERIC period alternatives on stock speech and measured acoustic periods."""
import argparse
import importlib.util
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory

import numpy as np

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
sys.path.insert(0, str(ROOT / 'scripts'))
from evs_generic_pitch import exact_pair_change, generic_pitch_pairs

spec = importlib.util.spec_from_file_location('pitch_ground_truth', HERE.parent / 'voiced-pitch/trajectory/evaluate.py')
reference = importlib.util.module_from_spec(spec)
spec.loader.exec_module(reference)
fingerprint = reference.parent.digest


def read_words(path):
    raw = np.fromfile(path, '<u2').reshape(-1, 266)
    if not np.all(raw[:, :2] == [0x6b21, 264]):
        raise ValueError('expected continuous 13.2 kb/s stock input')
    known = np.arange(33) % 3 != 1
    bits = raw[:, 2:][:, np.repeat(known, 8)]
    if not np.isin(bits, (0x7f, 0x81)).all():
        raise ValueError('unexpected G.192 symbol')
    words = np.zeros((len(raw), 33), np.uint8)
    words[:, known] = np.packbits(bits == 0x81, axis=1)
    return words, np.broadcast_to(known, words.shape)


def inventory(pairs):
    available = np.isfinite(pairs).any(axis=1)
    ambiguous = np.isfinite(pairs).all(axis=1) & (pairs[:, 0] != pairs[:, 1])
    changes = exact_pair_change(pairs)
    return dict(words=len(pairs), subframes=int(available.sum()), two_distinct_periods=int(ambiguous.sum()),
                two_distinct_pairs=int((ambiguous.any(axis=1) & available.all(axis=1)).sum()),
                exact_subframes=int((available & ~ambiguous).sum()), exact_changes=int(np.isfinite(changes).sum()),
                exact_changes_with_two_periods=int((np.isfinite(changes) & ambiguous.any(axis=1)).sum()),
                nonzero_exact_changes=int((np.isfinite(changes) & (changes != 0)).sum()))


def rf_coverage(path):
    with np.load(path, allow_pickle=False) as z:
        pairs = generic_pitch_pairs(z['direct_octets'], z['direct_octet_mask'])
    pairs = pairs[np.isfinite(pairs[..., 0]).any(axis=-1)]
    return dict(projection_sha256=fingerprint(path), **inventory(pairs))


def acoustic(pairs, periods, mode, ordinal):
    periodic = np.isfinite(periods)
    def score(rows):
        error = np.abs(12 * np.log2(rows / periods[:, None, :]))
        best = np.fmin(error[:, 0], error[:, 1])
        return float(np.mean(best[periodic] <= 1))
    rng = np.random.default_rng([20261202, 116, ordinal])
    shuffled = []
    for _ in range(31):
        order = np.arange(len(pairs))
        for octet in np.unique(mode):
            idx = np.flatnonzero(mode == octet)
            order[idx] = rng.permutation(idx)
        shuffled.append(score(pairs[order]))
    restrained = np.where(np.isfinite(pairs[:, 1]), pairs[:, 1], pairs[:, 0])
    single = np.abs(12 * np.log2(restrained[periodic] / periods[periodic]))
    return dict(periodic_subframes=int(periodic.sum()), eligible_period_positions=int(periods.size),
                nearest_within_semitone=score(pairs), restrained_first_within_semitone=float(np.mean(single <= 1)),
                shuffled_mean=float(np.mean(shuffled)), shuffled_draws=shuffled)


def open_control(entry, cache, probe, temp, ordinal):
    path = cache / entry['name']
    stream, pcm = path / 'speech.192', path / 'clean.pcm'
    if fingerprint(stream) != entry['stream_sha256'] or fingerprint(pcm) != entry['clean_sha256']:
        raise ValueError(f"unexpected training control {entry['name']}")
    words, known = read_words(stream)
    all_pairs = generic_pitch_pairs(words, known)
    frames = np.flatnonzero(np.isfinite(all_pairs[:, :, 0]).any(axis=1))
    pairs = all_pairs[frames]
    truth = reference.ground_truth(frames, stream, pcm, probe, temp)
    stock = truth['stock'][:, 2:]
    branch_matches = (pairs == stock[:, None, :]).all(axis=2)
    if not branch_matches.any(axis=1).all():
        raise ValueError('no single branch matched the stock pair')
    change = exact_pair_change(pairs)
    observed = np.isfinite(change)
    np.testing.assert_array_equal(change[observed], (stock[:, 1] - stock[:, 0])[observed])
    return dict(name=entry['name'], stream_sha256=fingerprint(stream), pcm_sha256=fingerprint(pcm),
                **inventory(pairs), stock_matched_pairs=int(branch_matches.any(axis=1).sum()),
                stock_extended_only=int((branch_matches[:, 0] & ~branch_matches[:, 1]).sum()),
                acoustic=acoustic(pairs, truth['yin'][:, 2:], words[frames, 0], ordinal))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('output', type=Path)
    parser.add_argument('--a1', type=Path, default=ROOT / 'work/dec01-iq/issue4-acelp/run1')
    parser.add_argument('--receivers', type=Path, default=ROOT / 'work/dec02-pitch')
    args = parser.parse_args()
    protocol = fingerprint(HERE / 'protocol.md')
    if protocol != 'df1176c7815ffe6b693154a8617a0983bbfd865b50a28b561aa244c66d509147':
        raise ValueError('unexpected validation protocol')
    pins = json.loads((HERE.parent / 'issue4-acelp/result.json').read_bytes())['sources']
    with TemporaryDirectory() as work:
        tmp = Path(work)
        probe = reference.parent.stock_probe(tmp)
        rows = [open_control(entry, args.a1, probe, tmp, i) for i, entry in enumerate(pins)]
    radio = {}
    for band, name in (('3205', 'trajectory-3205-diversity'), ('6140', 'trajectory-6140-diversity'),
                       ('nov19', 'nov19-with-trajectory')):
        rx = args.receivers / name
        radio[band] = {k: rf_coverage(p / 'transport/direct-slots.npz')
                       for k,p in (('primary', rx), ('diversity', rx / 'diversity'))}
    report = dict(protocol_sha256=protocol, reader_sha256=fingerprint(ROOT / 'scripts/evs_generic_pitch.py'),
                  scorer_sha256=fingerprint(Path(__file__)), sources=rows, radio=radio)
    with args.output.open('x') as target:
        target.write(json.dumps(report, indent=2, allow_nan=False) + '\n')
