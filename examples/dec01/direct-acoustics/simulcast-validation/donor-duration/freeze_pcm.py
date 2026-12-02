"""Freeze donor-duration PCM before opening a separate AM comparison recording."""
import argparse
from hashlib import file_digest
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import wave

import numpy as np
from threadpoolctl import threadpool_limits

HERE = Path(__file__).resolve().parent
ACOUSTICS = HERE.parents[1]
ROOT = ACOUSTICS.parents[2]
sys.path[:0] = [str(ROOT / 'scripts'), str(ACOUSTICS / 'intelligibility-training')]
from estimate_kcbs_speech import MODEL, MODEL_SHA, observed, write_run
# Load the acoustic model in a different module namespace from this file.
import importlib.util
spec = importlib.util.spec_from_file_location('donor_duration_playback', ACOUSTICS / 'intelligibility-training/receiver.py')
receiver = importlib.util.module_from_spec(spec)
spec.loader.exec_module(receiver)


def digest(path):
    with path.open('rb') as f:
        return file_digest(f, 'sha256').hexdigest()


def run(projection, weights, out):
    pinned = json.loads((ROOT / 'examples/receiver-control/estimated-speech/replays.json').read_bytes())['nov28']
    if digest(projection) != pinned['projection_sha256'] or digest(MODEL) != MODEL_SHA:
        raise ValueError('unexpected received projection or shipped coefficients')
    coords, words = observed(projection)
    if len(words) != 14840 or not np.all(np.diff(coords) == 1) or coords[0] != 20 * 131742453:
        raise ValueError('wrong received timeline')
    with np.load(MODEL, allow_pickle=False) as z:
        baseline = {k:z[k] for k in z.files}
    with np.load(weights, allow_pickle=False) as z:
        for k in ('mean', 'scale'):
            np.testing.assert_array_equal(baseline[k], z[k])
        models = {arm:{f'intelligibility_{i}':z[f'{arm}_{i}'] for i in range(4)} for arm in ['matched', 'candidate']}
    arms = {}
    with TemporaryDirectory() as temp:
        for name in ['deployed', 'matched', 'candidate']:
            bundle = MODEL
            if name != 'deployed':
                bundle = Path(temp) / (name + '.npz')
                np.savez_compressed(bundle, **(baseline | models[name]))
            path = out / (name + '.wav')
            with path.open('xb') as f:
                with wave.open(f, 'wb') as stream:
                    stream.setparams((1, 2, 32000, 0, 'NONE', 'not compressed'))
                    saturated = write_run(stream, words, lambda x, _:receiver.estimate(x, bundle))
            arms[name] = dict(file=path.name, sha256=digest(path), saturated_samples=saturated)
    if arms['deployed']['sha256'] != pinned['files'][0]['sha256']:
        raise ValueError('deployed playback differs from the single-command replay')
    return dict(protocol_sha256=digest(HERE / 'protocol.md'), renderer_sha256=digest(Path(__file__)),
                projection_sha256=pinned['projection_sha256'], shipped_model_sha256=MODEL_SHA,
                fold_zero_weights_sha256=digest(weights), first_slot=int(coords[0]), samples=14840 * 640, arms=arms)


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    for name in ('projection', 'weights', 'output'):
        p.add_argument(name, type=Path)
    a = p.parse_args()
    a.output.mkdir(exist_ok=False, parents=True)
    with threadpool_limits(limits=1):
        info = run(a.projection, a.weights, a.output)
    with (a.output / 'frozen.json').open('x') as f:
        f.write(json.dumps(info, indent=2, allow_nan=False) + '\n')
