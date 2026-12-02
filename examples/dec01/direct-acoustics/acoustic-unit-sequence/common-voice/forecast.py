"""Render registered Common Voice projections with the untouched Seoul acoustic model."""
import argparse
import hashlib
import importlib.util
import json
from pathlib import Path

import numpy as np
from threadpoolctl import threadpool_limits

HERE = Path(__file__).resolve().parent
PARENT = HERE.parent
AC = PARENT.parent
ROOT = HERE.parents[4]
FIELD = ROOT / 'work/dec02-spectrum'
WORK = FIELD / 'acoustic-unit-sequence'
CV = FIELD / 'broadband-korean'
DIRECT = np.arange(33) % 3 != 1
PROTOCOL = '33088b975ac6a3d2569488d8f4c2ee5cd209f49837e6a1f00660b57c9b5d6824'
REGISTRY = '075c83cad3fbe82930c6234be6b831e1fba434817e2d1304cea9368fa054ad73'
WEIGHTS = '3816edfdf9ba50b48ebfb8dac6772634ba55a39724c6e82f34ac2b4ed35bf487'
FIT = 'b90241cc693c457fa24cce6e24a682b6af87454014d1f8c5fefa249fc1566f33'
RECEIVER = '9d503713e3ab13f1c9dc6c4032baca1d33871ecd2bea7410c4e60cfa7724073a'
MODEL = 'dc5647c6663f915ff5f2f7d60430bc811614aa04c72f6203a4d71c2e18da70fa'
ARMS = ('source', 'candidate', 'independent', 'waveform', 'shuffled', 'prior', 'fixed')


def digest(path):
    with Path(path).open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def check(path, expected):
    if digest(path) != expected:
        raise ValueError(f'Hash mismatch for {path}')
    return path


def save(path, obj):
    with path.open('x') as output:
        json.dump(obj, output, indent=2, sort_keys=True, allow_nan=False)
        output.write('\n')


def registry():
    check(HERE/'protocol.md', PROTOCOL)
    check(AC/'broadband-korean/donor-waveforms.json', REGISTRY)
    data = json.loads(check(CV/'donor-waveforms/registry.json', REGISTRY).read_bytes())
    if len(data['speakers']) != 8 or not all(s.startswith('cv17-') for s in data['speakers']):
        raise ValueError('Eight registered Common Voice speakers required')
    return data


def forecast(out):
    cv = registry()['speakers']
    check(PARENT/'model.py', MODEL)
    check(WORK/'fit.json', FIT)
    check(WORK/'units.npz', WEIGHTS)
    spec = importlib.util.spec_from_file_location('common_voice_unit_receiver', check(PARENT/'receiver.py', RECEIVER))
    rx = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(rx)
    model, fit = rx.load_model()
    if len(fit['donor_names']) != 16 or set(fit['donor_names']) & set(cv) or float(model['dose']) != .75:
        raise ValueError('Unexpected donor roster or calibration')
    out.mkdir(parents=True, exist_ok=False)
    (out/'projections').mkdir()
    results = {}
    for name, row in sorted(cv.items()):
        words = np.load(check(ROOT/row['projection'], row['projection_sha256']), allow_pickle=False)
        if (words.dtype != np.uint8 or words.shape != (row['programme_samples']//640, 33)
                or np.any(words[:, ~DIRECT]) or row['programme_samples'] != len(words)*640 or row['rate_hz'] != 32000):
            raise ValueError(f'Invalid slots for {name}')
        visible_hash = hashlib.sha256(words[:, DIRECT].tobytes()).hexdigest()
        if visible_hash != row['visible_columns_sha256']:
            raise ValueError(f'Invalid received octets for {name}')
        projection = out/'projections'/(name + '.npz')
        np.savez_compressed(projection, words=words, coords=np.arange(len(words), dtype='<i8'),
                            observed=np.broadcast_to(DIRECT, words.shape))
        entry = rx.render(projection, out/name, model)
        check(ROOT/row['waveform'], row['waveform_sha256'])
        if (entry['files']['source']['sha256'] != row['waveform_sha256'] or entry['shipped_preclip'] != row['preclip']
                or set(entry['files']) != set(ARMS) or entry['first'] != 0 or entry['last'] != len(words)-1):
            raise ValueError(f'Released waveform or model interface differs for {name}')
        for arm, wav in entry['files'].items():
            if wav['samples'] != len(words)*640:
                raise ValueError(f'Clock differs for {name}/{arm}')
            wav['path'] = f'{name}/{arm}.wav'
        entry.update(posterior_path=f'{name}/posterior.npz', projection_path=f'projections/{name}.npz',
                     observed_npy_sha256=row['projection_sha256'], visible_columns_sha256=visible_hash)
        results[name] = entry
        print(name, len(words), flush=True)
    save(out/'sealed.json', dict(protocol_sha256=PROTOCOL, registry_sha256=REGISTRY, receiver_sha256=RECEIVER,
                                 forecast_sha256=digest(Path(__file__)), model_code_sha256=MODEL, fit_sha256=FIT,
                                 weights_sha256=WEIGHTS, calibration_dose=.75, sources=results))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('output', type=Path)
    with threadpool_limits(limits=1):
        forecast(parser.parse_args().output.resolve())
