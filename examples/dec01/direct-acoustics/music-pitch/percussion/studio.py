"""Render source-disjoint studio mixtures through the published 22-octet music estimator."""
from fractions import Fraction
from hashlib import sha256
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from zipfile import ZipFile

import numpy as np
from scipy.ndimage import median_filter
from scipy.signal import resample_poly

from measure import CAL,FIELD,HERE,OUT,ROOT,WINDOW,check,flux,read,save,sha

sys.path.insert(0,str(HERE.parent/'lead-singing'))
import corpus
sys.path.insert(0,str(HERE.parents[1]/'music-donor-spectrum/artist-diversity'))
import artist_runtime as artist

REGISTER='2cafcf0bfdeda6b72dd2e7aa504cb355c6834f00150ad6c673dd04f5901ac3fb'
EDGES=np.geomspace(60.,7500.,17)
FREQUENCY=np.fft.rfftfreq(1024,1/16000)
LEARN=OUT/'studio'


def feature(signal,start,n):
    margin=12
    first=round(start*16000)+160-320*margin-320
    total=(n+2*margin-1)*320+640
    lo,hi=max(0,first),min(len(signal),first+total)
    x=np.pad(signal[lo:hi],(lo-first,first+total-hi))
    frames=np.lib.stride_tricks.sliding_window_view(x,640)[::320]
    amp=np.abs(np.fft.rfft(frames*WINDOW,n=1024))/WINDOW.sum()
    transient=median_filter(amp,size=(1,17),mode='nearest')
    harmonic=median_filter(amp,size=(9,1),mode='nearest')
    amp_perc=amp*transient**2/np.maximum(1e-24,transient**2+harmonic**2)
    def positive(a):
        levels=np.log1p(1000*a)
        return np.maximum(0,np.diff(levels,axis=0,prepend=levels[:1]))
    broadband=positive(amp)
    percussion=positive(amp_perc)
    cols=[]
    for low,high in zip(EDGES[:-1],EDGES[1:]):
        band=(FREQUENCY>=low)&(FREQUENCY<high)
        cols.extend([np.log1p(1e6*(amp[:,band]**2).mean(1)),broadband[:,band].mean(1),
                    percussion[:,band].mean(1)])
    data=np.column_stack(cols)
    return np.column_stack([data[margin+off:margin+off+n] for off in range(-3,4)]).astype('f4')


def generate():
    check(HERE/'learned-protocol.md',REGISTER)
    archive=check(CAL/'controls.zip',corpus.ARCHIVE)
    check(ROOT/'work/evs_gcc_independent/EVS_cod',corpus.ENCODER)
    LEARN.mkdir(parents=True,exist_ok=True)
    assets=(artist.refine.baseline.load_model(),artist.model(),artist.bass_models())
    rows={}
    with ZipFile(archive) as z, TemporaryDirectory() as tmp:
        tmp=Path(tmp)
        keys=corpus.inventory(z)
        for i,(key,member) in enumerate(keys.items()):
            train=member.startswith('train/')
            dest=LEARN/(key+'-features.npz')
            if not dest.exists():
                path=tmp/'studio.mp4'; path.write_bytes(z.read(member))
                mix=corpus.decode_studio(path,0,32000)
                words=corpus.encode(mix,Fraction(1),tmp)
                assert not words[:,~corpus.DIRECT_COLUMNS].any()
                coords=np.arange(len(words),dtype=np.int64)
                signed=np.concatenate(list(artist.synthesize(words,coords,assets))).ravel()
                assert signed.dtype==np.int16 and len(signed)==len(words)*640
                x=feature(resample_poly(signed.astype(float)/32768,1,2),0,len(words))
                cols=dict(x=x,pcm=sha256(signed.astype('<i2').tobytes()).hexdigest(),
                          words_sha256=sha256(words.tobytes()).hexdigest())
                if train:
                    drum=corpus.decode_studio(path,1,16000)
                    cols['y']=flux(drum,0,len(words),False)
                temp=tmp/'features.npz'
                np.savez_compressed(temp,**cols)
                dest.write_bytes(temp.read_bytes())
            rows[key]=dict(member=member,training=train,sha256=sha(dest))
            if (i+1)%10==0: print('studio mixtures',i+1,len(keys),flush=True)
    save(LEARN/'features.json',dict(protocol=REGISTER,reader=sha(__file__),archive=corpus.ARCHIVE,
                                   encoder=corpus.ENCODER,rows=rows))


if __name__=='__main__':
    generate()
