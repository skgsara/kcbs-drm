"""Evaluate six frozen receiver-side forecasts and their oscillator output without tuning."""
import argparse
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

import numpy as np
from scipy.io import wavfile

import fit
from corpus import BASE, ROOT, digest, raw, write_json
from score import acoustic, chroma

ARMS=('natural','synthetic')
MIXED_CUTS={'quartet':(0,620),'djembe':(1180,1620),'choir':(2440,3180),'nocturne':(3560,4100)}
FRESH_CUTS={s:(1000*i,1000*(i+1)) for i,s in enumerate(('harpsichord','saxophone','marimba','mandolin'))}


def freeze(folder):
    fit.prior.verified(fit.HERE/'protocol.md',fit.PROTOCOL)
    seal=json.loads((folder/'seal.json').read_bytes())
    sources=seal['sources']
    if (seal['protocol_sha256']!=fit.PROTOCOL or seal['model_code_sha256']!=digest(fit.HERE/'fit.py') or
            seal['donor_registry_sha256']!=fit.prior.DONORS or seal['synthetic_seal_sha256']!=fit.OLD_SEAL or
            len(seal['training'])!=7 or set(sources)!={'3205','6140','mixed-a','mixed-b','fresh-a','fresh-b'}):
        raise ValueError('Complete frozen forecasts required')
    data={}
    for name,row in sources.items():
        with np.load(fit.prior.verified(folder/row['file'],row['sha256']),allow_pickle=False) as z:
            data[name]={k:z[k] for k in z.files}
        for k,v in data[name].items():
            if raw(v)!=row['arrays'][k]:raise ValueError('Unmatched archive content')
        for a in ARMS:
            p,y=data[name][a],data[name][a+'_pcm']
            if p.shape!=(row['frames'],12) or np.min(p)<0 or not np.allclose(p.sum(axis=1),1) or y.shape!=(len(p),640) or y.dtype!=np.int16:
                raise ValueError('Invalid class forecast or waveform')
    for n,m in (('mixed-a','mixed-b'),('fresh-a','fresh-b'),('3205','6140')):
        for k in data[m]:
            np.testing.assert_array_equal(data[n][k],data[m][k])
    return seal,data


def baseline(seal,dataset,oldname):
    is_fresh=dataset.startswith('fresh')
    path=BASE/'music-donor-spectrum'/('calibration/forecasts' if is_fresh else 'forecasts')
    pin=('a4ce63090d0add7f2751a106ed224cff61f9711a1f146a07a045a7d1667020cb' if is_fresh else
         '4fbd0911621964331c3f18b2599508ef483d2685ab58590e205d6266b12ee0e9')
    r=fit.load(path/'seal.json',pin)['sources'][oldname]
    if r['words_sha256']!=seal['sources'][dataset]['words_sha256'] and dataset not in ('3205','6140'):
        raise ValueError('Coarse model used different observed words')
    with np.load(fit.prior.verified(path/r['file'],r['sha256'])) as z:
        coords=z['coordinates'];wave=z['previous' if is_fresh else 'candidate']
    return coords,wave


def recording_hashes():
    donor=fit.load(BASE/'music-donor-spectrum/donors/manifest.json',fit.prior.DONORS)['sources']
    a1=fit.load(fit.HERE.parents[1]/'tcx-ltp-pitch/result.json','3f61caa645bcb98561a0e68c0a21990e8d026d6baf86fe9fbc650ce5e171a1dd')['music']
    donors={n:(a1[n] if n.startswith('librosa-') else r['original_source_record'])[
        'source_sha256' if n.startswith('librosa-') else 'original_sha256'] for n,r in donor.items()}
    mixed=fit.load(fit.MONTAGE/'seal.json',fit.MONTAGE_PIN)
    generation=fit.load(fit.MONTAGE/'generation.json',mixed['generation_sha256'])
    fresh=fit.load(fit.FRESH/'transmitter.json',fit.FRESH_PIN)
    fresh_sources=fit.load(fit.HERE.parents[1]/'music-donor-spectrum/calibration/fresh-sources.json',fresh['sources_sha256'])
    tests={}
    for s in generation['segments']:
        if s['kind']=='music':
            name=s['source']
            if MIXED_CUTS[name]!=(s['start_word'],s['end_word']):raise ValueError('Changed music cut')
            file,=(fit.MONTAGE/'sources').glob(name+'.*')
            tests[name]=digest(fit.prior.verified(file,s['source_sha256']))
    for n,s in fresh_sources.items():
        tests[n]=digest(fit.prior.verified(fit.FRESH.parent/'sources'/s['file'],s['sha256']))
    if len(set(donors.values())|set(tests.values()))!=15:
        raise ValueError('Training/held-out original recordings overlap')
    return dict(training=donors,test=tests)


def sound_score(ref,pcm):
    est=chroma.chroma(pcm.ravel())
    summary=chroma.compare(ref,est)
    return dict(passes=summary['passes_pitch_class_test'],active=summary['eligible_chroma_frames'],pitch_frames=len(est['pitch']),
                present=int(est['present'].sum()),chroma_change=summary['chroma_change'],dominant_class_agreement=summary['dominant_class_agreement'])


def evaluate(data,ref,y,ix):
    target=chroma.chroma(ref[ix].ravel())
    return dict(frames=len(ix),stock_pcm_sha256=raw(ref[ix]),
                probability={a:acoustic(target,data[a][ix]) for a in ARMS},
                waveform={**{a:sound_score(target,data[a+'_pcm'][ix]) for a in ARMS},'packaged':sound_score(target,y[ix])},
                signed_pcm_sha256={**{a:raw(data[a+'_pcm'][ix]) for a in ARMS},'packaged':raw(y[ix])})


def save_wave(folder,name,wave):
    path=folder/(name+'.wav')
    wavfile.write(path,32000,wave.ravel())
    rate,audio=wavfile.read(path)
    if rate!=32000 or audio.dtype!=np.int16:
        raise ValueError('Unexpected listening sample format')
    np.testing.assert_array_equal(wave.ravel(),audio)
    return dict(file=path.name,sha256=digest(path),signed_pcm_sha256=raw(wave))


def history_reference():
    tool=fit.HERE.parents[1]/'on-air-music-quality'
    code=("from evaluate import reference\nimport numpy as np,sys,json\n"
          "coords,_,pcm,_,_,meta=reference()\nnp.savez(sys.argv[1],coords=coords,pcm=pcm)\nprint(json.dumps(meta))")
    with TemporaryDirectory() as d:
        p=Path(d)/'reference.npz'
        run=subprocess.run([sys.executable,'-B','-c',code,p],cwd=tool,capture_output=True,check=True,text=True)
        with np.load(p) as z:
            return z['coords'],z['pcm'],json.loads(run.stdout)


def run(folder,listen):
    seal,data=freeze(folder)
    origins=recording_hashes()
    mixed_ref=fit.load(fit.MONTAGE/'reference.json','e1047fd0f94733ae28711f88825ca1b640204f9818c3b1a867a66d5e00d68f8f')
    mixed=np.load(fit.prior.verified(fit.MONTAGE/mixed_ref['stock_file'],mixed_ref['stock_sha256'])).reshape(4680,640)
    if raw(mixed)!=mixed_ref['stock_pcm_sha256']:raise ValueError('Stock mixed PCM differs')
    tx=fit.load(fit.FRESH/'transmitter.json',fit.FRESH_PIN)
    stream=fit.prior.verified(fit.FRESH/'programme.192',tx['stream_sha256'])
    with TemporaryDirectory() as d:
        path=Path(d)/'fresh.pcm'
        decoder=fit.prior.verified(ROOT/'work/evs_gcc_independent/EVS_dec','e07384175dad995379fb738a79e949cd2d25b002f65ad0fa6bda6b8f7a1f0184')
        subprocess.run([decoder,'-q','32',stream,path],capture_output=True,check=True)
        fresh=np.fromfile(path,'<i2').reshape(4000,640)
    registered=fit.load(fit.HERE.parents[1]/'music-donor-spectrum/calibration/results.json','0dad69413741d1ca04b9d82ad5f957719d9aacf9012981b3a8de4a9f1f61eef8')
    if raw(fresh)!=registered['fresh_stock_sha256']:
        raise ValueError('Fresh full-history stock PCM differs')
    sounds={}
    if listen:listen.mkdir(parents=True,exist_ok=True)
    cases={}
    for dataset,oldname,ref,cuts in [('mixed-a','montage-a',mixed,MIXED_CUTS),('fresh-a','fresh-a',fresh,FRESH_CUTS)]:
        coords,y=baseline(seal,dataset,oldname)
        np.testing.assert_array_equal(coords,data[dataset]['coords'])
        for s,(a,b) in cuts.items():
            ix=np.arange(a,b)
            cases[s]=evaluate(data[dataset],ref,y,ix)
            if listen:sounds[s]=save_wave(listen,s+'-natural-pitch-classes',data[dataset]['natural_pcm'][ix])
    gates={}
    for tag,comp in (('probability','synthetic'),('waveform','packaged')):
        passing=[n for n,c in cases.items() if c[tag]['natural']['passes']]
        gains=[c[tag]['natural']['chroma_change']['aligned']-c[tag][comp]['chroma_change']['aligned'] for c in cases.values()]
        med=float(np.median(gains))
        gates[tag]=dict(passing_recordings=passing,median_paired_change_gain=med,comparison=comp,
                        passes=bool(len(passing)>=4 and set(passing)&MIXED_CUTS.keys() and set(passing)&FRESH_CUTS.keys() and med>0))
    radio=dict(independent_receivers_equal=True,reference_opened=False)
    if all(g['passes'] for g in gates.values()):
        ids,pcm,meta=history_reference()
        coords,y=baseline(seal,'3205','3205')
        grid=data['3205']['coords']
        p=np.searchsorted(ids,grid);q=np.searchsorted(coords,grid)
        np.testing.assert_array_equal(ids[p],grid);np.testing.assert_array_equal(coords[q],grid)
        r=evaluate(data['3205'],pcm.reshape(-1,640)[p],y[q],np.arange(len(grid)))
        radio.update(reference_opened=True,stock=meta,result=r)
        if listen and r['waveform']['natural']['passes']:
            sounds['nov27']=save_wave(listen,'nov27-synthesized-pitch-classes',data['3205']['natural_pcm'])
    return dict(protocol_sha256=fit.PROTOCOL,forecast_seal_sha256=digest(folder/'seal.json'),scoring_code_sha256=digest(Path(__file__)),
                original_recordings=origins,mixed_stock_sha256=raw(mixed),fresh_stock_sha256=raw(fresh),
                held_out=cases,gates=gates,radio=radio,listening=sounds)


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--forecasts',type=Path,default=fit.WORK/'forecasts')
    parser.add_argument('--listen',type=Path,default=fit.WORK/'listening')
    parser.add_argument('--out',type=Path,default=fit.HERE/'results.json')
    args=parser.parse_args()
    write_json(args.out,run(args.forecasts,args.listen))
