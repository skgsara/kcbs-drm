"""Estimate LPC resonances at detected nuclei and freeze complete held voice and radio features."""
from hashlib import sha256
from io import BytesIO
from math import gcd
from pathlib import Path
import re
import sys
import tarfile
from zipfile import ZipFile

import numpy as np
from scipy.signal import resample_poly
from scipy.stats import rankdata
import soundfile as sf

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent))
import detect as d
from read_continuous import DRM

PIN='19088d0aea3ea77e6400d94fa5890ccbb6e2d4e29e96fb5ad106741a70a45d5b'
ZIP='2ef8f19ee60c0710d97c36c0ee616c265097f670c495d36afccc26b6412eb4d4'
HELD=('s03','s08','s13','s18','s23','s28','s33','s38')
ORDERS=(8,10,12,14)
AXES={'open':({'aa'},{'ii','uu','xx'},0),'front':({'ii','ee'},{'oo','uu'},1)}
WORK=d.WORK/'formants'


def poles(corr,order):
    groups=[];dist=np.abs(np.subtract.outer(np.arange(order),np.arange(order)))
    for a in range(0,len(corr),256):
        ac=corr[a:a+256];norm=ac[:,0].copy();valid=norm>1e-18
        ac=ac/np.maximum(norm,1e-18)[:,None];matrix=ac[:,dist]+1e-6*np.eye(order)
        coeff=np.linalg.solve(matrix,ac[:,1:order+1,None])[:,:,0]
        mat=np.broadcast_to(np.diag(np.ones(order-1),-1),(len(ac),order,order)).copy();mat[:,0,:]=coeff
        roots=np.linalg.eigvals(mat);freq=np.angle(roots)*8000/(2*np.pi)
        bw=-8000/np.pi*np.log(np.maximum(abs(roots),1e-12))
        keep=(freq>200)&(freq<3450)&(bw>=0)&(bw<650)&valid[:,None]
        f1=np.min(np.where(keep&(freq>=220)&(freq<=1100),freq,np.inf),axis=1)
        f2=np.min(np.where(keep&(freq>=780)&(freq>f1[:,None]+150)&(freq<=3300),freq,np.inf),axis=1)
        group=np.column_stack([f1,f2]);group[~np.isfinite(f2)]=np.nan;groups.append(group)
    return np.concatenate(groups) if groups else np.empty((0,2))


def extract(x,rate,orders):
    times=d.events(d.envelope(x,rate),(7,1.5,-30))['nucleus']
    common=gcd(rate,8000);wave=resample_poly(x,8000//common,rate//common)
    pre=wave.copy();pre[1:]-=.97*wave[:-1];centers=np.rint(times*8000).astype(int)
    pos=centers[:,None,None]+np.array([-120,0,120])[None,:,None]+np.arange(-160,160)[None,None,:]
    samples=np.where((pos>=0)&(pos<len(wave)),pre[np.clip(pos,0,len(wave)-1)],0)*np.hamming(320)
    power=abs(np.fft.rfft(samples.reshape(-1,320),1024,axis=1))**2
    ac=np.fft.irfft(power,1024,axis=1)
    rows={'time':times}
    for order in orders:
        f=poles(ac,order).reshape(-1,3,2); enough=np.sum(np.isfinite(f[:,:,0]),axis=1)>=2
        center=np.full((len(f),2),np.nan);center[enough]=np.nanmedian(f[enough],axis=1)
        rank=np.full_like(center,np.nan)
        if np.any(enough):rank[enough]=(rankdata(center[enough],axis=0)-.5)/int(enough.sum())
        rows['hz'+str(order)]=center;rows['rank'+str(order)]=rank
    return rows


def annotated(archive,stem):
    blob=archive.read(stem+'.TextGrid')
    tier,=[t for t in re.split(r'item \[\d+\]:',blob.decode('utf-16')) if 'name = "phoneme"' in t]
    data=re.findall(r'intervals \[\d+\]:\s*xmin = ([\d.]+)\s*xmax = ([\d.]+)\s*text = "([^"]*)"',tier)
    if len(data)!=int(re.search(r'intervals: size = (\d+)',tier)[1]):raise ValueError('Truncated phone tier')
    return [(float(a),float(b),v) for a,b,v in data if v in d.VOWELS and 0<=float(a)<float(b)<=240],sha256(blob).hexdigest()


def vowels(sources):
    with tarfile.open(d.raw.checked(d.CORPUS/'label.tgz',d.LABELS)) as tar, ZipFile(BytesIO(tar.extractfile('label-TextGrid.zip').read())) as archive:
        return {k:annotated(archive,stem) for k,stem in sources.items()}


def assigned(times,labels):
    idx=[];names=[];at=0
    for start,stop,name in labels:
        mid=(start+stop)/2; lo=max(start,mid-.060); hi=min(stop,mid+.060)
        at=max(at,int(np.searchsorted(times,lo)))
        if at<len(times) and times[at]<=hi:
            idx.append(at);names.append(name);at+=1
    return np.array(idx,dtype=int),np.array(names)


def classified(data,target,axis,order,threshold):
    yes,no,column=AXES[axis];ix,tags=target
    feature=data['rank'+str(order)][ix,column];eligible=np.isin(tags,list(yes|no));valid=eligible&np.isfinite(feature)
    return np.isin(tags[valid],list(yes)),feature[valid]>=threshold,int(eligible.sum())


def measures(ref,pred):
    n0=int((~ref).sum());n1=int(ref.sum());h0=int((~ref & ~pred).sum());h1=int((ref & pred).sum())
    return dict(low=n0,high=n1,low_hits=h0,high_hits=h1,balanced=.5*(h0/n0+h1/n1) if n0 and n1 else None)


def save_npz(p,outputs):
    np.savez_compressed(p,**{k+'_'+field:values for k,rec in outputs.items() for field,values in rec.items()})


def main():
    d.raw.checked(HERE/'protocol.md',PIN);WORK.mkdir(parents=True,exist_ok=True)
    origin=d.strong.read(d.PROVENANCE)['provenance'];dev={};gold=vowels({s:origin[s]['recording'] for s in d.DEV});targets={}
    for s in d.DEV:
        src=origin[s];samples=np.fromfile(d.raw.checked(d.CORPUS/'prepared'/s/'input.pcm',src['files']['input.pcm']),'<i2')
        if gold[s][1]!=src['label_sha256']:raise ValueError('Different development annotations')
        dev[s]=extract(samples.astype(float)/32768,32000,ORDERS);targets[s]=assigned(dev[s]['time'],gold[s][0])
    fitted={};trials={}
    for axis in AXES:
        candidates=[]
        for order in ORDERS:
            for threshold in (.25,.35,.45,.55,.65,.75):
                scores={s:measures(*classified(dev[s],targets[s],axis,order,threshold)[:2])['balanced'] for s in d.DEV}
                candidates.append(dict(order=order,threshold=threshold,mean=float(np.mean(list(scores.values()))),speakers=scores))
        fitted[axis]=max(candidates,key=lambda row:row['mean']);trials[axis]=candidates
    d.strong.save(WORK/'fit.json',dict(protocol=PIN,code=d.raw.digest(Path(__file__)),selected=fitted,trials=trials))
    orders=sorted({r['order'] for r in fitted.values()});out={};inputs={};stems={}
    with ZipFile(d.raw.checked(d.CORPUS/'sound-flac.zip',ZIP)) as archive:
        for s in HELD:
            name,=[n for n in archive.namelist() if re.fullmatch(s+r'[fm]\d{2}[fm]1\.flac',n)]
            src=archive.read(name);inputs[s]=sha256(src).hexdigest();stems[s]=Path(name).stem
            with sf.SoundFile(BytesIO(src)) as f:
                if f.samplerate!=22050 or f.channels!=1 or len(f)<240*22050:raise ValueError(name)
                out[s]=extract(f.read(240*22050,dtype='float64'),22050,orders)
    path=d.raw.FIELD/'broadcast-prosody';mix=d.strong.read(d.raw.checked(path/'mix-seal.json','a7b11fa96d37e66ae49b1f429d2367e805752226fe75841517ff05c40cd53a8c'))['files']['nov28']['arms']
    files={'untreated':(DRM,d.strong.SOURCE),**{k:(path/f'nov28-selected-{k}.wav',v['sha256']) for k,v in mix.items()}}
    for k,(p,pin) in files.items():out[k]=extract(d.strong.waveform(p,pin),32000,orders);inputs[k]=pin
    save_npz(WORK/'forecasts.npz',out)
    d.strong.save(WORK/'seal.json',dict(protocol=PIN,code=d.raw.digest(Path(__file__)),fit=d.raw.digest(WORK/'fit.json'),
                     forecasts=d.raw.digest(WORK/'forecasts.npz'),signed_sources=inputs,recordings=stems))


if __name__=='__main__':main()
