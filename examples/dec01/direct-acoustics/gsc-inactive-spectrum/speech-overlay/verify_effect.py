"""Independently check intervention error and the uncertainty of signed AM transfer."""
from hashlib import file_digest
import json
from pathlib import Path

import numpy as np
from scipy.io import wavfile
from scipy.signal import resample_poly

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[4]
SEAL = '65e4f497363db8c54f51a3679d6565514eb4003ea770ad35fb8898c89bd1b137'
SCORE = '73ba89cffb9a8190c6be600115bd7c901b19a8989cc5934c5672d796ac228545'
ARMS = ('source', 'matched', 'flipped', 'displaced')
CONTROLS = ('source', 'flipped', 'displaced')
BASIS = np.sqrt(2 / 256) * np.cos(np.pi / 256 * (np.arange(256)[:, None] + .5) *
                                  (np.arange(112, 144)[None, :] + .5))


def digest(path):
    with path.open('rb') as f:
        return file_digest(f, 'sha256').hexdigest()


def pinned(item):
    path = ROOT / item['path']
    assert digest(path) == item['sha256'], path
    return path


def measured_file(row):
    sr, pcm = wavfile.read(pinned(row))
    assert sr == 32000 and pcm.dtype == np.int16 and pcm.ndim == 1
    return resample_poly(pcm.astype(float), 2, 5).reshape(-1, 256)


def physical(row):
    with np.load(pinned(row['fields']), allow_pickle=False) as f:
        bins, sign = f['bins'], f['sign']
    assert np.array_equal(sign != 0, (bins >= 112) & (bins < 144))
    positions = np.flatnonzero(sign)
    starts = (bins[positions] // 16 - 7) * 16
    return positions, starts


def project(words, starts):
    both = words @ BASIS
    return np.take_along_axis(both, starts[:, None] + np.arange(16), axis=1)


def authored(row, reference):
    idx, starts = physical(row)
    assert len(idx) == reference['signed_words']
    if not len(idx):
        return {}
    stock = np.fromfile(pinned(row['stock']), '<i2')
    core = resample_poly(stock.astype(float), 2, 5).reshape(-1, 256)
    target = project(core[idx], starts)
    denominator = np.sum(target ** 2)
    errors = {}
    for arm in ARMS:
        got = project(measured_file(row['files'][arm])[idx], starts)
        err = float(np.sum((got - target) ** 2) / denominator)
        np.testing.assert_allclose(err, reference['arms'][arm]['subbands']['combined']['band_nmse'],
                                   rtol=1e-11, atol=1e-12)
        errors[arm] = err
    return errors


def signed_intervals(row, measurements, am):
    idx, starts = physical(row)
    waves = {arm: measured_file(row['files'][arm]) for arm in ARMS}
    out = {}
    for a, b in [(57, 76), (95, 114), (6, 12)]:
        pick = (idx >= a*50) & (idx < b*50)
        times, cols = idx[pick], starts[pick]
        X = {arm: project(w[times], cols) for arm, w in waves.items()}
        blocks = times//50-a
        width = b-a
        # Each bootstrap draw is re-expressed as counts for complete seconds.
        draws = np.random.default_rng(2026120341+a).integers(width, size=(2000, width))
        cross = np.vstack([np.bincount(sample, minlength=width) for sample in draws])
        results = {}
        for lag, label in [(0, 'fixed'), (64000, 'five_seconds_late')]:
            pos = times[:, None]*256 - int(5.26*12800) - 326 + np.arange(256) + lag
            y = project(am[pos], cols)
            scores = {}
            for arm, x in X.items():
                sums = np.column_stack([np.bincount(blocks, weights=v, minlength=width)
                                        for v in (np.sum(x*y, axis=1), np.sum(x*x, axis=1),
                                                  np.sum(y*y, axis=1))])
                values = cross @ sums
                den = np.sqrt(values[:, 1]*values[:, 2])
                scores[arm] = np.divide(values[:, 0], den, out=np.full(len(den), np.nan), where=den>0)
            intervals = {other: np.nanquantile(scores['matched']-scores[other], [.025, .975]).tolist()
                         for other in CONTROLS}
            for other, ci in intervals.items():
                expected = measurements[f'{a}-{b}'][label+'_paired_signed_cosine_interval'][other]
                np.testing.assert_allclose(ci, expected, rtol=0, atol=5e-12)
            results[label] = intervals
        out[f'{a}-{b}'] = results
    return out


def run():
    assert digest(HERE/'sealed.json') == SEAL
    seal = json.loads((HERE/'sealed.json').read_bytes())['sources']
    score = json.loads((HERE/'results.json').read_bytes())
    assert score['sealed_sha256'] == SEAL and digest(HERE/'score.py') == score['score_sha256'] == SCORE
    gains = []
    passing = []
    counts = {}
    for name, ref in score['authored'].items():
        errors = authored(seal[name], ref)
        n = ref['signed_words']
        counts[name] = n
        if n >= 25:
            gains.append(errors['matched']-errors['source'])
            if all(errors['matched'] < errors[c] for c in CONTROLS):
                passing.append(name)
    assert sorted(passing) == sorted(score['authored_signed_error_winners'])
    expected = score['authored_median_matched_minus_controls']['band_nmse']['source']
    np.testing.assert_allclose(np.median(gains), expected)
    am_file = ROOT/'work/dec02-spectrum/simulcast-validation/comparison/6100.wav'
    assert digest(am_file) == score['am_sha256']
    sr, am = wavfile.read(am_file)
    assert sr == 12000 and am.dtype == np.int16
    intervals = signed_intervals(seal['nov28'], score['on_air'], resample_poly(am.astype(float),16,15))
    result = dict(forecast_sha256=SEAL, scoring_result_sha256=digest(HERE/'results.json'),
                  auditor_sha256=digest(Path(__file__)), authored_signed_words=counts,
                  qualifying_sources=len(gains), sources_beating_all_controls=passing,
                  median_band_nmse_change=float(np.median(gains)), bootstrap_signed_cosines=intervals)
    (HERE/'effect-audit.json').write_text(json.dumps(result, indent=2)+'\n')


if __name__ == '__main__':
    run()
