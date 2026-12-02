"""Freeze and evaluate all waveform arms on registered held-out sources."""
import argparse
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory

import numpy as np
from pystoi import stoi
from threadpoolctl import threadpool_limits

from fit_adapter import HERE, OLD, WORK, PROTOCOL, SEED, backbone, data, frozen, original, strong

HELD = ('s05','s10','s15','s20','s25','s30','s35','s40')
A1 = ('librivox-ko-hyun-01','librivox-en-spc160-duringmusic','librivox-en-spc160-withaflower','librivox-en-spc160-anticipation')
ARMS = ('prior','candidate','mse','shuffled')
HOLDOUTS = data.SPECTRUM/'speaker-diversity/holdouts'
HOLD_SHA = 'e5cf9265badd31ead450bf26d54213f6a37080fd7332a9c08feed2b2dc177976'
FRESH_SHA = 'e68fc3087233acac3928ea90a538a969c98328057c833d4a3ea442c674a83249'
WAVE_SHA = '2d324530c0aacdb0234c93f3e89ae27e46f2d35d9fc55979226f60ec488b48a0'
OLD8_SHA = '027307a8999a038ceef497302fef98df138a13a6cba359eaa5e17e2b676e4b93'


def member(path,sha,name):
    return next(r for r in data.read(data.check(path,sha))['sources'] if r['source']==name)


def inputs(name,fold):
    if name in HELD:
        reg=data.read(data.check(HOLDOUTS/'manifest.json',HOLD_SHA))
        folder=HOLDOUTS/name
        pin=data.read(data.check(folder/'manifest.json',reg['receipts'][name]))
        path=data.check(folder/'projected.npz',pin['files']['projected.npz'])
        with np.load(path,allow_pickle=False) as z:
            words=z['words']
            np.testing.assert_array_equal(z['observed'],np.broadcast_to(strong.VISIBLE,(3000,33)))
            np.testing.assert_array_equal(z['coords'],np.arange(3000))
        if words.shape!=(3000,33) or words[:,~strong.VISIBLE].any() or pin['received_packets']!=600:
            raise ValueError('Incorrect six-hundred-packet receiver input')
        carrier,eligible=data.seoul.carrier_from_iq(words,data.carrier_weights(fold,data.donor_registry()))
        base=strong.predict(*strong.acoustic_inputs(words),backbone(fold))[1]
        old=member(OLD/'level-calibration/fresh-eight.json',FRESH_SHA,name)['arms']['waveform']
        check=dict(bands=old['bands_sha256'],wave=old['unscaled_waveform_sha256'],pcm=old['pcm_s16le_sha256'])
        return words[:,0],base,carrier,eligible,dict(projected_sha256=data.digest(path),iq_sha256=pin['files']['challenge.wav']),check
    old=member(OLD/'results.json',WAVE_SHA,name)
    calibrated=member(OLD/'level-calibration/old-eight.json',OLD8_SHA,name)
    stream=data.check(data.ROOT/'work/dec01-iq/issue4-acelp/run1'/name/'speech.192',old['stream_sha256'])
    modes=data.causal.direct_words(stream)[:,0]
    with np.load(data.check(data.WORK/'out'/(name+'.npz'),old['predictions_sha256']),allow_pickle=False) as z:
        base=z['baseline']
    with np.load(data.SPECTRUM/'intelligibility-training/carriers'/(name+'.npz'),allow_pickle=False) as z:
        carrier,eligible=z['carrier'],z['eligible']
    if data.raw(carrier)!=old['carrier_sha256']:
        raise ValueError('Historical A1 carrier hash changed')
    old_arm=old['arms']['waveform']
    check=dict(bands=old_arm['predicted_bands_sha256'],wave=old_arm['unscaled_waveform_sha256'],
               pcm=calibrated['arms']['waveform']['pcm_s16le_sha256'])
    return modes,base,carrier,eligible,dict(stream_sha256=data.digest(stream),historical_forecast_sha256=old['predictions_sha256']),check


def to_pcm(wave,gain):
    return np.clip(np.rint(wave*gain),-32767,32767).astype('<i2')


def infer_item(task):
    fold,name=task
    path=WORK/f'fold-{fold}'
    fit=data.read(path/'fit.json')
    model,cal=frozen(fold)
    if (fit['protocol_sha256']!=PROTOCOL or fit['old_weights_sha256']!=cal['weights_sha256']
            or fit['fold']!=fold or name in fit['training_speakers']):
        raise ValueError('Unexpected training provenance for test source')
    modes,base,carrier,eligible,source,pins=inputs(name,fold)
    with np.load(data.check(path/'weights.npz',fit['weights_sha256']),allow_pickle=False) as z:
        for k in ('mean','scale'):
            np.testing.assert_array_equal(z[k],model[k])
        np.testing.assert_array_equal(z['prior'],model['waveform'])
        x=original.design(data.context(base),modes,z['mean'],z['scale'],np.float32)
        bands={k:original.corrected(x,base,z[k])[0] for k in ('prior','candidate','mse')}
    order=np.arange(len(modes))
    rng=np.random.default_rng([SEED,93,fold])
    for mode in np.unique(modes):
        selected=np.flatnonzero(modes==mode)
        order[selected]=rng.permutation(selected)
    delta=bands['candidate'][:,:19]-bands['prior'][:,:19]
    bands['shuffled']=bands['prior'].copy()
    bands['shuffled'][:,:19]=np.clip(bands['prior'][:,:19]+delta[order],0,20)
    if data.raw(bands['prior'])!=pins['bands']:
        raise ValueError('Frozen original waveform band estimates changed')
    dest=path/'waves'/name
    dest.mkdir(exist_ok=True,parents=True)
    rows={}
    for k in ARMS:
        np.testing.assert_array_equal(bands[k][:,19:],base[:,19:])
        wave=data.published.fusion.synthesize(bands[k],carrier,eligible,fold)[0]['normalized']
        wave=wave.astype('<f8',copy=False)
        if wave.shape!=(len(base)*640,) or not np.isfinite(wave).all():
            raise ValueError('Nonfinite or incomplete waveform')
        out=dest/(k+'.npy')
        np.save(out,wave,allow_pickle=False)
        raw=wave*cal['gain']
        pcm=to_pcm(wave,cal['gain'])
        rows[k]=dict(bands_sha256=data.raw(bands[k]),file_sha256=data.digest(out),unscaled_wave_sha256=data.raw(wave),
                     pcm16_sha256=data.raw(pcm),samples=len(wave),raw_rms=float(np.sqrt(np.mean(raw**2))),
                     pcm_rms=float(np.sqrt(np.mean(pcm.astype(float)**2))),
                     fraction_beyond_rails=float(np.mean(np.abs(raw)>32767)))
    if rows['prior']['unscaled_wave_sha256']!=pins['wave'] or rows['prior']['pcm16_sha256']!=pins['pcm']:
        raise ValueError('Original float or fixed-gain PCM waveform did not reproduce')
    print('sealed',name,flush=True)
    return name,dict(fold=fold,source=source,carrier_sha256=data.raw(carrier),eligible_frames=int(eligible.sum()),
                     gain=cal['gain'],arms=rows)


def subjects(fold):
    return [A1[fold],*HELD] if fold==0 else [A1[fold]]


def seal(fold,workers):
    path=WORK/f'fold-{fold}'
    names=subjects(fold)
    with ProcessPoolExecutor(max_workers=workers) as pool:
        rows=dict(pool.map(infer_item,[(fold,name) for name in names]))
    data.write(path/'sealed.json',dict(protocol_sha256=PROTOCOL,fold=fold,fit_sha256=data.digest(path/'fit.json'),
               scorer_sha256=data.digest(Path(__file__)),sources=rows))


def reference(name):
    if name in HELD:
        row=member(OLD/'level-calibration/fresh-eight.json',FRESH_SHA,name)
        stream=data.check(HOLDOUTS/name/'speech.192',row['reference_stream_sha256'])
        decoder=data.check(data.ROOT/'work/evs_gcc_independent/EVS_dec',
                           'e07384175dad995379fb738a79e949cd2d25b002f65ad0fa6bda6b8f7a1f0184')
        with TemporaryDirectory() as tmp:
            file=Path(tmp)/'stock.pcm'
            subprocess.run([decoder,'-q','32',stream,file],check=True,capture_output=True)
            src=np.fromfile(data.check(file,row['reference_pcm_s16le_sha256']),'<i2')
        return src,20261202+HELD.index(name),row['arms']['waveform']['pcm16_estoi']
    row=member(OLD/'level-calibration/old-eight.json',OLD8_SHA,name)
    file=data.check(data.ROOT/'work/dec01-iq/issue4-acelp/run1'/name/'clean.pcm',row['registered_stock_pcm_sha256'])
    return np.fromfile(file,'<i2'),20261206+A1.index(name),row['arms']['waveform']['pcm16_estoi']


def score_item(task):
    name,info=task
    folder=WORK/f"fold-{info['fold']}"/'waves'/name
    target,seed,earlier=reference(name)
    y=target.astype(float)
    rms=float(np.sqrt(np.mean(y**2)))
    rows={}
    for k,pin in info['arms'].items():
        wave=np.load(data.check(folder/(k+'.npy'),pin['file_sha256']),allow_pickle=False)
        pcm=to_pcm(wave,info['gain'])
        if data.raw(pcm)!=pin['pcm16_sha256'] or len(wave)!=len(y):
            raise ValueError('PCM, signed timeline or gain changed')
        np.random.seed(seed)
        neutral=float(stoi(y,wave,32000,extended=True))
        np.random.seed(seed)
        delivered=float(stoi(y,pcm.astype(float),32000,extended=True))
        rows[k]=dict(gain_neutral_estoi=neutral,pcm16_estoi=delivered,
                     raw_rms_db_vs_stock=float(20*np.log10(pin['raw_rms']/rms)),
                     pcm_rms_db_vs_stock=float(20*np.log10(pin['pcm_rms']/rms)),
                     fraction_beyond_rails=pin['fraction_beyond_rails'],pcm16_sha256=pin['pcm16_sha256'])
    if abs(rows['prior']['pcm16_estoi']-earlier)>1e-10:
        raise ValueError('Prior whole-recording eSTOI differs from earlier measurement')
    print('scored',name, {k:round(r['gain_neutral_estoi'],6) for k,r in rows.items()},flush=True)
    return name,dict(fold=info['fold'],stock_sha256=data.raw(target),seconds=len(y)/32000,score_seed=seed,arms=rows)


def summary(rows):
    p='gain_neutral_estoi'
    paired={}
    rng=np.random.default_rng(SEED)
    bootstrap=rng.integers(0,8,size=(10000,8))
    for k in ('prior','mse','shuffled'):
        diffs=[rows[s]['arms']['candidate'][p]-rows[s]['arms'][k][p] for s in HELD]
        vals=np.asarray(diffs)
        paired[k]=dict(median=float(np.median(vals)),positive=int((vals>0).sum()),
                       bootstrap_ci95=np.quantile(np.median(vals[bootstrap],axis=1),[.025,.975]).tolist(),
                       hyun=rows[A1[0]]['arms']['candidate'][p]-rows[A1[0]]['arms'][k][p])
    checks=dict(hyun_gain_005=paired['prior']['hyun']>=.005,median_gain_005=paired['prior']['median']>=.005,
                six_speakers=paired['prior']['positive']>=6)
    for k in ('mse','shuffled'):
        checks['beats_'+k+'_on_hyun_and_median']=paired[k]['hyun']>0 and paired[k]['median']>0
    checks['levels_and_clipping']=all(abs(r['arms']['candidate'][field])<=6
        for r in rows.values() for field in ('raw_rms_db_vs_stock','pcm_rms_db_vs_stock')) and all(
        r['arms']['candidate']['fraction_beyond_rails']<.01 for r in rows.values())
    old=data.read(data.check(OLD/'level-calibration/old-eight.json',OLD8_SHA))
    historical={r['source']:r['arms']['waveform']['pcm16_estoi'] for r in old['sources'] if r['source'] in A1}
    return dict(paired_gain_neutral_estoi=paired,checks=checks,passes=all(checks.values()),
                median_eight={k:float(np.median([rows[s]['arms'][k][p] for s in HELD])) for k in ARMS},
                prior_four_a1_pcm16_estoi=historical,prior_four_a1_pcm16_median=float(np.median(list(historical.values()))),
                candidate_hyun_reaches_060=rows[A1[0]]['arms']['candidate'][p]>=.60)


def evaluate(fold,workers):
    path=WORK/f'fold-{fold}'
    pin=data.read(path/'sealed.json')
    if pin['protocol_sha256']!=PROTOCOL or tuple(pin['sources'])!=tuple(subjects(fold)):
        raise ValueError('Incomplete stage-wide waveform freeze')
    for name,s in pin['sources'].items():
        if tuple(s['arms'])!=ARMS:
            raise ValueError('Missing arms')
        for k,r in s['arms'].items():
            data.check(path/'waves'/name/(k+'.npy'),r['file_sha256'])
    with ProcessPoolExecutor(max_workers=workers) as pool:
        rows=dict(pool.map(score_item,pin['sources'].items()))
    result=dict(protocol_sha256=PROTOCOL,script_sha256=data.digest(Path(__file__)),
                fit=data.read(path/'fit.json'),seal_sha256=data.digest(path/'sealed.json'),sources=rows)
    if fold==0:
        result['summary']=summary(rows)
    data.write(path/'results.json',result)


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('stage',choices=('seal','score'))
    p.add_argument('--fold',type=int,choices=range(4),default=0)
    p.add_argument('--workers',type=int,default=2)
    a=p.parse_args()
    with threadpool_limits(limits=1):
        if a.stage=='seal':
            seal(a.fold,a.workers)
        else:
            evaluate(a.fold,a.workers)
