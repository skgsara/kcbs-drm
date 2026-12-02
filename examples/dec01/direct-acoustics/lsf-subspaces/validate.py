"""Check public low-LSF subspaces against a passive, signed-PCM-identical stock run."""
from collections import Counter
import json
import numpy as np
from threadpoolctl import threadpool_limits
import geometry as g

def native(name):
    base=g.ROOT/'work/dec02-spectrum'
    names={'hyun':g.ROOT/'work/dec01-iq/issue4-acelp/run1/librivox-ko-hyun-01/speech.192'}
    for k in ('flats','address','snow','weather'):
        names[k]=base/'north-korean-narration/prepared'/k/'speech.192'
    return names[name]

def trace(name):
    observations={}
    endpoints={}
    with (g.WORK/(name+'.trace')).open(errors='replace') as src:
        for line in src:
            if line.startswith('RV '):
                _,frame,mode,safe,bits,ber,*v=line.split()
                value=(int(mode),int(safe),int(bits),int(ber),np.array(v,float))
                observations[int(frame)]=value
            elif line.startswith('ENDLSF '):
                _,frame,mode,pred,*v=line.split()
                endpoints[int(frame)]=(int(mode),int(pred),np.array(v,float).reshape(3,16))
    return observations,endpoints

def run():
    old=json.loads((g.ROOT/'work/dec02-spectrum/gsc-spectral-pulses/known.json').read_bytes())
    books=g.tables(g.WORK/'public.bin')
    predictors=np.loadtxt(g.WORK/'predictors.txt')
    mean,a=predictors[:8,0],predictors[:8,1]
    tol=.001
    ranks={}; cache={}; results={}
    for name in ('hyun','flats','address','snow','weather'):
        expected=old[name]; raw=native(name); pcm=g.WORK/(name+'.pcm')
        if g.digest(raw)!=expected['input_g192_sha256'] or g.digest(pcm)!=expected['passive_pcm_sha256']:
            raise ValueError(f'Stock program changed: {name}')
        stream=np.fromfile(raw,'<u2').reshape(-1,266)
        assert np.all(stream[:,:2]==[0x6b21,264])
        all_words=np.packbits(stream[:,2:]==0x81,axis=1)
        mask=np.ones(33,bool);mask[1::3]=False
        words=all_words.copy();words[:,~mask]=0
        signals,ends=trace(name)
        cat=Counter()
        errors=[]; diffs=[]; before=[]; after=[]
        for i,w in enumerate(words):
            key=g.key(w,mask)
            if key is None: continue
            if key not in cache: cache[key]=g.describe(key,books,ranks)
            r=cache[key]
            k=key[0]
            mv,safe,bits,ber,stock=signals[i]
            mode,pred,lsf=ends[i]
            if ((mv,safe,bits)!=((11,1,26),(11,0,30),(6,0,26))[k] or mode!=mv):
                raise ValueError(f'Stock interpretation changed at {name}/{i}')
            bands=g.A@stock[:8]
            error=max(0.,float(np.max(r['lower']-bands)),float(np.max(bands-r['upper'])))
            if error>tol: raise ValueError(f'Contrast violates a stock bound at {name}/{i}: {error}')
            errors.append(error)
            q=r['projector']; p=r['projection']
            defect=float(np.linalg.norm(q@stock[:8]-p))
            if defect>tol: raise ValueError(f'Residual outside affine subspace at {name}/{i}: {defect}')
            diffs.append(defect)
            cat[g.NAMES[k]]+=1
            if r['joint_signed_norm']>1.e-6:
                if k!=1: raise ValueError('Unexpected signed subspace for a regular-stage layout')
                cat['joint_signed']+=1
                # Previous stabilized endpoint, current pre-sort endpoint, current stabilized endpoint.
                old_endpoint,raw_endpoint,final=lsf[:,:8]
                pred_endpoint=mean+a*(old_endpoint-mean)
                b=float(np.linalg.norm(q@(raw_endpoint-pred_endpoint)-p))
                e=float(np.linalg.norm(q@(final-pred_endpoint)-p))
                if b>tol: raise ValueError(f'Cross-frame affine relation failed at {name}/{i}: {b}')
                before.append(b);after.append(e)
                cat['stabilized_within_one_millihertz']+=e<tol
                cat['stabilized_within_5_hz']+=e<5
        results[name]=dict(input_g192_sha256=g.digest(raw),stock_pcm_sha256=g.digest(pcm),
            instrumented_pcm_equals_stock=True,word_count=len(words),checked_gsc_rows=len(errors),
            counts={k:int(v) for k,v in cat.items()},
            maximum_absolute_contrast_violation_hz=max(errors,default=None),
            maximum_residual_subspace_error_hz=max(diffs,default=None),
            maximum_previous_to_pre_sort_error_hz=max(before,default=None),
            stabilized_projection_error_hz_quantiles=np.quantile(after,[0,.5,.95,1]).tolist() if after else [])
        print(name,results[name]['counts'],flush=True)
    return dict(protocol_sha256=g.PROTO,public_tables_sha256=g.digest(g.WORK/'public.bin'),
        stock_observer_sha256=g.digest(g.WORK/'observer'),tolerance_hz=tol,
        source_files_sha256={p.name:g.digest(p) for p in (g.HERE/'observer.c',g.HERE/'observe.py',g.HERE/'validate.py',g.HERE/'tables.c',g.HERE/'predictors.c',g.HERE/'geometry.py')},
        predictor_columns=['mode_mean_hz','previous_endpoint_autoregressive_factor','lattice_coordinate_scale'],
        audio_ar_predictor_table=predictors.tolist(),sources=results)

if __name__=='__main__':
    with threadpool_limits(1):result=run()
    with (g.WORK/'stock.json').open('x') as fd:
        json.dump(result,fd,allow_nan=False,indent=2)
        fd.write('\n')
