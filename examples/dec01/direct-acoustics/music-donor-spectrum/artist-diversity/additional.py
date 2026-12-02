"""Evaluate sealed music forecasts on the two previously registered extra on-air intervals."""
import argparse
from collections import Counter
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

import numpy as np

from prepare_artists import HERE, WORK, digest, write

HISTORY = HERE.parents[1] / 'on-air-music-quality'
EXTENDED = HERE.parent / 'extended'


def load_historical(destination):
    # The legacy reference reader imports a module named model from its own study.
    script = ('from evaluate import reference; import sys,numpy as np; '
              'ids,c,pcm,_,good,_=reference(); '
              'np.savez(sys.argv[1],ids=ids,classes=c,pcm=pcm.reshape(-1,640),good=good)')
    subprocess.run([sys.executable, '-B', '-c', script, str(destination)], cwd=HISTORY, check=True)
    with np.load(destination, allow_pickle=False) as z:
        return {key: z[key] for key in z.files}


def spectral_rows(waves, reference):
    ref = reference.astype(np.float32)
    if not np.all(np.mean(ref ** 2, axis=1) > (32768 * 10 ** (-60 / 20)) ** 2):
        raise ValueError('Unexpected inactive reference word')
    window = np.hanning(640).astype(np.float32)
    def spectrum(pcm):
        return 20 * np.log10(1 + abs(np.fft.rfft(pcm.astype(np.float32) * window, axis=1)[:, 1:160]))
    target = spectrum(ref)
    return {k: np.sqrt(np.mean((spectrum(data) - target) ** 2, axis=1)) for k, data in waves.items()}


def read_forecasts():
    waves = {}
    for directory, keys in [('forecast', ('seven', 'augmented')), ('bass-forecast', ('seven_bass', 'augmented_bass'))]:
        root = WORK / directory
        entry = json.loads((root / 'forecast.json').read_bytes())['forecasts']['3205']
        path = root / entry['file']
        if digest(path) != entry['sha256']:
            raise ValueError('Forecast checksum differs')
        with np.load(path, allow_pickle=False) as z:
            waves.update({k:z[k] for k in keys})
    return waves


def run(out):
    with TemporaryDirectory() as tmp:
        ref = load_historical(Path(tmp) / 'historical.npz')
    waves = read_forecasts()
    earlier = json.loads((EXTENDED / 'results.json').read_bytes())
    published = json.loads((HISTORY / 'receipt.json').read_bytes())['receivers']['3205']['erasure_curve_lsd_db']
    rate = sorted(int(k) for k in published)
    source_zero = 2631293280
    def rows(ix):
        words = ref['ids'][ix] - source_zero
        if np.min(words) < 0 or np.max(words) >= len(waves['seven']) or not ref['good'][ix].all():
            raise ValueError('Selected words are outside the common, reference-supported reception')
        return spectral_rows({k:v[words] for k,v in waves.items()}, ref['pcm'][ix])
    spans = [r['ledger_frames'] for r in earlier['primary_passages']]
    extras = {}
    for i, ix in enumerate([np.arange(a,b) for a,b in spans] + [np.concatenate([np.arange(a,b) for a,b in spans])]):
        errors = rows(ix)
        baseline = earlier['primary_passages'][i]['receivers']['3205'] if i < len(spans) else earlier['pooled_primary']['3205']
        if abs(errors['seven'].mean() - baseline['arms']['candidate']['lsd_db']) > .0001:
            raise ValueError('Earlier independently published RF score differs')
        name = f'{spans[i][0]}-{spans[i][1]}' if i < len(spans) else 'pooled'
        extras[name] = dict(frames=len(ix), evidence=dict(Counter(ref['classes'][ix].tolist())),
                            lsd_db={k:float(np.mean(v)) for k,v in errors.items()},
                            reference_25_db=baseline['additional_erasure_calibration']['25']['mean_db'])
    ix = np.arange(260,860)
    errors = rows(ix)
    rng = np.random.default_rng(20261202)
    blocks = rng.integers(0,12,size=(10000,12))
    primary = {}
    for k,v in errors.items():
        err = float(v.mean())
        pair = (v-errors['augmented_bass']).reshape(12,50).mean(1)
        interval = np.quantile(pair[blocks].mean(1), [.025,.975])
        primary[k] = dict(lsd_db=err, equivalent_percent=float(np.interp(err,[published[str(r)]['mean'] for r in rate], rate)),
                          paired_gain_of_augmented_bass_db=float(pair.mean()), bootstrap95_db=interval.tolist())
    write(out, dict(primary=primary, extra_spans=spans, extra=extras, scorer_sha256=digest(Path(__file__)),
                    historical_reference_sha256=digest(HISTORY/'receipt.json'), previous_extra_sha256=digest(EXTENDED/'results.json'),
                    bootstrap='10000 paired draws of twelve one-second blocks within the primary 12 seconds, seed 20261202'))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('output',type=Path)
    run(parser.parse_args().output)
