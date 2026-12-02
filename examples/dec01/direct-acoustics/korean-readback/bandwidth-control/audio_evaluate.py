"""Compare two FLEURS bandwidth conditions on the same twenty-four source intervals."""
import argparse
from collections import Counter
from pathlib import Path

import numpy as np
from pystoi import stoi
from scipy.io import wavfile
from threadpoolctl import threadpool_limits

from audio_render import ARMS, HERE, HOP, N, OLD, ORIGINAL, PROTO, RATE, WORK, check, digest, old_seal, read, write

REGIONS=((0,4000),(4000,8000),(8000,14000),(14000,16000))
LABELS=('0_to_4khz','4_to_8khz','8_to_14khz','14_to_16khz')
WINDOW=np.hanning(HOP)
HZ=np.fft.rfftfreq(HOP,1/RATE)
MASKS=[(HZ>=lo)&((HZ<=hi) if hi==16000 else (HZ<hi)) for lo,hi in REGIONS]
BIN_WEIGHT=np.r_[1.,np.full(HOP//2-1,2.),1.]


def estoi(ref,samples,seed):
    state=np.random.get_state()
    try:
        np.random.seed(seed)
        return float(stoi(ref.astype(float),samples.astype(float),RATE,extended=True))
    finally:
        np.random.set_state(state)


def rms(samples):
    return float(np.sqrt(np.mean(np.square(samples,dtype=np.float64))))


def level(samples,ref):
    value=rms(samples)
    return dict(rms_pcm_units=value,rms_dbfs=float(20*np.log10(value/32768)),
              rms_db_vs_stock=float(20*np.log10(value/rms(ref))),peak_pcm_units=float(np.max(np.abs(samples.astype(float)))))


def spectral(samples):
    count=len(samples)//HOP
    frames=samples[:count*HOP].reshape(count,HOP)
    mag=np.abs(np.fft.rfft(frames*WINDOW,axis=1))
    power=np.sum(mag**2,axis=0)*BIN_WEIGHT
    band=np.array([power[mask].sum() for mask in MASKS])
    return mag,band


def power_fractions(band):
    if np.sum(band)<=0:
        raise ValueError('silent reference utterance')
    return {name:float(v/band.sum()) for name,v in zip(LABELS,band,strict=True)}


def band_distance(mag,ref):
    errors=20*(np.log10(1+mag)-np.log10(1+ref))
    return {k:float(np.sqrt(np.mean(errors[:,m]**2,axis=1)).mean()) for k,m in zip(LABELS,MASKS,strict=True)}


def load_wave(p,sha):
    rate,pcm=wavfile.read(check(p,sha),mmap=True)
    if rate!=RATE or pcm.dtype!=np.int16 or pcm.shape!=(N*HOP,):
        raise ValueError('wrong acoustic evaluation format')
    return pcm


def load_profiles(root,seal,audit_dir,audit,projection):
    decoded={}
    for arm in ('stock','clean',*ARMS):
        pin=seal['files'][arm]
        decoded[arm]=load_wave(root/pin['path'],pin['sha256'])
    raw={}
    for arm in ARMS:
        row=audit[arm]
        path=check(audit_dir/(arm+'.npy'),row['raw_file_sha256'])
        raw[arm]=np.load(path,mmap_mode='r',allow_pickle=False)
        if (row['wav_sha256']!=seal['files'][arm]['sha256'] or raw[arm].dtype!=np.float64
                or raw[arm].shape!=(N*HOP,)):
            raise ValueError('unmatched pre-saturation source')
    with np.load(check(projection,seal['projection_sha256']),allow_pickle=False) as z:
        modes=z['direct_octets'][:,:,0].ravel()
    if modes.shape!=(N,):
        raise ValueError('mode timeline differs')
    return decoded,raw,modes


def evaluate_utterance(signal,unscaled,modes,start,end,index,gain):
    sl=slice(start,end)
    waves={k:v[sl] for k,v in signal.items()}
    stock,clean=waves['stock'],waves['clean']
    seed=20261202+index
    mag={}
    band={}
    for name,samples in waves.items():
        mag[name],band[name]=spectral(samples)
    result={}
    for name,samples in waves.items():
        values=dict(pcm_level={**level(samples,stock),'rms_db_vs_clean':float(20*np.log10(rms(samples)/rms(clean)))},band_power_fraction=power_fractions(band[name]),
                pcm_rail_samples=int(((samples==32767)|(samples==-32768)|(samples==-32767)).sum()))
        if name in ARMS:
            pre=unscaled[name][sl]
            values.update(estoi_vs_stock=estoi(stock,samples,seed),estoi_vs_clean=estoi(clean,samples,seed),
                    raw_level={**level(pre,stock),'rms_db_vs_clean':float(20*np.log10(rms(pre)/rms(clean)))},gain=gain[name],
                    sample_count=len(samples),raw_over_full_scale=int((np.abs(pre)>32768).sum()),
                    raw_over_full_scale_fraction=float(np.mean(np.abs(pre)>32768)),
                    pcm_symmetric_saturated_samples=int((np.abs(np.rint(pre))>32767).sum()),
                    band_lsd_vs_stock_db=band_distance(mag[name],mag['stock']),
                    band_lsd_vs_clean_db=band_distance(mag[name],mag['clean']))
        result[name]=values
    # Count every native frame whose midpoint falls in this exact source interval.
    mids=np.arange(N)*HOP+HOP//2
    mode=modes[(mids>=start)&(mids<end)]
    group=Counter(f'{v:02x}' for v in mode)
    measures=dict(stock_vs_clean_estoi=estoi(clean,stock,seed),clean_vs_stock_estoi=estoi(stock,clean,seed),
        words_with_centers_inside=len(mode),direct_mode_hex_histogram=dict(sorted(group.items())),
        pulse_eligible_words=int(np.isin(mode&0xfc,(0x50,0x58,0x98)).sum()),
        full_spectral_words=len(stock)//HOP,unused_spectral_tail_samples=len(stock)%HOP,arms=result)
    return measures,band


def paired_bootstrap(rows,ref):
    native=np.array([r['native']['arms']['waveform']['estoi_vs_'+ref] for r in rows])
    forced=np.array([r['forced']['arms']['waveform']['estoi_vs_'+ref] for r in rows])
    differences=forced-native
    draws=np.random.default_rng(2026120224).integers(len(rows),size=(10000,len(rows)))
    return dict(native_median=float(np.median(native)),forced_median=float(np.median(forced)),
                paired_median_change=float(np.median(differences)),
                paired_median_95pct_ci=np.percentile(np.median(differences[draws],axis=1),[2.5,97.5]).tolist(),
                improved_utterances=int((differences>0).sum()),bootstrap_indices='24 utterances with replacement')


def score(work):
    check(HERE/'protocol.md',PROTO)
    native=old_seal()
    forced=read(work/'frozen.json')
    if (forced['protocol_sha256']!=PROTO or native['utterances']!=forced['utterances']
            or native['files']['clean']['sha256']!=forced['files']['clean']['sha256']):
        raise ValueError('source intervals or original clean samples differ')
    forecasts=read(check(work/'predictions.json',forced['predictions_sha256']))
    if not forecasts['all_four_waves_sealed_before_stock_decode']:
        raise ValueError('reference was not held back')
    earlier=read(check(HERE.parent/'acoustics.json','e4da22f8f3e32ce48535650e1c6d71dc7f750d5337e6ddaa6d6ec66c48265249'))
    audit=read(work/'native-audit/receipt.json')['profiles']
    native_input=load_profiles(OLD,native,work/'native-audit',audit,OLD/'programme-slots.npz')
    fresh=forecasts['forced_raw_receipts']
    forced_input=load_profiles(work,forced,work/'forced-audit',fresh,work/'a/programme-slots.npz')
    arms=('stock','clean',*ARMS)
    power={condition:{a:np.zeros(4) for a in arms} for condition in ('native','forced')}
    profiles={'native':(native_input,audit), 'forced':(forced_input,fresh)}
    rows=[]
    for i,u in enumerate(native['utterances']):
        start,end=u['start_sample'],u['end_sample']
        row=dict(filename=u['filename'],prompt_id=u['prompt_id'],start_sample=start,end_sample=end,
                 sample_count=end-start,seconds=(end-start)/RATE)
        for k,(data,pins) in profiles.items():
            row[k],bands=evaluate_utterance(*data,start,end,i,{a:pins[a]['whole_gain'] for a in ARMS})
            for a,v in bands.items():
                power[k][a]+=v
        official=earlier['utterances'][i]
        for a in ARMS:
            if (u['filename']!=official['filename']
                    or abs(row['native']['arms'][a]['estoi_vs_stock']-official['arms'][a]['estoi'])>1e-10
                    or abs(row['native']['arms'][a]['pcm_level']['rms_db_vs_stock']-official['arms'][a]['rms_db_vs_stock'])>1e-10):
                raise ValueError('native acoustic control failed to reproduce')
        if abs(row['native']['clean_vs_stock_estoi']-official['arms']['clean']['estoi'])>1e-10:
            raise ValueError('native stock perceptual ceiling differs')
        rows.append(row)
    medians={}
    for condition,(data,pins) in profiles.items():
        signal,raw,modes=data
        medians[condition]=dict(
            per_utterance_median_estoi={a:{ref:float(np.median([r[condition]['arms'][a]['estoi_vs_'+ref] for r in rows]))
                for ref in ('stock','clean')} for a in ARMS},
            utterances_waveform_at_least_060=sum(r[condition]['arms']['waveform']['estoi_vs_stock']>=.60 for r in rows),
            stock_vs_clean_median=float(np.median([r[condition]['stock_vs_clean_estoi'] for r in rows])),
            clean_vs_stock_median=float(np.median([r[condition]['clean_vs_stock_estoi'] for r in rows])),
            pooled_utterance_band_power_fraction={a:power_fractions(p) for a,p in power[condition].items()},
            pulse_eligible_words=int(np.isin(modes&0xfc,(0x50,0x58,0x98)).sum()),
            programme_mode_octet_counts=dict(sorted(Counter(f'{v:02x}' for v in modes).items())),
            full_track={a:dict(samples=len(signal[a]),absolute_pcm_rms=rms(signal[a]),absolute_raw_rms=rms(raw[a]),
                    raw_peak_full_scale=float(np.max(np.abs(raw[a]))/32768),raw_over_full_scale=int((np.abs(raw[a])>32768).sum()),
                    raw_over_full_scale_fraction=float(np.mean(np.abs(raw[a])>32768)),
                    saturated_samples=pins[a]['saturated_samples'],gain=pins[a]['whole_gain']) for a in ARMS})
    return dict(protocol_sha256=PROTO,prior_seal_sha256=ORIGINAL,new_seal_sha256=digest(work/'frozen.json'),
        scorer_sha256=digest(Path(__file__)),raw_reproducer_sha256=digest(HERE/'audio_render.py'),
        playback_sha256={k:profiles[k][1] for k in ('native','forced')},source_words=N,samples=N*HOP,
        programme_seconds=N*HOP/RATE,scored_samples=sum(r['sample_count'] for r in rows),
        scored_seconds=sum(r['sample_count'] for r in rows)/RATE,
        window_definition='Complete 640-sample nonoverlapping Hann frames reset at each utterance, one-sided power with double interior bins; last bin includes Nyquist. Band LSD uses 20 log10(1+amplitude). PCM rail counts mean abs(sample) >=32767 and include the symmetric renderer rail. Raw full scale counts use abs(sample)>32768.',
        reference_controls=dict(native_stock_sha256=native['files']['stock']['sha256'],forced_stock_sha256=forced['files']['stock']['sha256'],
            clean_sha256=forced['files']['clean']['sha256'],matched_full_track_samples=True),
        profiles=medians,paired_waveform_gain={k:paired_bootstrap(rows,k) for k in ('stock','clean')},utterances=rows)


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--work',type=Path,default=WORK)
    p.add_argument('--output',type=Path,default=HERE/'audio.json')
    args=p.parse_args()
    with threadpool_limits(limits=1):
        write(args.output,score(args.work))
