"""Score sealed authored spectral controls on the unchanged KSS and forced-FLEURS speech clocks."""
import argparse
from concurrent.futures import ProcessPoolExecutor
from hashlib import file_digest
import json
from pathlib import Path
import sys

import numpy as np
from scipy.io import wavfile
from pystoi import stoi
from threadpoolctl import threadpool_limits

HERE = Path(__file__).resolve().parent
STUDIES = HERE.parents[1]
ROOT = STUDIES.parents[2]
FIELD = ROOT / 'work/dec02-spectrum'
WORK = FIELD / 'vocoder-spectrum/information'
RATE = 32000
PROTOCOL = '59d263c92cbe1f6b8d97c38cb67ebcf582357bda4aebb93263639bfb03357665'
PRIMARY = ('coarse12','fine12','coarse24','fine24','low','mid','high','full')
ARMS = ('predicted','full','full_shuffle','phase_only','stock_vocos','coarse12','coarse12_shuffle',
        'fine12','fine12_shuffle','coarse24','coarse24_shuffle','fine24','fine24_shuffle','low','low_shuffle',
        'mid','mid_shuffle','high','high_shuffle','coarse24_stockphase','fine24_stockphase')
sys.path.insert(0,str(STUDIES/'waveform-speech-objective'))
import estoi
SOURCE_SEALS = {
    'kss': (FIELD/'kss-readback-labelled/frozen.json','288547af2ec4ce8b2689a83cca59fd742bd9a76676802c831bf95d9db313527d',32),
    'fleurs': (FIELD/'korean-readback/bandwidth-control/frozen.json','4f22ca97c7f4c2ab8d85587b61bffd30acfe362aa8632feccdfe24b72afc3e59',24),
}


def digest(path):
    with path.open('rb') as f:
        return file_digest(f,'sha256').hexdigest()


def checked(path, sha):
    if digest(path) != sha:
        raise ValueError('different file checksum: '+str(path))
    return path


def read(path):
    return json.loads(path.read_bytes())


def archive_files(name):
    path, fingerprint, count = SOURCE_SEALS[name]
    old = read(checked(path,fingerprint))
    if old['sample_rate'] != RATE or len(old['utterances']) != count:
        raise ValueError('different native speech clock or cohort')
    bounds = [(u['filename'],u['start_sample'],u['end_sample']) for u in old['utterances']]
    files = {k:checked(path.parent/v['path'],v['sha256']) for k,v in old['files'].items()}
    return old['samples'], bounds, files


def load_wave(path, samples):
    rate,pcm = wavfile.read(path,mmap=True)
    if rate != RATE or pcm.shape != (samples,) or pcm.dtype != np.int16:
        raise ValueError('expected a complete mono signed 32 kHz WAV: '+str(path))
    return pcm


def measure(ref, estimate, seed):
    np.random.seed(seed)
    return float(stoi(ref,estimate,RATE,extended=True))


def fixed_estoi(metric, estimated_10k):
    # Exact forward calculation of the published 32 kHz metric. Reuse the
    # reference silence mask, jitter and target normalization across all arms.
    if not metric.usable:
        return 1e-5
    _,_,segments=metric.analyze(estimated_10k)
    first,_=estoi.normalize(segments,metric.row_noise,2)
    units,_=estoi.normalize(first,metric.col_noise,1)
    return float((metric.target*units).sum()/(len(segments)*estoi.N))


def rms(x):
    return float(np.sqrt(np.mean(np.square(x,dtype=np.float64))))


def level(value, reference):
    return float(20*np.log10(value/reference))


def row(job):
    index, key, a, b, files, controls, samples = job
    waves={k:load_wave(v,samples)[a:b] for k,v in files.items()}
    clean=load_wave(controls['clean'],samples)[a:b].astype(np.float64)
    stock=load_wave(controls['stock'],samples)[a:b].astype(np.float64)
    cs,ss=rms(clean),rms(stock)
    seed=20261202+index
    s_metric=estoi.Estoi(stock,seed)
    c_metric=estoi.Estoi(clean,seed)
    arms={}
    for name,pcm in waves.items():
        signed=pcm.astype(np.float64)
        amp=rms(signed)
        at_10k=estoi.resample(signed)
        stock_value=fixed_estoi(s_metric,at_10k)
        clean_value=fixed_estoi(c_metric,at_10k)
        if name=='released' or (index==0 and name in ('predicted','full','stock_vocos','high')):
            if (abs(stock_value-measure(stock,signed,seed))>1e-10
                    or abs(clean_value-measure(clean,signed,seed))>1e-10):
                raise ValueError('cached eSTOI differs from original PySTOI on '+name)
        arms[name]=dict(estoi_vs_stock=stock_value,
                        estoi_vs_clean=clean_value,
                        rms_pcm_units=amp,rms_dbfs=level(amp,32768),rms_db_vs_stock=level(amp,ss),
                        rms_db_vs_clean=level(amp,cs),pcm_peak=int(np.max(np.abs(signed))),
                        pcm_rail_samples=int(np.count_nonzero((pcm==-32768)|(pcm==32767))),
                        symmetric_rail_samples=int(np.count_nonzero(np.abs(signed)>=32767)))
    return dict(index=index,filename=key,start_sample=a,end_sample=b,samples=b-a,
                stock_rms_pcm_units=ss,clean_rms_pcm_units=cs,
                stock_vs_clean_estoi=measure(clean,stock,20261202+index),arms=arms)


def summarize(rows, arm, full_file, samples, saturated):
    values=[r['arms'][arm] for r in rows]
    pcm=load_wave(full_file,samples)
    result=dict(
        median_estoi_vs_stock=float(np.median([v['estoi_vs_stock'] for v in values])),
        median_estoi_vs_clean=float(np.median([v['estoi_vs_clean'] for v in values])),
        reached_060_vs_stock=sum(v['estoi_vs_stock']>=.60 for v in values),
        reached_060_vs_clean=sum(v['estoi_vs_clean']>=.60 for v in values),
        median_rms_db_vs_stock=float(np.median([v['rms_db_vs_stock'] for v in values])),
        utterances_within_6db_stock=sum(abs(v['rms_db_vs_stock'])<=6 for v in values),
        scored_rail_samples=sum(v['pcm_rail_samples'] for v in values),
        full_pcm_rms=rms(pcm),full_samples=samples,
        full_rail_samples=int(np.count_nonzero((pcm==-32768)|(pcm==32767))),
        full_wave_sha256=digest(full_file))
    if saturated is not None:
        result.update(full_saturated_samples=int(saturated),full_saturated_fraction=saturated/samples)
    return result


def paired(rows, arm, control, field, seed):
    delta=np.array([r['arms'][arm][field]-r['arms'][control][field] for r in rows])
    rng=np.random.default_rng(seed)
    draws=rng.integers(len(rows),size=(10000,len(rows)))
    return dict(median=float(np.median(delta)),positive=int((delta>0).sum()),
                paired_95pct_interval=np.percentile(np.median(delta[draws],axis=1),[2.5,97.5]).tolist())


def earlier_checks(name, rows, files):
    if name == 'kss':
        previous = read(checked(FIELD/'neural-vocoder/results.json',
            'e57bd6be9b6d016744a6ddcc42a44a9c3074df0712f99743530638fb60327dfc'))['kss']
        delivery = read(checked(FIELD/'neural-vocoder/sealed.json',
            '52427896e52a201fc24e92c77e39af4b3505937cddef15d255d28a98f8f28ab6'))['sources']['kss']['files']
        stock = read(checked(FIELD/'neural-vocoder/stock.json',
            'f58e025c3dbd881516253abb77ac7c711ad80d9a9a128e7689f33df9b27bc68c'))['files']
        for arm,pin in [('predicted',delivery['vocos']['sha256']),('released',delivery['source']['sha256']),
                       ('stock_vocos',stock['vocos']['sha256'])]:
            checked(files[arm],pin)
        errs=[]
        for arm,old_name in [('released','source'),('predicted','vocos'),('stock_vocos','stock_vocos')]:
            for r in rows:
                x=r['arms'][arm]
                y=previous[r['filename']][old_name]
                errs.extend([abs(x['estoi_vs_stock']-y['estoi']),abs(x['rms_db_vs_stock']-y['level_db'])])
    else:
        past=read(checked(STUDIES/'korean-readback/bandwidth-control/audio.json',
            '8a990e5d309de87538c3bcbab504903f0918a22d5becbcf34a3b766c21256296'))['utterances']
        errs=[]
        for r,prior in zip(rows,past,strict=True):
            if r['filename']!=prior['filename'] or r['start_sample']!=prior['start_sample'] or r['end_sample']!=prior['end_sample']:
                raise ValueError('different forced-FLEURS enrollment')
            x=r['arms']['released']
            y=prior['forced']['arms']['waveform']
            errs.extend([abs(x['estoi_vs_stock']-y['estoi_vs_stock']),abs(x['estoi_vs_clean']-y['estoi_vs_clean']),
                         abs(x['rms_db_vs_stock']-y['pcm_level']['rms_db_vs_stock'])])
    if max(errs)>1e-10:
        raise ValueError('previously published endpoints did not reproduce')
    return dict(maximum_published_estoi_or_db_difference=max(errs), comparisons=len(errs))


def cohort(name, record, workers):
    samples,bounds,controls=archive_files(name)
    if record['old_seal_sha256']!=SOURCE_SEALS[name][1] or any(not key for key,_,_ in bounds):
        raise ValueError('upstream enrolment or playback seal differs')
    specs=record['files']
    if set(specs)!=set(ARMS):
        raise ValueError('unregistered or absent arms')
    files={'released':controls['waveform']}
    saturated={'released':None}
    for arm in ARMS:
        v=specs[arm]
        p=checked(ROOT/v['path'],v['sha256'])
        pcm=load_wave(p,samples)
        if v['samples']!=samples or int(np.count_nonzero((pcm==32767)|(pcm==-32768)))!=v['rail_samples']:
            raise ValueError('invalid registered sample or rail count for '+arm)
        files[arm]=p
        saturated[arm]=v['saturated_samples']
    jobs=[(i,key,a,b,files,controls,samples) for i,(key,a,b) in enumerate(bounds)]
    with ProcessPoolExecutor(max_workers=workers) as pool:
        rows=list(pool.map(row,jobs))
    checks=earlier_checks(name,rows,files)
    summary={arm:summarize(rows,arm,path,samples,saturated[arm]) for arm,path in files.items()}
    seed=2026120227+int(name=='fleurs')
    diffs={arm:{other:{ref:paired(rows,arm,other,'estoi_vs_'+ref,seed) for ref in ('stock','clean')}
                for other in ('predicted',arm+'_shuffle')} for arm in PRIMARY}
    for arm in PRIMARY:
        diffs[arm]['stock_gain_002_vs_predicted']=diffs[arm]['predicted']['stock']['median']>=.02
    return dict(sample_rate=RATE,samples=samples,scored_seconds=sum(b-a for _,a,b in bounds)/RATE,
                source_seal_sha256=SOURCE_SEALS[name][1],reference_file_sha256={k:digest(controls[k]) for k in ('clean','stock')},
                original_score_checks=checks,median_stock_vs_clean=float(np.median([r['stock_vs_clean_estoi'] for r in rows])),
                arms=summary,paired_estoi_differences=diffs,utterances=rows)


def save(path, result):
    with path.open('x') as f:
        json.dump(result,f,indent=2,allow_nan=False)
        f.write('\n')


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--work',type=Path,default=WORK)
    p.add_argument('--workers',type=int,default=3)
    p.add_argument('--output',type=Path,default=HERE/'acoustic.json')
    a=p.parse_args()
    checked(HERE/'protocol.md',PROTOCOL)
    metric=checked(STUDIES/'waveform-speech-objective/estoi.py','8d626bbef34e65d2f218791fee6df669725e79afbc5c4553929a803ae37756d0')
    seal_path=a.work/'sealed.json'
    seal=read(seal_path)
    if seal['protocol_sha256']!=PROTOCOL or set(seal['sources'])!=set(SOURCE_SEALS):
        raise ValueError('wrong intervention seal or study sources')
    output={}
    with threadpool_limits(limits=1):
        for name,record in seal['sources'].items():
            output[name]=cohort(name,record,a.workers)
            print(name,json.dumps({k:round(v['median_estoi_vs_stock'],5) for k,v in output[name]['arms'].items()}),flush=True)
    save(a.output,dict(protocol_sha256=PROTOCOL,seal_sha256=digest(seal_path),scorer_sha256=digest(Path(__file__)),
         metric_sha256=digest(metric),reference_rate=RATE,sources=output,
         acoustic_gain_on_both={arm:all(data['paired_estoi_differences'][arm]['stock_gain_002_vs_predicted']
                                        for data in output.values()) for arm in PRIMARY}))
