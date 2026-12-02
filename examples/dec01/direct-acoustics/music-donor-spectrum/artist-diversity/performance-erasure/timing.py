"""Check the standard encoder/decoder sample clock independently of broadcast estimation."""
import argparse
from pathlib import Path
from tempfile import TemporaryDirectory

import numpy as np
from scipy.signal import butter, correlate, sosfiltfilt

from measure import HERE, bits_from, decode, digest, originals, write


def run(label,out):
    master,estimate,start,_,source=originals(label)
    with TemporaryDirectory() as temp:
        stream=bits_from(master,Path(temp))
        stock=decode(b''.join(stream),len(stream))
    # Do not adjust the registered radio or archive clocks.
    x=master[start:start+len(estimate)].astype(float)
    y=stock[start:start+len(estimate)].astype(float)
    metrics={}
    for band,limits in [('full',(50,7950)),('lower',(100,1200)),('mid',(500,4000))]:
        sos=butter(4,limits,fs=32000,btype='bandpass',output='sos')
        a=sosfiltfilt(sos,x)[1600:-1600]
        b=sosfiltfilt(sos,y)[1600:-1600]
        a-=a.mean();b-=b.mean()
        c=correlate(b,a,mode='full',method='fft')/(np.linalg.norm(a)*np.linalg.norm(b))
        centre=len(a)-1
        nearby=c[centre-640:centre+641]
        best=np.argmax(abs(nearby))
        metrics[band]=dict(at_zero=float(nearby[640]),best_lag_samples=int(best)-640,best_correlation=float(nearby[best]))
    write(out,dict(label=label,scorer_sha256=digest(Path(__file__)),source=source,clock=metrics))


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('label',choices=('primary','second','duet'))
    p.add_argument('receipt',type=Path)
    a=p.parse_args()
    run(a.label,a.receipt)
