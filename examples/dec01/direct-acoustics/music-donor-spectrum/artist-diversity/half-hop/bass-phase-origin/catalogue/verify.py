"""Rerun the fixed twenty-track fingerprint tests on the bounded stable music output."""
from hashlib import sha256
from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path
import sys

import numpy as np

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent))
from seal import SCRATCH, h, observed, runtime
spec=spec_from_file_location('stable_catalogue_fixed_protocol',HERE.parents[1]/'fingerprints.py')
fixed=module_from_spec(spec)
spec.loader.exec_module(fixed)


def signed(natives, needed, models):
    coords,words=observed(natives)
    first=int(coords[0])
    out=np.zeros((needed,640),np.int16)
    coverage=np.zeros(needed,bool)
    spans=np.r_[0,np.flatnonzero(np.diff(coords)!=1)+1,len(coords)]
    for a,b in zip(spans[:-1],spans[1:]):
        start=int(coords[a])-first
        if start>=needed:
            break
        for audio in runtime.synthesize(words[a:b],coords[a:b],models,stable_phase=True):
            count=min(len(audio),needed-start)
            if count>0:
                out[start:start+count]=audio[:count]
                coverage[start:start+count]=True
            start+=len(audio)
    return out,coverage,first


def main():
    old=h.read(h.HERE/'fingerprint-queries.json')
    published=h.read(HERE.parent/'production.json')
    cases={}
    with np.load(h.artist.checked(SCRATCH/'3205.npz',published['cases']['3205']['research_checksum'])) as z:
        y=z['quadrature']
        assert sha256(y.tobytes()).hexdigest()==published['cases']['3205']['signed_pcm_sha256']
        cases['instrumental']=(y,z['received'],int(z['grid'][0]))
    assets=runtime.load_models()
    for name,count,stamp in [('duet',3000,'170940'),('solo',6250,'173139')]:
        path=h.OUT.parents[1]/'nov19-received-period'/stamp/'diversity/transport/direct-slots.npz'
        assert h.digest(path)==old['inputs'][name]['projection']
        cases[name]=signed(path,count,assets)
        if name=='solo':
            assert sha256(cases[name][0][:5500].tobytes()).hexdigest()==published['cases']['solo']['signed_pcm_sha256']
    output=SCRATCH/'catalogue'
    output.mkdir(exist_ok=True,parents=True)
    arrays,rows={},{}
    for name,(source,offset,length) in fixed.PANELS.items():
        y,mask,origin=cases[source]
        sample=y[offset:offset+length].ravel()
        gaps=~mask[offset:offset+length]
        old_record=old['panels'][name]
        assert len(sample)==length*640 and np.count_nonzero(gaps)==old_record['gap']
        assert origin+offset==old_record['native_first']
        with np.load(h.OUT/'fingerprints/queries.npz') as z:
            np.testing.assert_array_equal(gaps,z['gap-'+name])
        z=fixed.fp.fingerprint(samples=sample)
        arrays[name]=z
        arrays['gap-'+name]=gaps
        rows[name]=dict(pcm_sha256=sha256(sample.tobytes()).hexdigest(),fingerprint=sha256(z.tobytes()).hexdigest(),
                        native_first=origin+offset,words=length,gaps=int(gaps.sum()))
    np.savez(output/'queries.npz',**arrays)
    seal=dict(protocol=fixed.REGISTER,clock=fixed.fp.clock(),arrays=h.digest(output/'queries.npz'),
              mode='broadband_anchored_quadrature_120ms',code=h.digest(Path(__file__)),
              production=h.digest(HERE.parent/'production.json'),panels=rows)
    h.write(output/'queries.json',seal)
    h.write(HERE/'queries.json',seal)
    fixed.OUT, fixed.HERE = output,HERE
    fixed.score()


if __name__=='__main__':
    main()
