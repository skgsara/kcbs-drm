"""Recreate donor-only protected waveforms and inventory observed sources on the stable native grid."""
from hashlib import file_digest
from importlib.util import module_from_spec,spec_from_file_location
import json
from pathlib import Path
import sys

import numpy as np
from scipy.io import wavfile
from threadpoolctl import threadpool_limits

HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[3]
FIELD=ROOT/'work/dec02-spectrum'
WORK=FIELD/'rank-one-envelope'
SRC=HERE.parent/'contextual-speech/waveform-objective/headroom'
sys.path[:0]=[str(SRC),str(FIELD/'vocoder-tools')]
sp=spec_from_file_location('frozen_headroom_render',SRC/'forecast.py')
prior=module_from_spec(sp)
sp.loader.exec_module(prior)


def digest(p):
    with p.open('rb') as f:
        return file_digest(f,'sha256').hexdigest()


def main():
    reg=prior.preceding.read(prior.eq.checked(FIELD/'spectrum-trajectory/donors/manifest.json',prior.preceding.REGISTRY))
    refs=prior.preceding.read(prior.eq.checked(prior.preceding.BASE/'donor-features.json',prior.preceding.DONOR_FEATURES))
    params,selected=prior.prior_parameters(),prior.selected_parameters()
    data={}
    for name,d in sorted(reg['sources'].items()):
        wav=d['waveform']
        ref=refs['sources']['donor-'+name]
        if d['native_seconds']!=[240,360] or ref['samples']!=52*32000 or wav['sha256']!=ref['wav_sha256']:
            raise ValueError('Unexpected donor clock')
        sr,pcm=wavfile.read(prior.eq.checked(ROOT/wav['path'],wav['sha256']),mmap=True)
        if sr!=32000 or pcm.dtype!=np.int16:
            raise ValueError('Unexpected donor release')
        z=np.load(prior.eq.checked(prior.preceding.BASE/'features'/('donor-'+name+'.npy'),ref['features_sha256']),allow_pickle=False)
        records=prior.render(pcm[:ref['samples']],z,params,selected,WORK/'donor-audio'/name,('candidate',))
        for k in ('stock','words'):
            prior.eq.checked(ROOT/d[k]['path'],d[k]['sha256'])
        data[name]=dict(protected=records['candidate'],stock=d['stock'],words=d['words'],seconds=[240,292],
                        source_waveform_sha256=wav['sha256'],hidden_state_sha256=ref['features_sha256'])
        print(name,flush=True)
    with (WORK/'donors.json').open('x') as f:
        json.dump(dict(donor_sources_sha256=prior.preceding.REGISTRY,hidden_states_sha256=prior.preceding.DONOR_FEATURES,
                       headroom_implementation_sha256=digest(SRC/'forecast.py'),donor_code_sha256=digest(Path(__file__)),sources=data),f,indent=2)
        f.write('\n')


if __name__=='__main__':
    with threadpool_limits(1):
        main()
