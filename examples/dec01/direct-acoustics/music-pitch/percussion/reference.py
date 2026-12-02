"""Measure reference drum and non-drum envelopes without exposing them to the query."""
import argparse
import sys

from measure import CAL, FIELD, HERE, OUT, PRIOR, PROTOCOL, SECTIONS, check, flux, read, save, sha
import numpy as np
from scipy.signal import resample_poly
import torch
import torchaudio

sys.path.insert(0,str(PRIOR/'performance-stems'))
from separate import MODEL_HASH, SOURCES, ffread


def stems(model,mixed):
    mono=mixed.mean(axis=1)
    norm=(mixed-mono.mean())/mono.std()
    x=torch.from_numpy(np.ascontiguousarray(norm.T))
    padding,step=44100,8*44100
    result=[]
    for i in range(0,len(mixed),step):
        width=min(step,len(mixed)-i)
        lo,hi=max(0,i-padding),min(len(mixed),i+width+padding)
        block=torch.nn.functional.pad(x[:,lo:hi],(max(0,padding-i),max(0,i+width+padding-len(mixed))))
        with torch.inference_mode():
            y=model(block[None])[0,:,:,padding:padding+width].mean(1)
            y=y*mono.std()+mono.mean()
            result.append(torch.stack([y[0],y[1:].sum(0)]).numpy())
    return np.concatenate(result,axis=1)


def mono16(x):
    return resample_poly(x,160,441).astype(np.float64)


def extract(model,key,entry):
    path,pin,start,duration=entry
    mixed=ffread(check(path,pin),0,start,duration)
    group=key in ('solo','duet','instrumental')
    d,nd=stems(model,mixed)
    assert d.shape==nd.shape==(len(mixed),) and np.isfinite(d).all() and np.isfinite(nd).all()
    d,nd=mono16(d),mono16(nd)
    rows={}
    if group:
        for label,(name,_,reference,words) in SECTIONS.items():
            if name!=key: continue
            t=reference-start
            dest=OUT/(label+'-reference.npz')
            np.savez(dest,drum=flux(d,t,words,False),non_drum=flux(nd,t,words,False))
            rows[label]=dict(sha256=sha(dest),source=pin,crop=[start,duration],reference_start=reference)
    else:
        n=len(mixed)*50//44100
        good=ffread(path,1,start,duration).mean(1)
        residual=np.stack([ffread(path,s,start,duration).mean(1) for s in (2,3,4)]).sum(0)
        dest=OUT/(key+'-calibration.npz')
        np.savez(dest,drum=flux(d,0,n,False),non_drum=flux(nd,0,n,False),
                 true_drum=flux(mono16(good),0,n,False),true_non_drum=flux(mono16(residual),0,n,False),
                 query=flux(mono16(mixed.mean(1)),0,n,True))
        rows[key]=dict(sha256=sha(dest),source=pin,crop=[start,duration],multitrack_frames=n)
    return rows


def main(mode):
    check(HERE/'protocol.md',PROTOCOL)
    seal=read(OUT/'queries.json')
    assert seal['protocol']==PROTOCOL
    for name,row in seal['rows'].items(): check(OUT/(name+'-query.npz'),row['query_sha256'])
    torch.set_num_threads(1)
    m=torchaudio.models.hdemucs_high(sources=['drums','bass','other','vocals'])
    m.load_state_dict(torch.load(check(CAL/'demucs.pt',MODEL_HASH),map_location='cpu',weights_only=True))
    m.eval()
    if mode=='calibration':
        earlier=read(CAL/'controls-seal.json')['sources']
        inputs={k:(CAL/v['file'],v['sha256'],0,7) for k,v in read(CAL/'control-key.json').items()}
        assert all(v[1]==earlier[k]['source_sha256'] for k,v in inputs.items())
    else:
        inputs={**SOURCES,'solo':(FIELD/'nov19-received-period/reference/173139-audio.wav',
            '201767fd7f877f1561dea1c0a0794fbe331fca0eb1cdbf674445fc95ec7cf7be',144,132)}
    rows={}
    for name,v in inputs.items():
        rows.update(extract(m,name,v))
        print('sealed',name,flush=True)
    save(OUT/(mode+'-references.json'),dict(protocol=PROTOCOL,queries=sha(OUT/'queries.json'),
         demucs_sha256=MODEL_HASH,reader=sha(__file__),rows=rows))


if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('mode',choices=['calibration','performance'])
    main(p.parse_args().mode)
