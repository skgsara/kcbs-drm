"""Regenerate the music receiver's three-donor Ridge and frozen waveform-band correction."""
import argparse
from hashlib import file_digest, sha256
import json
from pathlib import Path
import sys

import numpy as np
from scipy import linalg, sparse
from sklearn.linear_model import Ridge
from threadpoolctl import threadpool_limits


ROOT=Path(__file__).resolve().parent.parent
ACOUSTICS=ROOT/'examples/dec01/direct-acoustics'
WORK=ROOT/'work/dec02-spectrum/music-waveform-training'
sys.path.insert(0,str(ACOUSTICS/'synthesis'))
import score as donor

INPUT_SHA='d05fe668b98dee48cf8bcaeb4da798b07700c8aef5641ec46f60f4619ebd7f37'
ADAPTER_SHA='856b7816e81baded4e50e3ede4245f8d9dd8653764bd0c5b3a8e5dbed8118296'
PROTOCOL_SHA='4ada89b6b27dbaddac2aea207382426112a0da0f91200095a7ff2a18320a9725'
NAMES=('librosa-brahms','librosa-fishin','librosa-vibeace')


def digest(path):
    with path.open('rb') as f:
        return file_digest(f,'sha256').hexdigest()


def check(path,expected):
    if digest(path)!=expected:
        raise ValueError(f'Unexpected donor material or prior weights: {path}')
    return path


def raw(x):
    return sha256(np.ascontiguousarray(x).tobytes()).hexdigest()


def bundle(work,output):
    inp=work/'input'
    reg=json.loads(check(inp/'manifest.json',INPUT_SHA).read_bytes())
    spectra={p['source']:p for p in reg['donor_pcm']}
    data={p['source']:p for p in reg['predictions'] if p['fold']=='rf'}
    xx,yy=[],[]
    sources=[]
    for name in NAMES:
        obs,stock=data[name],spectra[name]
        with np.load(check(inp/obs['file'],obs['sha256']),allow_pickle=False) as z:
            words,mask=z['words'],z['observed']
            np.testing.assert_array_equal(z['coords'],np.arange(len(words)))
        if (raw(words)!=obs['words_sha256'] or words[:,np.arange(33)%3==1].any()
                or not np.array_equal(mask,np.broadcast_to(np.arange(33)%3!=1,words.shape))):
            raise ValueError('Incorrect donor direct mask')
        pcm=np.load(check(inp/stock['file'],stock['sha256']),allow_pickle=False)
        if pcm.shape!=(len(words),640) or pcm.dtype!=np.int16 or raw(pcm)!=stock['decoded_pcm_sha256']:
            raise ValueError('Incorrect donor stock timeline')
        xx.append(donor.acoustic_features(words,mask))
        yy.append(donor.spectral_labels(pcm.ravel()))
        sources.append(dict(source=name,frames=len(words),input_sha256=stock['input_sha256'],
                            direct_words_sha256=obs['words_sha256'],stock_pcm_sha256=stock['decoded_pcm_sha256']))
    x,y=sparse.vstack(xx,format='csr'),np.concatenate(yy)
    keep=np.bincount(x.indices,minlength=x.shape[1])>0
    fit=Ridge(alpha=50.,solver='lsqr',tol=1e-5,max_iter=500).fit(x[:,keep],y)
    arrays=dict(keep=keep,coefficients=fit.coef_,intercept=fit.intercept_,low=y.min(axis=0),high=y.max(axis=0))
    with np.load(check(work/'models/weights-3.npz',ADAPTER_SHA),allow_pickle=False) as z:
        for key in ('mean','scale',*(f'candidate_{i}' for i in range(4))):
            arrays[key]=z[key]
    # Freeze the exact score-band projector used in the public music-error-budget experiment.
    freq=np.arange(1,160)*50.
    mel=2595*np.log10(1+freq/700)
    basis=np.column_stack([np.interp(mel,donor.CENTERS,v) for v in np.eye(32)])
    u=linalg.orth(basis)
    arrays['projector']=u@u.T
    check(ACOUSTICS/'music-error-budget/estimator-protocol.md',PROTOCOL_SHA)
    metadata=dict(format='kcbs-music-estimator-v1',sample_rate=32000,samples_per_word=640,
                  received_octets=22,donors=sources,initial_ridge_alpha=50.,
                  waveform_adapter_sha256=ADAPTER_SHA,input_manifest_sha256=INPUT_SHA,
                  synthesis_protocol_sha256=PROTOCOL_SHA,griffin_lim_iterations=12,
                  scored_bin_range_hz=[50,7950],coarse_projector_rank=u.shape[1])
    with output.open('xb') as f:
        np.savez_compressed(f,metadata=json.dumps(metadata,sort_keys=True),**arrays)
    return dict(file=output.name,sha256=digest(output),bytes=output.stat().st_size,**metadata)


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('output',type=Path)
    p.add_argument('--work',type=Path,default=WORK)
    p.add_argument('--metadata',type=Path)
    args=p.parse_args()
    if args.metadata and args.metadata.exists():
        p.error('Metadata output already exists')
    with threadpool_limits(limits=1):
        result=bundle(args.work,args.output)
    report=json.dumps(result,indent=2)+'\n'
    if args.metadata:
        with args.metadata.open('x') as f:
            f.write(report)
    else:
        print(report,end='')
