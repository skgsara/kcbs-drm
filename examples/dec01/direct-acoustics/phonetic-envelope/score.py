"""Score the frozen unsegmented phonetic estimators against original waveform and modulation references."""
import argparse
from concurrent.futures import ProcessPoolExecutor
import importlib.util
import json
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory
from types import SimpleNamespace

import numpy as np
from scipy.signal import butter,sosfiltfilt
from threadpoolctl import threadpool_limits

import phones as p

b=p.prior
spec=importlib.util.spec_from_file_location('previous_duration_audio',p.ACOUSTICS/'speech-donor-duration/score.py')
duration=importlib.util.module_from_spec(spec);spec.loader.exec_module(duration)
BASELINE=p.ACOUSTICS/'speech-donor-duration/results.json'
DURATION_PIN='2568b14b66716d790ce0f06f98bf07e8b67a58d0b049baf346ad837638807b95'
HOP=640
FILTER=butter(3,[2,12],fs=50,btype='bandpass',output='sos')


def freeze(work):
    results={}
    for f in range(4):
        path=work/'out'/f'fold-{f}.json'; row=b.load_json(path)
        if row['protocol_sha256']!=p.PINS or row['fold']!=f or tuple(row['donors'])!=p.DONORS:
            raise ValueError('wrong protocol, donor roster, or fold')
        b.check(work/'out'/f'weights-{f}.npz',row['weights_sha256'])
        for name,r in row['predictions'].items():
            if name in results or name in p.DONORS: raise ValueError('unfrozen or duplicate source')
            path=b.check(work/'out'/(name+'.npz'),r['sha256']); results[name]=(f,path,r)
    if len(results)!=8: raise ValueError('expected all eight frozen archives')
    return results


def reference(name,pin,n):
    if name.startswith('s'):
        path=b.check(b.SEOUL/name/'speech.192',
                     next(r for r in b.load_json(p.ACOUSTICS/'seoul-temporal/receipt.json')['training_sources'] if r['speaker']==name)['stream_sha256'])
        decoder=b.check(b.ROOT/'work/evs_gcc_independent/EVS_dec','e07384175dad995379fb738a79e949cd2d25b002f65ad0fa6bda6b8f7a1f0184')
        with TemporaryDirectory() as temp:
            out=Path(temp)/'stock.pcm';subprocess.run([decoder,'-q','32',path,out],check=True,capture_output=True)
            b.check(out,pin['original_240s_stock_pcm_sha256']); pcm=np.fromfile(out,'<i2',count=(n+1)*HOP)
    else:
        path=b.check(duration.a1.fusion.CACHE/name/'clean.pcm',pin['stock_pcm_sha256']);pcm=np.fromfile(path,'<i2')
    return pcm[:n*HOP],b.prior.spectral_labels(pcm)[:n]


def evaluate(args):
    name,source,pin,ordinal,forecast,previous_targets=args
    f,path,meta=forecast
    if f!=source['calibration_fold'] or source['predictions_sha256']!=meta['prior_sha256']:
        raise ValueError('different duration fold')
    options=SimpleNamespace(original_work=b.SPECTRUM/'intelligibility-training',iq_root=b.SPECTRUM/'korean-word-wave',
                            carrier_model=b.SPECTRUM/'partial-speech-rf/model.npz')
    with np.load(path,allow_pickle=False) as z:
        bands={k:z[k] for k in ('strong','aligned','shuffled')}
    strong=bands['strong'];keep=np.r_[0:5,19:32]
    for x in bands.values():
        if x.dtype!=np.float32 or x.shape!=(meta['frames'],32) or not np.isfinite(x).all():
            raise ValueError('invalid target prediction')
        np.testing.assert_array_equal(x[:,keep],strong[:,keep])
    _,carrier,eligible,_,info=duration.conditions(source,f,pin,options)
    if info['carrier_sha256']!=source['carrier_sha256'] or int(eligible.sum())!=source['carrier_eligible_frames']:
        raise ValueError('original source carrier differs')
    renders={k:duration.render(v,carrier,eligible,f,source['gain']) for k,v in bands.items()}
    expected=source['arms']['candidate']
    for key in ('pcm_s16le_sha256','unscaled_waveform_sha256','raw_float64_sha256','predicted_bands_sha256'):
        if renders['strong'][1][key]!=expected[key]: raise ValueError(f'{name}: different strong {key}')
    stock,mel=reference(name,pin,len(strong))
    if b.raw_hash(stock)!=source['scored_stock_pcm_sha256'] or b.raw_hash(mel)!=previous_targets[name]['target_sha256']:
        raise ValueError('wrong evaluation target')
    clean=mel[:,5:19].astype(float); seed=(20261206+f) if source['population']=='a1' else (20261202+ordinal)
    records={}
    for arm,(audio,meta) in renders.items():
        diff=bands[arm][:,5:19].astype(float)-clean
        mod=sosfiltfilt(FILTER,diff,axis=0)[25:-25]
        score=duration.level.metrics(audio,stock,seed)
        raw_level=20*np.log10(meta['raw_rms_full_scale']/score['reference_rms_full_scale'])
        records[arm]=dict(**meta,pcm16_estoi=score['estoi'],pcm_rms_difference_db=score['rms_difference_db'],
                          raw_rms_difference_db=float(raw_level),passes_levels=bool(abs(raw_level)<=6 and meta['raw_below_one_percent']),
                          low_mse=float(np.mean(diff**2)),modulation_mse=float(np.mean(mod**2)))
    if abs(records['strong']['pcm16_estoi']-expected['pcm16_estoi'])>1e-10:
        raise ValueError('prior baseline eSTOI changed')
    print(name,{k:round(v['pcm16_estoi'],6) for k,v in records.items()},flush=True)
    return name,dict(population=source['population'],frames=len(strong),whole_pcm_samples=len(stock),gain=source['gain'],
                     carrier_sha256=source['carrier_sha256'],stock_pcm_sha256=b.raw_hash(stock),
                     target_log_mel_sha256=b.raw_hash(mel),baseline_reproduced=True,arms=records)


def summarize(rows):
    subsets={g:[n for n,r in rows.items() if r['population']==g] for g in ('a1','seoul')}; result={}; mg=[];wg=[]
    for group,names in subsets.items():
        table={}
        for comp in ('strong','shuffled'):
            def metric(k):
                return np.array([r['arms']['aligned'][k]-r['arms'][comp][k] if k=='pcm16_estoi' else
                    100*(1-r['arms']['aligned'][k]/r['arms'][comp][k]) for r in (rows[n] for n in names)])
            estoi=metric('pcm16_estoi'); mod=metric('modulation_mse'); loss=metric('low_mse')
            table[comp]=dict(median_paired_estoi=float(np.median(estoi)),estoi_positive=int((estoi>0).sum()),
                             median_modulation_reduction_percent=float(np.median(mod)),median_low_mse_reduction_percent=float(np.median(loss)))
            mg.append(np.median(mod)>=1.);wg.extend((np.median(estoi)>=.010,(estoi>0).sum()>=3))
            if group=='a1':wg.append(estoi[names.index('librivox-ko-hyun-01')]>0)
        result[group]=table
    valid_levels=all(r['arms']['aligned']['passes_levels'] for r in rows.values());wg.append(valid_levels)
    return dict(cohorts=result,all_eight_level_guards=valid_levels,passes_modulation=bool(all(mg)),passes_waveform=bool(all(wg)))


def run(work,output,workers):
    b.check(p.HERE/'protocol.md',p.PINS); preds=freeze(work)
    durations=b.load_json(b.check(BASELINE,DURATION_PIN)); prior_targets=b.load_json(p.ACOUSTICS/'speech-donor-duration/envelopes.json')['sources']
    a1={x['source']:x for x in b.load_json(duration.PRIOR/'a1-waveform.json')['folds']}
    seoul={x['speaker']:x for x in b.load_json(duration.PRIOR/'seoul-waveform.json')['folds']}
    tasks=[]
    for source in durations['sources']:
        name=source['source']; group=a1 if source['population']=='a1' else seoul
        tasks.append((name,source,group[name],list(group).index(name),preds[name],prior_targets))
    with ProcessPoolExecutor(workers) as pool: rows=dict(pool.map(evaluate,tasks))
    summary=summarize(rows)
    p.write_json(output,dict(protocol_sha256=p.PINS,source_sha256=b.digest(Path(__file__)),previous_results_sha256=DURATION_PIN,
                             fit_receipts=[b.digest(work/'out'/f'fold-{f}.json') for f in range(4)],
                             phone_scores=b.load_json(work/'phones/manifest.json')['summary'],summary=summary,sources=rows))
    print(json.dumps(summary),flush=True)


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--work',type=Path,default=p.WORK)
    parser.add_argument('--output',type=Path,default=p.WORK/'results.json');parser.add_argument('--workers',type=int,default=2)
    args=parser.parse_args()
    with threadpool_limits(limits=1):run(args.work.resolve(),args.output.resolve(),args.workers)
