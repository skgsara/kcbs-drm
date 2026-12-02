"""Measure all sealed single-IQ predictions against known authored and broadcast references."""
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory

import numpy as np
import soundfile as sf

from features import FIELD, HERE, OUT, ROOT, ctc, load_module

metrics = load_module('historical_acoustic_test', HERE.parent/'vocoder-spectrum/evaluate.py')


def wave(row):
    data = metrics.load_wave(ctc.checked(ROOT/row['path'],row['sha256']))
    if len(data)!=row['samples']:
        raise ValueError('incorrect waveform size')
    return data


def summarize(group):
    arms = next(iter(group.values())).keys()
    scores = {a:np.array([s[a]['estoi'] for s in group.values()]) for a in arms}
    return dict(utterances=len(group), medians={k:float(np.median(v)) for k,v in scores.items()},
                at_060={k:int((v>=.60).sum()) for k,v in scores.items()},
                contextual_minus={k:float(np.median(scores['contextual']-v)) for k,v in scores.items() if k!='contextual'},
                positive_over_source=int((scores['contextual']>scores['source']).sum()))


def score():
    sealed=ctc.read(OUT/'forecasts.json')
    if sealed['protocol_sha256']!=ctc.digest(HERE/'protocol.md'):
        raise ValueError('incorrect registered study')
    src=sealed['sources']
    known=ctc.read(ctc.checked(HERE.parent/'waveform-speech-objective/level-calibration/fresh-eight.json',
                                'e68fc3087233acac3928ea90a538a969c98328057c833d4a3ea442c674a83249'))
    if set(src)!={'kss','fleurs','nov28',*(r['source'] for r in known['sources'])}:
        raise ValueError('incomplete evaluation panel')
    metric=metrics.prior_scorer()
    groups={}
    prior=ctc.read(ctc.checked(metrics.OLD/'results.json',metrics.PRIOR_SCORES))
    for name,folder in ctc.FOLDERS.items():
        seal=ctc.read(folder/'frozen.json')
        row=seal['files']['stock']
        stock=metrics.load_wave(ctc.checked(folder/row['path'],row['sha256']))
        tracks={a:wave(r) for a,r in src[name].items()}
        utterances={}
        for i,r in enumerate(seal['utterances']):
            span=slice(r['start_sample'],r['end_sample'])
            utterances[r['filename']]={a:metric.quality(stock[span],w[span],20261202+i) for a,w in tracks.items()}
        groups[name]=utterances
    decoder=ctc.checked(ROOT/'work/evs_gcc_independent/EVS_dec',known['decoder_sha256'])
    seoul={}
    with TemporaryDirectory() as tmp:
        for r in known['sources']:
            name=r['source']
            stream=ctc.checked(FIELD/'speaker-diversity/holdouts'/name/'speech.192',r['reference_stream_sha256'])
            pcm=Path(tmp)/(name+'.pcm')
            subprocess.run([decoder,'-q','32',stream,pcm],check=True,capture_output=True)
            stock=np.fromfile(ctc.checked(pcm,r['reference_pcm_s16le_sha256']),'<i2')
            seoul[name]={a:metric.quality(stock,wave(row),r['estoi_seed']) for a,row in src[name].items()}
    groups['seoul']=seoul
    meta=ctc.read(ROOT/'examples/receiver-control/estimated-speech/waveform-scores.json')
    am,rate=sf.read(ctc.checked(FIELD/'simulcast-validation/comparison/6100.wav',meta['am_sha256']))
    if rate!=12000:
        raise ValueError('invalid AM sampling rate')
    radio={}
    for arm,row in src['nov28'].items():
        track=wave(row)
        radio[arm]={str(a):metric.waveform_quality(track[a*32000:(a+19)*32000],am,a*50,0,-326) for a in (57,95)}
    for name in ('kss','seoul'):
        for ident,arms in groups[name].items():
            for arm in ('source','vocos'):
                if abs(arms[arm]['estoi']-prior[name][ident][arm]['estoi'])>1e-9:
                    raise ValueError('published baseline metric failed to reproduce')
    for a,b in [(57,76),(95,114)]:
        for arm in ('source','vocos'):
            if abs(radio[arm][str(a)]['fixed']-prior['radio'][f'{a}-{b}'][arm]['fixed'])>1e-9:
                raise ValueError('published radio control failed to reproduce')
    summaries={k:summarize(g) for k,g in groups.items()}
    gates=dict(all_cohorts=all(g['contextual_minus']['source']>0 for g in summaries.values()),
               mel_only=sum(g['contextual_minus']['local']>0 for g in summaries.values())>=2,
               real_passages=all(v['fixed']>radio['source'][k]['fixed'] and v['fixed']>v['shifted']
                                 for k,v in radio['contextual'].items()))
    return dict(forecasts_sha256=ctc.digest(OUT/'forecasts.json'),summary=summaries,radio=radio,
                clipping={name:{a:r['clipped']/r['samples'] for a,r in arms.items() if 'clipped' in r} for name,arms in src.items()},
                groups=groups,gates=gates,passes=all(gates.values()))


if __name__=='__main__':
    ctc.save(OUT/'results.json',score())
