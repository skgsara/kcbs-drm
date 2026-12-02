"""Test one pre-frozen AM-only reference against independent signed DRM pulse words."""
import argparse
import json
from pathlib import Path
import sys
import numpy as np
from scipy.io import wavfile
from scipy.ndimage import uniform_filter1d
from scipy.signal import butter, correlate, hilbert, lfilter, resample_poly, sosfiltfilt
from threadpoolctl import threadpool_limits

from receive_am import DELTA, HERE, IQ, PROTOCOL, TIMES, digest, dump

sys.path.insert(0,str(HERE.parent/'extended'))
from check_pcm import waveform_quality

PULSES='1528425e5b98e59b81d652807e7417a8e85a17784416746b2f9f9c5385d6fdae'
PLAYBACK='b9ea54c7423a390d7a803ee7e3aeac2f595c9630ad0aa7b7b78dc6682efb00d4'
COUNT=1999
R=6400
LAGS=np.arange(-R,R+1)
FIX=R-326
MASK=(np.abs(LAGS)<=.48*12800)&(np.abs(LAGS+326)>=.02*12800)
IMP=np.zeros(2*R+1)
IMP[0]=1
KERNEL=hilbert(IMP).imag[(FIX-np.arange(2*R+1))%(2*R+1)]
POSITIVES={(57,76),(95,114)}
NEGATIVES={(114,133),(152,171),(171,190),(190,209)}


def extract(reference):
    down=resample_poly(reference,16,15)
    filt=sosfiltfilt(butter(4,(250,3200),fs=12800,btype='bandpass',output='sos'),down)
    y=lfilter([1.,-.9],[1.],filt)
    return y/np.maximum(1e-9,np.sqrt(np.maximum(0,uniform_filter1d(y*y,256,mode='nearest'))))


def cross_terms(words,reference):
    """Exact fixed-lag analytic correlation matrix for arbitrary permutations and signs."""
    n=len(words)
    size=words.size
    ordered=correlate(reference,words.ravel(),mode='valid',method='fft')
    analytic=hilbert(ordered)
    real=reference[FIX:FIX+size]
    imag=correlate(reference,KERNEL,mode='valid',method='fft')
    matrix=(words@real.reshape(n,256).T)+1j*(words@imag.reshape(n,256).T)
    np.testing.assert_allclose(np.trace(matrix),analytic[FIX],rtol=3e-11,atol=1e-9)
    return matrix,abs(analytic)


def quarter_null(matrix,words,mode,rng_order,rng_sign):
    indices=np.arange(len(words))
    perm=np.broadcast_to(indices,(COUNT,len(words))).copy()
    weight=np.ones(perm.shape)
    supported=np.any(words,axis=1)
    sign=np.sign(words[indices,np.argmax(words!=0,axis=1)])
    for m in np.unique(mode):
        group=indices[mode==m]
        perm[:,group]=rng_order.permuted(np.broadcast_to(group,(COUNT,len(group))),axis=1)
        live=group[supported[group]]
        if len(live):
            actual=sign[live]
            flags=rng_sign.permuted(np.broadcast_to(actual,(COUNT,len(live))),axis=1)
            weight[:,live]=flags*actual
    return np.abs(matrix[perm,indices].sum(axis=1)),abs(weight@matrix.diagonal())


def timing(x,modes,y,start,index,do_null):
    rng_order=np.random.default_rng([20270206,index,0])
    rng_sign=np.random.default_rng([20270206,index,1])
    totals=np.zeros_like(LAGS,dtype=float)
    nulls=np.zeros((2,COUNT))
    counts=[]
    for part in np.array_split(np.arange(len(x)),4):
        words=x[part].astype(float)
        count=int(np.count_nonzero(words.any(axis=1)))
        counts.append(count)
        if count<10:
            return dict(counts_per_quarter=[int(x[q].any(axis=1).sum()) for q in np.array_split(np.arange(len(x)),4)],pulse_eligible=False),None
        off=round((start-5.26)*12800)+256*part[0]-R
        ref=y[off:off+words.size+2*R]
        if len(ref)!=words.size+2*R:
            raise ValueError('Reference does not cover lag guards')
        matrix,curve=cross_terms(words,ref)
        totals+=curve/(64*count)
        if do_null:
            a,b=quarter_null(matrix,words,modes[part],rng_order,rng_sign)
            nulls[0]+=a/(64*count)
            nulls[1]+=b/(64*count)
    return dict(counts_per_quarter=counts,pulse_eligible=True,fixed=float(totals[FIX]),
                wrong_delay_max=float(totals[MASK].max())),nulls if do_null else None


def verify_matrix():
    rng=np.random.default_rng(20270207)
    words=rng.normal(size=(41,256))
    ref=rng.normal(size=words.size+2*R)
    matrix,_=cross_terms(words,ref)
    errors=[]
    for _ in range(6):
        order=rng.permutation(len(words))
        signs=rng.choice([-1,1],len(words))
        altered=(words[order]*signs[:,None]).ravel()
        direct=hilbert(correlate(ref,altered,mode='valid',method='fft'))[FIX]
        fast=np.sum(matrix[order,np.arange(len(words))]*signs)
        errors.append(float(abs(direct-fast)))
    if max(errors)>1e-8:
        raise ValueError('Analytic matrix permutation does not reproduce explicit cross-correlation')
    return max(errors)


def run(folder,drm_root,out):
    rf_file=folder/'rf.json'
    first=json.loads(rf_file.read_bytes())
    if (digest(HERE/'protocol.md')!=PROTOCOL or first['protocol_sha256']!=PROTOCOL
            or first['receiver_sha256']!=digest(HERE/'receive_am.py') or first['iq_sha256']!=IQ
            or first['reference_sha256']!=digest(folder/'reference.npy')):
        raise ValueError('RF-only reference or registration has changed')
    reference=np.load(folder/'reference.npy',allow_pickle=False)
    frozen=drm_root/'extended/frozen/observed.npz'
    wav=drm_root/'receiver-waveform/estimated-speech/estimate-001.wav'
    if digest(frozen)!=PULSES or digest(wav)!=PLAYBACK:
        raise ValueError('Frozen physical observations or packaged predictor differ')
    with np.load(frozen,allow_pickle=False) as z:
        x,modes=z['pulses'],z['modes']
    if x.shape!=(14840,256) or modes.shape!=(len(x),):
        raise ValueError('Wrong received pulse clock')
    fs,model=wavfile.read(wav)
    if fs!=32000 or model.dtype!=np.int16 or len(model)!=len(modes)*640:
        raise ValueError('Wrong packaged playback')
    checked=verify_matrix()
    y=extract(reference)
    windows=[]
    distributions={}
    for idx,(a,b,rf) in enumerate(zip(TIMES[:-1],TIMES[1:],first['quality'])):
        if rf['drm_seconds']!=[a,b]:
            raise ValueError('Changed RF windows')
        lo,hi=int(round(a*50)),int(round(b*50))
        stats,distrib=timing(x[lo:hi],modes[lo:hi],y,a,idx,rf['eligible'])
        row=dict(index=idx,drm_seconds=[a,b],rf_quality=rf,**stats,timing_pass=False)
        windows.append(row)
        if distrib is not None and np.all(np.std(distrib,axis=1)>1e-12):
            identity=(stats['fixed']-distrib.mean(axis=1))/distrib.std(axis=1)
            distributions[idx]=(distrib-distrib.mean(axis=1)[:,None])/distrib.std(axis=1)[:,None]
            row['standardized']=identity.tolist()
            row['null_mean']=distrib.mean(axis=1).tolist()
            row['null_sd']=distrib.std(axis=1).tolist()
    if distributions:
        maxima=np.max(np.stack(list(distributions.values())),axis=0)
        for idx in distributions:
            row=windows[idx]
            p=(1+(maxima>=np.array(row['standardized'])[:,None]).sum(axis=1))/(1+COUNT)
            row['family_adjusted_p_word_permutation']=float(p[0])
            row['family_adjusted_p_sign_permutation']=float(p[1])
            row['timing_pass']=bool(row['fixed']>row['wrong_delay_max'] and (p<=.025).all())
    verified={tuple(r['drm_seconds']) for r in windows if r['timing_pass']}
    control_ok=POSITIVES.issubset(verified) and not bool(NEGATIVES&verified)
    newly=[]
    for row in windows:
        a,b=row['drm_seconds']
        previous=((12<=a and b<=51) or (54<=a and b<=114))
        row['previously_exposed_fit_or_positive_region']=previous
        if row['timing_pass'] and (previous or control_ok):
            lo,hi=int(round(a*50)),int(round(b*50))
            row['packaged_waveform_estoi']=waveform_quality(model[lo*640:hi*640],reference,lo,0,-326)
            if not previous:
                newly.append([a,b])
    result=dict(protocol_sha256=PROTOCOL,scorer_sha256=digest(Path(__file__)),rf_only_freeze_sha256=digest(rf_file),
        frozen_reference_sha256=first['reference_sha256'],raw_am_iq_sha256=IQ,independent_drm_pulse_sha256=PULSES,
        packaged_drm_wav_sha256=PLAYBACK,am_minus_drm_seconds=DELTA,delay_refit=False,draws_per_null=COUNT,
        max_explicit_analytic_permutation_error=checked,windows=windows,
        rf_eligible=sum(r['rf_quality']['eligible'] for r in windows),family_tested_windows=len(distributions),
        positive_controls_passed=[list(v) for v in sorted(POSITIVES&verified)],
        negative_controls_timing_unconfirmed=[list(v) for v in sorted(NEGATIVES-verified)],
        negative_controls_rf_and_pulse_eligible=[list(windows[i]['drm_seconds']) for i in distributions if tuple(windows[i]['drm_seconds']) in NEGATIVES],
        required_control_gate=control_ok,timing_passed_windows=[list(v) for v in sorted(verified)],
        newly_confirmed_intervals=newly,newly_confirmed_seconds=sum(b-a for a,b in newly),
        upper_weight_quantiles=first['upper_weight_quantiles'])
    dump(out,result)


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('reference_directory',type=Path)
    p.add_argument('drm_cache',type=Path)
    p.add_argument('output',type=Path)
    a=p.parse_args()
    with threadpool_limits(limits=1):
        run(a.reference_directory,a.drm_cache,a.output)
