"""Compare the pretrained restoration waveforms to independent Korean speech and radio."""
from importlib.util import module_from_spec,spec_from_file_location
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory

import numpy as np
import soundfile as sf

from enhance import FIELD,HERE,OUT,ROOT,checked,digest,read,save

spec=spec_from_file_location('speech_metrics',HERE.parent/'vocoder-spectrum/evaluate.py')
previous=module_from_spec(spec)
spec.loader.exec_module(previous)
METRIC=previous.prior_scorer()
ARMS=('source','selected','full')


def score_rows(tracks,ref,spans):
    return {name:{a:METRIC.quality(ref[start:end],w[start:end],seed) for a,w in tracks.items()}
            for name,start,end,seed in spans}


def summarize(rows):
    result={}
    for arm in ARMS:
        vals=np.array([row[arm]['estoi'] for row in rows.values()])
        diff=vals-np.array([row['source']['estoi'] for row in rows.values()])
        result[arm]=dict(median=float(np.median(vals)),paired_median=float(np.median(diff)),
                         improved=int((diff>1e-12).sum()),threshold_060=int((vals>=.60).sum()))
    return result


def score():
    sealed=read(OUT/'forecast.json')
    fit=read(checked(OUT/'calibration.json',sealed['calibration_sha256']))
    if set(sealed['sources'])!={'kss','fleurs','nov28',*previous.HOLD}:
        raise ValueError('incomplete evaluation')
    def tracks(name):
        arms=sealed['sources'][name]
        if set(arms)!=set(ARMS):
            raise ValueError('missing output or source')
        return {a:previous.load_wave(checked(ROOT/row['path'],row['sha256'])) for a,row in arms.items()}
    groups={}
    for name,folder in [('kss',FIELD/'kss-readback-labelled'),('fleurs',FIELD/'korean-readback/bandwidth-control')]:
        meta=read(folder/'frozen.json')
        r=meta['files']['stock']
        stock=previous.load_wave(checked(folder/r['path'],r['sha256']))
        spans=[(u['filename'],u['start_sample'],u['end_sample'],20261202+i) for i,u in enumerate(meta['utterances'])]
        groups[name]=score_rows(tracks(name),stock,spans)
    known=read(checked(HERE.parent/'waveform-speech-objective/level-calibration/fresh-eight.json',
                       'e68fc3087233acac3928ea90a538a969c98328057c833d4a3ea442c674a83249'))
    decoder=checked(ROOT/'work/evs_gcc_independent/EVS_dec',known['decoder_sha256'])
    groups['seoul']={}
    with TemporaryDirectory() as tmp:
        for r in known['sources']:
            name=r['source']
            stream=checked(FIELD/'speaker-diversity/holdouts'/name/'speech.192',r['reference_stream_sha256'])
            path=Path(tmp)/(name+'.pcm')
            subprocess.run([decoder,'-q','32',stream,path],check=True,capture_output=True)
            ref=np.fromfile(checked(path,r['reference_pcm_s16le_sha256']),'<i2')
            groups['seoul'].update(score_rows(tracks(name),ref,[(name,0,len(ref),r['estoi_seed'])]))
    history=read(checked(previous.OLD/'results.json',previous.PRIOR_SCORES))
    for name in ('seoul','kss'):
        for rid,arms in groups[name].items():
            if abs(arms['source']['estoi']-history[name][rid]['source']['estoi'])>1e-9:
                raise ValueError('different packaged comparison')
    info=read(ROOT/'examples/receiver-control/estimated-speech/waveform-scores.json')
    ref,rate=sf.read(checked(FIELD/'simulcast-validation/comparison/6100.wav',info['am_sha256']))
    if rate!=12000:
        raise ValueError('unexpected radio clock')
    radio={}
    for arm,wave in tracks('nov28').items():
        radio[arm]={str(a):METRIC.waveform_quality(wave[a*32000:(a+19)*32000],ref,a*50,0,-326) for a in (57,95)}
    summary={name:summarize(rows) for name,rows in groups.items()}
    clipping={n:{a:v['clipped']/v['samples'] for a,v in arms.items() if a!='source'} for n,arms in sealed['sources'].items()}
    passing={}
    for arm in ('selected','full'):
        passing[arm]=(all(s[arm]['paired_median']>0 for s in summary.values())
                      and max(summary['kss'][arm]['paired_median'],summary['fleurs'][arm]['paired_median'])>=.01
                      and all(v['fixed']>radio['source'][name]['fixed'] and v['fixed']>v['shifted'] for name,v in radio[arm].items())
                      and max(v[arm] for v in clipping.values())<.01)
    return dict(forecast_sha256=digest(OUT/'forecast.json'),selected_dose=fit['dose'],summary=summary,
                current_radio=radio,clipping=clipping,passes=passing,authored=groups)


if __name__=='__main__':
    save(OUT/'score.json',score())
