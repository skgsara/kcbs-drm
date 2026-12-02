"""Measure speech-filter motion and acoustic resonances on source-disjoint A1 folds."""
import argparse
import importlib.util
import json
from pathlib import Path
from tempfile import TemporaryDirectory

import numpy as np
from scipy.signal import lfilter,resample_poly
from threadpoolctl import threadpool_limits

from model import endpoint_formants, infer, lsp_to_lpc, pcm_formants, subframe_filters
from prepare import ACOUSTICS, CACHE, HERE, ROOT, digest

spec=importlib.util.spec_from_file_location('endpoint_trajectory_input',ACOUSTICS/'voiced-pitch/trajectory/waveform/score.py')
trajectory=importlib.util.module_from_spec(spec)
spec.loader.exec_module(trajectory)
causal=trajectory.parent


def resonance_error(prediction,truth):
    missing=~np.isfinite(prediction)
    error=np.where(missing,3350.,np.abs(prediction-truth))
    return dict(windows=len(error),missing=missing.sum(axis=0).tolist(),median_abs_hz=np.median(error,axis=0).tolist(),
                mean_abs_hz=error.mean(axis=0).tolist())


def references(s,pcm):
    at=np.flatnonzero((s['mode'] & 0xfc)==0x58)
    ref=endpoint_formants(s['truth'][at])
    ok=np.isfinite(ref).all(axis=1)
    stock=(at[ok],ref[ok])

    v=(s['mode'] & 0xfc)==0x58
    centers=np.flatnonzero(v[:-2] & v[1:-1] & v[2:])+1
    corr,peaks,active=trajectory.voiced.autocorrelation(pcm,centers)
    keep=active & (corr[np.arange(len(centers)),peaks]>=.60)
    at,formants=pcm_formants(pcm,centers[keep])
    measurable=np.isfinite(formants).all(axis=1)
    return stock,(at[measurable],formants[measurable])


def waveform(i,source,pred,pcm,folder,baseline,reference):
    words=causal.direct_words(CACHE/reference['target']/'speech.192')
    exc,counts=trajectory.drive(words,i,baseline)
    if causal.wave_hash(exc['ordered'])!=folder['arms']['predicted']['ordered']['excitation_sha256']:
        raise ValueError('ordered pulse waveform differs from prior')
    arms=dict(independent=pred['independent'],ordered=pred['ordered'],shuffled=pred['shuffled'],clean_endpoint=source['truth'])
    scores={}
    with TemporaryDirectory() as tmp:
        render=causal.native_render(Path(tmp))
        for name,freq in arms.items():
            co=subframe_filters(source,freq)
            wave=resample_poly(lfilter([1.],[1.,-.68],render(exc['ordered'],co)),5,2)
            if not np.isfinite(wave).all() or wave.shape!=pcm.shape:
                raise ValueError('invalid time-varying speech filter')
            np.random.seed(20261202+i)
            scores[name]=dict(estoi=float(causal.stoi(pcm.astype(float),wave,32000,extended=True)),
                              wave_sha256=causal.wave_hash(wave),filter_sha256=causal.wave_hash(co))
    return dict(arms=scores,ordered_excitation_sha256=causal.wave_hash(exc['ordered']))


def evaluate(directory,output):
    if digest(HERE/'protocol.md')!='c7dba50ee88841ccb904332b295de22fbc55020f2524f80a1d33232f74db7297':
        raise ValueError('protocol changed')
    physical=json.loads((directory/'physical.json').read_bytes())
    material=[]
    for r in physical['development']:
        archive=directory/(r['source']+'.npz')
        if digest(archive)!=r['archive_sha256']:
            raise ValueError('derived input hash changed')
        with np.load(archive,allow_pickle=False) as z:
            material.append({key:z[key] for key in z.files})
    measured=[]
    estimates=[]
    baseline=json.loads((ACOUSTICS/'pulse-lpc-waveform/voiced/result.json').read_bytes())['folds']
    prior=json.loads((ACOUSTICS/'voiced-pitch/trajectory/waveform/result.json').read_bytes())['folds']
    refs=json.loads((ACOUSTICS/'speech-endpoint-control/receipt.json').read_bytes())['folds']
    for i,s in enumerate(material):
        target=physical['development'][i]['source']
        pcm_path=CACHE/target/'clean.pcm'
        if digest(pcm_path)!=physical['development'][i]['matching_stock_pcm']:
            raise ValueError('held-out PCM differs')
        pcm=np.fromfile(pcm_path,'<i2')
        at=np.flatnonzero(s['layout']>=0)
        trace=np.fromfile(ROOT/'work/dec01-iq/speech-endpoint-control'/target/'filters.bin',causal.TRACE)
        chosen=trace[np.isin(trace['slot'],at)]
        np.testing.assert_array_equal(chosen['slot'],at)
        ours=lsp_to_lpc(np.cos(np.pi*s['truth'][at]/6400.))
        conversion_error=float(np.abs(ours-chosen['filter'][:,1]).max())
        if conversion_error>.005:
            raise ValueError(f'endpoint to LPC convention mismatch: {conversion_error}')
        pred,info=infer(material,i)
        estimates.append(pred)
        stock,acoustic=references(s,pcm)
        arms={}
        for k,v in pred.items():
            err=v[at]-s['truth'][at]
            arms[k]=dict(endpoint_rmse_hz=float(np.sqrt(np.mean(err**2))),
                         low_eight_rmse_hz=float(np.sqrt(np.mean(err[:,:8]**2))),
                         stock_formants=resonance_error(endpoint_formants(v[stock[0]]),stock[1]),
                         pcm_formants=resonance_error(endpoint_formants(v[acoustic[0]]),acoustic[1]),
                         endpoint_sha256=causal.wave_hash(v[at]))
        measured.append(dict(source=target,eligible_words=len(at),max_lpc_conversion_error=conversion_error,
                             **info,arms=arms,stock_reference_vs_pcm=resonance_error(endpoint_formants(s['truth'][acoustic[0]]),acoustic[1])))
        print(target,{k:round(v['endpoint_rmse_hz'],3) for k,v in arms.items()},flush=True)
    total=sum(r['eligible_words'] for r in measured)
    pooled={k:float(np.sqrt(sum(r['eligible_words']*r['arms'][k]['endpoint_rmse_hz']**2 for r in measured)/total))
            for k in measured[0]['arms']}
    improvement=1-pooled['ordered']/pooled['independent']
    gate=improvement>=.05 and all(r['arms']['ordered']['endpoint_rmse_hz']<r['arms']['independent']['endpoint_rmse_hz'] for r in measured)
    med={}
    if gate:
        for i,(r,s,pred) in enumerate(zip(measured,material,estimates,strict=True)):
            pcm=np.fromfile(CACHE/r['source']/'clean.pcm','<i2')
            r['waveform']=waveform(i,s,pred,pcm,prior[i],baseline[i],refs[i])
            print(r['source'],{k:round(v['estoi'],5) for k,v in r['waveform']['arms'].items()},flush=True)
        med={k:float(np.median([r['waveform']['arms'][k]['estoi'] for r in measured])) for k in measured[0]['waveform']['arms']}
    dep=[HERE/f for f in ('protocol.md','prepare.py','model.py','study.py')]
    dep+=[ACOUSTICS/'voiced-pitch/trajectory/waveform/score.py',ACOUSTICS/'voiced-pitch/trajectory/waveform/result.json',
          ACOUSTICS/'speech-endpoint-control/receipt.json']
    record=dict(folds=measured,pooled_endpoint_rmse_hz=pooled,paired_pooled_fractional_reduction=improvement,
                waveform_test_eligible=gate,median_waveform_estoi=med,physical_receipt_sha256=digest(directory/'physical.json'),
                sha256={str(p.relative_to(ROOT)):digest(p) for p in dep})
    with output.open('x') as file:
        json.dump(record,file,indent=2,allow_nan=False)
        file.write('\n')


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('inputs',type=Path)
    p.add_argument('output',type=Path)
    a=p.parse_args()
    with threadpool_limits(limits=1):
        evaluate(a.inputs,a.output)
