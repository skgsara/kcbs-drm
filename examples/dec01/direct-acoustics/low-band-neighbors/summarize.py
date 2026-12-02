"""Collect the four fits and eight independent speech waveform evaluations."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
from statistics import median

HERE = Path(__file__).resolve().parent


def digest(path):
    return sha256(path.read_bytes()).hexdigest()


def summarize(run, scores):
    protocol = digest(HERE / 'protocol.md')
    folds, sources = [], []
    for fold in range(4):
        fit_path = run / f'fold-{fold}.json'
        fit = json.loads(fit_path.read_bytes())
        if fit['fold'] != fold or fit['protocol_sha256'] != protocol or fit['generator_sha256'] != digest(HERE / 'predict.py'):
            raise ValueError('different donor protocol')
        folds.append(dict(fold=fold, donor_count=len(fit['donors']), centers_per_donor=fit['centers_per_donor'],
                          receipt_sha256=digest(fit_path), model_sha256=fit['model_sha256'], table_sha256=fit['table_sha256']))
        for source, prediction in fit['predictions'].items():
            row = json.loads((scores / (source + '.json')).read_bytes())
            if (source != row['source'] or row['input_predictions_sha256'] != prediction['sha256']
                    or row['scorer_sha256'] != digest(HERE / 'measure.py') or row['protocol_sha256'] != protocol):
                raise ValueError('different source, predictions or scorer')
            sources.append(row)
    if len({r['source'] for r in sources}) != 8 or len(sources) != 8:
        raise ValueError('expected eight distinct held-out sources')
    cohorts = {}
    for pop in ('a1', 'seoul'):
        rows = [r['arms'] for r in sources if r['population'] == pop]
        if len(rows) != 4:
            raise ValueError('expected four distinct sources in each cohort')
        summary = {}
        for arm in rows[0]:
            gains = [r[arm]['estoi'] - r['baseline']['estoi'] for r in rows]
            reductions = [100 * (1 - r[arm]['low_band_mse'] / r['baseline']['low_band_mse']) for r in rows]
            summary[arm] = dict(median_estoi=median(r[arm]['estoi'] for r in rows), median_paired_estoi_gain=median(gains),
                                median_low_band_mse_reduction_percent=median(reductions))
        cohorts[pop] = summary
    korean, = [r['arms'] for r in sources if r['source'] == 'librivox-ko-hyun-01']
    passed = (korean['neighbors']['estoi'] > korean['baseline']['estoi']
              and all(p['neighbors']['median_estoi'] > p['baseline']['median_estoi'] for p in cohorts.values()))
    return dict(protocol_sha256=protocol, folds=folds, sources=sources, cohorts=cohorts, broadcast_transfer_gate=passed)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('predictions', type=Path)
    parser.add_argument('scores', type=Path)
    parser.add_argument('output', type=Path)
    a = parser.parse_args()
    with a.output.open('x') as f:
        f.write(json.dumps(summarize(a.predictions, a.scores), indent=2, allow_nan=False) + '\n')
