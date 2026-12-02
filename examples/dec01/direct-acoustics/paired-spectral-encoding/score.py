"""Score frozen EQ-augmented and clean-only forecasts on unmodified stock speech."""
import argparse
import hashlib
import json
from pathlib import Path
import sys

import numpy as np


HERE = Path(__file__).resolve().parent
DURATION = HERE.parent / 'speech-donor-duration'
PROTOCOL_SHA = '86ffba9a30d2e7ec834bb25880aef20ae98bb2a4dd3038c291739145e65f9507'
PRIOR_WAVE_SHA = '2568b14b66716d790ce0f06f98bf07e8b67a58d0b049baf346ad837638807b95'
PRIOR_MEL_SHA = '959ddb25a6bf4ef4e69391d3c31c26ab1921fc7bb98566701ea4e4f4c6a4b62a'
ARMS = ('strong', 'matched', 'augmented')
COMPARATORS = ARMS[:2]
REGIONS = {'corrected': (5, 19), 'lower': (5, 12), 'upper': (12, 19), 'all': (0, 32)}
BLOCK_FRAMES = 50
DRAWS = 10000
SEED = 20270108
A1 = ('librivox-ko-hyun-01', 'librivox-en-spc160-duringmusic',
      'librivox-en-spc160-withaflower', 'librivox-en-spc160-anticipation')
SEOUL = ('s02', 's11', 's27', 's36')
SOURCE_ORDER = A1 + SEOUL
DONORS = ('s01', 's06', 's07', 's12', 's16', 's17', 's21', 's22', 's26', 's31', 's32', 's37')


def sha(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def array_sha(arr):
    return hashlib.sha256(np.ascontiguousarray(arr).tobytes()).hexdigest()


def checked_json(path, expected):
    if sha(path) != expected:
        raise ValueError(f'Unexpected digest for {path}')
    return json.loads(path.read_bytes())


def frozen_forecasts(work, prior):
    """Validate every prediction and freeze its contents in memory before label access."""
    out = work / 'out'
    archive, pins = {}, {}
    corpus_sha = sha(work / 'encodings/manifest.json')
    for fold, target in enumerate(A1):
        fit_path = out / f'fold-{fold}.json'
        record = json.loads(fit_path.read_bytes())
        expected = {target, *SEOUL} if fold == 0 else {target}
        if (record['fold'] != fold or record['protocol_sha256'] != PROTOCOL_SHA
                or record['target'] != target or set(record['predictions']) != expected
                or tuple(record['training_speakers']) != DONORS or record['matched_frame_equivalent'] != 12 * 3100
                or record['regularization'] != .002 or not record['clean_strong_matches_registered']
                or record['encodings_manifest_sha256'] != corpus_sha
                or sha(out / f'weights-{fold}.npz') != record['weights_sha256']):
            raise ValueError(f'Unexpected target roster, fold or protocol in {fit_path}')
        for name in sorted(expected):
            entry = record['predictions'][name]
            path = out / (name + '.npz')
            if entry['file'] != path.name or sha(path) != entry['sha256']:
                raise ValueError(f'Forecast hash or file differs for {name}')
            ref = prior[name]
            if (ref['calibration_fold'] != fold or entry['frames'] != ref['frames']
                    or entry['frozen_strong_npz_sha256'] != ref['predictions_sha256']):
                raise ValueError(f'Incorrect calibration fold for {name}')
            with np.load(path, allow_pickle=False) as data:
                forecasts = {arm: data[arm] for arm in ARMS}
            for arm, bands in forecasts.items():
                if (bands.dtype != np.float32 or bands.shape != (ref['frames'], 32)
                        or not np.isfinite(bands).all()):
                    raise ValueError(f'Invalid spectrum in {name}/{arm}')
            strong = forecasts['strong']
            digest = array_sha(strong)
            if digest != ref['arms']['candidate']['predicted_bands_sha256']:
                raise ValueError(f'Frozen duration forecast differs for {name}')
            for arm in ('matched', 'augmented'):
                bands = forecasts[arm]
                if (np.abs(bands[:, 5:19] - strong[:, 5:19]) > .500002).any():
                    raise ValueError(f'{name}/{arm} exceeded its fixed partial correction')
                if (bands[:, :5].tobytes() != strong[:, :5].tobytes()
                        or bands[:, 19:].tobytes() != strong[:, 19:].tobytes()):
                    raise ValueError(f'{name}/{arm} changed a band outside [5,19)')
            archive[name] = forecasts
            pins[name] = dict(fold=fold, frames=ref['frames'], fit_receipt_sha256=sha(fit_path),
                              forecast_archive_sha256=entry['sha256'], strong_bands_sha256=digest)
    if set(archive) != set(SOURCE_ORDER):
        raise ValueError('Expected eight distinct forecasts')
    return archive, pins


def source_scores(forecasts, truth, ordinal, prior_mse):
    starts = np.arange(0, len(truth), BLOCK_FRAMES)
    block_lengths = np.diff(np.r_[starts, len(truth)])
    squared = {arm: (values.astype(np.float64) - truth)**2 for arm, values in forecasts.items()}
    if not np.isclose(squared['strong'].mean(), prior_mse, atol=1e-12, rtol=0):
        raise ValueError('The previously published all-band strong-model MSE did not reproduce')
    rng = np.random.Generator(np.random.PCG64(SEED + ordinal))
    draws = rng.integers(0, len(starts), size=(DRAWS, len(starts)))
    regions, blocks = {}, {}
    for region, (lo, hi) in REGIONS.items():
        sums = {arm: np.add.reduceat(error[:, lo:hi].sum(axis=1), starts) for arm, error in squared.items()}
        mse = {arm: float(s.sum() / (len(truth) * (hi-lo))) for arm, s in sums.items()}
        sampled = {arm: s[draws].sum(axis=1) for arm, s in sums.items()}
        comparisons = {}
        for comp in COMPARATORS:
            if (sampled[comp] <= 0).any() or mse[comp] <= 0:
                raise ValueError('Zero bootstrap MSE denominator')
            # Equal sampled denominators for paired arms cancel, including a resampled partial block.
            gain = 100 * (1 - sampled['augmented'] / sampled[comp])
            comparisons[comp] = dict(reduction_percent=100 * (1 - mse['augmented'] / mse[comp]),
                                     bootstrap_95_percent=np.quantile(gain, [.025, .975]).tolist())
        regions[region] = dict(mse=mse, augmented_vs=comparisons)
        blocks[region] = {arm: s.tolist() for arm, s in sums.items()}
    detail = dict(block_lengths_frames=block_lengths.tolist(), block_squared_error_sums=blocks)
    return regions, detail


def summarize(sources):
    summary, checks = {}, {}
    for cohort, names in (('a1', A1), ('seoul', SEOUL)):
        population = {}
        for region in REGIONS:
            values = {}
            for comp in COMPARATORS:
                gains = [sources[name]['regions'][region]['augmented_vs'][comp]['reduction_percent']
                         for name in names]
                median = float(np.median(gains))
                positive = int(np.count_nonzero(np.asarray(gains) > 0))
                values[comp] = dict(median_reduction_percent=median, positive_sources=positive)
                if region == 'corrected':
                    checks[f'{cohort}_{comp}_median_at_least_0.5_percent'] = median >= .5
                    checks[f'{cohort}_{comp}_three_positive'] = positive >= 3
            population[region] = values
        summary[cohort] = population
    for comp in COMPARATORS:
        hyun = sources[A1[0]]['regions']['corrected']['augmented_vs'][comp]['reduction_percent']
        checks[f'hyun_positive_vs_{comp}'] = hyun > 0
    return dict(cohorts=summary, material_gate=checks, passes_spectral_transfer_gate=all(checks.values()))


def write_json(path, data):
    with path.open('x') as stream:
        json.dump(data, stream, indent=2, allow_nan=False)
        stream.write('\n')


def score(work, output, compact):
    if sha(HERE / 'protocol.md') != PROTOCOL_SHA:
        raise ValueError('Changed spectral augmentation protocol')
    old = checked_json(DURATION / 'results.json', PRIOR_WAVE_SHA)
    prior = {row['source']: row for row in old['sources']}
    forecasts, pins = frozen_forecasts(work, prior)
    # Defer even reference registry imports until all eight forecast archives pass validation.
    sys.path.insert(0, str(HERE.parent / 'speech-bound-features'))
    from labels import load_mel
    old_mel = checked_json(DURATION / 'envelopes.json', PRIOR_MEL_SHA)['sources']
    sources, blocks = {}, {}
    for ordinal, name in enumerate(SOURCE_ORDER):
        frames = pins[name]['frames']
        y = load_mel(name, frames, evaluation=True)
        ref = old_mel[name]
        digest = array_sha(y)
        if digest != ref['target_sha256'] or frames != ref['frames']:
            raise ValueError(f'The original stock targets did not reproduce for {name}')
        regions, blocks[name] = source_scores(forecasts[name], y, ordinal, ref['log_mel_mse']['candidate'])
        sources[name] = dict(**pins[name], bootstrap_seed=SEED+ordinal, target_sha256=digest, regions=regions)
    report = dict(protocol_sha256=PROTOCOL_SHA, score_sha256=sha(Path(__file__)),
                  prior_duration_results_sha256=PRIOR_WAVE_SHA, prior_duration_envelopes_sha256=PRIOR_MEL_SHA,
                  band_intervals_zero_based_half_open=REGIONS, bootstrap_block_frames=BLOCK_FRAMES,
                  bootstrap_draws=DRAWS, sources=sources, summary=summarize(sources))
    write_json(output, dict(**report, bootstrap_blocks=blocks))
    if compact is not None:
        write_json(compact, dict(**report, detailed_results_sha256=sha(output)))
    return report


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('work', type=Path)
    p.add_argument('output', type=Path)
    p.add_argument('--compact', type=Path, help='Also write a portable summary without block-level sums.')
    args = p.parse_args()
    score(args.work, args.output, args.compact)
