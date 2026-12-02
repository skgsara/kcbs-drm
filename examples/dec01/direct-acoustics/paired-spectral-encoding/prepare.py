"""Paired public Seoul EQ controls. The baseline command must finish before variants."""
import argparse
from concurrent.futures import ProcessPoolExecutor
from hashlib import file_digest, sha256
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

import numpy as np
import scipy
from scipy.signal import fftconvolve, firwin2

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
CORPUS = ROOT / 'work/dec01-iq/seoul-speech/prepared'
OUT = ROOT / 'work/dec02-spectrum/paired-spectral-encoding/encodings'
BINS = ROOT / 'work/evs_gcc_independent'
ORIGINAL = HERE.parent / 'seoul-spectrum/receipt.json'
PROTOCOL = '86ffba9a30d2e7ec834bb25880aef20ae98bb2a4dd3038c291739145e65f9507'
DONORS = ('s01','s06','s07','s12','s16','s17','s21','s22','s26','s31','s32','s37')
RATE, HOP, START, END = 32000, 640, 61*50, 123*50
CORE = slice(START, END)
CONTEXT = slice(START-5, END+5)
PRE_ONSET = 59*50
ARM_SETTINGS = {'clean':None, 'lo_plus':(500,1500,3), 'lo_minus':(500,1500,-3),
                'hi_plus':(1500,4000,3), 'hi_minus':(1500,4000,-3)}
COMPONENTS = {
    ORIGINAL:'dc8fee2190bfeccda1ba40dc0cae9e3762b959416049632fe039a06eb6339309',
    BINS/'EVS_cod':'3e266c30e60fb953a05e1ab66d814f725e750df136da65ce398ff55a0b4123f7',
    BINS/'EVS_dec':'e07384175dad995379fb738a79e949cd2d25b002f65ad0fa6bda6b8f7a1f0184',
    HERE.parent/'synthesis/score.py':'3aa3db0376e80f2b9f481f222729b1792111d977e57cd702cb5be7e220b6506f',
}
sys.path.insert(0,str(HERE.parent/'speech-generalization'))
from prepare_korean import VISIBLE, direct_words, prior


def file_hash(path):
    with path.open('rb') as source:
        return file_digest(source, 'sha256').hexdigest()


def hashed(values):
    return sha256(np.ascontiguousarray(values).tobytes()).hexdigest()


def json_write(path, payload):
    with path.open('x') as handle:
        json.dump(payload,handle,indent=2,allow_nan=False)
        handle.write('\n')


def checked_sources():
    if any(file_hash(path)!=expected for path,expected in COMPONENTS.items()):
        raise ValueError('registered input receipt, encoder, decoder or spectrogram reader changed')
    records = {r['speaker']:r for r in json.loads(ORIGINAL.read_bytes())['speakers']}
    selected = {}
    for name in DONORS:
        row = records[name]
        src = CORPUS/name/'input.pcm'
        if row['frames']!=12000 or src.stat().st_size!=240*RATE*2 or file_hash(src)!=row['input_sha256']:
            raise ValueError('changed original donor waveform: '+name)
        selected[name] = row
    return selected


def encode(input_file, scratch):
    stream,stock = scratch/'speech.192',scratch/'stock.pcm'
    subprocess.run([BINS/'EVS_cod','-q','-max_band','SWB','13200','32',input_file,stream],
                   check=True,capture_output=True)
    subprocess.run([BINS/'EVS_dec','-q','32',stream,stock],check=True,capture_output=True)
    return stream, stock


def central(stream,stock):
    words = direct_words(stream)
    samples = np.memmap(stock,dtype='<i2',mode='r')
    if len(samples)!=len(words)*HOP or len(words)<CONTEXT.stop or np.any(words[:,~VISIBLE]):
        raise ValueError('unexpected encoded duration or direct mask')
    # One left and one right stock frame surround the mel crop. See centered 40ms stock label FFT.
    data = samples[(START-1)*HOP:(END+1)*HOP]
    mel = prior.spectral_labels(data)[1:-1].copy()
    if mel.shape!=(3100,32) or mel.dtype!=np.float32 or not np.isfinite(mel).all():
        raise ValueError('invalid mel array')
    context=words[CONTEXT].copy()
    return dict(words=context[5:-5], context_words=context, mel=mel)


def prefix(path, nbytes):
    with path.open('rb') as f:
        block = f.read(nbytes)
    if len(block)!=nbytes:
        raise ValueError('missing pre-onset recording')
    return sha256(block).hexdigest()


def before_onset(stream, stock):
    return dict(g192_first_59s=prefix(stream,PRE_ONSET*266*2),stock_pcm_first_59s=prefix(stock,PRE_ONSET*HOP*2))


def full(task):
    name,record,out = task
    src=CORPUS/name/'input.pcm'
    with TemporaryDirectory(prefix='baseline-'+name+'-',dir=out) as tmp:
        stream,stock=encode(src,Path(tmp))
        if (file_hash(stream)!=record['stream_sha256'] or file_hash(stock)!=record['decoded_pcm_sha256']
                or stream.stat().st_size!=12000*266*2 or stock.stat().st_size!=12000*HOP*2):
            raise ValueError('full four-minute stock mismatch: '+name)
        native = central(stream,stock)
        row = dict(name=name,recording=record['recording'],input_sha256=record['input_sha256'],
                   stream_sha256=record['stream_sha256'],stock_pcm_sha256=record['decoded_pcm_sha256'],
                   input_first_60s_sha256=prefix(src,60*RATE*2),
                   native={k:hashed(v) for k,v in native.items()},**before_onset(stream,stock))
    print('Verified full stock baseline '+name,flush=True)
    return name,row


def filter_design(low, high, decibels):
    hz = np.linspace(0,RATE/2,8193)
    fraction = np.zeros_like(hz)
    left = (hz>.8*low)&(hz<low)
    right = (hz>high)&(hz<1.2*high)
    fraction[left] = .5-.5*np.cos(np.pi*(hz[left]-.8*low)/(.2*low))
    fraction[(hz>=low)&(hz<=high)] = 1
    fraction[right] = .5+.5*np.cos(np.pi*(hz[right]-high)/(.2*high))
    desired = 10**(decibels*fraction/20)
    taps = firwin2(513,hz,desired,nfreqs=8193,window='hann',fs=RATE)
    if not np.allclose(taps,taps[::-1],atol=1e-14,rtol=0):
        raise ValueError('filter is not symmetric')
    return taps


def make_input(clean, setting):
    if setting is None:
        return clean.copy(), dict(input_clipped_samples=0)
    taps = filter_design(*setting)
    filtered = fftconvolve(clean.astype(float),taps,mode='same')
    first, length = 60*RATE, RATE//20
    fade = .5-.5*np.cos(np.linspace(0,np.pi,length))
    filtered[first:first+length] = clean[first:first+length] + fade*(filtered[first:first+length]-clean[first:first+length])
    filtered[:first] = clean[:first]
    rounded = np.rint(filtered)
    result = np.clip(rounded,-32768,32767).astype('<i2')
    np.testing.assert_array_equal(result[:first],clean[:first])
    clipped = int(np.count_nonzero((rounded < -32768) | (rounded > 32767)))
    return result,dict(input_clipped_samples=clipped,filter_sha256=hashed(taps),filter_taps=len(taps),
                       filter_design_grid_points=8193,transition_samples=length)


def variants(task):
    name, baseline, out, protocol = task
    target = out/name
    if target.is_dir():
        row=json.loads((target/'manifest.json').read_bytes())
        if (row['protocol_sha256']!=protocol or row['prepare_sha256']!=file_hash(Path(__file__))
                or any(file_hash(target/(arm+'.npz')) != r['npz_sha256'] for arm,r in row['arms'].items())
                or set(row['arms'])!=set(ARM_SETTINGS)):
            raise ValueError('incompatible receipt in '+str(target))
        return name,row
    clean = np.fromfile(CORPUS/name/'input.pcm','<i2',count=124*RATE)
    with TemporaryDirectory(prefix='variants-'+name+'-',dir=out) as tmp:
        stage=Path(tmp)/'complete'
        stage.mkdir()
        records={}
        anchor_mel=None
        for arm,setting in ARM_SETTINGS.items():
            with TemporaryDirectory(dir=tmp) as child:
                scratch=Path(child)
                pcm,details=make_input(clean,setting)
                if hashed(pcm[:60*RATE])!=baseline['input_first_60s_sha256']:
                    raise ValueError('waveform changed before 60 seconds')
                raw=scratch/'input.pcm'
                pcm.tofile(raw)
                stream,stock=encode(raw,scratch)
                if stream.stat().st_size!=6200*266*2 or stock.stat().st_size!=124*RATE*2:
                    raise ValueError('wrong 124 s paired encoding')
                pre=before_onset(stream,stock)
                if any(pre[k]!=baseline[k] for k in pre):
                    raise ValueError('encoder or decoder history changed before EQ onset')
                data=central(stream,stock)
                native={k:hashed(v) for k,v in data.items()}
                if arm=='clean' and native!=baseline['native']:
                    raise ValueError('124s unchanged crop disagrees with complete 240s baseline')
                if arm=='clean':
                    anchor_mel=data['mel'].astype(np.float64)
                db_change=(data['mel']-anchor_mel)*(20/np.log(10))
                shift={}
                for region,columns in (('500_1500_hz',slice(5,12)),('1500_4000_hz',slice(12,19))):
                    per_frame=db_change[:,columns].mean(axis=1)
                    shift[region]=dict(mean_db=float(per_frame.mean()), median_db=float(np.median(per_frame)))
                path=stage/(arm+'.npz')
                np.savez_compressed(path,**data)
                records[arm]=dict(npz_sha256=file_hash(path), input_124s_sha256=file_hash(raw),
                                  g192_124s_sha256=file_hash(stream),stock_pcm_124s_sha256=file_hash(stock),
                                  input_first_60s_sha256=baseline['input_first_60s_sha256'],
                                  arrays_sha256=native,stock_log_mel_change_vs_clean=shift,**details,**pre)
        row = dict(source=name,protocol_sha256=protocol,prepare_sha256=file_hash(Path(__file__)),
                   full_baseline=baseline,arms=records)
        json_write(stage/'manifest.json',row)
        stage.rename(target)
    print('Prepared paired spectra and direct words for '+name,flush=True)
    return name,row


def run(action,out,workers):
    sources=checked_sources()
    out.mkdir(parents=True,exist_ok=True)
    baseline=out/'baseline.json'
    if action=='baseline':
        if baseline.exists():
            raise FileExistsError(baseline)
        with ProcessPoolExecutor(workers) as pool:
            rows=dict(pool.map(full,[(n,sources[n],out) for n in DONORS]))
        json_write(baseline,dict(donors=rows,input_seconds=240,source_receipt_sha256=file_hash(ORIGINAL),
                   encoder_sha256=file_hash(BINS/'EVS_cod'),decoder_sha256=file_hash(BINS/'EVS_dec')))
        return
    protocol_path=HERE/'protocol.md'
    protocol=file_hash(protocol_path)
    if protocol!=PROTOCOL:
        raise ValueError('paired control protocol differs from registration')
    pins=json.loads(baseline.read_bytes())
    if set(pins['donors'])!=set(DONORS) or pins['source_receipt_sha256']!=file_hash(ORIGINAL):
        raise ValueError('require successful full baseline reproduction on every donor')
    for name,row in sources.items():
        pin=pins['donors'][name]
        if (pin['input_sha256'],pin['stream_sha256'],pin['stock_pcm_sha256'])!=(row['input_sha256'],row['stream_sha256'],row['decoded_pcm_sha256']):
            raise ValueError('fresh baseline differs from published source')
    with ProcessPoolExecutor(workers) as pool:
        rows=dict(pool.map(variants,[(n,pins['donors'][n],out,protocol) for n in DONORS]))
    receipt=dict(protocol_sha256=protocol,prepare_sha256=file_hash(Path(__file__)),numpy=np.__version__,scipy=scipy.__version__,
                 sources=DONORS,baselines_sha256=file_hash(baseline),rate=RATE,word_samples=HOP,
                 scored_word_interval=[START,END],context_word_interval=[CONTEXT.start,CONTEXT.stop],
                 source_receipts={n:file_hash(out/n/'manifest.json') for n in rows},
                 sources_arms={n:{arm:r['npz_sha256'] for arm,r in row['arms'].items()} for n,row in rows.items()})
    json_write(out/'manifest.json',receipt)


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action', choices=('baseline','variants'))
    parser.add_argument('--output',type=Path,default=OUT)
    parser.add_argument('--workers',type=int,default=3)
    args=parser.parse_args()
    run(args.action,args.output,args.workers)
