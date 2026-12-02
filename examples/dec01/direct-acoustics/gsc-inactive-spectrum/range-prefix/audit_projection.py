"""Certify existence of nonzero projections with exact integer rank and recreate their examples."""
from functools import lru_cache
import json
from pathlib import Path

import numpy as np
from scipy.io import wavfile

from probe import HERE, OUT, PRIOR, digest

P=2147483647  # prime larger than every nonzero determinant possible in this experiment


def rank_mod_p(matrix,modulus=P):
    a=np.array(matrix,dtype=np.int64)%modulus
    row=0
    for col in range(a.shape[1]):
        pivots=np.flatnonzero(a[row:,col])
        if not len(pivots):
            continue
        pivot=row+int(pivots[0])
        a[[row,pivot]]=a[[pivot,row]]
        inverse=pow(int(a[row,col]),-1,modulus)
        a[row]=(a[row]*inverse)%modulus
        a[row+1:]=(a[row+1:] - a[row+1:,col,None]*a[row])%modulus
        row+=1
        if row==len(a):
            break
    return row


@lru_cache(maxsize=1000)
def verify_single(rank_bytes,sign):
    ranks=np.frombuffer(rank_bytes,'<i2')
    table=np.memmap(PRIOR/'k3.i8',np.int8,'r',shape=(2,2736,16))
    x=table[sign,ranks].astype(np.int64)
    energy=(x**2).sum(axis=1)
    assert np.isin(energy,(3,5,9)).all() and len(x)<=12
    # Square roots of 3 and 5 and the rational number 3 are Q-linearly independent.
    # Nonzero affine anchor iff a vector could dot every unit shape to exactly 1,
    # i.e. iff each norm-indicator column is in the span of the integer shape columns.
    b=np.column_stack([x,energy==9,energy==3,energy==5])
    # Each row's Euclidean norm <= sqrt(10), also after deleting any columns.
    # Hence no square minor's nonzero determinant can vanish mod P by Hadamard.
    assert 10**(len(x)/2)<P
    consistent=rank_mod_p(x)==rank_mod_p(b)
    if not consistent:
        return False,np.zeros(16)
    u=x/np.sqrt(energy[:,None])
    orientation=np.linalg.lstsq(u,np.ones(len(u)),rcond=None)[0]
    assert np.max(abs(u@orientation-1))<1e-10
    return True,orientation/(orientation@orientation)


def run():
    control=json.loads((HERE/'sealed.json').read_bytes())
    rec=json.loads((HERE/'prefixes.json').read_bytes())
    source=OUT/'nov28-certified.npz'
    prefix=OUT/'nov28-prefixes.npz'
    assert digest(source)==control['archive'] and digest(prefix)==rec['native_prefix_archive']
    ntrue=0;maximum=0.
    with np.load(prefix) as p,np.load(source) as sparse:
        tag='98_3_'
        data=p[tag+'flags'].astype(bool)
        native=p[tag+'native']
        np.testing.assert_array_equal(native,sparse[tag+'native'])
        forecast=[]
        allr=np.arange(2736)
        for i,valid in enumerate(data):
            sign=int(p[tag+'sign'][i])
            assert sign in (0,1)
            suffix=int(p[tag+'low'][i]); mask=int(p[tag+'mask'][i])
            allowed=valid[allr>>4]&(((allr&15)&mask)==suffix)
            # A high in 171..172 has no in-range K3 rank (2736 == 171*16).
            if valid[171:257].any() or valid[257]:
                allowed[0]=True
            sure,v=verify_single(np.flatnonzero(allowed).astype('<i2').tobytes(),sign)
            earlier=sparse[tag+'full_affine'][i]
            assert (np.linalg.norm(earlier)>1e-7)==sure
            maximum=max(maximum,float(abs(v-earlier).max()))
            forecast.append(v)
            ntrue+=sure
        forecast=np.stack(forecast)
        assert maximum<1e-10
    renders={}
    # Explicit inverse DCT-IV independent of the stored render implementation.
    idx=np.arange(80,96)+.5
    t=np.arange(256)+.5
    basis=np.sqrt(2/256)*np.cos(np.pi*idx[:,None]*t/256)
    for a,b in ((57,76),(95,114)):
        rows=native-rec['origin']-50*a
        use=(rows>=0)&(rows<50*(b-a))
        wave=np.zeros(((b-a)*50,256))
        wave[rows[use]]=forecast[use]@basis
        rate,recorded=wavfile.read(HERE/f'nov28-{a}-{b}-exact-shape.wav')
        assert rate==12800
        expected=np.rint(wave*.8*32767).astype('<i2').ravel()
        np.testing.assert_array_equal(recorded,expected)
        renders[f'{a}-{b}']=len(expected)
    receipt=dict(program_sha256=digest(Path(__file__)),native_archive=digest(source),integer_rank_prime=P,
                 words=len(forecast),exactly_nonzero=ntrue,maximum_independent_svd_difference=maximum,
                 exact_waveform_samples=renders)
    (HERE/'projection-audit.json').write_text(json.dumps(receipt,indent=2)+'\n')


if __name__=='__main__':
    run()
