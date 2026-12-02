"""Score the eleven released, Vocos and trajectory waveforms against fixed independent references."""
import argparse
from importlib.util import spec_from_file_location, module_from_spec
import json
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory

import numpy as np
import soundfile as sf
from threadpoolctl import threadpool_limits

HERE=Path(__file__).resolve().parent
spec=spec_from_file_location('registered_vocoder_evaluator', HERE.parent/'vocoder-spectrum/evaluate.py')
prev=module_from_spec(spec);spec.loader.exec_module(prev)
ROOT,FIELD=prev.ROOT,prev.FIELD
WORK=FIELD/'spectrum-trajectory'
FLEURS=FIELD/'korean-readback/bandwidth-control'
KSS=FIELD/'kss-readback-labelled'
PROTOCOL='e9c24a540b595ea88e26e84b8af93bdb33a4b4e2c39d2ca30cd10176ec13f0c7'
ORACLE='ddeb02a2c5ebad3eb092cd2aef8c0ee482980348b18ad2cb37c9ed60b0296500'
FORCED='4f22ca97c7f4c2ab8d85587b61bffd30acfe362aa8632feccdfe24b72afc3e59'
CHECK_EVALUATE='55a22288845c2380b341b5424a351d3ad816f67101ebe4c2640b3a34689f8dbf'
checked,read,digest=prev.checked,prev.read,prev.digest


def inventory(seal_file):
    checked(HERE/'protocol.md',PROTOCOL);checked(Path(prev.__file__),CHECK_EVALUATE)
    seal=read(seal_file);former=read(checked(prev.OLD/'sealed.json',prev.BASELINE))
    oracle=read(checked(prev.WORK/'information/sealed.json',ORACLE));forced=read(checked(FLEURS/'frozen.json',FORCED))
    if (seal['protocol_sha256']!=PROTOCOL or seal['baseline_seal_sha256']!=prev.BASELINE or seal['oracle_control_seal_sha256']!=ORACLE
            or set(seal['sources'])!={'fleurs','kss','nov28',*prev.HOLD}):
        raise ValueError('Unregistered test set')
    sources,levels={},{}
    for name,source in seal['sources'].items():
        files=source['files']; previous=(oracle['sources'][name]['files']['predicted'] if name in ('fleurs','kss') else former['sources'][name]['files']['vocos'])
        if set(files)!=set(prev.TREATMENTS) or files['prior']['sha256']!=previous['sha256']:
            raise ValueError('Incorrect prior Vocos or arm list')
        if name=='fleurs':
            item=forced['files']['waveform'];base=dict(path=str((FLEURS/item['path']).relative_to(ROOT)),sha256=item['sha256'],samples=forced['samples'])
        else:base=former['sources'][name]['files']['source']
        if source['shipped_wav_sha256']!=base['sha256'] or base['samples']!=source['words']*640:
            raise ValueError('Freshly regenerated shipping receiver differs from the original IQ estimate')
        checked(ROOT/source['shipped_file'],base['sha256'])
        base={**base,'saturated_samples':int(source['shipped_preclip'])}
        entries={'source':base,**files};source_levels={}
        for arm,r in entries.items():
            path=checked(ROOT/r['path'],r['sha256']); info=sf.info(path)
            if (r['samples']!=base['samples'] or (info.frames,info.channels,info.samplerate,info.subtype)!=(base['samples'],1,32000,'PCM_16')):
                raise ValueError(f'Incomplete signed waveform at {name}/{arm}')
            sample=prev.load_wave(path);rails=int(np.count_nonzero((sample==-32768)|(sample==32767)))
            if arm!='source' and (rails!=r['rail_samples'] or r['saturated_samples']>rails or r['saturated_samples']<0):
                raise ValueError('Incorrect rail count')
            rms=float(np.sqrt(np.mean((sample.astype(float)/32768.)**2)))
            source_levels[arm]=dict(samples=len(sample),rail_samples=rails,rms_dbfs=float(20*np.log10(rms)),
                saturated_samples=r.get('saturated_samples'),saturated_fraction=(r['saturated_samples']/len(sample) if 'saturated_samples' in r else None))
        sources[name]=entries;levels[name]=source_levels
    return sources,levels,forced


def authored(entries,ledger,stock,clean,metric,prior):
    waves={k:prev.load_wave(ROOT/r['path']) for k,r in entries.items()}
    result={}
    for i,(name,a,b,seed) in enumerate(ledger):
        cut=slice(a,b)
        row={arm:metric.quality(stock[cut],w[cut],seed) for arm,w in waves.items()}
        if clean is not None:
            for arm,w in waves.items():row[arm]['clean_estoi']=metric.quality(clean[cut],w[cut],seed)['estoi']
        if prior is not None:prev.verify_prior(row,prior[name])
        result[name]=row
    return result


def run(seal_file):
    files,levels,forced=inventory(seal_file)
    metric=prev.prior_scorer();old=read(checked(prev.OLD/'results.json',prev.PRIOR_SCORES))
    kss=read(checked(KSS/'frozen.json','288547af2ec4ce8b2689a83cca59fd742bd9a76676802c831bf95d9db313527d'))
    summary={}; scores={}
    for name,base,meta in [('kss',KSS,kss),('fleurs',FLEURS,forced)]:
        def ref(arm):
            r=meta['files'][arm];return prev.load_wave(checked(base/r['path'],r['sha256']))
        items=[(v['filename'],v['start_sample'],v['end_sample'],20261202+i) for i,v in enumerate(meta['utterances'])]
        if len(items)!=(32 if name=='kss' else 24):raise ValueError('Wrong authored readings')
        rows=authored(files[name],items,ref('stock'),ref('clean'),metric,old['kss'] if name=='kss' else None)
        if name=='fleurs':
            audio=read(checked(HERE.parent/'korean-readback/bandwidth-control/audio.json','8a990e5d309de87538c3bcbab504903f0918a22d5becbcf34a3b766c21256296'))
            for v in audio['utterances']:
                truth=v['forced']['arms']['waveform'];current=rows[v['filename']]['source']
                if (abs(current['estoi']-truth['estoi_vs_stock'])>1e-10 or abs(current['clean_estoi']-truth['estoi_vs_clean'])>1e-10):
                    raise ValueError('Forced FLEURS shipped result differs')
        scores[name]=rows;summary[name]=prev.summary(list(rows.values()))
    known=read(checked(HERE.parent/'waveform-speech-objective/level-calibration/fresh-eight.json','e68fc3087233acac3928ea90a538a969c98328057c833d4a3ea442c674a83249'))
    decoder=checked(ROOT/'work/evs_gcc_independent/EVS_dec',known['decoder_sha256']);seoul={}
    with TemporaryDirectory() as tmp:
        for r in known['sources']:
            who=r['source'];stream=checked(FIELD/'speaker-diversity/holdouts'/who/'speech.192',r['reference_stream_sha256']);dest=Path(tmp)/(who+'.pcm')
            subprocess.run([decoder,'-q','32',stream,dest],check=True,capture_output=True)
            ref=np.fromfile(checked(dest,r['reference_pcm_s16le_sha256']),'<i2')
            seoul.update(authored(files[who],[(who,0,len(ref),r['estoi_seed'])],ref,None,metric,old['seoul']))
    summary['seoul']=prev.summary(list(seoul.values()));scores['seoul']=seoul
    meta=read(checked(ROOT/'examples/receiver-control/estimated-speech/waveform-scores.json','1218b4054f60ef0aa36ae3848dde5c5412f448597b24e2207c0542aa6defc4d1'))
    am,rate=sf.read(checked(FIELD/'simulcast-validation/comparison/6100.wav',meta['am_sha256']))
    if rate!=12000 or am.ndim!=1:raise ValueError('Wrong AM clock')
    waves={k:prev.load_wave(ROOT/r['path']) for k,r in files['nov28'].items()}; radio={}
    for a,b in ((57,76),(95,114)):
        key=f'{a}-{b}';row={k:metric.waveform_quality(w[a*32000:b*32000],am,a*50,0,-326) for k,w in waves.items()}
        prev.verify_prior(row,old['radio'][key],True);radio[key]=row
    radio_pass={k:v['candidate']['fixed']-v['source']['fixed']>=.005 for k,v in radio.items()}
    authored_pass={k:s['candidate_minus']['source']>=.01 for k,s in summary.items()}
    gates={**{k+'_release':v for k,v in authored_pass.items()}, **{k+'_broadcast':v for k,v in radio_pass.items()},
        **{k+'_controls':all(s['candidate_minus'][a]>0 for a in ('static','shuffled')) for k,s in summary.items()},
        'seoul_within_six_db':all(abs(row['candidate']['level_db'])<=6 for row in seoul.values()),
        'saturation':all(v['candidate']['saturated_fraction']<.01 for v in levels.values())}
    return dict(protocol_sha256=PROTOCOL,code_sha256=digest(Path(__file__)),seal_sha256=digest(seal_file),
           fixed_comparator_seals=dict(neural_vocoder=prev.BASELINE,information=ORACLE,forced_fleurs=FORCED),
           reference_start_seconds=-5.26-326/12800,shift_control_seconds=5, verified_sources=11,
           summary=summary,sources=scores,radio=radio,full_levels=levels,
           gates=gates,passes=all(gates.values()),trigger_authored_asr=any(authored_pass.values()) or any(radio_pass.values()),
           trigger_broadcast_asr=all(radio_pass.values()))


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--seal',type=Path,default=WORK/'sealed.json')
    p.add_argument('--output',type=Path,default=HERE/'acoustic.json');a=p.parse_args()
    with threadpool_limits(limits=1):r=run(a.seal)
    with a.output.open('x') as handle:json.dump(r,handle,indent=2,allow_nan=False);handle.write('\n')
