"""Fit matched small/large receiver models with a frozen clean acoustic posterior probe."""
import argparse
from pathlib import Path
import time

import numpy as np
from pystoi import stoi
from scipy.io import wavfile
from threadpoolctl import threadpool_limits

import network as net
from network import h

BOUNDARY='3179d4cdb98bacae5e8a9509b585098468558c17e9b9a9c5c1ff728088fc7370'
STEPS=1200
OFFSETS=net.PROBE_OFFSETS


def block(speaker, part, teacher_name, fit_prefix=None):
    folder=net.WORK/'features'/speaker/part if fit_prefix is None else net.WORK/'boundary'/speaker/fit_prefix
    meta=h.read(folder/'features.json')
    if fit_prefix is not None and (meta['boundary_protocol_sha256']!=BOUNDARY or meta['fit_words']!=(3000 if fit_prefix=='small' else 10500)):
        raise ValueError('Incorrectly isolated fitting prefix')
    src=net.WORK/'donors'/speaker/part
    origin=h.read(h.check(src/'manifest.json',meta['donor_manifest_sha256']))
    teacher=net.WORK/'teacher'/speaker/(teacher_name+'.json')
    target_meta=h.read(teacher)
    if (target_meta['stock_file_sha256']!=meta['donor_stock_sha256']
            or target_meta['model_sha256']!='28c6af1c7c51e304d8fbc1bab4dce7adf9d979150741a4fc12f812ae2445fea0'
            or target_meta['part']!=teacher_name or target_meta['speaker']!=speaker
            or origin['protocol_sha256']!=net.DONOR_PROTOCOL or meta['protocol_sha256']!=net.PROTOCOL):
        raise ValueError('Mismatched donor/teacher pairing')
    arrays={k:np.load(h.check(folder/(k+'.npy'),v),mmap_mode='r') for k,v in meta['files'].items()}
    with np.load(h.check(h.ROOT/target_meta['posterior_path'],target_meta['posterior_file_sha256'])) as z:
        post,activity=z['posterior'],z['activity']
    if teacher_name=='part-1':
        if target_meta['reset_seconds']!=[0,210] or len(post)!=11999:
            raise ValueError('Wrong teacher fitting/calibration boundary')
        p0,c0=net.teacher_values(post[:10499],activity[:10499])
        if fit_prefix is not None:
            arrays['post'],arrays['confidence']=p0,c0
        else:
            p1,c1=net.teacher_values(post[10500:],activity[10500:])
            arrays['post'],arrays['confidence']=np.vstack((p0,p1)),np.r_[c0,c1]
    else:
        arrays['post'],arrays['confidence']=net.teacher_values(post,activity)
    arrays['source']=src/origin['files']['released']['name']
    arrays['stock']=src/origin['files']['stock']['name']
    arrays['pins']=dict(features=h.digest(folder/'features.json'),teacher=h.digest(teacher))
    return arrays


def stats(data,floor):
    total=np.zeros(data.shape[1])
    square=np.zeros_like(total)
    for start in range(0,len(data),4096):
        batch=data[start:start+4096].astype(float)
        total+=batch.sum(axis=0)
        square+=np.einsum('ij,ij->j',batch,batch)
    mean=total/len(data)
    return mean.astype('f4'),np.maximum(np.sqrt(np.maximum(square/len(data)-mean**2,0)),floor).astype('f4')


def training_bank(size):
    select=('part-0','part-1') if size=='large' else ('part-0',)
    saved={k:[] for k in ('x','base','target','post','confidence')}
    centers=[]; starts=[]; shift=[]; pins={}
    offset=0
    for speaker in net.NAMES:
        for part in select:
            teacher_name=part if size=='large' else 'small'
            b=block(speaker,part,teacher_name, size if (size=='small' or part=='part-1') else None)
            stop=(12000 if part=='part-0' else 10500) if size=='large' else 3000
            sl=slice(10,stop-10)
            length=stop-20
            for k,arrays in saved.items():
                arrays.append(b[k][sl])
            pins[speaker+'/'+part]=b['pins']
            centers.append(np.arange(offset+4,offset+length-4))
            starts.append(np.arange(offset+4,offset+length-32-4+1))
            shift.append(offset+(np.arange(length)-100)%length)
            offset+=length
    arrays={k:np.concatenate(v) for k,v in saved.items()}
    del saved
    mean,sd=stats(arrays['x'],.1)
    cm,cs=stats(arrays['target'],.3)
    arrays['x']-=mean;arrays['x']/=sd;np.clip(arrays['x'],-5,5,out=arrays['x'])
    for k in ('base','target'):
        arrays[k]-=cm; arrays[k]/=cs
    arrays.update(centers=np.concatenate(centers),starts=np.concatenate(starts),shift=np.concatenate(shift))
    return arrays,dict(xmean=mean,xsd=sd,tmean=cm,tsd=cs),pins


def probe_fit(bank):
    p=net.initial(120,68,2026120332,False)
    optimizer=net.Adam(p,.002)
    rng=np.random.default_rng(2026120333)
    history=[]
    seen=np.zeros(len(bank['x']),dtype=bool)
    for step in range(STEPS):
        rows=rng.choice(bank['centers'],256)
        seen[rows]=True
        z=bank['target'][rows[:,None]+OFFSETS].reshape(-1,120)
        loss,g=net.probe_step(np.clip(z,-5,5),bank['post'][rows],bank['confidence'][rows],p)
        optimizer.update(g)
        history.append(loss)
    prior=np.average(bank['post'],axis=0,weights=bank['confidence']).astype('f4')
    return p,prior,history,int(seen.sum())


def receiver_fit(arm,bank,probe):
    model=net.initial(bank['x'].shape[1],23,2026120334,True)
    optimizer=net.Adam(model,.0015)
    rng=np.random.default_rng(2026120335)
    history=[]
    seen=np.zeros(len(bank['x']),dtype=bool)
    for step in range(STEPS):
        starts=rng.choice(bank['starts'],8)
        idx=starts[:,None]+np.arange(-4,36)
        centers=idx[:,4:-4]
        seen[centers]=True
        labels=bank['shift'][centers] if arm=='shifted' else centers
        loss,g=net.receiver_step(bank['x'][idx],bank['base'][idx],bank['target'][centers],
                    bank['post'][labels],bank['confidence'][labels],model,probe,0. if arm=='acoustic' else .35)
        optimizer.update(g)
        history.append(loss)
    return model,history,int(seen.sum())


def calibration(norm,probe,prior,models):
    doses={a:{} for a in models}
    probe_kl={}
    for i,name in enumerate(net.NAMES):
        b=block(name,'part-1','part-1')
        _,pcm=wavfile.read(b['source'],mmap=True)
        stock=np.memmap(b['stock'], '<i2', mode='r')
        lo,hi=212*50,238*50
        ids=np.arange(lo,hi)
        features=(b['target'][ids[:,None]+OFFSETS]-norm['tmean'])/norm['tsd']
        _,logits=net.feed(np.clip(features.reshape(-1,120),-5,5),probe)
        p=b['post'][ids]; conf=b['confidence'][ids]
        marginal=np.broadcast_to(np.log(np.maximum(prior,1e-20)),logits.shape)
        probe_kl[name]=dict(probe=net.soft_loss(logits,p,conf)[0],marginal=net.soft_loss(marginal,p,conf)[0])
        guard=slice(lo-5,hi+5)
        target=stock[lo*h.WORD:hi*h.WORD].astype(float)
        for a,m in models.items():
            corr=net.fit_correction(b['x'][guard],norm,m)
            values=[]
            for dose in h.DOSES:
                x,_=h.synthesize(pcm[guard.start*h.WORD:guard.stop*h.WORD],corr,dose)
                np.random.seed(2026120336+i)
                values.append(float(stoi(target,x[5*h.WORD:-5*h.WORD].astype(float),32000,extended=True)))
            doses[a][name]=values
    means={k:np.mean(list(v.values()),axis=0).tolist() for k,v in doses.items()}
    return {k:h.DOSES[int(np.argmax(v))] for k,v in means.items()},means,doses,probe_kl


def fit(size,out):
    start=time.monotonic()
    h.check(net.HERE/'protocol.md',net.PROTOCOL)
    h.check(net.HERE/'fit-boundary.md',BOUNDARY)
    check=net.gradient_check()
    bank,norm,pins=training_bank(size)
    probe,prior,probe_losses,probe_unique=probe_fit(bank)
    print('Fitted',size,'clean phonetic probe',flush=True)
    models={};losses={};unique={}
    arms=('acoustic','candidate','shifted') if size=='large' else ('small',)
    for a in arms:
        models[a],history,unique[a]=receiver_fit(a,bank,probe)
        losses[a]=[float(np.mean(history[k:k+100])) for k in range(0,STEPS,100)]
        print('Fitted',a,flush=True)
    words=len(bank['x'])
    del bank
    choice,avg,cal,quality=calibration(norm,probe,prior,models)
    out.mkdir(parents=True,exist_ok=False)
    with (out/'probe.npz').open('xb') as f:
        np.savez_compressed(f,**probe,prior=prior,tmean=norm['tmean'],tsd=norm['tsd'])
    for a,m in models.items():
        with (out/(a+'.npz')).open('xb') as f:
            np.savez_compressed(f,**m,**norm,dose=np.array(choice[a]))
    h.write(out/'fit.json',dict(protocol_sha256=net.PROTOCOL,source_sha256=h.digest(Path(__file__)),
            network_sha256=h.digest(Path(net.__file__)),boundary_protocol_sha256=BOUNDARY,size=size,donor_names=net.NAMES,source_pins=pins,
            distinct_fitting_words=words,steps_per_model=STEPS,center_word_exposure=STEPS*8*32,
            unique_probe_sampled_words=probe_unique,unique_receiver_sampled_centers=unique,
            gradient_directional_errors=check,probe_sha256=h.digest(out/'probe.npz'),
            probe_mean_kl_by_100_steps=[float(np.mean(probe_losses[k:k+100])) for k in range(0,STEPS,100)],
            probe_validation_kl=quality,receiver_loss_by_100_steps=losses,
            weights_sha256={a:h.digest(out/(a+'.npz')) for a in arms},doses=h.DOSES,
            selected_doses=choice,mean_calibration_estoi=avg,donor_calibration_estoi=cal))
    print('Completed',size,'in',round(time.monotonic()-start,1),'seconds',flush=True)


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('size',choices=('large','small'))
    p.add_argument('--out',type=Path);a=p.parse_args()
    with threadpool_limits(limits=1):fit(a.size,a.out or net.WORK/('fit-'+a.size))
