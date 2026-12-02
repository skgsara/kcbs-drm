"""Seal ten full-source programme selections, then score their independently held references."""
import argparse
from concurrent.futures import ProcessPoolExecutor
from functools import partial
from hashlib import file_digest, sha256
import importlib.util
import json
from pathlib import Path
import sys
import warnings
import wave

import numpy as np
from pystoi import stoi
from threadpoolctl import threadpool_limits

HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[3]
AC=HERE.parent
SPEC=ROOT/'work/dec02-spectrum'
WORK=SPEC/'programme-selection'
A1=ROOT/'work/dec01-iq/issue4-acelp/run1'
MUSIC=('librosa-brahms','librosa-fishin','librosa-vibeace')
SPEECH=('librivox-ko-hyun-01',*(f'librivox-en-spc160-{n}' for n in ('duringmusic','withaflower','anticipation')))
AIR=('nov27-3205','nov27-6140','nov28')
NAMES=(*MUSIC,*SPEECH,*AIR)
ARMS=('selected','speech','music')
HOP=640
SEED=20261202
PROTOCOL='a37abd9d20f0b2aebb86ce57dbc4e4fbf507e6d191aa07c62e2ec471f84a3bc8'
REFERENCE_PROTOCOL='bf834701e26ee070f9a4dccf5e62179e1aa5bea92378bdf99d60b0721ba5a5fb'
SELECTOR='6fe542a2b1c7b1da09da1173ec89fd6a0ea23b642165cfa591a5562dc893b7ea'
FIXED=np.arange(2631293400,2631294000,dtype=np.int64)


def digest(path):
    with path.open('rb') as f:
        return file_digest(f,'sha256').hexdigest()


def raw(x):
    return sha256(np.ascontiguousarray(x).tobytes()).hexdigest()


def check(path,sha):
    if digest(path)!=sha:
        raise ValueError('unexpected file digest for '+str(path))
    return path


def read(path):
    return json.loads(path.read_bytes())


def write(path,report):
    with path.open('x') as f:
        json.dump(report,f,indent=2,allow_nan=False)
        f.write('\n')


def register():
    check(HERE/'protocol.md',PROTOCOL)
    check(HERE/'reference-protocol.md',REFERENCE_PROTOCOL)
    check(HERE/'selector.py',SELECTOR)


def load_named(alias, path):
    spec=importlib.util.spec_from_file_location(alias,path)
    mod=importlib.util.module_from_spec(spec)
    sys.modules[alias]=mod
    spec.loader.exec_module(mod)
    return mod


def speech_receipts():
    path=AC/'waveform-speech-objective/level-calibration/old-eight.json'
    return {r['source']:r for r in read(check(path,'027307a8999a038ceef497302fef98df138a13a6cba359eaa5e17e2b676e4b93'))['sources']}


def music_receipts():
    return read(check(AC/'music-error-budget/result.json','b8d067c440f651abbe1ccc1c04377b1c7e6c46509fd6fa4708f51fc6f83f61ad'))


def direct_words(stream):
    # Slice observed G.192 bit columns before packing any word.
    f=np.memmap(stream,dtype='<u2',mode='r').reshape(-1,266)
    if np.any(f[:,0]!=0x6b21) or np.any(f[:,1]!=264):
        raise ValueError('unexpected G.192 frame')
    visible=np.arange(33)%3!=1
    v=f[:,2:][:,np.repeat(visible,8)]
    if not np.isin(v,[0x7f,0x81]).all():
        raise ValueError('unrecognized observed bit')
    out=np.zeros((len(f),33),dtype=np.uint8)
    out[:,visible]=np.packbits(v==0x81,axis=1)
    return out


def deployed_music(words,coords):
    sys.path.insert(0,str(ROOT/'scripts'))
    import kcbs_music_waveform as music
    return np.concatenate(list(music.iter_run(words,coords,music.load_model())))


def deployed_speech(words):
    sys.path.insert(0,str(ROOT/'scripts'))
    import estimate_kcbs_speech as speech
    sys.path.insert(0,str(AC/'intelligibility-training'))
    # The pinned package's estimate implementation and gain. These clips fit one synthesis block.
    from receiver import estimate
    if len(words)>6000 or digest(speech.MODEL)!=speech.MODEL_SHA:
        raise ValueError('wrong shipped speech path or unexpected source length')
    profile,_=speech.load_waveform_profile()
    samples,info=estimate(words,speech.MODEL,spectrum_profile=profile)
    return np.clip(np.rint(samples*info['gain']),-32767,32767).astype('<i2').reshape(-1,HOP)


def known_source(name):
    if name in SPEECH:
        pin=speech_receipts()[name]
        f=pin['calibration_fold']
        source=next(r for r in read(AC/'voiced-pitch/trajectory/waveform/result.json')['folds'] if r['recording']==name)
        stream=check(A1/name/'speech.192',source['stream_sha256'])
        words=direct_words(stream)
        coords=np.arange(len(words),dtype=np.int64)
        base=SPEC/'waveform-speech-objective/level-calibration/old-waves'
        p=read(base/'manifest.json')['sources'][name]
        with np.load(check(base/p['file'],p['sha256']),allow_pickle=False) as z:
            forecast=z['waveform']
        if raw(forecast)!=pin['arms']['waveform']['unscaled_waveform_sha256']:
            raise ValueError('different source-excluded speech carrier')
        speech=np.clip(np.rint(forecast*pin['gain']),-32767,32767).astype('<i2').reshape(-1,HOP)
        if raw(speech)!=pin['arms']['waveform']['pcm_s16le_sha256']:
            raise ValueError('source-excluded speech PCM differs')
        music=deployed_music(words,coords)
        info=dict(source_disjoint_speech_fold=f,music_model='shipped',direct_source_sha256=source['stream_sha256'],
                  source_excluded_forecast_archive_sha256=p['sha256'])
    else:
        f=MUSIC.index(name)
        pin=music_receipts()['folds'][name]
        p=SPEC/'music-waveform-training/input'/f'fold-{f}'/(name+'.npz')
        with np.load(check(p,pin['feature_npz_sha256']),allow_pickle=False) as z:
            words,coords=z['words'],z['coords']
        archive=SPEC/'music-error-budget/estimator'/(name+'.npz')
        with np.load(check(archive,pin['new_estimator_sha256']),allow_pickle=False) as z:
            np.testing.assert_array_equal(coords,z['coordinates'])
            music=z['coarse']
        if raw(music)!=pin['arms']['coarse']['in_memory_waveform_sha256']:
            raise ValueError('source-excluded music PCM differs')
        speech=deployed_speech(words)
        info=dict(source_disjoint_music_fold=f,speech_model='shipped',direct_source_sha256=digest(p),
                  source_excluded_forecast_archive_sha256=digest(archive))
    return coords,words,speech,music,info


def on_air(name,work):
    sys.path.insert(0,str(ROOT/'scripts'))
    import estimate_kcbs_speech as runtime
    out=SPEC/'estimated-music/nov28-both' if name=='nov28' else work/'receiver'/name
    report=read(out/'report.json')
    prior=read(ROOT/'examples/receiver-control/estimated-music/replays.json')['replays']['nov28-both' if name=='nov28' else name]
    native=out/report['direct_slots']['file']
    if (digest(native)!=prior['native_projection_sha256'] or digest(Path(report['source']))!=prior['source_sha256']
            or report['consumed_sample_pairs']!=prior['iq_sample_pairs_consumed']):
        raise ValueError('single-IQ replay differs from the frozen native input')
    coords,words=runtime.observed(native)
    arms={}
    for arm in ('speech','music'):
        folder=out/('estimated-'+arm)
        meta=read(folder/'report.json')
        row,=meta['files']
        if (row['received_ranges']!=[[0,len(coords)]] or row['silence_samples']!=0
                or row['first_native_tick']*20+row['first_slot']!=coords[0]):
            raise ValueError('incorrect lossless broadcast interval')
        with wave.open(str(check(folder/row['file'],row['sha256'])),'rb') as wav:
            if (wav.getnchannels(),wav.getsampwidth(),wav.getframerate(),wav.getnframes())!=(1,2,32000,len(coords)*HOP):
                raise ValueError('incorrect broadcast WAV timeline')
            arms[arm]=np.frombuffer(wav.readframes(wav.getnframes()),'<i2').reshape(-1,HOP)
    if raw(arms['music'])!=prior['supported_pcm_sha256']:
        raise ValueError('shipped broadcast music output differs')
    if name=='nov28':
        earlier=read(ROOT/'examples/receiver-control/estimated-speech/waveform-scores.json')
        if digest(out/report['estimated_speech']['files'][0])!=earlier['wav_sha256']:
            raise ValueError('shipped broadcast speech output differs')
    return coords,words,arms['speech'],arms['music'],dict(speech_model='shipped',music_model='shipped',
               raw_iq_sha256=prior['source_sha256'],direct_source_sha256=digest(native),sample_pairs=prior['iq_sample_pairs_consumed'])


def prepare_one(name,work):
    from selector import mix
    coords,words,speech,music,meta=on_air(name,work) if name in AIR else known_source(name)
    if (words.shape!=(len(coords),33) or words.dtype!=np.uint8 or np.any(words[:,1::3])
            or np.any(np.diff(coords)!=1) or speech.shape!=(len(coords),HOP) or music.shape!=speech.shape
            or speech.dtype!=np.int16 or music.dtype!=np.int16):
        raise ValueError('source does not satisfy the complete local timeline')
    selected,weights=mix(words[:,0],speech,music)
    path=work/'reference-inputs'/(name+'.npz')
    with path.open('xb') as f:
        np.savez(f,coords=coords,words=words,speech=speech,music=music,selected=selected,weights=weights)
    print('Sealed '+name,flush=True)
    return name,dict(frames=len(coords),first_native_word=int(coords[0]),file_sha256=digest(path),
         signed_pcm_sha256=dict(speech=raw(speech),music=raw(music),selected=raw(selected)),
         weight_sha256=raw(weights),**meta)


def prepare(work,workers):
    register()
    (work/'reference-inputs').mkdir(exist_ok=True,parents=True)
    with ProcessPoolExecutor(max_workers=workers) as pool:
        jobs=[pool.submit(prepare_one,s,work) for s in NAMES]
        sources=dict(j.result() for j in jobs)
    write(work/'reference-inputs/seal.json',dict(protocol_sha256=PROTOCOL,reference_protocol_sha256=REFERENCE_PROTOCOL,
         selector_sha256=SELECTOR,source_count=len(sources),sources=sources))


def routing(w):
    state=w>=.5
    return dict(words=len(w),mean_music_weight=float(np.mean(w)),music_majority_words=int(np.count_nonzero(state)),
                transitioning_words=int(np.count_nonzero((w>0)&(w<1))),majority_state_changes=int(np.count_nonzero(np.diff(state))))


def distances(ref,signals,weights,expected):
    # Exactly the published float32 Hann 20 ms amplitude convention and clean threshold.
    from score_music import frequency_errors, history
    active=np.sum(ref.astype(np.float32)**2,axis=1)>HOP*(32768*10**(-60/20))**2
    scores={}
    losses={}
    for name,s in signals.items():
        value,n=history.lsd(s,ref)
        if n!=active.sum():
            raise ValueError('unexpected LSD activity')
        scores[name]=value
        losses[name]=frequency_errors(s,ref,HOP,False)
    if abs(scores['music']-expected['arms']['coarse']['low_band_lsd_db'])>1e-7:
        raise ValueError('music-only score differs from the previous publication')
    group=np.arange(len(ref))//50
    nb=int(group[-1])+1
    count=np.bincount(group[active],minlength=nb)
    draws=np.random.default_rng([20261231,73,nb]).integers(nb,size=(10000,nb))
    sum_count=count[draws].sum(axis=1)
    if np.any(sum_count==0):
        raise ValueError('empty musical bootstrap')
    paired={}
    for control in ('music','speech'):
        delta=(losses['selected'].astype(float)-losses[control])[active]
        sums=np.bincount(group[active],weights=delta,minlength=nb)
        paired[control]=dict(increase_db=scores['selected']-scores[control],
               bootstrap_95pct_db=np.quantile(sums[draws].sum(axis=1)/sum_count,[.025,.975]).tolist())
    curve=expected['stock_lsd_low_erasure_curve_db']
    return dict(routing=routing(weights),active_words=int(active.sum()),signed_pcm_sha256={k:raw(s) for k,s in signals.items()},
        equivalent_erasure_percent={k:('>75' if v>curve[-1] else float(np.interp(v,curve,history.PERCENT))) for k,v in scores.items()},
        low_band_lsd_db=scores,paired=paired,bootstrap_groups=nb,bootstrap_draws=10000,
        stock_25pct_lsd_db=curve[4],selected_reaches_25pct=scores['selected']<=curve[4])


def estoi(reference,estimate,seed):
    state=np.random.get_state()
    try:
        np.random.seed(seed)
        with warnings.catch_warnings(record=True) as caught:
            warnings.simplefilter('always')
            value=float(stoi(reference.astype(float,copy=False),estimate.astype(float,copy=False),32000,extended=True))
        if any('Not enough STFT frames' in str(w.message) for w in caught):
            return None
        return value if np.isfinite(value) else None
    finally:
        np.random.set_state(state)


def speech_scores(ref,signals,weights,seed,expected,normalized=False,shift=False):
    if ref.shape!=(signals['speech'].size,):
        raise ValueError('different reference and output duration')
    s={k:v.reshape(-1).astype(float) for k,v in signals.items()}
    if normalized:
        s={k:v/32768. for k,v in s.items()}
    fixed={k:estoi(ref,v,seed) for k,v in s.items()}
    if fixed['speech'] is None or abs(fixed['speech']-expected)>1e-9 or any(v is None for v in fixed.values()):
        raise ValueError(f'dedicated speech full-source eSTOI differs: {fixed["speech"]} vs {expected}')
    n=len(ref)//32000
    rows=[]
    for j in range(n):
        cut=slice(32000*j,32000*(j+1))
        each=[estoi(ref[cut],s[k][cut],seed) for k in ARMS]
        if all(v is not None for v in each):
            rows.append(each)
    if not rows:
        raise ValueError('no valid one-second speech-score blocks')
    table=np.asarray(rows)
    draw=np.random.default_rng([20261231,73,n]).integers(len(rows),size=(10000,len(rows)))
    differences={}
    for i,k in enumerate(ARMS[1:],1):
        loss=table[:,i]-table[:,0]
        differences[k]=dict(whole_estoi_loss=fixed[k]-fixed['selected'],mean_block_estoi_loss=float(loss.mean()),
                            block_mean_loss_95pct=np.quantile(loss[draw].mean(axis=1),[.025,.975]).tolist())
    result=dict(routing=routing(weights),signed_pcm_sha256={k:raw(v) for k,v in signals.items()},pcm16_estoi=fixed,
                complete_one_second_blocks=n,usable_blocks=len(rows),bootstrap_draws=10000,
                partial_tail_samples=len(ref)%32000,paired=differences,selected_reaches_060=fixed['selected']>=.60)
    if shift:
        moved=np.roll(ref,5*32000)
        result['shifted_estoi']={k:estoi(moved,v,seed) for k,v in s.items()}
    return result


def am_grid(am, start, count):
    first=start*12000 - 63120 - 326*15/16
    grid=first+np.arange(count,dtype=float)*3/8
    a,b=int(np.floor(grid[0])),int(np.ceil(grid[-1]))+1
    if a<0 or b>len(am):
        raise ValueError('reference does not cover the window')
    return np.interp(grid,np.arange(a,b),am[a:b])


def score(work,output):
    register()
    seal_path=work/'reference-inputs/seal.json'
    seal=read(seal_path)
    if (set(seal['sources'])!=set(NAMES) or seal['reference_protocol_sha256']!=REFERENCE_PROTOCOL
            or seal['protocol_sha256']!=PROTOCOL or seal['selector_sha256']!=SELECTOR):
        raise ValueError('incomplete forecast seal')
    paths={k:check(work/'reference-inputs'/(k+'.npz'),seal['sources'][k]['file_sha256']) for k in NAMES}
    sys.path.insert(0,str(AC/'music-waveform-training'))
    import score_music as original
    old_music=music_receipts()
    old_speech=speech_receipts()
    music={}
    speech={}
    for name in (*MUSIC,*SPEECH):
        with np.load(paths[name],allow_pickle=False) as z:
            signals={k:z[k] for k in ARMS}
            weights=z['weights']
        if name in MUSIC:
            pin=old_music['folds'][name]
            ref=np.load(SPEC/'music-waveform-training/input/pcm'/(name+'.npy'),allow_pickle=False)
            previous=read(check(AC/'music-waveform-training/result.json',old_music['old_results_sha256']))
            if raw(ref)!=previous['folds'][name]['stock_pcm_sha256']:
                raise ValueError('different A1 music stock decode')
            music[name]=distances(ref,signals,weights,pin)
        else:
            pin=old_speech[name]
            f=pin['calibration_fold']
            ref=np.fromfile(check(A1/name/'clean.pcm',pin['registered_stock_pcm_sha256']),'<i2')
            speech[name]=speech_scores(ref,signals,weights,20261206+f,pin['arms']['waveform']['pcm16_estoi'])
    ids,_,stock,_,_,info=original.history.reference()
    if info!=old_music['historical_reference']:
        raise ValueError('different historical comparison')
    cut=slice(original.history.START,original.history.STOP)
    np.testing.assert_array_equal(ids[cut],FIXED)
    radio={}
    for name in AIR[:2]:
        with np.load(paths[name],allow_pickle=False) as z:
            indices=np.searchsorted(z['coords'],FIXED)
            np.testing.assert_array_equal(z['coords'][indices],FIXED)
            signals={k:z[k][indices] for k in ARMS}
            radio[name]=distances(stock.reshape(-1,HOP)[cut],signals,z['weights'][indices],old_music['receivers'][name.split('-')[1]])
    del stock
    import soundfile as sf
    official=read(check(ROOT/'examples/receiver-control/estimated-speech/waveform-scores.json',
                    '1218b4054f60ef0aa36ae3848dde5c5412f448597b24e2207c0542aa6defc4d1'))
    am,rate=sf.read(check(SPEC/'simulcast-validation/comparison/6100.wav',official['am_sha256']))
    if rate!=12000:
        raise ValueError('incorrect AM sample rate')
    radio['nov28']=[]
    with np.load(paths['nov28'],allow_pickle=False) as z:
        for pin in official['intervals']:
            if not pin['primary']:
                continue
            a,b=pin['seconds']
            pick=slice(a*50,b*50)
            signals={k:z[k][pick] for k in ARMS}
            ref=am_grid(am,a,(b-a)*32000)
            row=speech_scores(ref,signals,z['weights'][pick],SEED,pin['fixed_estoi'],normalized=True,shift=True)
            if abs(row['shifted_estoi']['speech']-pin['shifted_estoi'])>1e-9:
                raise ValueError('different shifted-reference control')
            radio['nov28'].append(dict(seconds=[a,b],**row))
    sm=float(np.median([r['paired']['speech']['whole_estoi_loss'] for r in speech.values()]))
    mm=float(np.median([r['paired']['music']['increase_db'] for r in music.values()]))
    gates=dict(a1_median_speech_loss_at_most_001=sm<=.010,a1_median_music_loss_at_most_05db=mm<=.50,
        both_nov28_speech_losses_at_most_001=all(r['paired']['speech']['whole_estoi_loss']<=.010 for r in radio['nov28']),
        both_nov27_music_losses_at_most_01db=all(radio[k]['paired']['music']['increase_db']<=.10 for k in AIR[:2]))
    result=dict(verification='Ten full-source programme and specialist estimates were sealed before opening any scoring PCM.',
        protocol_sha256=PROTOCOL,reference_protocol_sha256=REFERENCE_PROTOCOL,selector_sha256=SELECTOR,
        scorer_sha256=digest(Path(__file__)),seal_sha256=digest(seal_path),sources=seal['sources'],a1_speech=speech,a1_music=music,
        broadcast=radio,registered_am_sha256=official['am_sha256'],nov27_historical_reference=info,
        a1_median_whole_estoi_loss=sm,a1_median_lsd_increase_db=mm,gates=gates,all_reference_gates=all(gates.values()))
    write(output,result)


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('stage',choices=('prepare','score'))
    p.add_argument('--work',type=Path,default=WORK)
    p.add_argument('--output',type=Path,default=HERE/'references.json')
    p.add_argument('--workers',type=int,choices=(1,2,3,4),default=2)
    args=p.parse_args()
    with threadpool_limits(limits=1):
        if args.stage=='prepare':
            prepare(args.work,args.workers)
        else:
            score(args.work,args.output)
