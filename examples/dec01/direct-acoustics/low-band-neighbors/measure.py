"""Measure held-out low-band energy error and rendered PCM16 intelligibility."""
import argparse
import importlib.util
import json
from pathlib import Path
from types import SimpleNamespace

import numpy as np
from threadpoolctl import threadpool_limits

HERE = Path(__file__).resolve().parent
DURATION = HERE.parent/'speech-donor-duration'
spec = importlib.util.spec_from_file_location('speech_frequency_controls', DURATION/'frequency-control/source.py')
control = importlib.util.module_from_spec(spec)
spec.loader.exec_module(control)
duration = control.duration
hash_file = control.seoul.digest
ARMS = ('baseline', 'constant', 'linear', 'neighbors', 'shuffled')


def evaluate(folder, row):
    source, fold, population = row['source'], row['calibration_fold'], row['population']
    ordinal = fold if population == 'a1' else control.seoul.SPEAKERS.index(source)
    seed = (20261206 if population == 'a1' else 20261202) + ordinal
    old_path = duration.PRIOR / ('a1-waveform.json' if population == 'a1' else 'seoul-waveform.json')
    old = json.loads(old_path.read_bytes())['folds'][ordinal]
    args = SimpleNamespace(original_work=duration.CACHE/'intelligibility-training', iq_root=duration.CACHE/'korean-word-wave',
                           carrier_model=duration.CACHE/'partial-speech-rf/model.npz')
    _, carrier, eligible, _, info = duration.conditions(row, fold, old, args)
    if info['carrier_sha256'] != row['carrier_sha256']:
        raise ValueError('carrier differs from existing waveform')
    path = folder / (source + '.npz')
    fit = json.loads((folder/f'fold-{fold}.json').read_bytes())
    if (fit['predictions'][source]['sha256'] != hash_file(path) or fit['protocol_sha256'] != hash_file(HERE/'protocol.md')
            or fit['generator_sha256'] != hash_file(HERE/'predict.py')):
        raise ValueError('source predictions differ from freeze')
    with np.load(path, allow_pickle=False) as z:
        if set(z.files) != set(ARMS):
            raise ValueError('wrong prediction arms')
        bands = {k:z[k] for k in ARMS}
    renders = {}
    for name, band in bands.items():
        np.testing.assert_array_equal(band[:,19:], bands['baseline'][:,19:])
        renders[name] = duration.render(band,carrier,eligible,fold,row['gain'])
    if renders['baseline'][1]['wav_sha256'] != row['arms']['candidate']['wav_sha256']:
        raise ValueError('baseline PCM differs from independently verified longer-donor model')
    truth = control.labels.load_mel(source, row['frames'], evaluation=True)
    if population == 'a1':
        pcm_path = control.a1.fusion.CACHE/source/'clean.pcm'
        pcm = np.fromfile(pcm_path, '<i2')
    else:
        pcm = control.level.stock_seoul_pcm(source,old)
    from hashlib import sha256
    if sha256(np.asarray(pcm,dtype='<i2').tobytes()).hexdigest() != row['scored_stock_pcm_sha256']:
        raise ValueError('stock scoring PCM differs')
    arms = {}
    for name,(wave,metrics) in renders.items():
        err = bands[name][:,:19].astype(float)-truth[:,:19]
        measured = control.level.metrics(wave,pcm,seed)
        arms[name] = dict(wav_sha256=metrics['wav_sha256'], estoi=measured['estoi'], low_band_mse=float(np.mean(err**2)),
                          rms_difference_db=measured['rms_difference_db'], clipped_samples=metrics['pcm_saturated_samples'])
    if abs(arms['baseline']['estoi']-row['arms']['candidate']['pcm16_estoi'])>1e-10:
        raise ValueError('baseline eSTOI differs')
    return dict(source=source, population=population, frames=len(truth), input_predictions_sha256=hash_file(path),
                carrier_sha256=info['carrier_sha256'], stock_pcm_sha256=row['scored_stock_pcm_sha256'], arms=arms)


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('predictions',type=Path)
    p.add_argument('source',choices=control.SOURCES)
    p.add_argument('output',type=Path)
    a=p.parse_args()
    info=json.loads((DURATION/'results.json').read_bytes())
    row, = [r for r in info['sources'] if r['source']==a.source]
    with threadpool_limits(limits=1):
        result=evaluate(a.predictions,row)
    result.update(protocol_sha256=hash_file(HERE/'protocol.md'),scorer_sha256=hash_file(Path(__file__)))
    with a.output.open('x') as f:
        f.write(json.dumps(result,indent=2,allow_nan=False)+'\n')


if __name__ == '__main__':
    main()
