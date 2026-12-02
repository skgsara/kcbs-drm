"""Check both CD peak tables with independent scalar matching and peak extraction."""
from hashlib import file_digest
import json
from math import gcd
from pathlib import Path
import sys

import numpy as np
from scipy.signal import resample_poly
import soundfile as sf


HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[5]
WORK=ROOT/'work/dec02-spectrum/music-period-trajectory'
PIN='9feb23a9bc5fb6effaa348743cfe181ae7254206fcc8f2e7f743cdfad5b2964d'
RESULT='1eef0a19020d9e96ae863021ceb363129825e28eb17f8eab4a4d75e7227d882d'
ARMS=('base','candidate','shifted')


def digest(path,alg='sha256'):
    with path.open('rb') as f:return file_digest(f,alg).hexdigest()


def peak_list(pcm):
    # Scalar, direct implementation. A word centre lies at native sample 640*i+320.
    padded=np.pad(np.asarray(pcm, dtype=float),1280)
    win=np.hanning(3200)
    hz=np.arange(3201)*5.
    reference=[]
    for i in range(len(pcm)//640):
        m=abs(np.fft.rfft(padded[i*640:i*640+3200]*win,n=6400))
        eligible=[]
        for b in np.flatnonzero((m[70:401]>m[69:400])&(m[70:401]>m[71:402]))+70:
            if m[b] < np.max(m[70:401])*10**(-30/20):
                continue
            lo,mid,hi=np.log(np.maximum(1e-15,m[b-1:b+2]))
            delta=float(np.clip(.5*(lo-hi)/(lo-2*mid+hi),-.5,.5))
            freq=5*(b+delta)
            if not 350<=freq<=2000:
                continue
            dist=np.abs(12*np.log2(np.maximum(hz,1)/hz[b]))
            floor=np.median(m[(dist>=1.5)&(dist<=3.5)])
            if m[b] >= 10**(.3)*floor:
                eligible.append((m[b],freq))
        accepted=[]
        for _,f in sorted(eligible,key=lambda v:-v[0]):
            if all(abs(12*np.log2(f/g))>=1 for g in accepted):
                accepted.append(f)
                if len(accepted)==3:
                    break
        reference.append(accepted)
    return reference


def match(a,b):
    left,right=sorted(a),sorted(b)
    i=j=n=0
    while i<len(left) and j<len(right):
        cents=1200*np.log2(left[i]/right[j])
        if cents < -50:i+=1
        elif cents > 50:j+=1
        else:
            n+=1;i+=1;j+=1
    return n


def main(out):
    folder=WORK/'pitched-components/forecast'
    assert digest(folder/'seal.json')==PIN and digest(HERE/'measured.json')==RESULT
    seal=json.loads((folder/'seal.json').read_bytes())
    assert len(seal['sources'])==24
    for record in seal['sources'].values():assert digest(folder/record['file'])==record['sha256']
    ref=WORK/'performance/track01.flac'
    assert digest(ref,'sha1')=='b11333861dd79fb1c423e5acfecba51e8f9c2973'
    original,rate=sf.read(ref,always_2d=True)
    d=gcd(rate,32000)
    cd=resample_poly(original.mean(axis=1),32000//d,rate//d)*32768
    recorded=json.loads((HERE/'measured.json').read_bytes())['radio']
    rows={}
    for name,n,first in [('main',600,4072102),('next',500,4488102)]:
        target=cd[first:first+n*640]
        good=np.sqrt(np.mean(target.reshape(-1,640)**2,axis=1))>32768*.001
        truth=peak_list(target)
        info=seal['sources']['3205-'+name]
        arm_scores={}
        with np.load(folder/info['file']) as archive:
            for key in ARMS:
                estimate=peak_list(archive[key])
                pairs=[(a,b) for a,b,on in zip(truth,estimate,good,strict=True) if on]
                got=sum(match(a,b) for a,b in pairs)
                largest=sum(bool(a and b and abs(1200*np.log2(a[0]/b[0]))<=50) for a,b in pairs)
                total=sum(len(a) for a,b in pairs)
                extra=sum(len(b) for a,b in pairs)
                expected=recorded[name]['arms'][key]['peaks']
                assert [got,largest,total,extra]==[expected[k] for k in ('matches','strongest_correct','reference_count','output_count')]
                arm_scores[key]=dict(matches=got,strongest_correct=largest,reference_peaks=total,output_peaks=extra)
        rows[name]=arm_scores
    with out.open('x') as f:
        json.dump(dict(forecast_sha256=PIN,score_sha256=RESULT,scorer_sha256=digest(Path(__file__)),
                       verified_signed_spectra=4400,radio=rows),f,indent=2)
        f.write('\n')


if __name__=='__main__':main(Path(sys.argv[1]))
