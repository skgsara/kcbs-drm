"""Build source-isolated music Ridge inputs from the three A1 recordings and two IQs."""
import argparse
from hashlib import sha256
from itertools import combinations
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory

import numpy as np
from threadpoolctl import threadpool_limits

HERE = Path(__file__).resolve().parent
PRIOR = HERE.parent / 'tcx-harmonic-carrier'
sys.path.insert(0, str(PRIOR))
import holdout as prior

ROOT = prior.model.ROOT
OUT = ROOT / 'work/dec02-spectrum/music-waveform-training/input'
NAMES = tuple(name for name, _ in prior.DONORS)
PHASE = ('3205', '6140')
# The two published endpoint coordinates were registered before this experiment.
PASSAGE = np.arange(2631293400, 2631294000, dtype=np.int64)
RF_PASSAGE_BANDS = 'e97066523896121a6f5c82942ce996a68eeb146fa484fe7a88a03f81d1958f61'


def array_digest(a):
    return sha256(np.ascontiguousarray(a).tobytes()).hexdigest()


def write_json(path, obj):
    path.write_text(json.dumps(obj, indent=2, allow_nan=False) + '\n')


def runs_from_coordinates(coords):
    if coords.ndim != 1 or len(coords) == 0 or np.any(np.diff(coords) <= 0):
        raise ValueError('coordinates must be strictly increasing')
    cuts = np.r_[0, np.flatnonzero(np.diff(coords) != 1) + 1, len(coords)]
    return np.column_stack((cuts[:-1], cuts[1:])).astype(np.int64)


def export(root, fold, source, fitted_names, fitted, coords, words, observed, expected_hash=None):
    if source in fitted_names or (fold != 'rf' and NAMES[int(fold)] in fitted_names):
        raise ValueError(f'held-out source leaked into Ridge for {fold}/{source}')
    if words.dtype != np.uint8 or words.shape != (len(coords), 33) or observed.dtype != bool:
        raise ValueError('unexpected direct projection')
    if observed.shape != words.shape or not np.all(observed == prior.VISIBLE) or np.any(words[~observed]):
        raise ValueError('expected exactly the 22 universal visible octets')
    runs = runs_from_coordinates(coords)
    ridge, keep, low, high = fitted
    bands = np.empty((len(coords), prior.model.BANDS), np.float32)
    interior = np.zeros(len(coords), bool)
    for start, stop in runs:
        span = slice(start, stop)
        features = prior.model.acoustic_features(words[span], observed[span])
        bands[span] = np.clip(ridge.predict(features[:, keep]), low, high)
        if stop - start > 4:
            interior[start + 2:stop - 2] = True
    if not np.isfinite(bands).all():
        raise ValueError('nonfinite initial band estimates')
    score_mask = np.ones(len(coords), bool)
    if source in PHASE:
        score_mask = (coords >= PASSAGE[0]) & (coords <= PASSAGE[-1]) & interior
        if not np.array_equal(coords[score_mask], PASSAGE):
            raise ValueError('original fixed RF passage incomplete')
    bands_sha = array_digest(bands)
    scored_sha = array_digest(bands[score_mask])
    if expected_hash and scored_sha != expected_hash:
        raise ValueError(f'{fold}/{source}: published band digest differs ({scored_sha})')
    path = root / f'fold-{fold}' / f'{source}.npz'
    path.parent.mkdir(exist_ok=True)
    np.savez_compressed(path, coords=coords, words=words, observed=observed, modes=words[:, 0],
                        bands=bands, runs=runs, interior=interior, score_mask=score_mask)
    return dict(file=str(path.relative_to(root)), sha256=prior.digest(path), source=source, fold=fold,
                ridge_training_sources=list(fitted_names), frames=len(coords),
                coordinate_runs_inclusive=[[int(coords[a]), int(coords[b-1])] for a, b in runs],
                score_frames=int(score_mask.sum()), words_sha256=array_digest(words),
                full_bands_sha256=bands_sha, scored_bands_sha256=scored_sha,
                published_scored_bands_sha256=expected_hash)


def donor_pool(reference, root, scratch):
    (root / 'pcm').mkdir(exist_ok=True)
    recordings, pcms = {}, []
    for name, filename in prior.DONORS:
        record = prior.prepare(name, filename, prior.model.BASELINE, scratch / name)
        pcm = prior.stock_pcm(record)
        approved = reference[name]
        if (any(record.provenance[key] != approved[key] for key in record.provenance)
                or len(pcm) != approved['frames'] or array_digest(pcm) != approved['decoded_pcm_sha256']):
            raise ValueError(f'{name}: source, stock stream or PCM differs from prior holdout')
        path = root / 'pcm' / f'{name}.npy'
        if path.exists():
            saved = np.load(path, allow_pickle=False)
            if saved.dtype != pcm.dtype or saved.shape != pcm.shape or not np.array_equal(saved, pcm):
                raise ValueError(f'{name}: inconsistent saved donor stock PCM')
        else:
            np.save(path, pcm, allow_pickle=False)
        pcms.append(dict(source=name, file=str(path.relative_to(root)), sha256=prior.digest(path),
                         frames=len(pcm), decoded_pcm_sha256=array_digest(pcm), **record.provenance))
        recordings[name] = record
    return recordings, pcms


def donor_cases():
    cases = []
    for fold, held in enumerate(NAMES):
        for name in NAMES:
            trainers = tuple(n for n in NAMES if n != held and n != name)
            cases.append((str(fold), name, trainers))
    for name in NAMES:
        cases.append(('rf', name, tuple(n for n in NAMES if n != name)))
    return cases


def export_donors(pool, root, reference):
    result = []
    cases = donor_cases()
    for group_size in (1, 2):
        for trainers in combinations(NAMES, group_size):
            fitted = prior.fit_spectrum([pool[n] for n in trainers])
            for fold, name, registered in cases:
                if registered != trainers:
                    continue
                rec = pool[name]
                coords = np.arange(len(rec.words), dtype=np.int64)
                observed = np.broadcast_to(prior.VISIBLE, rec.words.shape)
                expected = reference[name]['predicted_spectrum_sha256'] if group_size == 2 else None
                result.append(export(root, fold, name, trainers, fitted, coords, rec.words, observed, expected))
            print('built Ridge from ' + ', '.join(trainers), flush=True)
    if len(result) != len(cases):
        raise RuntimeError('incomplete source-disjoint donor cases')
    return result


def export_radios(pool, root):
    from prepare_rf import load_radio
    result = []
    fitted = prior.fit_spectrum([pool[n] for n in NAMES])
    for carrier in PHASE:
        coords, modes, words, observed = load_radio(int(carrier), root / 'radio-reproduction')
        if not np.array_equal(words[:, 0], modes):
            raise ValueError('mode differs from observed octet zero')
        result.append(export(root, 'rf', carrier, NAMES, fitted, coords, words, observed, RF_PASSAGE_BANDS))
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, default=OUT)
    parser.add_argument('--stage', choices=('all', 'donors', 'radio'), default='all',
                        help='radio consumes the independently replayed native outputs from prepare_rf.py')
    args = parser.parse_args()
    root = args.output.resolve()
    root.mkdir(parents=True, exist_ok=True)
    published = PRIOR / 'holdout-result.json'
    doc = json.loads(published.read_text())
    reference = {row['target']: row for row in doc['folds']}
    if list(reference) != list(NAMES):
        raise ValueError('published held-out sources differ')
    for key, expected in doc['hashes'].items():
        if prior.digest(ROOT / key) != expected:
            raise ValueError(f'prior dependency changed: {key}')
    with TemporaryDirectory() as temp, threadpool_limits(limits=1):
        pool, pcms = donor_pool(reference, root, Path(temp))
        if args.stage in ('all', 'donors'):
            arrays = export_donors(pool, root, reference)
            write_json(root / 'donors.json', dict(pcm=pcms, arrays=arrays))
        if args.stage in ('all', 'radio'):
            arrays = export_radios(pool, root)
            write_json(root / 'radio.json', dict(arrays=arrays))
    if all((root / f'{stage}.json').exists() for stage in ('donors', 'radio')):
        finalize(root, published)


def finalize(root, published):
    donors = json.loads((root / 'donors.json').read_text())
    radios = json.loads((root / 'radio.json').read_text())
    for row in donors['pcm'] + donors['arrays'] + radios['arrays']:
        if prior.digest(root / row['file']) != row['sha256']:
            raise ValueError(f'output digest mismatch for {row["file"]}')
    protocol = HERE / 'protocol.md'
    files = [published, HERE / 'prepare.py', HERE / 'prepare_rf.py', protocol,
             HERE.parent / 'tcx-harmonic-carrier/receipt.json']
    source_pins = {str(p.relative_to(ROOT)):prior.digest(p) for p in files}
    relative = ['donors.json', 'radio.json', 'radio-reproduction/manifest.json']
    write_json(root / 'manifest.json', dict(
        schema=1, fold_targets={str(i):n for i,n in enumerate(NAMES)},
        range_convention='runs are half-open row offsets; native coordinates count 20 ms slots',
        phase='radio initial bands computed on separate full native runs before selecting the fixed 600 rows',
        fixed_programme_frames_half_open=[260, 860], fixed_native_coordinates_half_open=[2631293400, 2631294000],
        sample_rate=prior.model.RATE, frames_per_second=50, samples_per_frame=prior.model.HOP,
        sources=source_pins, input_receipts={k:prior.digest(root/k) for k in relative},
        donor_pcm=donors['pcm'], predictions=donors['arrays'] + radios['arrays']))


if __name__ == '__main__':
    main()
