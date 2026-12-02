"""Seal signed candidate and control output before scoring the broadcast fit on held sources."""
import argparse
from hashlib import file_digest, sha256
from importlib.util import spec_from_file_location, module_from_spec
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory

import numpy as np
import soundfile as sf

HERE = Path(__file__).resolve().parent
TRANSFER = HERE.parent
ROOT = next(path for path in HERE.parents if (path/'.git').is_dir())
WORK = ROOT/'work/dec02-spectrum'
sys.path[:0] = [str(TRANSFER),str(WORK/'open-speech/python')]
from freeze_transfer import adjusted, held_station, native, prep, station_baseline
from pystoi import stoi

_spec = spec_from_file_location('nov28_frozen_broadcast_fit',HERE/'model.py')
fit_model = module_from_spec(_spec)
_spec.loader.exec_module(fit_model)

REGISTRY = 'a3f13f568a5ef2b322d1cb047f715f6b492c89abe0c8ee75bf0b0275c5da588e'
ARMS = ('baseline','received','static','shuffled')


def digest(path):
    with path.open('rb') as stream:
        return file_digest(stream,'sha256').hexdigest()


def read(path, expected=None):
    if expected and digest(path)!=expected:
        raise ValueError(f'Different pinned input {path}')
    return json.loads(path.read_bytes())


def save(path, data):
    if path.exists():
        if read(path)!=data:
            raise ValueError(f'Different replay output at {path}')
        return
    with path.open('x') as output:
        json.dump(data,output,indent=2,ensure_ascii=False,allow_nan=False)
        output.write('\n')


def pcm(samples):
    if samples.ndim!=1 or samples.dtype!=np.dtype('<i2') or not samples.size:
        raise ValueError('Expected signed 32 kHz mono PCM16')
    return sha256(np.ascontiguousarray(samples).tobytes()).hexdigest()


def fit_receipt(weights):
    return dict(registry=REGISTRY, model=digest(HERE/'model.py'), weights=digest(weights),
                score_code=digest(Path(__file__)))


def freeze_one(key, base, direct, first, weight_state, expected, folder):
    if pcm(base)!=expected or len(base)%640:
        raise ValueError(f'Different signed station baseline {key}')
    silent = ~base.reshape(-1,640).any(axis=1)
    arms = {}
    for arm in ARMS:
        wave = base if arm=='baseline' else fit_model.render(base,direct,first,weight_state,arm)[0]
        if wave.shape!=base.shape or np.any(wave.reshape(-1,640)[silent]):
            raise ValueError(f'Changed native clock or digital silence for {key}/{arm}')
        peak = max(-int(wave.min()),int(wave.max()))
        if peak>31456:
            raise ValueError(f'Exceeded signed headroom for {key}/{arm}')
        arms[arm] = dict(pcm=pcm(wave),samples=wave.size,peak=peak)
        sf.write(folder/f'{key}-{arm}.flac',wave,32000,subtype='PCM_16')
    return dict(first=first, direct=digest(direct), silent_words=int(silent.sum()), arms=arms)


def load_waves(name, folder, record):
    result = {}
    for arm in ARMS:
        path = folder/f'{name}-{arm}.flac'
        wave,rate = sf.read(path,dtype='int16')
        if rate!=32000 or pcm(wave)!=record['arms'][arm]['pcm']:
            raise ValueError(f'Forecast differs at {name}/{arm}')
        result[arm] = wave
    return result


def metric(target, wave, index=0):
    np.random.seed(20261202+index)
    return float(stoi(target.astype(float),wave.astype(float),32000,extended=True))


def summarize(rows):
    arms = {arm:float(np.median([r[arm] for r in rows.values()])) for arm in ARMS}
    delta = {arm:np.array([r['received']-r[arm] for r in rows.values()]) for arm in ('baseline','static','shuffled')}
    return dict(count=len(rows),median=arms,paired_median={a:float(np.median(d)) for a,d in delta.items()},
                improved={a:int((d>0).sum()) for a,d in delta.items()},
                at_060=sum(r['received']>=.60 for r in rows.values()))


def score_fixtures(registry, seal, folder):
    prior = read(TRANSFER/'results.json',registry['graph_free_prior_scores'])
    readings,stations = {},{}
    for name,info in registry['readings'].items():
        waves = load_waves(name,folder,seal['cases'][name])
        source = ROOT/info['cohort']
        cohort = read(source,info['cohort_sha256'])
        stock = source.parent/cohort['files']['stock']['path']
        if digest(stock)!=info['stock']['sha256']:
            raise ValueError(f'Different held stock {name}')
        target,rate = sf.read(stock)
        if rate!=32000 or len(target)!=len(waves['baseline']):
            raise ValueError(f'Different stock timeline {name}')
        result={}
        for i,row in enumerate(cohort['utterances']):
            label = row['filename']; segment=slice(row['start_sample'],row['end_sample'])
            if {k:row[k] for k in ('filename','start_sample','end_sample')}!=info['utterances'][i]:
                raise ValueError(f'Different held reading {name}/{label}')
            result[label] = {arm:metric(target[segment],wave[segment],i) for arm,wave in waves.items()}
            if abs(result[label]['baseline']-prior['cohorts'][name]['estoi'][label]['received'])>1e-10:
                raise ValueError(f'Unreproduced graph-free held baseline {name}/{label}')
        if len(result)!=info['cases']:
            raise ValueError('Incomplete held reading cohort')
        stats=summarize(result)
        readings[name]=dict(scores=result,summary=stats,passed=stats['paired_median']['baseline']>=-.005)
    for key,info in registry['alternate_station_controls'].items():
        waves=load_waves(key,folder,seal['cases'][key]); target,rate=sf.read(folder/f'{key}-stock.flac',dtype='int16')
        if rate!=32000 or pcm(target)!=info['stock_pcm_sha256']:
            raise ValueError(f'Different held station stock {key}')
        stations[key]={arm:metric(target,wave) for arm,wave in waves.items()}
        if abs(stations[key]['baseline']-prior['station'][key]['estoi']['received'])>1e-10:
            raise ValueError(f'Unreproduced graph-free station score {key}')
    return dict(readings=readings,reading_gate=all(v['passed'] for v in readings.values()),
                station=dict(scores=stations,summary=summarize(stations)))


def fixtures(weights):
    registry=read(HERE/'fixture-protocol.json',REGISTRY)
    old=read(TRANSFER/'forecasts.json',registry['graph_free_forecasts'])
    state=fit_model.restore(weights); seal=dict(**fit_receipt(weights),cases={})
    with TemporaryDirectory(dir='/dev/shm') as scratch:
        folder=Path(scratch)
        for name,v in registry['readings'].items():
            x,active,pitch,carrier,meta=native(name)
            base,_=adjusted(x,active,pitch,carrier,'received')
            if meta['direct']!=v['direct'] or meta['first']!=v['first']:
                raise ValueError(f'Different held native inputs {name}')
            direct=ROOT/meta['direct']['path']
            seal['cases'][name]=freeze_one(name,base,direct,v['first'],state,v['baseline_pcm'],folder)
        for row in held_station():
            key=f"nov{row['day']}-{row['t']}"; expected=old['station_holdouts'][key]
            with TemporaryDirectory(dir=folder) as temp:
                source=Path(temp)
                # prepare authors the masked fixture from its pinned historical
                # donor. Hold its parallel complete-stock decode aside until all
                # forecast hashes are made public; render cannot receive it.
                case,identity=prep.prepare(row,source,station_baseline())
                if identity!=expected['identity']:
                    raise ValueError(f'Different stock-encoded historical fixture {key}')
                sf.write(folder/f'{key}-stock.flac',case.pop('stock'),32000,subtype='PCM_16')
                base,_=adjusted(case['x'],case['active'],case['pitch'],case['carrier'],'received')
                seal['cases'][key]=freeze_one(key,base,source/'direct.npz',0,state,expected['arms']['received']['pcm'],folder)
        fname=HERE/'fixture-forecasts.json';save(fname,seal)
        scored=score_fixtures(registry,read(fname),folder)
        save(HERE/'fixture-results.json',dict(forecasts=digest(fname),**scored))


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('weights',type=Path)
    fixtures(parser.parse_args().weights)
