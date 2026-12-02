"""Offline scoring of pre-registered extra November 27 slots on the original 30 s grid."""
from collections import Counter
from hashlib import sha256
import os
from pathlib import Path
import subprocess
import sys

import numpy as np
from scipy.io import wavfile

from geometry import CHANNELS,HERE,NOV,OUTPUT,PROTOCOL,ROOT,SEAL,STUDY,check,digest,dump,geometry,read,runs
sys.path.insert(0,str(HERE.parents[1]/'on-air-music-quality'))
import evaluate as history

GEO='0ebc646df9eb38eda9afcd9d2ed5f9a68f7620042400b8f3a410443f86368a76'


def raw(a):
    return sha256(np.ascontiguousarray(a).tobytes()).hexdigest()


def indices(spans):
    return np.concatenate([np.arange(a,b) for a,b in spans]) if spans else np.array([],int)


def uncompensated(payload):
    binary=check(ROOT/'work/evs_gcc_independent/EVS_dec','e07384175dad995379fb738a79e949cd2d25b002f65ad0fa6bda6b8f7a1f0184')
    with os.fdopen(os.memfd_create('historical-g192'),'w+b') as source, os.fdopen(os.memfd_create('historical-pcm'),'w+b') as output:
        source.write(payload);source.flush()
        subprocess.run([binary,'-q','-no_delay_cmp','32',f'/proc/self/fd/{source.fileno()}',f'/proc/self/fd/{output.fileno()}'],
                       check=True,pass_fds=(source.fileno(),output.fileno()),capture_output=True)
        output.seek(0)
        return np.frombuffer(output.read(),'<i2')


def predictions(reg):
    release=read(ROOT/'examples/receiver-control/estimated-music/replays.json')
    seal=read(check(STUDY/'forecasts/seal.json',SEAL))
    arms={};scope={}
    for ch in CHANNELS:
        row=seal['sources'][ch]
        with np.load(check(STUDY/'forecasts'/row['file'],row['sha256']),allow_pickle=False) as z:
            ix=z['coordinates']-reg['native_word_zero'];samples={k:z[k] for k in ('candidate','baseline')}
        folder=ROOT/f'work/dec02-spectrum/estimated-music/nov27-{ch}/estimated-music'
        files=read(folder/'report.json')['files'];f,=files
        p=check(folder/f['file'],f['sha256'])
        check(p,release['replays']['nov27-'+ch]['music_files'][0]['sha256'])
        rate,shipped=wavfile.read(p)
        first=f['first_native_tick']*20+f['first_slot']-reg['native_word_zero']
        if rate!=32000 or shipped.dtype!=np.int16 or not np.array_equal(ix,np.arange(first,first+len(shipped)//640)):
            raise ValueError('Different production clock')
        np.testing.assert_array_equal(shipped.reshape(-1,640),samples['baseline'])
        scope[ch]=dict(shipped_wav_sha256=digest(p),published_forecast_sha256=row['sha256'],
                       all_received_baseline_samples_verified=shipped.size)
        arms[ch]={}
        for name,value in samples.items():
            full=np.zeros((1500,640),'<i2');full[ix]=value;arms[ch][name]=full
    return arms,scope


def calibration(blocks,good,ref):
    original=read(HERE.parents[1]/'on-air-music-quality/receipt.json')['receivers']['3205']['erasure_curve_lsd_db']
    old=np.arange(260,860)
    rates={};receipts={}
    for pct in (25,75):
        waves=[];draws=[]
        for draw in range(3):
            random=np.random.default_rng([20261212,draw]).random(len(good))
            drop=good&(random<pct/100)
            impaired=b''.join(history.LOST if skip else frame for skip,frame in zip(drop,blocks,strict=True))
            wave=history.stock_decode(impaired,32).reshape(ref.shape)
            value,count=history.lsd(wave[old],ref[old])
            if count!=600 or value!=original[str(pct)]['draws'][draw]:
                raise ValueError('Original published erasure control did not reproduce')
            waves.append(wave);draws.append(dict(dropped=int(drop.sum()),full_pcm_sha256=raw(wave),old_600_distance=value))
        rates[pct]=waves;receipts[pct]=draws
    return rates,receipts


def describe(ix,signals,ref,classes,rates):
    if not len(ix):
        return dict(frames=0,seconds=0.,active_frames=0)
    out={};y=ref[ix]
    activity=np.mean(y.astype(np.float32)**2,axis=1)>(32768*10**(-60/20))**2
    for name,s in signals.items():
        v,count=history.lsd(s[ix],y)
        if count!=int(activity.sum()):
            raise ValueError('Disagreement in reference activity')
        out[name]=dict(lsd_db=v,signed_pcm_sha256=raw(s[ix]))
    control={}
    for pct,waves in rates.items():
        values=[history.lsd(w[ix],y)[0] for w in waves]
        control[pct]=dict(draws=values,mean_db=None if not activity.any() else float(np.mean(values)))
    for value in out.values():
        spectrum=value['lsd_db']
        if spectrum is not None:
            lo,hi=(control[k]['mean_db'] for k in (25,75))
            value.update(excess_vs_25_db=spectrum-lo,excess_vs_75_db=spectrum-hi,
                         erasure_comparison=('nonmonotone' if lo>=hi else 'at_or_below_25' if spectrum<=lo else
                                             'between_25_and_75' if spectrum<=hi else 'above_75'))
    return dict(frames=len(ix),seconds=len(ix)/50,active_frames=int(activity.sum()),active_seconds=float(activity.sum()/50),
                evidence=dict(Counter(classes[ix].tolist())),next_evidence=dict(Counter(classes[ix+1].tolist())),
                active_evidence=dict(Counter(classes[ix][activity].tolist())),arms=out,
                baseline_minus_candidate_db=(out['baseline']['lsd_db']-out['candidate']['lsd_db']) if activity.any() else None,
                additional_erasure_calibration=control)


def run():
    reg=read(check(OUTPUT/'geometry.json',GEO))
    if reg!=geometry():
        raise ValueError('Previously frozen geometry changed')
    arms,scope=predictions(reg)
    ids,classes,pcm,blocks,good,info=history.reference()
    classes=np.asarray(classes)
    uncomp=uncompensated(b''.join(blocks))
    np.testing.assert_array_equal(uncomp[74:],pcm[:-74])
    ref=pcm.reshape(1500,640)
    rates,cal=calibration(blocks,good,ref)
    shared=indices(reg['common_context_runs'])
    outside=(np.arange(1500)<260)|(np.arange(1500)>=860)
    identities={k:dict(full_context_words=len(shared),equal_all=bool(np.array_equal(arms['3205'][k][shared],arms['6140'][k][shared])),
                     equal_words=int((arms['3205'][k][shared]==arms['6140'][k][shared]).all(axis=1).sum())) for k in arms['3205']}
    def score(ch,ix):
        if len(ix) and (not (good[ix]&good[ix+1]&outside[ix]&outside[ix+1]).all()):
            raise ValueError('Reference erasure or old interval in selected samples')
        return describe(ix,arms[ch],ref,classes,rates)
    passages=[]
    for a,b in reg['primary']:
        ix=np.arange(a,b)
        name=f'nov27-3205-candidate-ledger-{a:04d}-{b:04d}.wav'
        wavfile.write(OUTPUT/name,32000,arms['3205']['candidate'][ix].ravel())
        rate,returned=wavfile.read(OUTPUT/name)
        np.testing.assert_array_equal(returned,arms['3205']['candidate'][ix].ravel())
        passages.append(dict(ledger_frames=[a,b],ledger_seconds=[a/50,b/50],native_frames=[int(ids[a]),int(ids[b-1])+1],
                       audio_file=name,audio_sha256=digest(OUTPUT/name),receivers={c:score(c,ix) for c in CHANNELS}))
    ix=indices(reg['primary']);history_sensitivity={}
    for h,spans in reg['common_history_runs'].items():
        history_sensitivity[h]=dict(disjoint_runs=len(spans),score=score('3205',indices(spans)))
    primary={c:score(c,ix) for c in CHANNELS}
    contexts={c:indices(reg['receivers'][c]['outside_with_context_and_forward_good']) for c in CHANNELS}
    separate={}
    for c,other in [('3205','6140'),('6140','3205')]:
        extra=np.setdiff1d(contexts[c],contexts[other]);mask=np.isin(np.arange(1500),extra)
        separate[c]=dict(all_forward_good_context=score(c,contexts[c]),only_this_rx_ledger_runs=runs(mask),only_this_rx=score(c,extra))
    return dict(protocol_sha256=PROTOCOL,geometry_sha256=GEO,scorer_sha256=digest(Path(__file__)),waveforms=scope,
                full_reference=info,uncompensated_32k_pcm_sha256=raw(uncomp),verified_normal_delay_samples=74,
                full_clock_calibration=cal,cross_frequency=identities,primary_passages=passages,pooled_primary=primary,
                common_history_sensitivity=history_sensitivity,receiver_specific=separate,
                twelve_second_benchmark_included=False)


if __name__=='__main__':
    dump(OUTPUT/'results.json',run())
