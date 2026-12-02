"""Bundle the registered English ridge, LPC, fold-0 correction and donor level calibration."""
import argparse
from hashlib import file_digest
import json
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
FORMAT = 'ef0201-intelligibility-audio-v1'
BASE_SHA = '872ea667c3fc14732eb518b9d2bb819880ccebac212450931e18a97d9fd20c30'
CORRECTION_SHA = '90a1e443c06036b31abaf87bb27facbac4f431da44064456c44eefcf42176627'
CORRECTION_KEYS = ('mean','scale',*(f'intelligibility_{i}' for i in range(4)))


def digest(path):
    with path.open('rb') as f:
        return file_digest(f,'sha256').hexdigest()


def bundle(baseline, work, output):
    correction = work/'models/fold-0-weights.npz'
    fold = json.loads((work/'models/fold-0.json').read_bytes())
    calibration_path = work/'calibration.json'
    calibration = json.loads(calibration_path.read_bytes())
    if (digest(baseline) != BASE_SHA or digest(correction) != CORRECTION_SHA
            or fold['fold'] != 0 or fold['weights_sha256'] != CORRECTION_SHA
            or fold['target'] in fold['donors']):
        raise ValueError('unexpected fold-0 model inputs')
    registered = [row for row in calibration['folds'] if row['fold'] == 0]
    if len(registered) != 1:
        raise ValueError('expected a single calibration for this fold')
    if registered[0]['weights_sha256'] != CORRECTION_SHA or registered[0]['target'] != fold['target']:
        raise ValueError('gain was fitted for a different acoustic model')
    gain = float(registered[0]['gain'])
    if not np.isfinite(gain) or gain <= 0:
        raise ValueError('expected a positive finite donor gain')
    with np.load(baseline,allow_pickle=False) as old:
        old_meta = json.loads(str(old['metadata']))
        if old_meta['format'] != 'partial-ef0201-speech-model-v1':
            raise ValueError('unknown base model layout')
        arrays = {key:old[key] for key in old.files if key != 'metadata'}
    with np.load(correction,allow_pickle=False) as net:
        arrays.update({key:net[key] for key in CORRECTION_KEYS})
    metadata = dict(format=FORMAT, base_sha256=BASE_SHA, correction_sha256=CORRECTION_SHA,
                    calibration_sha256=digest(calibration_path), gain=gain,
                    ridge_lpc_donors=[r['source'] for r in old_meta['donors']],
                    ridge_augmentation=old_meta['augmentation'], correction_donors=sorted(fold['donors']),
                    training_protocol_sha256=fold['protocol_sha256'])
    output.parent.mkdir(parents=True,exist_ok=True)
    with output.open('xb') as target:
        np.savez_compressed(target,metadata=json.dumps(metadata,sort_keys=True),**arrays)
    return dict(model_sha256=digest(output), model_bytes=output.stat().st_size, **metadata)


if __name__=='__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('base',type=Path,help='registered English ridge/LPC model.npz')
    p.add_argument('training',type=Path,help='training result with models/ and calibration.json')
    p.add_argument('output',type=Path,help='new portable NPZ path')
    a=p.parse_args()
    print(json.dumps(bundle(a.base,a.training,a.output),indent=2))
