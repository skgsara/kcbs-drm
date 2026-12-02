"""Fit the full five-band envelope with equal donor weight and a withheld-speaker calibration."""
import numpy as np

from envelope import FIELD,HERE,OUT,PIN,bands_from_pcm,checked,phone_archive,phone_kind,predict,read,save,sha,source_fields


def fit(x,y,ids):
    donors,counts=np.unique(ids,return_counts=True)
    w=np.zeros(len(y))
    for i,n in zip(donors,counts):
        w[ids==i]=1/(len(donors)*n)
    mean=w@x
    scale=np.maximum(np.sqrt(w @ (x-mean)**2), .01)
    z=(x-mean)/scale
    y0=w@y
    coef=np.linalg.solve(z.T@(w[:,None]*z)+.1*np.eye(z.shape[1]),z.T@(w[:,None]*(y-y0)))
    return dict(mean=mean,scale=scale,coef=coef,intercept=y0)


def main():
    checked(HERE/'protocol.md',PIN)
    data=[]
    sources={}
    with phone_archive() as archive:
        for i,path in enumerate(sorted((FIELD/'speaker-diversity/donors').glob('s*'))):
            meta=read(path/'manifest.json')
            npz=checked(path/'features.npz',meta['files']['features.npz'])
            pcm_path=checked(path/'stock.pcm',meta['files']['stock.pcm'])
            pcm=np.memmap(pcm_path,dtype='<i2',mode='r')
            with np.load(npz) as z:
                idx,x=source_fields(z['words'],z['observed'],z['coords'])
                label=phone_kind(archive,meta['recording'],z['recording_coords'][idx])
            y=bands_from_pcm(pcm,idx)
            data.append((x,y,label,np.full(len(idx),i)))
            sources[path.name]=dict(features=sha(npz),stock=sha(pcm_path),words=len(idx),
                fricative=int((label==1).sum()),affricate=int((label==2).sum()),unlabelled=int((label<0).sum()))
            print(path.name,len(idx),flush=True)
    x,y,labels,ids=map(np.concatenate,zip(*data))
    estimated=np.zeros_like(y)
    average=np.zeros_like(y)
    for fold in range(4):
        val=ids%4==fold
        model=fit(x[~val],y[~val],ids[~val])
        estimated[val]=predict(x[val],model)
        average[val]=model['intercept']
    stats={}
    for k,mask in [('all',np.ones(len(y),bool)),('fricative',labels==1),('affricate',labels==2)]:
        stats[k]=dict(words=int(mask.sum()),model_mae_db=np.abs(estimated[mask]-y[mask]).mean(axis=0).tolist(),
                      donor_mean_mae_db=np.abs(average[mask]-y[mask]).mean(axis=0).tolist())
    np.savez_compressed(OUT/'model.npz',**fit(x,y,ids))
    save(HERE/'training.json',dict(protocol=PIN,extractor=sha(HERE/'envelope.py'),implementation=sha(HERE/'train.py'),
           donors=sources,source_excluded=stats,model=sha(OUT/'model.npz')))


if __name__=='__main__':
    main()
