"""Cross-check the first March frame-rate spectrum with explicit sine/cosine sums."""
import argparse
from pathlib import Path

import numpy as np

import beat
import measure


def check(projection):
    with np.load(projection,allow_pickle=False) as z:
        clock=(z["ticks"][:,None]*20+np.arange(20)).ravel()-measure.ORIGIN
        good=z["direct_octet_mask"][...,measure.VISIBLE].all(axis=-1).ravel()
        rows=np.flatnonzero(good&(clock>=1000)&(clock<1100))
        words=z["direct_octets"][...,measure.VISIBLE].reshape(-1,22)[rows]
        time=clock[rows]-1000
    bits=np.unpackbits(words,axis=1)
    count=bits.sum(0)
    x=bits[:,(count>=5)&(count<=len(time)-5)]
    x=x-x.mean(0)
    x/=np.linalg.norm(x,axis=0)
    bins=np.arange(1,51)/2
    angle=2*np.pi*bins[:,None]*time/50
    def explicit(matrix):
        return ((np.cos(angle)@matrix)**2+(np.sin(angle)@matrix)**2).mean(1)
    ordered=explicit(x)
    rng=np.random.default_rng(2026120244)
    null=max(explicit(x[rng.permutation(len(x))]).max() for _ in range(39))
    observed=beat.line(words,time)
    np.testing.assert_allclose([bins[np.argmax(ordered)],ordered.max(),null],
                               [observed["peak_hz"],observed["peak_power"],observed["max_randomized_peak_power"]],
                               rtol=0,atol=1e-12)
    # The signed line measurement must identify both frequency and phase on an
    # exactly known signed oscillator; sign reversal must move phase by pi.
    phi=.64
    t=np.arange(2*measure.CORE)/measure.CORE
    tone=np.sin(2*np.pi*999*t+phi)
    f,_,_,phase=measure.peak(tone)
    f2,_,_,opposite=measure.peak(-tone)
    np.testing.assert_allclose([f,f2,np.cos(phase-phi),np.cos(opposite-phase)],[999,999,1,-1],rtol=0,atol=1e-10)
    print("First March peak and maximum over 39 nulls agree within 1e-12. Signed 999 Hz phase control passed.")


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("projection",type=Path)
    check(p.parse_args().projection)
