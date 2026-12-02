"""Score the unchanged Korean-fold correction on four unseen Seoul speakers' IQ."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

import numpy as np
from scipy.io import wavfile
from scipy.signal import lfilter, resample_poly

HERE=Path(__file__).resolve().parent
ACOUSTICS=HERE.parent
sys.path.insert(0,str(ACOUSTICS/'partial-speech-rf'))
from render import causal, fusion, ordered_excitation, read_test_projection, spectral

ROOT=ACOUSTICS.parents[2]
N=3000
SPEAKERS=('s02','s11','s27','s36')
digest=causal.file_hash


def carrier_from_iq(words,weights):
    known=np.broadcast_to(causal.VISIBLE,words.shape)
    excitation,eligible=ordered_excitation(words,known)
    x=causal.training_features(words)[eligible]
    x=np.clip((x-weights['lpc_mean'])/weights['lpc_scale'],-8,8)
    predicted=np.clip((x-weights['lpc_center']) @ weights['lpc_coeff']+weights['lpc_intercept'],
                      weights['lpc_low'],weights['lpc_high'])
    filters=np.zeros((len(words),4,17))
    filters[...,0]=1
    filters[eligible]=causal.step_up(np.clip(np.tanh(predicted.reshape(-1,4,16)),-.995,.995))
    with TemporaryDirectory() as tmp:
        render=causal.native_render(Path(tmp))
        pcm=resample_poly(lfilter([1.],[1.,-.68],render(excitation,filters)),5,2)
    return pcm,eligible


def measure(wave,pcm,ordinal):
    if wave.shape!=pcm.shape or not np.isfinite(wave).all():
        raise ValueError('invalid Seoul output')
    np.random.seed(20261202+ordinal)
    return dict(estoi=float(causal.stoi(pcm,wave,32000,extended=True)),
                rms_dbfs=float(10*np.log10(np.mean((wave/32768.)**2))),
                above_full_scale=int(np.sum(np.abs(wave)>32768)),
                peak_full_scale=float(np.max(np.abs(wave))/32768),wave_sha256=causal.wave_hash(wave))


def run(work,iq_root,old_model,output):
    if digest(old_model)!=json.loads((ACOUSTICS/'partial-speech-rf/model.json').read_bytes())['model_sha256']:
        raise ValueError('unexpected English donor acoustic model')
    public={r['speaker']:r for r in json.loads((ACOUSTICS/'seoul-temporal/receipt.json').read_bytes())['training_sources']}
    previous=json.loads((ACOUSTICS/'korean-word-rf/waveform/result.json').read_bytes())['speakers']
    reports=[]
    for order,person in enumerate(SPEAKERS):
        native=iq_root/person/'rx/native'
        _,words=read_test_projection(native)
        with np.load(old_model,allow_pickle=False) as weights:
            carrier,eligible=carrier_from_iq(words,weights)
        old_render=json.loads((iq_root/person/'rx/rendered/render.json').read_bytes())
        if causal.wave_hash(carrier)!=old_render['carrier_sha256']:
            raise ValueError('did not reproduce the original full IQ carrier')
        carrier,eligible=carrier[:N*640],eligible[:N]
        bands={'ridge':np.load(work/'ridge/fold-0'/(person+'.npy'),allow_pickle=False)}
        with np.load(work/'models'/(person+'.npz'),allow_pickle=False) as z:
            bands.update({k:z[k] for k in ('intelligibility','mse')})
        perm=np.arange(N)
        mode=words[:N,0]
        for m in np.unique(mode):
            ix=np.flatnonzero(mode==m)
            perm[ix]=np.random.default_rng([20261231,764,order,int(m)]).permutation(ix)
        bands['shuffle']=bands['intelligibility'][perm]
        outputs={}
        for key,b in bands.items():
            if b.shape!=(N,32):
                raise ValueError('wrong held-out projection duration')
            outputs[key]=fusion.synthesize(b,carrier,eligible,0)[0]['normalized']
        # The 60s renderer uses the same seed, input context and carrier. Only the
        # final carrier analysis window and its overlap need later context.
        _,archived=wavfile.read(iq_root/person/'rx/rendered/ordered.wav',mmap=True)
        np.testing.assert_array_equal((outputs['ridge'][:-960]/32768.).astype(np.float32),archived[:N*640-960])

        # Only after all prospective outputs exist open the historical stock source.
        source=ROOT/'work/dec01-iq/seoul-speech/prepared'/person/'speech.192'
        if digest(source)!=public[person]['stream_sha256']:
            raise ValueError('wrong comparison encoding')
        with TemporaryDirectory() as tmp:
            raw=Path(tmp)/'stock.pcm'
            subprocess.run([ROOT/'work/evs_gcc_independent/EVS_dec','-q','32',source,raw],check=True,capture_output=True)
            if digest(raw)!=public[person]['stock_pcm_sha256']:
                raise ValueError('stock reference differs')
            ref=np.fromfile(raw,'<i2',count=640*(N+1))
        truth=spectral.spectral_labels(ref)[:N]
        pcm=ref[:640*N].astype(np.float64)
        outputs['true_bands']=fusion.synthesize(truth,carrier,eligible,0)[0]['normalized']
        reports.append(dict(speaker=person,samples=len(pcm),iq_sha256=previous[person]['iq_sha256'],
            projection_sha256=digest(native/'direct-slots.npz'),original_240s_carrier_sha256=old_render['carrier_sha256'],
            original_240s_stock_pcm_sha256=public[person]['stock_pcm_sha256'],prior_ridge_matched_samples=len(pcm)-960,
            arms={k:measure(v,pcm,order) for k,v in outputs.items()}))
    keys=tuple(reports[0]['arms'])
    scores={k:np.asarray([r['arms'][k]['estoi'] for r in reports]) for k in keys}
    result=dict(folds=reports, median_estoi={k:float(np.median(s)) for k,s in scores.items()},
                median_paired_candidate_gain={k:float(np.median(scores['intelligibility']-v)) for k,v in scores.items()
                                             if k!='intelligibility'},scorer_sha256=digest(Path(__file__)))
    with output.open('x') as out:
        json.dump(result,out,indent=2,allow_nan=False)
        out.write('\n')


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('work',type=Path)
    p.add_argument('iq_root',type=Path)
    p.add_argument('frozen_model',type=Path)
    p.add_argument('output',type=Path)
    a=p.parse_args()
    run(a.work,a.iq_root,a.frozen_model,a.output)
