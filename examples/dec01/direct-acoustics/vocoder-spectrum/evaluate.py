"""Evaluate four sealed spectrum treatments and a published receiver on fixed speech clocks."""
import argparse
from hashlib import file_digest
import importlib.util
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

import numpy as np
from scipy.io import wavfile
import soundfile as sf
from threadpoolctl import threadpool_limits

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
FIELD = ROOT/'work/dec02-spectrum'
WORK = FIELD/'vocoder-spectrum'
OLD = FIELD/'neural-vocoder'
PRIOR_STUDY = HERE.parent/'neural-vocoder'
PROTOCOL = 'd7bb7bcb031c05679d7f5269a6c912eacbff55c4ef70eeacd01b2efbda6f03ff'
BASELINE = '52427896e52a201fc24e92c77e39af4b3505937cddef15d255d28a98f8f28ab6'
PRIOR_SCORES = 'e57bd6be9b6d016744a6ddcc42a44a9c3074df0712f99743530638fb60327dfc'
HOLD = ('s05','s10','s15','s20','s25','s30','s35','s40')
TREATMENTS = ('prior','static','candidate','shuffled')
ARMS = ('source', *TREATMENTS)


def digest(path):
    with path.open('rb') as handle:
        return file_digest(handle,'sha256').hexdigest()


def checked(path, pin):
    if digest(path) != pin:
        raise ValueError(f'Checksum differs at {path}')
    return path


def read(path):
    return json.loads(path.read_bytes())


def prior_scorer():
    checked(PRIOR_STUDY/'render.py','dfe28c073beb058fe8bbd544afb275f90b6eec0bb4d68ea5fe11df9c9be5c544')
    checked(HERE.parent/'simulcast-validation/extended/check_pcm.py','b275400682f42d773c079a1458ddc77db6d11440e0061a06a70206fb04126de5')
    path = checked(PRIOR_STUDY/'score.py','3996621d8ad2dda7e17a0f1e43a8b3e5ac01fb4efe1a292dfaa8d1c81d254a9d')
    sys.path.insert(0,str(PRIOR_STUDY))
    spec = importlib.util.spec_from_file_location('frozen_music_free_speech_metrics',path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def freeze(seal_file):
    checked(HERE/'protocol.md',PROTOCOL)
    old = read(checked(OLD/'sealed.json',BASELINE))
    seal = read(seal_file)
    keys = {'nov28','kss',*HOLD}
    if (seal['protocol_sha256'] != PROTOCOL or seal['baseline_seal_sha256'] != BASELINE
            or set(seal['sources']) != keys or set(old['sources']) != keys):
        raise ValueError('Wrong cohort or registration')
    files = {}
    for name in sorted(keys):
        previous = old['sources'][name]['files']
        record = seal['sources'][name]['files']
        if set(record) != set(TREATMENTS) or record['prior']['sha256'] != previous['vocos']['sha256']:
            raise ValueError(f'Missing arms or changed source-independent Vocos for {name}')
        files[name] = {'source':previous['source'], **record}
        for arm, entry in files[name].items():
            path = checked(ROOT/entry['path'],entry['sha256'])
            expected = 4838400 if name=='kss' else (9497600 if name=='nov28' else 1920000)
            info = sf.info(path)
            if (entry['samples'] != expected or (info.channels,info.frames,info.samplerate,info.subtype)!=(1,expected,32000,'PCM_16')):
                raise ValueError(f'Short or resampled waveform: {name}/{arm}')
    return files


def load_wave(path):
    rate, wave = wavfile.read(path)
    if rate!=32000 or wave.dtype!=np.int16 or wave.ndim!=1:
        raise ValueError('Invalid stock or delivered signed sample clock')
    return wave


def verify_prior(found, expected, radio=False):
    for new, old in [('source','source'),('prior','vocos')]:
        for metric in (('fixed','shifted') if radio else ('estoi','level_db','rail_fraction')):
            if abs(found[new][metric]-expected[old][metric])>1e-10:
                raise ValueError(f'Published {old}/{metric} differs')


def summary(rows):
    return dict(observations=len(rows), medians={k:float(np.median([r[k]['estoi'] for r in rows])) for k in ARMS},
                candidate_minus={k:float(np.median([r['candidate']['estoi']-r[k]['estoi'] for r in rows])) for k in ARMS if k!='candidate'},
                candidate_above_060=sum(r['candidate']['estoi']>=.60 for r in rows))


def evaluate(seal_file):
    files = freeze(seal_file)
    metric = prior_scorer()
    previous = read(checked(OLD/'results.json',PRIOR_SCORES))
    known = read(checked(HERE.parent/'waveform-speech-objective/level-calibration/fresh-eight.json',
                         'e68fc3087233acac3928ea90a538a969c98328057c833d4a3ea442c674a83249'))
    roster = read(checked(HERE.parent/'kss-readback/scores.json','ace75389646cce9c00e8cc2a26aaaa6fc6bc979659b0f8f216b4497ebfa6e3d6'))
    kss_source = FIELD/'kss-readback-labelled'
    source_meta = read(checked(kss_source/'frozen.json','288547af2ec4ce8b2689a83cca59fd742bd9a76676802c831bf95d9db313527d'))
    def waves(name):
        return {arm:load_wave(ROOT/item['path']) for arm,item in files[name].items()}
    def stock_kss(arm):
        row = source_meta['files'][arm]
        return load_wave(checked(kss_source/row['path'],row['sha256']))
    src = waves('kss')
    stock, clean = stock_kss('stock'), stock_kss('clean')
    kss = {}
    for i, item in enumerate(roster['utterances']):
        name = item['filename']
        a,b = item['start_sample'], item['end_source_sample']
        section = slice(a,b)
        row = {arm:metric.quality(stock[section],wave[section],20261202+i) for arm,wave in src.items()}
        verify_prior(row,previous['kss'][name])
        for arm in ARMS:
            row[arm]['clean_estoi'] = metric.quality(clean[section],src[arm][section],20261202+i)['estoi']
        kss[name] = row
    del src, stock, clean
    decoder = checked(ROOT/'work/evs_gcc_independent/EVS_dec',known['decoder_sha256'])
    seoul = {}
    with TemporaryDirectory() as tmp:
        for r in known['sources']:
            name = r['source']
            input_dir = FIELD/'speaker-diversity/holdouts'/name
            stream = checked(input_dir/'speech.192',r['reference_stream_sha256'])
            dest = Path(tmp)/(name+'.pcm')
            subprocess.run([decoder,'-q','32',stream,dest],check=True,capture_output=True)
            target = np.fromfile(checked(dest,r['reference_pcm_s16le_sha256']),'<i2')
            row = {k:metric.quality(target,w,r['estoi_seed']) for k,w in waves(name).items()}
            verify_prior(row,previous['seoul'][name])
            seoul[name] = row
    radio = {}
    broadcast = waves('nov28')
    meta = read(checked(ROOT/'examples/receiver-control/estimated-speech/waveform-scores.json','1218b4054f60ef0aa36ae3848dde5c5412f448597b24e2207c0542aa6defc4d1'))
    am, rate = sf.read(checked(FIELD/'simulcast-validation/comparison/6100.wav',meta['am_sha256']))
    if rate!=12000 or am.ndim!=1:
        raise ValueError('Wrong AM sample clock')
    for a,b in ((57,76),(95,114)):
        key = f'{a}-{b}'
        row = {k:metric.waveform_quality(w[a*32000:b*32000],am,a*50,0,-326) for k,w in broadcast.items()}
        verify_prior(row,previous['radio'][key],True)
        radio[key] = row
    ss, ks = summary(list(seoul.values())),summary(list(kss.values()))
    levels = {n:r['candidate']['level_db'] for n,r in seoul.items()}
    clips = {name:{k:dict(samples=items[k]['samples'], saturated_samples=items[k]['saturated_samples'],
                           fraction=items[k]['saturated_samples']/items[k]['samples']) for k in TREATMENTS} for name,items in files.items()}
    gates = dict(seoul_vs_released=ss['candidate_minus']['source']>=.010, kss_vs_released=ks['candidate_minus']['source']>=.010,
        radio_vs_released=all(r['candidate']['fixed']-r['source']['fixed']>=.005 for r in radio.values()),
        seoul_vs_controls=all(ss['candidate_minus'][k]>0 for k in ('static','shuffled')),
        kss_vs_controls=all(ks['candidate_minus'][k]>0 for k in ('static','shuffled')),
        seoul_relative_rms=all(abs(v)<=6 for v in levels.values()),
        candidate_saturation=all(row['candidate']['fraction']<.01 for row in clips.values()))
    return dict(protocol_sha256=PROTOCOL, evaluator_sha256=digest(Path(__file__)), prior_baseline_sha256=BASELINE,
                new_seal_sha256=digest(seal_file), all_sources_verified_before_reference=len(files),
                prior_vocos_identical_on_all=True, prior_estoi_verified=True, seoul_summary=ss, kss_summary=ks,
                seoul=seoul, kss=kss, radio=radio, saturated=clips, radio_fixed_delay_seconds=-5.26-326/12800,
                radio_shift_control_seconds=5, gates=gates, passes=all(gates.values()))


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--seal',type=Path,default=WORK/'sealed.json')
    p.add_argument('--output',type=Path,default=HERE/'acoustic.json')
    args=p.parse_args()
    with threadpool_limits(limits=1):
        result=evaluate(args.seal)
    with args.output.open('x') as handle:
        json.dump(result,handle,indent=2,allow_nan=False)
        handle.write('\n')
