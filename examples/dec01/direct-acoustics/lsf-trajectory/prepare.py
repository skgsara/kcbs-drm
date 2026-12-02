"""Build held-out reference endpoints and physical input features for the LSF trajectory study."""
import argparse
import hashlib
import json
from pathlib import Path
import sys
import tempfile
import subprocess

import numpy as np

HERE = Path(__file__).resolve().parent
ACOUSTICS = HERE.parent
ROOT = ACOUSTICS.parents[2]
sys.path[:0] = [str(ACOUSTICS/'lsf-codebook-intervals'),str(ACOUSTICS/'speech-generalization'),str(ROOT/'scripts')]
from check import stock, digest, public_words
from estimate import SRC, tables, observations, stabilize, quotient_bounds
from evs_direct_lsf import midpoint_lsf_weights
from physical_features import physical_features

CACHE = ROOT/'work/dec01-iq/issue4-acelp/run1'
# TS 26.443 lib_com/rom_com.c Predictor0 for VOICED/12.8 kHz.
AR = np.array([.83499,.83499,.83499,.82999,.82999,.82999,.80499,.80750,.79999,.79300,.80750,.80750,.79300,.78500,.78500,.75500],np.float32)


def inputs(words,mask,coords,books,with_model):
    layout, residual, safe = observations(words,mask,books)
    valid = np.zeros(len(words),bool)
    local = np.zeros((len(words),16))
    for i,t in enumerate(books):
        active = layout == i
        _,upper = quotient_bounds(words[active],mask[active],43-t.width,t.width,len(t.second))
        valid[active] = upper < len(t.first)
        local[active] = stabilize(residual[active,1]+t.fixed)
    bound = np.full_like(safe,np.nan)
    reason = np.zeros(len(words),np.int8)
    for j in np.flatnonzero(valid):
        kind = layout[j]
        contiguous = j>0 and coords[j]==coords[j-1]+1 and valid[j-1]
        if kind == 1:
            bound[j] = safe[j]
            reason[j] = 1
        elif contiguous and kind==0 and layout[j-1]==0:
            # In GENERIC, stock writes this residual into MA memory before
            # adding the previous memory and before sorting the endpoint.
            bound[j] = stabilize(books[0].fixed + residual[j] + residual[j-1]/3.)
            reason[j] = 2
        elif contiguous and kind==2 and reason[j-1]:
            prediction = books[2].fixed + AR*(bound[j-1]-books[2].fixed)
            bound[j] = stabilize(prediction+residual[j])
            reason[j] = 3
    result = dict(coords=coords,layout=layout,reason=reason,bounds=bound)
    if with_model:
        w = midpoint_lsf_weights(words,mask)[1]
        features = np.column_stack([physical_features(words,mask),np.nan_to_num(residual[:,1]),np.nan_to_num(w),
                                    local,(layout>=0).astype(float)])
        anchor = np.column_stack([np.nan_to_num(bound[:,1]),(reason!=0).astype(float)])
        result.update(mode=words[:,0],features=features,anchor=anchor,weights=w)
    return result


def describe(layout,reason,coords,bounds):
    marked = reason>0
    starts = np.flatnonzero(marked & ~np.r_[False,marked[:-1] & (np.diff(coords)==1)])
    ends = np.flatnonzero(marked & ~np.r_[marked[1:] & (np.diff(coords)==1),False])
    rows={}
    for code,tag in [(1,'safety_net'),(2,'paired_generic'),(3,'bounded_predecessor_ar')]:
        at=reason==code
        widths=bounds[at,2]-bounds[at,0]
        rows[tag]=dict(frames=int(at.sum()),median_low_width_hz=float(np.median(widths[:,:8])) if at.any() else None,
                       median_high_width_hz=float(np.median(widths[:,8:])) if at.any() else None)
    return dict(eligible=int((layout>=0).sum()),total_absolute_endpoints=int(marked.sum()),origins=rows,
                longest_bounded_run=int(np.max(ends-starts+1,initial=0)))


def build(folder,receivers):
    folder.mkdir()
    refs=json.loads((ACOUSTICS/'speech-endpoint-control/receipt.json').read_bytes())['folds']
    result=[]
    with tempfile.TemporaryDirectory() as temporary:
        tmp=Path(temporary)
        books=tables(tmp)
        decoder=stock(tmp)
        for f in refs:
            stream=CACHE/f['target']/'speech.192'
            if digest(stream)!=f['stream_sha256']:
                raise ValueError('A1 stream changed')
            words,mask=public_words(stream)
            material=inputs(words,mask,np.arange(len(words)),books,True)
            truth=np.full((len(words),16),np.nan)
            process=subprocess.run([decoder,'-q','32',stream,tmp/'probe.pcm'],text=True,capture_output=True,check=True)
            if digest(tmp/'probe.pcm')!=f['pcm_sha256']:
                raise ValueError('stock PCM mismatch')
            eligible=material['layout']>=0
            for line in process.stderr.splitlines():
                if line.startswith('ENDP '):
                    _,n,*values=line.split()
                    j=int(n)
                    if eligible[j]:
                        if np.isfinite(truth[j,0]):
                            raise ValueError('duplicate stock endpoint')
                        truth[j]=np.array(values).astype(np.float32)
            np.testing.assert_array_equal(np.isfinite(truth).all(axis=1),eligible)
            physical=material['bounds']
            at=material['reason']!=0
            if not np.all((physical[at,0]-.01<=truth[at]) & (truth[at]<=physical[at,2]+.01)):
                raise ValueError('stock endpoint escaped the physical bound')
            material['truth']=truth
            archive=folder/(f['target']+'.npz')
            with archive.open('xb') as file:
                np.savez_compressed(file,**material)
            info={k:material[k] for k in ('layout','reason','coords','bounds')}
            result.append(dict(source=f['target'],matching_stock_pcm=f['pcm_sha256'],stream_sha256=f['stream_sha256'],
                               archive_sha256=digest(archive),**describe(**info)))
        radio={}
        for k in ('3205','6140'):
            path=receivers/('trajectory-'+k+'-diversity')/'diversity/transport/direct-slots.npz'
            with np.load(path,allow_pickle=False) as z:
                coords=(z['ticks'][:,None]*20+np.arange(20)).ravel()
                words,mask=[z[key].reshape(-1,33) for key in ('direct_octets','direct_octet_mask')]
            material=inputs(words,mask,coords,books,False)
            radio[k]=dict(projection_sha256=digest(path),**describe(**material))
    deps=[HERE/'prepare.py',HERE/'protocol.md',ACOUSTICS/'lsf-codebook-intervals/estimate.py',ACOUSTICS/'lsf-codebook-intervals/check.py',
          ACOUSTICS/'speech-generalization/physical_features.py',ROOT/'scripts/evs_direct_lsf.py',
          SRC/'lib_com/rom_com.c',SRC/'lib_dec/lsf_dec.c']
    report=dict(development=result,radio=radio,sha256={str(p.relative_to(ROOT)):digest(p) for p in deps})
    with (folder/'physical.json').open('x') as file:
        json.dump(report,file,indent=2,allow_nan=False)
        file.write('\n')


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('output',type=Path)
    p.add_argument('--receivers',type=Path,default=ROOT/'work/dec02-pitch')
    a=p.parse_args()
    build(a.output,a.receivers)
