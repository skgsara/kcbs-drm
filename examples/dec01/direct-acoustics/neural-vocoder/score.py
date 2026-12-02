"""Score frozen Vocos and rate-conversion forecasts against isolated radio and stock references."""
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

import numpy as np
from scipy.io import wavfile
import soundfile as sf
from pystoi import stoi
from threadpoolctl import threadpool_limits

from render import HERE, FIELD, PROTOCOL, ROOT, WORK, checked, digest, read, write
sys.path.insert(0,str(HERE.parent/'simulcast-validation/extended'))
from check_pcm import waveform_quality


def load(files):
    waves = {}
    for arm,record in files.items():
        rate,pcm = wavfile.read(checked(ROOT/record['path'],record['sha256']))
        if rate!=32000 or pcm.shape!=(record['samples'],) or pcm.dtype!=np.int16:
            raise ValueError('invalid sealed playback clock')
        waves[arm] = pcm
    return waves


def quality(ref,estimate,seed):
    np.random.seed(seed)
    target = ref.astype(float)
    delivered = estimate.astype(float)
    return dict(estoi=float(stoi(target,delivered,32000,extended=True)),
                level_db=float(10*np.log10(np.mean(delivered**2)/np.mean(target**2))),
                rail_fraction=float(np.mean((estimate==32767)|(estimate== -32768))))


def compare(rows):
    deltas = np.array([r['vocos']['estoi']-r['src']['estoi'] for r in rows])
    return dict(median_estoi={arm:float(np.median([r[arm]['estoi'] for r in rows])) for arm in rows[0]},
                median_gain_vs_src=float(np.median(deltas)),improved=int((deltas>0).sum()),observations=len(deltas))


def evaluate(forecasts,positive):
    rows = {}
    stock = load(positive['files'])
    kss = load(forecasts['sources']['kss']['files'])
    kss['stock_vocos'] = stock['vocos']
    kss['stock_src'] = stock['src']
    canonical = read(HERE.parent/'kss-readback/scores.json')
    for i,item in enumerate(canonical['utterances']):
        a,b = item['start_sample'],item['end_source_sample']
        arms = {k:quality(stock['source'][a:b],y[a:b],20261202+i) for k,y in kss.items()}
        if abs(arms['source']['estoi']-item['arms']['waveform']['estoi_vs_stock'])>1e-10:
            raise ValueError('KSS baseline differs from the earlier registered score')
        rows[item['filename']] = arms
    kss_summary = compare(list(rows.values()))
    source_rows = {}
    fresh = read(HERE.parent/'waveform-speech-objective/level-calibration/fresh-eight.json')
    decoder = checked(ROOT/'work/evs_gcc_independent/EVS_dec','e07384175dad995379fb738a79e949cd2d25b002f65ad0fa6bda6b8f7a1f0184')
    with TemporaryDirectory() as tmp:
        for item in fresh['sources']:
            name = item['source']
            stream = checked(FIELD/'speaker-diversity/holdouts'/name/'speech.192',item['reference_stream_sha256'])
            file = Path(tmp)/(name+'.pcm')
            subprocess.run([decoder,'-q','32',stream,file],check=True,capture_output=True)
            ref = np.fromfile(checked(file,item['reference_pcm_s16le_sha256']),'<i2')
            waves = load(forecasts['sources'][name]['files'])
            arms = {k:quality(ref,y,item['estoi_seed']) for k,y in waves.items()}
            if abs(arms['source']['estoi']-item['arms']['waveform']['pcm16_estoi'])>1e-10:
                raise ValueError('Seoul baseline differs from the earlier registered score')
            source_rows[name] = arms
    clips = load(forecasts['sources']['nov28']['files'])
    prior = read(ROOT/'examples/receiver-control/estimated-speech/waveform-scores.json')
    am,rate = sf.read(checked(FIELD/'simulcast-validation/comparison/6100.wav',prior['am_sha256']))
    if rate!=12000 or am.ndim!=1:
        raise ValueError('wrong AM clock')
    radio = {}
    for r in prior['intervals']:
        if not r['primary']:
            continue
        a,b = r['seconds']
        arms = {k:waveform_quality(w[a*32000:b*32000],am,a*50,0,-326) for k,w in clips.items()}
        if abs(arms['source']['fixed']-r['fixed_estoi'])>1e-10 or abs(arms['source']['shifted']-r['shifted_estoi'])>1e-10:
            raise ValueError('radio baseline differs from the released estimate')
        radio[f'{a}-{b}'] = arms
    seoul = compare(list(source_rows.values()))
    clip_guard = all(r['files']['vocos']['saturated_samples']<.01*r['files']['vocos']['samples'] for r in forecasts['sources'].values())
    level_guard = all(abs(arms['vocos']['level_db'])<=6 for arms in source_rows.values())
    gates = dict(kss=kss_summary['median_gain_vs_src']>=.01,seoul=seoul['median_gain_vs_src']>=.01,
                 broadcast=all(r['vocos']['fixed']>=r['src']['fixed']+.005 for r in radio.values()),
                 timing=all(r['vocos']['fixed']>r['vocos']['shifted'] for r in radio.values()),
                 levels=level_guard,clipping=clip_guard)
    return dict(protocol_sha256=PROTOCOL,seal_sha256=digest(WORK/'sealed.json'),stock_forecast_sha256=digest(WORK/'stock.json'),
                source_ledger_sha256=digest(HERE.parent/'kss-readback/scores.json'),kss_summary=kss_summary,seoul_summary=seoul,
                radio=radio,kss=rows,seoul=source_rows,gates=gates,passes=all(gates.values()))


if __name__=='__main__':
    checked(HERE/'protocol.md',PROTOCOL)
    with threadpool_limits(limits=1):
        write(WORK/'results.json',evaluate(read(WORK/'sealed.json'),read(WORK/'stock.json')))
