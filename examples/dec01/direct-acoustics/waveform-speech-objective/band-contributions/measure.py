"""Decompose the prior full-band extended STOI using all 15 jointly normalized channels."""
import argparse
from hashlib import file_digest, sha256
import importlib
from importlib.metadata import version
import json
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory

import numpy as np
from scipy.io import wavfile
from threadpoolctl import threadpool_limits

pystoi = importlib.import_module('pystoi.stoi')
HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[4]
CACHE = ROOT/'work/dec02-spectrum'
RF = CACHE/'simulcast-validation'
RADIO_STUDY = HERE.parents[1]/'simulcast-validation/waveform-objective/result.json'
RADIO_RELEASE = ROOT/'examples/receiver-control/estimated-speech'
SEOUL = HERE.parent/'level-calibration/fresh-eight.json'
PROTOCOL = '72d938fb686d37c198b71d9f605182f2f691d72de0b7874a626c5927b3cbd99f'
PINS = {HERE/'protocol.md':PROTOCOL, SEOUL:'e68fc3087233acac3928ea90a538a969c98328057c833d4a3ea442c674a83249',
        RADIO_STUDY:'58352caa9a93bc04ea0bea24004feb668a3184a0da0b8d069ebceb2ac796df74',
        RADIO_RELEASE/'waveform-scores.json':'1218b4054f60ef0aa36ae3848dde5c5412f448597b24e2207c0542aa6defc4d1'}
GROUPS = {'low':slice(0,5),'middle':slice(5,10),'high':slice(10,15)}
ROSTER = tuple(f's{i:02d}' for i in range(5,41,5))
RATE = 32000
OLD_GAIN = 2.374780461594655
NEW_GAIN = 1.6060805360296355


def digest(path):
    with path.open('rb') as f:
        return file_digest(f,'sha256').hexdigest()


def checked(path,expected):
    if digest(path) != expected:
        raise ValueError(f'changed source: {path}')
    return path


def raw(a):
    return sha256(np.ascontiguousarray(a).tobytes()).hexdigest()


def contributions(ref, estimate, seed, expected):
    # Score the standard function without intercepting its intermediate state.
    np.random.seed(seed)
    score = float(pystoi.stoi(ref,estimate,RATE,extended=True))
    np.random.seed(seed)
    x, y = [pystoi.utils.resample_oct(a,pystoi.FS,RATE) for a in (ref,estimate)]
    x, y = pystoi.utils.remove_silent_frames(x,y,pystoi.DYN_RANGE,pystoi.N_FRAME,pystoi.N_FRAME//2)
    def normalized(a):
        stft = pystoi.utils.stft(a,pystoi.N_FRAME,pystoi.NFFT,overlap=2).T
        bands = np.sqrt(pystoi.OBM @ (abs(stft)**2))
        segments = np.lib.stride_tricks.sliding_window_view(bands,pystoi.N,axis=1).transpose(1,0,2)
        # PySTOI materializes its list of transposed (band, frame) slices
        # before normalization. Assemble that same numerical axis order here.
        return pystoi.utils.row_col_normalize(segments.copy())
    nx, ny = normalized(x), normalized(y)
    nseg, bands, frames = nx.shape
    if bands!=15 or frames!=30 or nseg<1:
        raise ValueError('unexpected PySTOI segment layout')
    values = np.einsum('sbt,sbt->b',nx,ny)/(nseg*frames)
    reconstructed = float(values.sum())
    if abs(reconstructed-score)>1e-10 or (expected is not None and abs(score-expected)>1e-10):
        raise ValueError(f'eSTOI reduction mismatch: {reconstructed}, {score}, {expected}')
    return dict(whole=score, segments=nseg, by_center=values.tolist(), additive_sum=reconstructed,
                by_group={name:float(values[ix].sum()) for name,ix in GROUPS.items()},
                published=expected)


def table(reference, waves, seed, expected, scale=1.):
    ref = reference.astype(np.float64)
    scored = {arm:contributions(ref,wave.astype(np.float64)*scale,seed,expected.get(arm))
              for arm,wave in waves.items()}
    for comp in ('baseline','previous_gain'):
        values = np.subtract(scored['waveform']['by_center'],scored[comp]['by_center'])
        group = {g:float(values[ix].sum()) for g,ix in GROUPS.items()}
        whole = scored['waveform']['whole'] - scored[comp]['whole']
        if abs(sum(group.values())-whole)>1e-10:
            raise ValueError('paired components fail to reproduce whole difference')
        scored['waveform_minus_'+comp] = dict(whole=whole,by_center=values.tolist(),by_group=group)
    return scored


def audio(path, pin):
    rate, data = wavfile.read(checked(path,pin))
    if rate != RATE or data.dtype!=np.int16 or data.ndim!=1:
        raise ValueError('expected mono 32 kHz signed PCM16')
    return data


def seoul(work):
    published = json.loads(SEOUL.read_bytes())
    if tuple(r['source'] for r in published['sources'])!=ROSTER:
        raise ValueError('unexpected held-out speakers')
    decoder = checked(ROOT/'work/evs_gcc_independent/EVS_dec',published['decoder_sha256'])
    controls = CACHE/'waveform-speech-objective/level-calibration/fresh-eight'
    checked(controls/'seal.json',published['seal_sha256'])
    results = {}
    for info in published['sources']:
        name = info['source']
        fixtures = CACHE/'speaker-diversity/holdouts'/name
        checked(fixtures/'challenge.wav',info['receiver']['iq_sha256'])
        stream = checked(fixtures/'speech.192',info['reference_stream_sha256'])
        pins = info['arms']
        if (pins['baseline']['gain'],pins['waveform']['gain'])!=(OLD_GAIN,NEW_GAIN):
            raise ValueError('registered calibration changed')
        waves = {arm:audio(controls/name/(arm+'.wav'),pins[arm]['wav_sha256']) for arm in ('baseline','waveform')}
        estimate = np.load(controls/name/'waveform.npy',allow_pickle=False)
        if raw(estimate)!=pins['waveform']['unscaled_waveform_sha256']:
            raise ValueError('uncalibrated waveform changed')
        def quantize(g):
            return np.clip(np.rint(estimate*g),-32767,32767).astype('<i2')
        np.testing.assert_array_equal(quantize(NEW_GAIN),waves['waveform'])
        waves['previous_gain'] = quantize(OLD_GAIN)
        with TemporaryDirectory(dir=work) as scratch:
            full = Path(scratch)/'stock.pcm'
            subprocess.run([decoder,'-q','32',stream,full],check=True,capture_output=True)
            pcm = np.fromfile(checked(full,info['reference_pcm_s16le_sha256']),'<i2')
        if len(pcm)!=1920000 or any(len(w)!=len(pcm) for w in waves.values()):
            raise ValueError('wrong duration')
        results[name] = dict(iq_sha256=info['receiver']['iq_sha256'],reference_sha256=raw(pcm),
                             estimates_sha256={a:raw(v) for a,v in waves.items()}, seed=info['estoi_seed'],
                             fixed=table(pcm,waves,info['estoi_seed'],{a:pins[a]['pcm16_estoi'] for a in ('baseline','waveform')}))
        print('Scored',name,flush=True)
    return results


def broadcast():
    old = json.loads(RADIO_STUDY.read_bytes())
    release = json.loads((RADIO_RELEASE/'waveform-scores.json').read_bytes())
    ledger = json.loads(checked(RADIO_RELEASE/'waveform-replays.json',release['replay_ledger_sha256']).read_bytes())['nov28']
    if (ledger['source_sha256']!=old['source_iq_sha256'] or release['fixed_gain']!=NEW_GAIN
            or old['full_capture']['gain']!=OLD_GAIN or ledger['silence_samples'] or ledger['files'][0]['first_slot']
            or ledger['files'][0]['first_tick']*20!=old['full_capture']['first_slot']):
        raise ValueError('real receiver IQ, level or origin differs')
    checked(RF/'6140-iq.wav',ledger['source_sha256'])
    full = old['full_capture']['arms']
    provider = ROOT/'work/simulcast-validation/waveform-objective'
    waves = dict(baseline=audio(provider/'baseline.wav',full['baseline']['sha256']),
                 previous_gain=audio(provider/'waveform.wav',full['waveform']['sha256']),
                 waveform=audio(RF/'receiver-waveform/estimated-speech'/ledger['files'][0]['file'],release['wav_sha256']))
    if any(len(w)!=ledger['estimated_samples'] for w in waves.values()):
        raise ValueError('real reception timeline mismatch')
    import soundfile as sf
    am, rate = sf.read(checked(RF/'comparison/6100.wav',release['am_sha256']))
    if rate!=12000 or release['am_sha256']!=old['reference_am_sha256']:
        raise ValueError('AM reference differs')
    results = {}
    for k,(start,end) in enumerate(((57,76),(95,114))):
        old_score, new_score = old['windows'][k], release['intervals'][k]
        if not (old_score['primary'] and new_score['primary'] and old_score['seconds']==new_score['seconds']==[start,end]):
            raise ValueError('timing differs')
        window = {a:w[start*RATE:end*RATE] for a,w in waves.items()}
        # Each 32 kHz sample takes 3/8 of a 12 kHz AM sample. Both offset
        # terms are exactly representable on this grid.
        grid = start*12000 - 63120 - 326*15/16 + np.arange((end-start)*RATE)*3/8
        ref = np.interp(grid,np.arange(len(am)),am)
        arms = {}
        for delay_name, signal in (('fixed',ref),('shifted',np.roll(ref,5*RATE))):
            pins = dict(baseline=old_score['arms']['baseline'][delay_name],
                        previous_gain=old_score['arms']['waveform'][delay_name],
                        waveform=new_score[delay_name+'_estoi'])
            arms[delay_name]=table(signal,window,20261202,pins,scale=1/32768)
        results[f'{start}-{end}']=dict(seconds=[start,end],reference_sha256=raw(ref),**arms)
        print('Scored broadcast', start, end,flush=True)
    return dict(source_iq_sha256=ledger['source_sha256'],am_sha256=release['am_sha256'],
                full_wav_sha256=dict(waveform=release['wav_sha256'],baseline=full['baseline']['sha256'],
                                     previous_gain=full['waveform']['sha256']),intervals=results)


def summarize(authored,rf):
    intervals = list(rf['intervals'].values())
    result={}
    for comp in ('baseline','previous_gain'):
        key='waveform_minus_'+comp
        src=np.array([row['fixed'][key]['by_center'] for row in authored.values()])
        air=np.array([r['fixed'][key]['by_center'] for r in intervals])
        null=np.array([r['shifted'][key]['by_center'] for r in intervals])
        def directions(x,y,z):
            return dict(positive_speakers=int((x>0).sum()),negative_speakers=int((x<0).sum()),
                        median_paired_speaker=float(np.median(x)),fixed_intervals=y.tolist(),shifted_intervals=z.tolist(),
                        all_ten_positive=bool((x>0).all() and (y>0).all()),
                        all_ten_negative=bool((x<0).all() and (y<0).all()))
        result[key]=dict(
            by_group={g:directions(src[:,ix].sum(1),air[:,ix].sum(1),null[:,ix].sum(1)) for g,ix in GROUPS.items()},
            by_center=[directions(src[:,i],air[:,i],null[:,i]) for i in range(15)])
    return result


def main(args):
    for p,h in PINS.items():
        checked(p,h)
    args.work.mkdir(parents=True,exist_ok=True)
    if version('pystoi')!='0.4.1':
        raise ValueError('unexpected PySTOI version')
    on_air=broadcast()
    authored=seoul(args.work)
    result=dict(protocol_sha256=PROTOCOL,scorer_sha256=digest(Path(__file__)),
                scores_pinned={str(p.relative_to(ROOT)):v for p,v in PINS.items()},
                pystoi_version=version('pystoi'),pystoi_sha256=digest(Path(pystoi.__file__)),
                nominal_centers_hz=pystoi.CF.tolist(),by_group_indices={g:[ix.start,ix.stop] for g,ix in GROUPS.items()},
                baseline_gain=OLD_GAIN,calibrated_gain=NEW_GAIN,authored=authored,broadcast=on_air,summary=summarize(authored,on_air))
    with args.output.open('x') as f:
        json.dump(result,f,indent=2,allow_nan=False)
        f.write('\n')


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('work',type=Path)
    p.add_argument('output',type=Path)
    with threadpool_limits(limits=1):
        main(p.parse_args())
