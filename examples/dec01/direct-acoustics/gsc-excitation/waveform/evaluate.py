"""Donor-only waveform approximation of naturally occurring noisy AUDIO passages."""
import argparse
from dataclasses import dataclass
from hashlib import sha256
import importlib.util
import json
from pathlib import Path
import subprocess
import sys

import numpy as np
from pystoi import stoi
from scipy import sparse
from scipy.signal.windows import hann
from sklearn.linear_model import Ridge

HERE = Path(__file__).resolve().parent
AC = HERE.parents[1]
ROOT = AC.parents[2]
sys.path.insert(0,str(ROOT/'scripts'))
from evs_direct_acoustics import ENERGY_DB_4BIT
from evs_direct_gsc_envelope import gsc_envelope
from evs_gsc_excitation import gsc_excitation
from render import synthesize, voiced_carrier

spec = importlib.util.spec_from_file_location('registered_speech_bands',AC/'synthesis/score.py')
prior = importlib.util.module_from_spec(spec)
sys.modules[spec.name] = prior
spec.loader.exec_module(prior)
BASE = ROOT/'work/dec01-iq'
VISIBLE = np.arange(33)%3 != 1
ARMS = ('baseline','ordered','shuffled','clean_bands','clean_pcm')
PROTOCOL = '24d8c7bbf699c81e22921f4e077f15b5e9bda3f7638430f7b8490b1276a5e8f1'


def digest(path):
    return sha256(path.read_bytes()).hexdigest()


def direct(path):
    raw = np.fromfile(path,'<u2').reshape(-1,266)
    assert np.all(raw[:,0] == 0x6b21) and np.all(raw[:,1] == 264)
    words = np.zeros((len(raw),33),np.uint8)
    words[:,VISIBLE] = np.packbits(raw[:,2:][:,np.repeat(VISIBLE,8)]==0x81,axis=1)
    return words


def mask(words):
    return np.broadcast_to(VISIBLE,words.shape)


def targets(pcm, centers):
    padded = np.pad(pcm,(prior.HOP//2,prior.HOP//2))
    frame = np.lib.stride_tricks.sliding_window_view(padded,prior.WIDTH)[centers*prior.HOP]
    p = abs(np.fft.rfft(frame*prior.WINDOW))**2
    return np.stack([np.log(np.maximum(np.sqrt(p[:,prior.BAND_ID==i].mean(axis=1)),1))
                     for i in range(prior.BANDS)],axis=1).astype(np.float32)


def baseline():
    references = json.loads((AC/'issue4-acelp/result.json').read_text())['sources']
    train, labels = [], []
    for r in references:
        if not r['name'].startswith('librivox-en-'):
            continue
        base = BASE/'issue4-acelp/run1'/r['name']
        assert digest(base/'speech.192')==r['stream_sha256'] and digest(base/'clean.pcm')==r['clean_sha256']
        w = direct(base/'speech.192')
        train.append(prior.acoustic_features(w,mask(w)))
        labels.append(prior.spectral_labels(np.fromfile(base/'clean.pcm','<i2')))
    x = sparse.vstack(train,format='csr'); y = np.concatenate(labels)
    keep = np.bincount(x.indices,minlength=x.shape[1])>0
    model = Ridge(alpha=50.,solver='lsqr',tol=1e-5,max_iter=500).fit(x[:,keep],y)
    return model,keep,y.min(axis=0),y.max(axis=0)


def captures(tmp, cohorts=None):
    if cohorts is None:
        cohorts = {'a1','ravdess','fleurs','seoul','music'}
    decoder = ROOT/'work/evs_gcc_independent/EVS_dec'
    a1 = BASE/'issue4-acelp/run1'
    r = next(s for s in json.loads((AC/'issue4-acelp/result.json').read_text())['sources'] if '-ko-' in s['name'])
    folder = a1/r['name']
    assert digest(folder/'speech.192')==r['stream_sha256'] and digest(folder/'clean.pcm')==r['clean_sha256']
    if 'a1' in cohorts:
        yield 'a1',r['name'],'hyun-reader',direct(folder/'speech.192'),np.fromfile(folder/'clean.pcm','<i2')
    extras = AC/'speech-generalization'
    for cohort, loc, pinned in [('ravdess','extra','training-manifest.json'),
                                 ('fleurs','fleurs/training','korean-training-manifest.json')]:
        if cohort not in cohorts:
            continue
        manifest = BASE/'speech-generalization'/loc/'manifest.json'
        assert digest(manifest)==digest(extras/pinned)
        for row in json.loads(manifest.read_text())['sources']:
            path = manifest.parent/row['npz']; assert digest(path)==row['sha256']
            with np.load(path,allow_pickle=False) as z:
                yield cohort,row['id'],row.get('speaker'),z['direct_octets'],z['pcm']
    for speaker in ('s01','s02','s06','s07','s11','s12','s16','s17','s21','s22','s26','s27','s31','s32','s36','s37'):
        if 'seoul' not in cohorts:
            continue
        folder = BASE/'seoul-speech/prepared'/speaker
        path = folder/'speech.192'
        assert digest(path)==json.loads((folder/'manifest.json').read_text())['files']['speech.192']
        pcm = tmp/'stock.pcm'
        subprocess.run([decoder,'-q','32',path,pcm],check=True,capture_output=True)
        yield 'seoul',speaker,speaker,direct(path),np.fromfile(pcm,'<i2')
    for name in ('librosa-brahms','librosa-fishin','librosa-vibeace'):
        if 'music' not in cohorts:
            continue
        path = BASE/'observed-acoustics/gsc'/(name+'.192')
        assert digest(path)==json.loads((BASE/'a1-baseline'/(name+'.json')).read_text())['encoder_stream_sha256']
        pcm = tmp/'stock.pcm'
        subprocess.run([decoder,'-q','32',path,pcm],check=True,capture_output=True)
        yield 'music',name,None,direct(path),np.fromfile(pcm,'<i2')


@dataclass
class Clip:
    cohort: str
    name: str
    speaker: str|None
    rows: np.ndarray
    mode: np.ndarray
    features: np.ndarray
    lags: np.ndarray
    gains: np.ndarray
    corrections: np.ndarray
    positions: np.ndarray
    signs: np.ndarray
    edges: np.ndarray
    base: np.ndarray
    labels: np.ndarray
    runs: list


def collect(cohort,name,speaker,w,pcm,base):
    assert w.dtype==np.uint8 and not w[:,~VISIBLE].any() and (pcm is None or len(pcm)==len(w)*640)
    m=mask(w)
    f=gsc_excitation(w,m)
    rows=f['source_row']
    if not len(rows): return None
    rel=gsc_envelope(w[rows],mask(w[rows]))[0][:,:8]
    use=(np.isfinite(rel).all(axis=1)&np.isfinite(f['lag_bounds']).all(axis=(1,2))
         &np.isfinite(f['pitch_gains']).all(axis=1)&(f['pulse_signs']!=0).all(axis=1))
    r=rows[use]
    if not len(r):return None
    lag,pg,corr,pos,sign=(f[k][use] for k in ('lag_bounds','pitch_gains','innovation_factors','pulse_positions','pulse_signs'))
    roots=np.sqrt(lag[:,:,0]*lag[:,:,1])
    edge=1175+400*((w[r,5].astype(int)>>3)&15)
    energy=ENERGY_DB_4BIT[((w[r,5]&7)<<1)|(w[r,6]>>7)]
    x=np.column_stack((rel[use],energy,edge,np.log(roots),np.log(lag[:,:,1]/lag[:,:,0]),pg,
                       np.log(corr),pos/63,sign))
    model,keep,low,high=base
    estimated=np.clip(model.predict(prior.acoustic_features(w,m)[r][:,keep]),low,high)
    true=targets(pcm,r) if pcm is not None else None
    pieces=np.split(np.arange(len(r)),np.flatnonzero(np.diff(r)>1)+1)
    runs=[(s,pcm[r[s[0]]*640:(r[s[-1]]+1)*640].copy()) for s in pieces if len(s)>=10 and pcm is not None]
    return Clip(cohort,name,speaker,r,w[r,0],x,lag,pg,corr,pos,sign,edge,estimated,true,runs)


def context(clip,order):
    x=clip.features[order]
    idx=np.arange(len(x))
    left=idx.copy();right=idx.copy()
    linked=np.diff(clip.rows)==1
    left[1:]-=linked;right[:-1]+=linked
    return np.column_stack((x[left],x,x[right]))


def train(clips,excluded):
    xs=[];ys=[];weights=[]
    donors=sorted({'seoul','ravdess','fleurs'}-{excluded})
    for cohort in donors:
        records=[s for s in clips if s.cohort==cohort]
        n=sum(len(s.rows) for s in records)
        for s in records:
            xs.append(context(s,np.arange(len(s.rows))))
            ys.append(s.labels-s.base)
            weights.extend([1/n]*len(s.rows))
    x=np.concatenate(xs);y=np.concatenate(ys);w=np.array(weights)
    w*=len(w)/w.sum()
    mu=np.average(x,axis=0,weights=w)
    sd=np.sqrt(np.average((x-mu)**2,axis=0,weights=w));sd[sd<1e-8]=1
    model=Ridge(alpha=100.,solver='cholesky').fit((x-mu)/sd,y,sample_weight=w)
    return mu,sd,model,donors


def shuffle(clip):
    key=int.from_bytes(sha256(clip.name.encode()).digest()[:4],'big')
    rng=np.random.default_rng([20261205,key]);order=np.arange(len(clip.rows));single=0
    for mode in np.unique(clip.mode):
        group=np.flatnonzero(clip.mode==mode)
        if len(group)==1:single+=1
        group=rng.permutation(group)
        order[group]=np.roll(group,1)
    return order,single


def band_prediction(clip,order,model,bounds):
    mu,sd,ridge,_=model
    residual=ridge.predict((context(clip,order)-mu)/sd)
    bands=clip.base.copy()
    use=700*(10**(prior.CENTERS/2595)-1)<=6400
    bands[:,use]+=residual[:,use]
    return np.clip(bands,*bounds)


def differences(clean,wave):
    window=hann(640,sym=False)
    keep=(np.fft.rfftfreq(640,1/32000)>=250)&(np.fft.rfftfreq(640,1/32000)<=2800)
    def spectrum(x):
        frame=x.reshape(-1,640)[1:-1].astype(np.float64)/32768
        amp=np.abs(np.fft.rfft(frame*window))/window.sum()*2
        level=20*np.log10(np.maximum(np.sqrt((frame**2).mean(axis=1)),1e-5))
        return 20*np.log10(np.maximum(amp[:,keep],1e-5)),level
    ref,ref_db=spectrum(clean);est,est_db=spectrum(wave)
    return np.sqrt(np.mean((ref-est)**2,axis=1)),ref_db,est_db


def evaluate(clip,reg,bounds,buckets,estoi):
    identity=np.arange(len(clip.rows));perm,singletons=shuffle(clip)
    ordered=band_prediction(clip,identity,reg,bounds);shuffled=band_prediction(clip,perm,reg,bounds)
    for idx,ref in clip.runs:
        seed=int.from_bytes(sha256(f'{clip.name}:{clip.rows[idx[0]]}'.encode()).digest()[:4],'big')
        def excitation(order):
            return voiced_carrier(clip.lags[order],clip.gains[order],clip.corrections[order],clip.positions[order],clip.signs[order],seed)
        carrier=excitation(idx)
        mapped=perm[idx]
        rendered={'baseline':synthesize(clip.base[idx],None,None,seed,prior),
                  'ordered':synthesize(ordered[idx],carrier,clip.edges[idx],seed,prior),
                  'shuffled':synthesize(shuffled[idx],excitation(mapped),clip.edges[mapped],seed,prior),
                  'clean_bands':synthesize(clip.labels[idx],carrier,clip.edges[idx],seed,prior),
                  'clean_pcm':ref}
        scores={}
        for arm,wave in rendered.items():
            buckets[arm].append(differences(ref,wave))
            if len(idx)>=50:
                scores[arm]=float(stoi(ref.astype(float),wave.astype(float),32000,extended=True))
        if scores:
            estoi.append(dict(name=clip.name,speaker=clip.speaker,start=int(clip.rows[idx[0]]),frames=len(idx),scores=scores))
    return singletons


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('output',type=Path)
    p.add_argument('--work',type=Path,default=ROOT/'work/dec02-spectrum/gsc-waveform')
    args=p.parse_args();args.work.mkdir(parents=True,exist_ok=True)
    assert digest(HERE/'protocol.md')==PROTOCOL
    base=baseline();clips=[]
    for values in captures(args.work):
        clip=collect(*values,base)
        if clip is not None:clips.append(clip)
    results={}
    for cohort in ('a1','seoul','fleurs','ravdess','music'):
        train_params=train(clips,cohort)
        records=[s for s in clips if s.cohort==cohort]
        buckets={a:[] for a in ARMS};estoi=[]
        singletons=sum(evaluate(s,train_params,base[2:],buckets,estoi) for s in records)
        by_arm={}
        for a,items in buckets.items():
            if not items:continue
            ls,ref,out=[np.concatenate(v) for v in zip(*items)]
            by_arm[a]=dict(frames=len(ls),mean_lsd_db=float(ls.mean()),
                           rms_dbfs_r=float(np.corrcoef(ref,out)[0,1]) if ref.std() and out.std() else None)
        results[cohort]=dict(donors=train_params[-1],eligible_recordings=len(records),
                eligible_frames=sum(len(s.rows) for s in records),exact_mode_shuffle_singletons=singletons,
                runs_at_least_200ms=sum(len(s.runs) for s in records),by_arm=by_arm,intact_estoi=estoi)
    speech=[results[c] for c in ('a1','seoul','fleurs','ravdess')]
    runs=[row for c in speech for row in c['intact_estoi']]
    identified={(c,row['speaker']) for c in ('a1','seoul','fleurs','ravdess')
                for row in results[c]['intact_estoi'] if row['speaker']}
    cohorts=sum(bool(c['intact_estoi']) for c in speech)
    enough=len(runs)>=5 and len(identified)>=2 and cohorts>=2
    speech_scores={a:float(np.median([r['scores'][a] for r in runs])) for a in ARMS} if runs else {}
    lsd_gate=all(c['by_arm']['ordered']['mean_lsd_db']<min(c['by_arm'][a]['mean_lsd_db'] for a in ('baseline','shuffled'))
                 for c in speech if c['intact_estoi'])
    eligible=bool(enough and speech_scores['ordered']>=.60 and speech_scores['ordered']>=.05+max(speech_scores[a] for a in ('baseline','shuffled')) and lsd_gate)
    hashes={str(path.relative_to(ROOT)):digest(path) for path in [HERE/'protocol.md',HERE/'render.py',Path(__file__).resolve(),
           AC/'synthesis/score.py',ROOT/'scripts/evs_gsc_excitation.py',ROOT/'scripts/evs_direct_gsc_envelope.py',
           AC/'speech-generalization/training-manifest.json',AC/'speech-generalization/korean-training-manifest.json',
           ROOT/'work/evs_gcc_independent/EVS_dec',AC/'issue4-acelp/result.json']}
    report=dict(cohorts=results,qualifying_speech_runs=len(runs),identified_speakers=len(identified),
                qualifying_speech_cohorts=cohorts,adequate_speech_support=enough,median_estoi=speech_scores,
                speech_transfer_gate=eligible,hashes=hashes)
    args.output.write_text(json.dumps(report,indent=2,allow_nan=False)+'\n')


if __name__=='__main__':
    main()
