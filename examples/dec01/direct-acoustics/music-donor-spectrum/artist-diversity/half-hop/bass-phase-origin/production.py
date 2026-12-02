"""Check the bounded production synthesis against separate full-array radio forecasts."""
import hashlib
from pathlib import Path

import numpy as np
import soundfile as sf

from seal import HERE, SCRATCH, PEER_START, h, observed, runtime, sources


def signed_hash(array):
    digest=hashlib.sha256()
    for start in range(0,len(array),512):
        digest.update(array[start:start+512].tobytes())
    return digest.hexdigest()


def source(name):
    if name in ('member','edogawa'):
        folder=h.OUT.parents[1]/'narrow-runtime'/name
        p=folder/'radio/diversity/transport/direct-slots.npz'
        coords,words=observed(p)
        return coords,words
    for k,c,w,pin,length in sources():
        if name==k:
            return c,w
    raise ValueError(name)


def run():
    seals=h.read(HERE/'forecasts.json')['inputs']
    result={}
    assets=runtime.load_models()
    for name in ['3205','duet','solo','edogawa','member']:
        rec=seals[name]
        with np.load(h.artist.checked(SCRATCH/(name+'.npz'),rec['file'])) as z:
            expected,grid,present=z['quadrature'],z['grid'],z['received']
        actual=np.zeros_like(expected)
        coords,words=source(name)
        edges=np.r_[0,np.flatnonzero(np.diff(coords)!=1)+1,len(coords)]
        natural=[]
        for a,b in zip(edges[:-1],edges[1:]):
            low,high=max(int(coords[a]),int(grid[0])),min(int(coords[b-1]),int(grid[-1]))
            if low>high:
                continue
            offset=int(coords[a]);length=b-a
            for chunk in runtime.synthesize(words[a:b],coords[a:b],assets,stable_phase=True):
                lo=max(offset,low);hi=min(offset+len(chunk)-1,high)
                if lo<=hi:
                    actual[lo-grid[0]:hi-grid[0]+1]=chunk[lo-offset:hi-offset+1]
                offset+=len(chunk)
            assert offset==int(coords[b-1])+1
            natural.append(length)
        np.testing.assert_array_equal(actual,expected)
        assert not actual[~present].any()
        result[name]=dict(samples=actual.size,received=int(present.sum()),absent=int((~present).sum()),
            max_natural_run=int(max(natural)),signed_pcm_sha256=signed_hash(actual),research_checksum=rec['file'])
        if name == '3205':
            excerpt = HERE / 'nov27-stable-music-12s.flac'
            pcm = actual[120:720].ravel()
            sf.write(excerpt, pcm, 32000, subtype='PCM_16')
            restored, rate = sf.read(excerpt, dtype='int16')
            assert rate == 32000
            np.testing.assert_array_equal(restored, pcm)
            result[name]['audition'] = dict(file=excerpt.name, sha256=h.digest(excerpt),
                samples=len(pcm), first_native_word=int(grid[120]))
        print(name,result[name],flush=True)
    h.write(HERE/'production.json',dict(half_hop_runtime=h.digest(Path(runtime.__file__)),
        bass_runtime=h.digest(Path(runtime.artist.bass.__file__)),verifier=h.digest(Path(__file__)),cases=result))


if __name__=='__main__':
    run()
