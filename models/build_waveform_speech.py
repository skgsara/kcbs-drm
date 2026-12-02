"""Bundle the two frozen Korean-fold spectral corrections and the donor-only output gain."""
import argparse
from hashlib import file_digest
import json
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
PARENT_SHA = '70cabf1f23699d4621f3e130a11bf43220d8ae3e1dea3d29cec5ddf4e15c434e'
DURATION_SHA = '7d24c0f31d472ef10fad8c52e81b39995f85aa5295bb64ccfe4c13e3221419aa'
ADAPTER_SHA = 'b008629668dedb41be96b9aa565f49101c4c87780e57f335e9682193c9327980'
CALIBRATION = ROOT / 'examples/dec01/direct-acoustics/waveform-speech-objective/level-calibration/calibration.json'


def digest(path):
    with path.open('rb') as f:
        return file_digest(f,'sha256').hexdigest()


def bundle(duration, adapter, output):
    parent = ROOT / 'models/received-speech-v1.npz'
    if (digest(parent), digest(duration), digest(adapter)) != (PARENT_SHA, DURATION_SHA, ADAPTER_SHA):
        raise ValueError('unexpected base model or correction weights')
    registry = json.loads(CALIBRATION.read_bytes())
    fold, = [row for row in registry['folds'] if row['fold'] == 0]
    if (fold['weights_sha256'] != ADAPTER_SHA or len(fold['donors']) != 12
            or registry['protocol_sha256'] != digest(CALIBRATION.with_name('protocol.md'))):
        raise ValueError('incorrect level calibration')
    ratios = [row['ratio'] for row in fold['donors']]
    gain = np.exp(np.median(np.log(ratios)))
    if gain != fold['gain'] or not np.isfinite(gain) or gain <= 0:
        raise ValueError('incorrect donor gain')
    metadata = dict(format='kcbs-waveform-speech-v1', parent_sha256=PARENT_SHA,
                    duration_weights_sha256=DURATION_SHA, waveform_weights_sha256=ADAPTER_SHA,
                    calibration_sha256=digest(CALIBRATION), gain=float(gain))
    with np.load(parent,allow_pickle=False) as old, np.load(duration,allow_pickle=False) as spec, np.load(adapter,allow_pickle=False) as net:
        for name in ('mean','scale'):
            np.testing.assert_array_equal(old[name], spec[name])
        coefficients = {f'intelligibility_{i}':spec[f'candidate_{i}'] for i in range(4)}
        for name in ('mean','scale','waveform'):
            coefficients['adapter_'+name] = net[name]
    with output.open('xb') as f:
        np.savez_compressed(f, metadata=json.dumps(metadata,sort_keys=True), **coefficients)
    return dict(file=output.name, sha256=digest(output), bytes=output.stat().st_size, **metadata)


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('duration', type=Path)
    p.add_argument('adapter', type=Path)
    p.add_argument('output', type=Path)
    a = p.parse_args()
    print(json.dumps(bundle(a.duration,a.adapter,a.output),indent=2))
