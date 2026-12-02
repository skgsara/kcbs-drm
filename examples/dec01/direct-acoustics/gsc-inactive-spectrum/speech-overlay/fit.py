"""Calibrate the two signed pulse transfer functions using disjoint, published Seoul donors."""
import numpy as np
from scipy.fft import dct
from scipy.io import wavfile
from scipy.optimize import nnls
from threadpoolctl import threadpool_limits

import inactive as h


def donor(metadata):
    rate,source=wavfile.read(h.pinned(metadata['protected']))
    assert rate==32000 and len(source)==52*32000 and metadata['seconds']==[240,292]
    n=len(source)//640
    words=np.load(h.pinned(metadata['words']),mmap_mode='r')[:n]
    stock=np.memmap(h.pinned(metadata['stock']),dtype='<i2',mode='r')[:len(source)]
    stock_core=h.core(stock)
    _,_,groups=h.parts(words,source)
    out={}
    for g,(row,bins,sign,old,x) in groups.items():
        true=stock_core[row]
        spec=dct(true,type=4,norm='ortho',axis=1)[:,16*g:16*g+16]
        baseline=[];target=[]
        for delay in range(9):
            v=h.direction(bins,sign,delay)
            baseline.append(np.einsum('ij,ij->i',old,v))
            target.append(np.einsum('ij,ij->i',true,v))
        out[g]=(x,np.asarray(baseline),np.asarray(target),np.mean(np.sum(spec**2,axis=1)))
    return out


def run():
    h.registration()
    reg=h.STUDIES/'rank-one-envelope/donors.json'
    rows=h.get(reg)['sources']
    names=sorted(rows)
    train,cal=names[::2],names[1::2]
    if len(names)!=16:
        raise ValueError('Donor cohort changed')
    cache={n:donor(rows[n]) for n in names}
    fit={}
    decisions={}
    for g in (7,8):
        ledger=[]
        for delay in range(9):
            xs=[];ys=[];target=[]
            for n in train:
                if g not in cache[n]:
                    continue
                x,_,truth,_=cache[n][g]
                y=truth[delay]
                target.extend(abs(y))
                weight=1/np.sqrt(len(y)*np.mean(y**2))
                xs.append(x*weight);ys.append(y*weight)
            xx=np.vstack(xs)/np.sqrt(len(xs));yy=np.concatenate(ys)/np.sqrt(len(xs))
            unit=np.sqrt(np.sum(xx**2,axis=0))
            w=nnls(np.vstack([xx/unit,.1*np.eye(4)]),np.r_[yy,np.zeros(4)])[0]/unit
            maximum=float(np.percentile(target,99))
            e={}
            for n in cal:
                if g not in cache[n]:
                    continue
                x,old,q,reference_energy=cache[n][g]
                p=np.clip(x@w,0,maximum)
                prior=old[delay]-q[delay]
                after=prior+.5*(p-old[delay])
                e[n]=float(np.mean(after**2-prior**2)/reference_energy)
            ledger.append(dict(delay=delay,weights=w.tolist(),maximum=maximum,
                               calibration_change=float(np.mean(list(e.values()))),calibration_sources=e))
        selected=min(ledger,key=lambda v:(v['calibration_change'],v['delay']))
        fit[str(g)]={k:selected[k] for k in ['delay','weights','maximum','calibration_change']}
        decisions[str(g)]=ledger
    record=dict(protocol_sha256=h.PROTOCOL,reader_sha256=h.READER,donor_registry_sha256=h.digest(reg),
                code={f:h.digest(h.HERE/f) for f in ['inactive.py','fit.py']},fit_ids=train,calibration_ids=cal,
                counts={n:{str(g):len(v[0]) for g,v in cache[n].items()} for n in names},
                groups=fit,calibration=decisions)
    h.save(h.HERE/'fit.json',record)
    h.save(h.WORK/'fit.json',record)


if __name__=='__main__':
    with threadpool_limits(1):
        run()
