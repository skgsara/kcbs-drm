"""Independent small spectral, overlap, mask and deterministic model checks."""
from pathlib import Path
import json

import numpy as np

import envelope as h


def inspect():
    h.check(h.HERE/'protocol.md',h.PROTO)
    reg=h.read(h.WORK/'fit.json')
    direction=np.array(reg['direction'])
    rng=np.random.default_rng(65611)
    errors=[]
    for n in (1,2,4,35):
        p=rng.integers(-4000,4000,size=n*640,dtype=np.int16)
        p[:640]=0
        for d in (0.,1.):
            y,c=h.render(p,np.zeros(n),direction,d)
            assert np.array_equal(y,p) and not c
        width=h.bands(p)
        padded=np.pad(p.astype(float),(320,320),mode='reflect')
        for j in {0,n-1}:
            y=padded[j*640:j*640+1280]*np.hanning(1281)[:-1]
            power=np.abs(np.fft.rfft(y,2048)/(32768*h.WIN.sum()))**2
            by_band=[.5*np.log(max(1e-12,np.mean(power[mask]))) for mask in h.BANDS]
            errors.append(float(np.max(np.abs(width[j]-by_band))))
        q,_=h.render(p,rng.normal(size=n),direction,.25)
        assert not np.any(q[:640])
    # A known synthetic spectral change should be recovered in the requested direction.
    variable=np.sin(np.arange(257)*.21)
    base=rng.normal(size=(257,15))
    injected=base+variable[:,None]*direction+np.arange(15)[None,:]*.5+variable[:,None]*7
    oracle=h.target(base,injected) @ direction
    distance=float(np.max(np.abs(oracle-h.moving(variable))))
    if max(errors)>1e-10 or distance>1e-10:
        raise ValueError('Unmatched acoustic coordinates')
    return dict(protocol_sha256=h.PROTO,fit_sha256=h.digest(h.WORK/'fit.json'),verification_code_sha256=h.digest(Path(__file__)),
                largest_fft_band_discrepancy=max(errors),rank_one_time_shape_oracle_error=distance,zero_identity_words=[1,2,4,35],
                preserved_all_zero_words=True,axis_sum=float(direction.sum()),axis_squared_norm=float(direction @ direction))


if __name__=='__main__':
    print(json.dumps(inspect(),indent=2))
