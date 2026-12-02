"""Fit two positive gains on two named, open training recordings only."""
import subprocess
import sys

import numpy as np
from scipy.io import wavfile
from scipy.optimize import nnls
from threadpoolctl import threadpool_limits

import overlay as h
import listen_kcbs_iq as listen


def hyun():
    folder=h.WORK/'hyun'
    folder.mkdir(parents=True,exist_ok=True)
    raw=h.ROOT/'work/dec01-iq/issue4-acelp/run1/librivox-ko-hyun-01'
    pins=h.read(h.HERE.parent/'results.json')['complete_known_inputs']['hyun']
    if h.digest(raw/'speech.192') != pins['input_g192_sha256']:
        raise ValueError('Hyun training transmission changed')
    # Isolate exactly the 176 directly observed bit positions on this open donor.
    g=np.memmap(raw/'speech.192',dtype='<u2',mode='r').reshape(-1,266)
    cols=2+np.flatnonzero(np.repeat(h.DIRECT_COLUMNS,8))
    w=np.zeros((len(g),33),np.uint8)
    w[:,h.DIRECT_COLUMNS]=np.packbits(g[:,cols]==0x81,axis=1)
    z=folder/'projection.npz'
    if not z.exists():
        grid=w.reshape(-1,20,33)
        np.savez_compressed(z,ticks=np.arange(len(grid)),direct_octets=grid,
                            direct_octet_mask=np.broadcast_to(h.DIRECT_COLUMNS,grid.shape))
    base=folder/'protected.wav'
    if not base.exists():
        release=folder/'released'
        subprocess.run([sys.executable,'-B',h.ROOT/'scripts/estimate_kcbs_speech.py',z,release,
                        '--waveform-speech'],check=True,capture_output=True)
        row,=h.read(release/'report.json')['files']
        path=release/row['file']
        if h.digest(path)!=row['sha256'] or row['received_ranges']!=[[0,len(w)]]:
            raise ValueError('Invalid Hyun release')
        module,state=listen.prepare_speech(listen.GRAPH)
        rate,pcm=wavfile.read(path)
        wavfile.write(base,rate,module.equalize_range(pcm,*state))
    return w,base,raw/'clean.pcm',pins['passive_pcm_sha256'],z


def flats():
    north=h.WORK.parents[1]/'north-korean-narration'
    d=north/'prepared/flats'
    reg=h.read(north/'prepared.json')['sources']['flats']
    baseline=north/'baseline/flats/protected.wav'
    if h.digest(d/'words.npy')!=reg['words_sha256'] or h.digest(baseline)!=h.read(north/'baseline.json')['sources']['flats']['wav_sha256']:
        raise ValueError('Changed flats donor')
    return np.load(d/'words.npy'), baseline,d/'stock.pcm',reg['stock_pcm_sha256'],d/'words.npy'


def run():
    if h.digest(h.HERE/'protocol.md')!=h.PROTOCOL:
        raise ValueError('Changed registration')
    rows=[[],[]]
    donors={}
    for name,loader in [('hyun',hyun),('flats',flats)]:
        words,base,target,target_pin,projection=loader()
        if h.digest(target)!=target_pin:
            raise ValueError('Wrong training stock')
        rate,pcm=wavfile.read(base)
        if rate!=32000 or pcm.dtype!=np.int16:
            raise ValueError('Wrong training baseline')
        stock=h.spectrum(np.fromfile(target,'<i2'))
        _,parts=h.features(words,pcm)
        for b,(keep,p,x,old) in enumerate(parts):
            y=np.sum(p*stock[keep,b*16:(b+1)*16],axis=1)/np.sum(p**2,axis=1)
            rows[b].append((x,y))
        donors[name]={'projection':h.entry(projection),'source':h.entry(base),'stock':h.entry(target),'band_rows':[len(a[1]) for a in parts]}
    bands=[]
    for group in rows:
        xs,ys=[],[]
        for x,y in group:
            weight=1/np.sqrt(len(group)*len(y)*np.mean(y*y))
            xs.append(x*weight)
            ys.append(y*weight)
        x,y=np.vstack(xs),np.concatenate(ys)
        scale=np.sqrt(np.sum(x*x,axis=0))
        standard=x/scale
        w=nnls(np.vstack([standard,np.sqrt(.01)*np.eye(x.shape[1])]),np.r_[y,np.zeros(x.shape[1])])[0]/scale
        ceiling=float(np.percentile(abs(np.concatenate([v for _,v in group])),99))
        bands.append({'weights':w.tolist(),'maximum':ceiling})
    receipt={'protocol_sha256':h.PROTOCOL,'implementation':{k:h.digest(h.HERE/k) for k in ('overlay.py','train.py')},'donors':donors,'bands':bands}
    h.save(h.WORK/'fit.json',receipt)
    h.save(h.HERE/'fit.json',receipt)


if __name__=='__main__':
    with threadpool_limits(1):
        run()
