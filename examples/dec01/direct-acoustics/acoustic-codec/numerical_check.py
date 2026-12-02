"""Deterministic short checks for the native clock, controls and waveform algebra."""
import json

import numpy as np

import latent as l


def check():
    rng=np.random.default_rng(41417)
    cases={}
    for words in (1,2,3,4,50,499):
        hops=(3*words+1)//2
        ix=l.clock(words,hops)
        # In units of 1/150 of a second, a native word covers three ticks
        # and a codec hop covers two ticks. Check both even and padded endpoints.
        expected=[min(words-1,(i*2+1)//3) for i in range(hops)]
        assert np.array_equal(ix,expected)
        cases[str(words)]=dict(hops=hops,last=int(ix[-1]))
    words=800
    hops=(3*words+1)//2
    z=rng.normal(size=(hops,128)).astype('f4')
    x=rng.normal(size=(words,402)).astype('f4')
    baseline=l.features(z,x)
    altered=x.copy()
    altered[:,120:]+=rng.normal(size=(words,282)).astype('f4')
    changed=l.features(z,altered)
    norm={'xm':baseline.mean(axis=0),'xs':baseline.std(axis=0).clip(1e-4)}
    assert np.array_equal(l.normalize(baseline,norm,True),l.normalize(changed,norm,True))
    assert np.any(l.normalize(baseline,norm,False)!=l.normalize(changed,norm,False))
    byte=rng.integers(0,20,size=words,dtype='u1')
    native=byte[l.clock(words,hops)]
    shuffled=l.permute(np.arange(hops)[:,None],byte)[:,0]
    assert np.array_equal(np.sort(shuffled),np.arange(hops)) and np.array_equal(native[shuffled],native)
    source=rng.integers(-32768,32768,size=10*640,dtype='i2')
    source[:640]=0
    rendered=rng.normal(0,12345,len(source)).astype('f4')
    exact,n=l.pcm(source.astype('f4')+(rendered-rendered),source)
    assert n==0 and np.array_equal(source,exact)
    return dict(protocol_sha256=l.PROTOCOL,model_sha256=l.digest(l.HERE/'latent.py'),
                clock_cases=cases,masked_control_invariant=True,within_first_octet_permutation=True,
                fixed_points=int((shuffled==np.arange(hops)).sum()),zero_residual_matches_signed_pcm=True)


if __name__=='__main__':
    print(json.dumps(check(),indent=2))
