"""Open stock/AM only after checking every high-band waveform prediction against the complete seal."""
import argparse
import sys
from pathlib import Path

import numpy as np
from pystoi import stoi
from scipy.fft import dct
from scipy.io import wavfile
from scipy.signal import resample_poly
import soundfile as sf
from threadpoolctl import threadpool_limits

import inactive as h
sys.path.insert(0,str(h.STUDIES/'simulcast-validation/extended'))
from check_pcm import waveform_quality

ARMS=('source','matched','flipped','displaced')
AM_SHA='c9215072c875deea703b21b0ea4a9072ccbb3ec09ab720e87a7fda404207049a'


def spectrum(core):
    return dct(core,axis=1,type=4,norm='ortho')[:,112:144].copy()


def cosine(a,b):
    a,b=np.ravel(a),np.ravel(b)
    d=np.linalg.norm(a)*np.linalg.norm(b)
    return float((a@b)/d) if d>1e-15 else None


def pearson(a,b):
    if len(a)<2:
        return None
    return cosine(a-np.mean(a),b-np.mean(b))


def power(a):
    return np.einsum('ij,ij->i',a,a)


def energy_log(a):
    return 10*np.log10(np.maximum(power(a)/16,1.))


def local(spec,prev,idx,bins):
    group=bins[idx]//16
    cols=(group-7)[:,None]*16+np.arange(16)
    now=spec[idx[:,None],cols]
    before=prev[idx[:,None],cols]
    return now,energy_log(now),energy_log(now)-energy_log(before)


def ratios(sel,energy):
    return np.divide(sel,energy,out=np.zeros_like(sel),where=energy>1e-16)


def metrics(a,b,idx,bins,sign,prev_a,prev_b,has_predecessor):
    if not len(idx):
        return {'words':0}
    x,energy_a,step_a=local(a,prev_a,idx,bins)
    y,energy_b,step_b=local(b,prev_b,idx,bins)
    e1,e2=power(x),power(y)
    sel1=x[np.arange(len(x)),bins[idx]%16]
    sel2=y[np.arange(len(y)),bins[idx]%16]
    fraction1=ratios(sel1**2,e1);fraction2=ratios(sel2**2,e2)
    usable=e2>1e-16
    return dict(words=len(idx),signed_cosine=cosine(x,y),
                band_nmse=float(power(x-y).sum()/e2.sum()) if e2.sum() else None,
                selected_coefficient_series_cosine=cosine(sel1,sel2),
                receiver_known_sign_mean_fraction=float(np.mean(ratios(sign[idx]*sel1,np.sqrt(e1)))),
                reference_known_sign_mean_fraction=float(np.mean(ratios(sign[idx]*sel2,np.sqrt(e2))[usable])) if usable.any() else None,
                receiver_selected_energy_fraction=float(fraction1.mean()),reference_selected_energy_fraction=float(fraction2.mean()),
                bin_energy_fraction_correlation=pearson(fraction1,fraction2),
                group_log_energy_correlation=pearson(energy_a,energy_b),
                group_word_log_energy_change_correlation=pearson(step_a[(idx>0)|has_predecessor],step_b[(idx>0)|has_predecessor]))


def previous(x):
    return np.vstack([x[0],x[:-1]])


def groups(a,b,bins,sign,prev_a,prev_b,has_predecessor=False):
    return {key:metrics(a,b,np.flatnonzero(keep),bins,sign,prev_a,prev_b,has_predecessor)
            for key,keep in [('7',bins//16==7),('8',bins//16==8),('combined',sign!=0)]}


def load_fields(row):
    with np.load(h.pinned(row['fields']),allow_pickle=False) as z:
        bins,sign=z['bins'],z['sign']
    if not np.array_equal(sign!=0,(bins>=112)&(bins<144)):
        raise ValueError('Unexpected signed field')
    return bins,sign


def wave(row):
    rate,arr=wavfile.read(h.pinned(row))
    if rate!=32000 or arr.dtype!=np.int16 or arr.ndim!=1:
        raise ValueError('Expected mono 32k PCM16')
    return arr


def estoi(stock,a):
    np.random.seed(20261202)
    return float(stoi(stock.astype(float),a.astype(float),32000,extended=True))


def level(x):
    return float(10*np.log10(np.mean(x.astype(float)**2)/32768**2))


def authored(row):
    bins,sign=load_fields(row)
    stock=np.fromfile(h.pinned(row['stock']),'<i2')
    target=spectrum(h.core(stock))
    prev_y=previous(target)
    baseline=wave(row['files']['source'])
    assert len(stock)==len(baseline)==len(bins)*640
    arms={};cache={}
    for name,val in row['files'].items():
        fingerprint=val['sha256']
        if fingerprint not in cache:
            pcm=wave(val)
            assert np.array_equal(pcm.reshape(-1,640)[sign==0],baseline.reshape(-1,640)[sign==0])
            y=spectrum(h.core(pcm))
            cache[fingerprint]=dict(estoi=estoi(stock,pcm),pcm_nmse=float(np.sum((pcm.astype(float)-stock)**2)/np.sum(stock.astype(float)**2)),
                subbands=groups(y,target,bins,sign,previous(y),prev_y),changed_samples=int(np.count_nonzero(pcm!=baseline)),
                rms_dbfs=level(pcm),clipped=val['clipped'])
        arms[name]=cache[fingerprint]
    return dict(native_words=len(bins),signed_words=int(np.count_nonzero(sign)),arms=arms)


def bootstrap(spec,ref,bins,sign,seed):
    """Paired signed cosine differences, from sufficient dot sums per 1s block."""
    blocks=len(bins)//50
    idx=np.flatnonzero(sign)
    gs=bins[idx]//16-7
    cols=gs[:,None]*16+np.arange(16)
    yy=ref[idx[:,None],cols]
    sums={}
    for arm,r in spec.items():
        xx=r[idx[:,None],cols]
        trip=np.column_stack([np.einsum('ij,ij->i',xx,yy),power(xx),power(yy)])
        by_block=np.zeros((blocks,3))
        np.add.at(by_block,idx//50,trip)
        sums[arm]=by_block
    draws=np.random.default_rng(seed).integers(0,blocks,size=(2000,blocks))
    scores={}
    for arm,v in sums.items():
        w=v[draws].sum(1)
        den=np.sqrt(w[:,1]*w[:,2])
        scores[arm]=np.divide(w[:,0],den,out=np.full_like(den,np.nan),where=den>0)
    return {c:np.nanpercentile(scores['matched']-scores[c],[2.5,97.5]).tolist() for c in ('source','flipped','displaced')}


def radio(row):
    path=h.check(h.ROOT/'work/dec02-spectrum/simulcast-validation/comparison/6100.wav',AM_SHA)
    am,rate=sf.read(path)
    assert am.ndim==1 and rate==12000
    amplitude=resample_poly(am,16,15)*32768.
    bins,sign=load_fields(row)
    waves={n:wave(info) for n,info in row['files'].items()}
    spectra={n:spectrum(h.core(v)) for n,v in waves.items()}
    windows={}
    for a,b in [(57,76),(95,114),(6,12)]:
        first,last=a*50,b*50
        support=slice(first,last)
        if np.count_nonzero(sign[support])<10:
            windows[f'{a}-{b}']={'words':int(np.count_nonzero(sign[support])),'skipped':True}
            continue
        pri=slice(first-1,last-1)
        b0,s0=bins[support],sign[support]
        curr={n:hx[support] for n,hx in spectra.items()}
        window={'eligible_words':int(np.count_nonzero(s0)),'groups':{str(g):int((b0//16==g).sum()) for g in [7,8]}}
        for label,shift in [('fixed',0),('five_seconds_late',5*12800)]:
            start=(first-1)*256-round(5.26*12800)-326+shift
            assert start>=0
            t=amplitude[start:start+(last-first+1)*256].reshape(last-first+1,256)
            y=spectrum(t)
            window[label]={n:groups(v,y[1:],b0,s0,spectra[n][pri],y[:-1],True) for n,v in curr.items()}
            window[label+'_paired_signed_cosine_interval']=bootstrap(curr,y[1:],b0,s0,2026120341+a)
        window['waveforms']={}
        for n,v in waves.items():
            quality=waveform_quality(v[first*640:last*640],am,first,0,-326)
            window['waveforms'][n]=dict(**quality,rms_dbfs=level(v[first*640:last*640]),clipped=row['files'][n]['clipped'])
        windows[f'{a}-{b}']=window
    return windows


def main(pin):
    h.registration()
    seal=h.get(h.check(h.WORK/'sealed.json',pin))
    if h.digest(h.HERE/'sealed.json')!=pin or h.digest(h.HERE/'fit.json')!=seal['fit_sha256']:
        raise ValueError('Incomplete research seal')
    roster=seal['sources']
    if set(roster)!={*h.get(h.PRIOR/'sealed.json')['sources'],'nov28'}:
        raise ValueError('Incomplete source roster')
    for row in roster.values():
        assert set(row['files'])==set(ARMS)
        for f in [row['fields'],*row['files'].values()]:
            h.pinned(f)
    # Every forecast, including the true radio, is now verified. Read references offline.
    held={}
    for n,r in roster.items():
        if n!='nov28':
            held[n]=authored(r)
            print(n,held[n]['signed_words'],flush=True)
    windows=radio(roster['nov28'])
    sufficient={n:v for n,v in held.items() if v['signed_words']>=25}
    winners=[]
    for n,row in sufficient.items():
        values={a:q['subbands']['combined']['band_nmse'] for a,q in row['arms'].items()}
        if all(values['matched']<values[c] for c in ('source','flipped','displaced')):
            winners.append(n)
    medians={}
    for key in ['signed_cosine','band_nmse','group_log_energy_correlation','group_word_log_energy_change_correlation']:
        medians[key]={c:float(np.median([v['arms']['matched']['subbands']['combined'][key]-v['arms'][c]['subbands']['combined'][key] for v in sufficient.values()])) for c in ('source','flipped','displaced')}
    primary=[windows[k] for k in ('57-76','95-114')]
    signed=all(w['fixed']['matched']['combined']['signed_cosine']>0 and all(w['fixed']['matched']['combined']['signed_cosine']>w['fixed'][c]['combined']['signed_cosine'] for c in ('source','flipped','displaced'))
               and w['fixed']['matched']['combined']['signed_cosine']-w['fixed']['source']['combined']['signed_cosine']>
                   w['five_seconds_late']['matched']['combined']['signed_cosine']-w['five_seconds_late']['source']['combined']['signed_cosine']
               for w in primary)
    local_gate=len(winners)>len(sufficient)/2
    gains=[w['waveforms']['matched']['fixed']-w['waveforms']['source']['fixed'] for w in primary]
    acoustic=all(all(w['waveforms']['matched']['fixed']>w['waveforms'][c]['fixed'] for c in ('source','flipped','displaced')) for w in primary)
    guard=all(abs(w['waveforms']['matched']['rms_dbfs']-w['waveforms']['source']['rms_dbfs'])<=3 and w['waveforms']['matched']['clipped']<=w['waveforms']['source']['clipped'] for w in primary)
    trigger=bool(signed and local_gate and acoustic and np.mean(gains)>=.005 and guard)
    result=dict(protocol_sha256=h.PROTOCOL,sealed_sha256=pin,score_sha256=h.digest(Path(__file__)),am_sha256=AM_SHA,
                authored=held,on_air=windows,sufficient_sources=sorted(sufficient),authored_signed_error_winners=winners,
                authored_median_matched_minus_controls=medians,authored_median_whole_estoi_gain=float(np.median([v['arms']['matched']['estoi']-v['arms']['source']['estoi'] for v in sufficient.values()])),
                gates=dict(authored_signed=local_gate,on_air_signed=signed,both_estoi_over_controls=acoustic,mean_gain_005=bool(np.mean(gains)>=.005),level_guard=guard,
                           open_word_test=trigger,both_roadmap_estoi=all(w['waveforms']['matched']['fixed']>=.6 for w in primary)))
    h.save(h.WORK/'results.json',result);h.save(h.HERE/'results.json',result)


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('seal_sha256')
    with threadpool_limits(1):
        main(p.parse_args().seal_sha256)
