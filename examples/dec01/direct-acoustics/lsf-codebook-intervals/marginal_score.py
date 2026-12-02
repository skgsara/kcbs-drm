"""Score modular lattice coordinate ranges, centroids and waveform effects against stock EVS."""
import argparse
import json
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory

import numpy as np
from scipy.signal import lfilter,resample_poly
from threadpoolctl import threadpool_limits

from estimate import HERE,ROOT,observations,tables
from check import digest,public_words,rmse
from lattice import probe
from marginal import acoustic_marginals
from waveform import BASE,causal


def inventory(known,old,new):
    about = {}
    for k,group in [('low',slice(0,8)),('high',slice(8,16))]:
        al,ah = old[:,0,group],old[:,2,group]
        lo,hi = new[:,0,group],new[:,2,group]
        exact = lo==hi
        old_sign = (al>0) | (ah<0)
        new_sign = (lo>0) | (hi<0)
        if np.any((lo<al) | (hi>ah)):
            raise ValueError('new bounds exceed the earlier outer intervals')
        about[k] = dict(strict_signs=int(new_sign.sum()),additional_strict_signs=int((new_sign & ~old_sign).sum()),
                        additional_sign_frames=int((new_sign & ~old_sign).any(axis=1).sum()),known_zero=int((exact & (lo==0)).sum()),
                        exact_nonzero=int((exact & new_sign).sum()),exact_nonzero_frames=int((exact & new_sign).any(axis=1).sum()),
                        excludes_one_sign_including_zero=int((((lo>=0) | (hi<=0)) & ~exact).sum()),
                        narrowed_coordinates=int(((lo>al) | (hi<ah)).sum()))
    about['refined_frames'] = int(known.sum())
    return about


def pack_history(layout,slots,residual):
    rows = np.maximum(slots[:,None]-np.arange(3),0)
    valid = (slots[:,None]>=np.arange(3)) & np.logical_and.accumulate(layout[rows]>=0,axis=1)
    return np.where(valid[:,:,None],residual[rows],0.).reshape(len(slots),-1)


def run(output):
    cache = ROOT/'work/dec01-iq/issue4-acelp/run1'
    traces = ROOT/'work/dec01-iq/speech-endpoint-control'
    folds = json.loads((HERE.parent/'speech-endpoint-control/receipt.json').read_bytes())['folds']
    prev = json.loads((HERE/'waveform.json').read_bytes())
    with TemporaryDirectory() as folder:
        tmp = Path(folder)
        books = tables(tmp)
        decoder = probe(tmp,16)
        render = causal.native_render(tmp)
        sources,previous,improved,records = [],[],[],[]
        for i,f in enumerate(folds):
            source = causal.prepare(f,i,cache,traces)
            stream = cache/source.name/'speech.192'
            words,mask = public_words(stream)
            known, old, new = acoustic_marginals(words,mask,books)
            data = inventory(known,old,new)
            layout,residual,_ = observations(words,mask,books)
            truth = np.full((len(words),16),np.nan)
            process = subprocess.run([decoder,'-q','32',stream,tmp/'traced.pcm'],check=True,capture_output=True,text=True)
            if digest(tmp/'traced.pcm')!=f['pcm_sha256']:
                raise ValueError('stock PCM mismatch')
            for line in process.stderr.splitlines():
                if line.startswith('LATTICE '):
                    _,n,*cells=line.split()
                    row=int(n)
                    if layout[row]>=0:
                        if np.isfinite(truth[row,0]):
                            raise ValueError('duplicate stock row')
                        truth[row] = np.array(cells,float)
            active=layout>=0
            if not np.all((new[active,0]-.0001<=truth[active]) & (truth[active]<=new[active,2]+.0001)):
                raise ValueError('stock value outside a reported interval')
            # The nine-digit printed stock floats uniquely identify float32 values.
            exact = new[:,0] == new[:,2]
            np.testing.assert_array_equal(new[:,0][exact].astype(np.float32),truth[exact].astype(np.float32))
            for k,sl in [('low',slice(0,8)),('high',slice(8,16))]:
                data[k]['previous_centroid_rmse_hz']=rmse(old[active,1,sl]-truth[active,sl])
                data[k]['marginal_centroid_rmse_hz']=rmse(new[active,1,sl]-truth[active,sl])
            sources.append(source)
            previous.append(pack_history(layout,source.slots,residual[:,1]))
            improved.append(pack_history(layout,source.slots,residual[:,1] + (new[:,1]-old[:,1])))
            records.append(dict(source=source.name,**source.hashes,eligible_frames=len(source.slots),**data))
        radio={}
        for k in ('3205','6140'):
            path = ROOT/'work/dec02-pitch'/(k+'-diversity')/'diversity/transport/direct-slots.npz'
            with np.load(path,allow_pickle=False) as z:
                words,mask=[z[x].reshape(-1,33) for x in ('direct_octets','direct_octet_mask')]
            radio[k]=dict(projection_sha256=digest(path),**inventory(*acoustic_marginals(words,mask,books)))
        from dataclasses import replace
        donors = [[replace(s,features=np.column_stack([s.features,e])) for s,e in zip(sources,extras,strict=True)]
                  for extras in (previous,improved)]
        for i,s in enumerate(sources):
            idx = [j for j in range(len(sources)) if j!=i]
            old = causal.predict([donors[0][j] for j in idx],donors[0][i].features)
            perm = causal.permutations(s.mode[s.slots],i,818)
            target=np.vstack([donors[1][i].features,np.column_stack([s.features,improved[i][perm]])])
            good,sham=np.split(causal.predict([donors[1][j] for j in idx],target),2)
            arms={}
            for key, chosen in [('previous',old),('marginal',good),('within_mode_shuffle',sham)]:
                co=np.zeros((len(s.mode),4,17))
                co[...,0]=1
                co[s.slots]=chosen
                wave=resample_poly(lfilter([1.],[1.,-.68],render(s.excitation,co)),5,2)
                if not np.all(np.isfinite(wave)) or wave.shape!=s.pcm.shape:
                    raise ValueError('invalid waveform')
                np.random.seed(20261202+i)
                arms[key]=dict(estoi=float(causal.stoi(s.pcm.astype(float),wave,32000,extended=True)),wave_sha256=causal.wave_hash(wave))
            if arms['previous']['wave_sha256']!=prev['folds'][i]['arms']['centroid']['wave_sha256']:
                raise ValueError('previous centroid waveform changed')
            records[i]['arms']=arms
            print(s.name,{k:round(v['estoi'],6) for k,v in arms.items()},flush=True)
    scores={k:np.array([r['arms'][k]['estoi'] for r in records]) for k in records[0]['arms']}
    med={k:float(np.median(a)) for k,a in scores.items()}
    diffs={k:scores['marginal']-scores[k] for k in ('previous','within_mode_shuffle')}
    material=all(np.all(v>0) and np.median(v)>=.02 for v in diffs.values())
    dep=[HERE/n for n in ('marginal-protocol.md','marginal.py','marginal_score.py','lattice.py','estimate.py',
                          'tables.c','check.py','waveform.py','waveform.json')]
    with output.open('x') as out:
        json.dump(dict(folds=records,radio=radio,median_estoi=med,median_paired_gain={k:float(np.median(v)) for k,v in diffs.items()},
                       material=bool(material),demonstration=bool(material and med['marginal']>=.6 and scores['marginal'][0]>=.6),
                       hashes={str(p.relative_to(ROOT)):digest(p) for p in dep}),out,indent=2,allow_nan=False)
        out.write('\n')


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('output',type=Path)
    with threadpool_limits(limits=1):
        run(p.parse_args().output)
