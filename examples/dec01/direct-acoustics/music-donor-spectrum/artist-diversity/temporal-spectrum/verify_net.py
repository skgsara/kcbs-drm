"""Check independent NumPy inference against the trained PyTorch convolution on a known donor."""
import argparse
from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path

import numpy as np
import torch

from data import HERE, OUT, digest, write
from train import TemporalSpectrum


def run(path):
    script = HERE/'forecast.py'
    spec = spec_from_file_location('temporal_render',script)
    renderer = module_from_spec(spec)
    spec.loader.exec_module(renderer)
    z = renderer.load()[2]
    with np.load(OUT/'training/drese.npz',allow_pickle=False) as data:
        t,v = data['token'][:512],data['x'][:512]
    model = TemporalSpectrum(len(z['mean']))
    model.load_state_dict({k:torch.from_numpy(z[k]) for k in model.state_dict()})
    x = np.clip((v-z['mean'])/z['scale'],-6.,6.)
    with torch.inference_mode():
        a = model(torch.from_numpy(t[None]),torch.from_numpy(x[None]))[0].numpy()
    b = renderer.infer(t,v,z)
    np.testing.assert_allclose(a,b,atol=.00003,rtol=.00001)
    write(path,dict(source='drese',words=len(a),outputs=int(b.size),max_abs=float(np.max(abs(a-b))),
                    model=digest(OUT/'model/weights.npz'),scorer=digest(Path(__file__))))


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('receipt',type=Path)
    run(p.parse_args().receipt)
