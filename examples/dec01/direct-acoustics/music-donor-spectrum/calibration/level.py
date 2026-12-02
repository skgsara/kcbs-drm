"""Estimate a fixed low shelf and signed waveform gain on seven held-out donor recordings."""
import argparse
from pathlib import Path

import numpy as np
from threadpoolctl import threadpool_limits

import select_strength as cv
from select_strength import c

REGISTRATION='c9b9c8fbb4629f85e88db5fb360c7ee6df2c9b006f3adb643b8ecd54787b3ca4'
HEIGHTS=(0,3,6,9)
GAINS=(-2,0,2,4,6,8)
SHELF=np.clip(np.log2(1500/c.old.FREQ)/np.log2(6),0,1) @ c.old.COARSE * (np.log(10)/20)


def run(cv_dir,out):
    sources=cv.register(); c.checked(cv.HERE/'level-protocol.md',REGISTRATION)
    first=c.read(cv_dir/'selection.json')
    if first['protocol_sha256']!=cv.PROTOCOL or not first['guard_failure'] or first['selected_strength']!=.65:
        raise ValueError('Prior registered fallback missing')
    table={}
    for name in c.ALL:
        with np.load(c.checked(c.WORK/'donors'/sources[name]['file'],sources[name]['sha256']),allow_pickle=False) as z:
            words,stock=z['words'],z['stock']
        with np.load(c.checked(cv_dir/(name+'.npz'),first['folds'][name]['weights_sha256']),allow_pickle=False) as z:
            fit={k:z[k] for k in z.files}
        coords=np.arange(len(words),dtype=np.int64)
        bands=cv.fixed.input_for(name)[2] if name in c.A1 else c.released._predict_bands(words,c.released.load_model())[1]
        prior,inc=cv.controls(words,coords,bands,fit)
        options={str(s):.85*inc+s*SHELF for s in HEIGHTS}
        active=np.mean((stock.astype(float)/32768.)**2,axis=1)>1.e-6
        w=np.hanning(640).astype(np.float32)
        def mag(q):
            return 20*np.log10(1+np.abs(np.fft.rfft(q[active].astype(np.float32)*w,axis=1))[:,1:160])
        target=mag(stock); rms=np.sqrt(np.mean(stock.astype(float)**2)); rows={}
        for key, signal in c.old.run_wave(prior,options):
            for db in GAINS:
                raw=np.rint(signal*10**(db/20)); q=np.clip(raw,-32768,32767).astype('<i2')
                num=int(np.count_nonzero((raw<-32768)|(raw>32767)))
                rows[f'{key}/{db}']=dict(distance_db=float(np.sqrt(np.mean((mag(q)-target)**2,axis=1)).mean()),
                         level_db=float(20*np.log10(np.sqrt(np.mean(q.astype(float)**2))/rms)),clipped_samples=num,
                         clip_fraction=num/q.size, signed_pcm_sha256=c.raw(q))
        table[name]=rows
        print('Shelf donor completed',name,flush=True)
    means={}; eligible=[]
    for shelf in HEIGHTS:
        for gain in GAINS:
            key=f'{shelf}/{gain}'
            means[key]=float(np.mean([r[key]['distance_db'] for r in table.values()]))
            ok=all(abs(r[key]['level_db'])<=12 and r[key]['clip_fraction']<=.001+first['folds'][n]['arms']['0.65']['clipped_fraction'] for n,r in table.items())
            if ok: eligible.append((shelf,gain))
    if eligible:
        lowest=min(means[f'{s}/{g}'] for s,g in eligible)
        shelf,gain=min(((s,g) for s,g in eligible if means[f'{s}/{g}']<=lowest+.01),key=lambda v:(abs(v[0])+abs(v[1]),v))
        strength=.85
    else:
        shelf,gain,strength=0,0,.65
    c.save(out,dict(protocol_sha256=REGISTRATION,original_selection_sha256=c.digest(cv_dir/'selection.json'),
           code_sha256=c.digest(Path(__file__)), strength=strength, shelf_db=shelf, gain_db=gain,
           eligible=eligible, mean_donor_distance_db=means, guard_failure=not bool(eligible), folds=table))
    print('Selected',strength,shelf,gain,flush=True)


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--cv',type=Path,default=cv.OUT/'cv');p.add_argument('--out',type=Path,default=cv.OUT/'level.json');args=p.parse_args()
    with threadpool_limits(limits=1):run(args.cv,args.out)
