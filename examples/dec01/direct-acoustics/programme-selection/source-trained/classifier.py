"""Source-balanced programme probabilities from directly received codec controls."""
from pathlib import Path
import sys

import numpy as np
from scipy.special import expit

HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[4]
sys.path.insert(0,str(ROOT/'scripts'))
from evs_direct_acoustics import scaled_innovation_energy
from evs_direct_gains import joint_gains
from evs_direct_gsc_envelope import gsc_envelope
from evs_direct_subframe_pitch import subframe_pitch
from evs_direct_tbe import superhighband_gains,superhighband_first_lsf
from evs_direct_tcx import tcx_envelope_fields
from evs_generic_pitch import generic_pitch_pairs
from evs_voiced_pitch_bounds import voiced_pitch_bounds

VISIBLE=np.arange(33)%3!=1
PROTOCOL='a559e4fc57b5dd8ca8d929f9effb894e135825550a516cc6c7d7aad76c8791a8'
TYPES=('innovation_energy_db','pitch_gain','innovation_correction','exact_pitch_fraction','exact_log2_hz',
       'generic_log2_hz_mid','generic_log2_hz_width','voiced_log2_hz_mid','voiced_log2_hz_width',
       'voiced_abs_lag_change','tbe_log10_gain','tbe_sd_log10_subgain','tbe_first_lsf',
       *(f'gsc_{kind}_{g}' for kind in ('relative','absolute') for g in range(4)),
       'tcx_gain_mid','tcx_gain_width','tcx_noise_mid','tcx_noise_width','tcx_ltp_enabled')
CATEGORICAL=tuple(f'family_{i}' for i in range(32))+('hq','tcx20','same_family_lag1','same_family_lag5','same_family_lag15')
NAMES=tuple(f'r{r}_{k}' for r in (10,40) for k in (*CATEGORICAL,*(f'{k}_{stat}' for stat in ('available','mean','sd','change') for k in TYPES)))


def ratio(numerator,denominator,fill=0.):
    return np.divide(numerator,denominator,out=np.full(numerator.shape,fill,dtype=float),where=denominator>0)


def average(x):
    present=np.isfinite(x)
    return ratio(np.where(present,x,0.).sum(axis=1),present.sum(axis=1),np.nan)


def frames(words):
    words=np.asarray(words)
    if words.dtype!=np.uint8 or words.ndim!=2 or words.shape[1]!=33:
        raise ValueError('expected uint8 N by 33 direct words')
    words=np.where(VISIBLE,words,np.uint8(0))
    known=np.broadcast_to(VISIBLE,words.shape)
    mode=words[:,0]
    family=mode>>3
    indicator=[np.eye(32,dtype=float)[family],((mode>=0xf8)&(mode<0xfc))[:,None],(mode>=0xfc)[:,None]]
    for lag in (1,5,15):
        equal=np.full(len(words),np.nan)
        equal[lag:]=family[lag:]==family[:-lag]
        indicator.append(equal[:,None])
    _,energy=scaled_innovation_energy(words,known)
    _,pitch_gain,correction=joint_gains(words,known)
    _,_,hz=subframe_pitch(words,known)
    gen=generic_pitch_pairs(words,known)[:,:,0]
    lo,hi,change=voiced_pitch_bounds(words,known)
    _,_,sub,frame=superhighband_gains(words,known)
    _,lsf=superhighband_first_lsf(words,known)
    with np.errstate(divide='ignore',invalid='ignore'):
        exact=np.log2(hz)
        gen_hz=np.log2(12800/gen)
        voiced_lo=np.log2(12800/hi[:,0])
        voiced_hi=np.log2(12800/lo[:,0])
        sub=np.log10(sub)
        tbe=np.log10(frame)
    sub_mean=average(sub)
    acoustic=[energy,average(pitch_gain),average(correction),np.isfinite(hz).mean(axis=1),average(exact),
              .5*(gen_hz[:,0]+gen_hz[:,1]),np.abs(gen_hz[:,1]-gen_hz[:,0]),
              .5*(voiced_lo+voiced_hi),voiced_hi-voiced_lo,average(np.abs(change)),tbe,
              np.sqrt(average((sub-sub_mean[:,None])**2)),lsf]
    for gains in gsc_envelope(words,known):
        acoustic.extend(average(gains[:,j:j+4]) for j in range(0,16,4))
    tcx=np.full((len(words),5),np.nan)
    for i in np.flatnonzero(mode>=0xfc):
        f=tcx_envelope_fields(words[i],VISIBLE)
        for offset,stem in ((0,'gain_index'),(2,'noise_index')):
            low,high=f[stem+'_low'],f[stem+'_high']
            tcx[i,offset:offset+2]=[(low+high)/2,high-low]
        tcx[i,4]=f.get('ltp_enabled',np.nan)
    numeric=np.column_stack((*acoustic,tcx))
    if numeric.shape!=(len(words),len(TYPES)):
        raise ValueError('unexpected acoustic field count')
    return np.concatenate(indicator,axis=1),numeric


def window_sum(x,start,stop):
    sums=np.vstack((np.zeros((1,x.shape[1])),np.cumsum(x,dtype=float,axis=0)))
    return sums[stop]-sums[start]


def features(words):
    n=len(words)
    if n==0:
        return np.empty((0,len(NAMES)),dtype=float)
    categories,acoustic=frames(words)
    index=np.arange(n)
    present=np.isfinite(acoustic)
    values=np.where(present,acoustic,0.)
    category_known=np.isfinite(categories)
    category_values=np.where(category_known,categories,0.)
    change_ok=present[1:]&present[:-1]
    change=np.where(change_ok,np.abs(np.diff(values,axis=0)),0.)
    output=[]
    for r in (10,40):
        first=np.maximum(0,index-r)
        stop=np.minimum(n,index+r+1)
        available=window_sum(present,first,stop)
        mean=ratio(window_sum(values,first,stop),available)
        sd=np.sqrt(np.maximum(0,ratio(window_sum(values**2,first,stop),available)-mean**2))
        average_change=ratio(window_sum(change,first,stop-1),window_sum(change_ok,first,stop-1))
        output.extend((ratio(window_sum(category_values,first,stop),window_sum(category_known,first,stop)),
                       available/(stop-first)[:,None],mean,sd,average_change))
    result=np.concatenate(output,axis=1)
    if result.shape!=(n,len(NAMES)) or not np.isfinite(result).all():
        raise ValueError('non-finite direct source features')
    return result


def load_model(path,exclude=None):
    label='global' if exclude is None else exclude
    with np.load(path,allow_pickle=False) as z:
        names=z['models'].tolist()
        if label not in names or tuple(z['feature_names'])!=NAMES or str(z['protocol'])!=PROTOCOL:
            raise ValueError('unregistered selector model or exclusion')
        i=names.index(label)
        return dict(mean=z['mean'][i],scale=z['scale'][i],beta=z['beta'][i],intercept=float(z['intercept'][i]))


def probability(x,model):
    z=np.clip((x-model['mean'])/model['scale'],-6,6)
    return expit(z@model['beta']+model['intercept'])


def predict(words,model):
    return probability(features(words),model)


def mix(words,speech,music,model):
    p=predict(words,model)
    n=len(p)
    speech,music=np.asarray(speech),np.asarray(music)
    if (speech.dtype!=np.int16 or music.dtype!=np.int16 or speech.shape!=music.shape
            or speech.shape not in ((n,640),(n*640,))):
        raise ValueError('expected two equally sized signed PCM16 specialist streams on a 640-sample clock')
    if not n:
        return speech.copy(),p
    centers=np.convolve(np.pad(p>=.5,(2,2),mode='edge'),np.array([1,2,3,2,1])/9.,mode='valid')
    centers[np.isclose(centers,1.,rtol=0.,atol=1e-15)]=1.
    ticks=(np.arange(n)+.5)*640
    a,b=speech.ravel(),music.ravel()
    output=np.empty_like(a)
    for start in range(0,len(a),512*640):
        stop=min(start+512*640,len(a))
        w=np.interp(np.arange(start,stop)+.5,ticks,centers)
        output[start:stop]=np.clip(np.rint((1-w)*a[start:stop]+w*b[start:stop]),-32768,32767).astype('<i2')
    return output.reshape(speech.shape),centers
