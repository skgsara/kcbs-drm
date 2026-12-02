"""Score frozen held-out vocal estimates against independent MUSDB vocal/bass stems."""
import json

import numpy as np

from corpus import HERE, PROTOCOL, WORK, digest, save


def totals(voice, bass, pred, shipped):
    paired = np.isfinite(voice) & np.isfinite(pred)
    voiced = np.isfinite(voice)
    est = np.isfinite(pred)
    distinct = voiced & np.isfinite(bass) & (np.abs(12*np.log2(voice/bass)) >= 2)
    def hit(hz, ref):
        return np.abs(12*np.log2(hz/ref)) <= .5
    chroma = np.abs((12*np.log2(pred/voice)+6)%12-6) <= .5
    return dict(words=len(voice), ref=int(voiced.sum()), estimate=int(est.sum()), joint=int(paired.sum()),
                raw=int(hit(pred,voice).sum()), chroma=int(chroma.sum()), baseline=int(hit(shipped,voice).sum()),
                distinct=int(distinct.sum()), distinct_vocal=int((distinct & hit(pred,voice)).sum()),
                distinct_bass=int((distinct & hit(pred,bass)).sum()),
                **{f'shift_{s}':int(hit(np.roll(pred,s),voice).sum()) for s in (-100,-50,50,100)})


def measures(count):
    ratio = lambda a,b: np.divide(a,b, out=np.full(np.shape(a), np.nan), where=np.asarray(b)>0)
    ref,raw = count['ref'],count['raw']
    shifted = np.maximum.reduce([count[f'shift_{i}'] for i in (-100,-50,50,100)])
    return dict(raw_pitch=ratio(raw,ref), raw_chroma=ratio(count['chroma'],ref),
                joint_pitch=ratio(raw,count['joint']), voiced_precision=ratio(count['joint'],count['estimate']),
                voiced_recall=ratio(count['joint'],ref), predicted_coverage=ratio(count['estimate'],count['words']),
                reference_coverage=ratio(ref,count['words']), previous_pitch=ratio(count['baseline'],ref),
                best_shift_pitch=ratio(shifted,ref), above_best_shift=ratio(raw-shifted,ref),
                above_previous=ratio(raw-count['baseline'],ref),
                distinct_vocal_advan=ratio(count['distinct_vocal']-count['distinct_bass'],count['distinct']))


def serial(x):
    return {k:float(v) if np.isfinite(v) else None for k,v in x.items()}


def main():
    seal = json.loads((HERE/'forecasts.json').read_bytes())
    assert seal['protocol'] == PROTOCOL and seal['forecaster'] == digest(HERE/'model.py')
    names = json.loads((WORK/'inventory.json').read_bytes())
    rows = []
    for key,pin in seal['test_forecasts'].items():
        path = WORK/f'{key}-forecast.npz'
        assert digest(path) == pin and names[key].startswith('test/')
        with np.load(path) as pred, np.load(WORK/f'{key}-test-truth.npz') as target:
            v,b = target['f0']
            assert len(v) == len(pred['voice'])
            c = totals(v[5:-5],b[5:-5],pred['voice'][5:-5],pred['previous'][5:-5])
            rows.append(dict(name=names[key], source=key, counts=c, metrics=serial(measures(c))))
    summed = {k:sum(r['counts'][k] for r in rows) for k in rows[0]['counts']}
    point = serial(measures(summed))
    rng = np.random.default_rng(1447)
    boot = rng.integers(len(rows),size=(2000,len(rows)))
    values = measures({k:np.array([r['counts'][k] for r in rows])[boot].sum(axis=1) for k in summed})
    ci = {k:np.nanpercentile(v,[2.5,97.5]).tolist() for k,v in values.items()}
    gate = (point['raw_pitch'] >= .2 and (point['voiced_precision'] or 0.) > .6 and
            min(ci[k][0] for k in ('above_previous','above_best_shift','distinct_vocal_advan')) > 0)
    report = dict(protocol=PROTOCOL, forecasts_sha256=digest(HERE/'forecasts.json'), held_out_tracks=len(rows),
                  counts=summed, metrics=point, song_bootstrap95=ci, passes=gate, per_track=rows)
    save(HERE/'results.json',report)
    print(json.dumps({k:v for k,v in report.items() if k != 'per_track'},indent=2))


if __name__ == '__main__':
    main()
