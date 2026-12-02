"""Produce independent Whisper hypotheses on fixed single-IQ and AM passages."""
import argparse
from importlib.util import module_from_spec, spec_from_file_location
import json
from pathlib import Path
import re
import subprocess

import numpy as np
from scipy.io import wavfile
from scipy.signal import resample_poly

HERE = Path(__file__).resolve().parent
SPEC = spec_from_file_location('previous_multilingual_readback', HERE.parent/'readback.py')
base = module_from_spec(SPEC)
SPEC.loader.exec_module(base)
WORK = base.WORK/'strong-model'
OUT = WORK/'readback'
PROTO = 'eeeb779527a84264aba683924b4e58d846b9ad27e8e5655e75d71e6546f0488e'
MODEL = '394221709cd5ad1f40c46e6031ca61bce88931e6e088c188294c6d5a55ffa7e2'
SOURCE = '43adb26e8f772e5fa78a66c8d050a097be3bde2dce1298e2aebf9a0e8de04bf9'
FLEURS = 'a9caf9240232df870de0d503400017dfcaa4a29185d4f437037722bf933e0a07'
FLEURS_META = '4f22ca97c7f4c2ab8d85587b61bffd30acfe362aa8632feccdfe24b72afc3e59'
TAR = '166140e9a6d8a36f787a2bd77f8f44dd64874f12dd8359ff7c1f4f9acb86202e'
WINDOWS = ((57,76),(95,114),(6,12))
MODES = ('ko','auto')

def save(path, data):
    with path.open('x') as f:
        json.dump(data, f, indent=2, ensure_ascii=False, allow_nan=False)
        f.write('\n')

def read(path):
    return json.loads(path.read_text())

def waveform(path, expected):
    sr, data = wavfile.read(base.checked(path, expected))
    if sr != 32000 or data.ndim != 1 or data.dtype != np.int16:
        raise ValueError('invalid signed waveform')
    return data.astype(float)/32768

def prepare(out):
    base.checked(HERE/'protocol.md', PROTO)
    out.mkdir(parents=True, exist_ok=False)
    shipped = base.FIELD/'contextual-speech/waveform-objective/headroom/out'
    drm = waveform(shipped/'nov28/candidate.wav', SOURCE)
    am = np.load(base.checked(base.FIELD/'simulcast-validation/sideband-reference/reference.npy', base.AM),allow_pickle=False)
    if len(drm) != 9497600 or am.shape != (3600000,):
        raise ValueError('wrong radio extent')
    signals = {}
    for a,b in WINDOWS:
        segment = drm[a*32000:b*32000]
        loc = a*12000-63120-326*15/16+np.arange(len(segment))*3/8
        lo,hi = int(np.floor(loc[0])),int(np.ceil(loc[-1]))+1
        signals[f'drm-{a}'] = segment
        signals[f'drm-{a}-reverse'] = segment[::-1]
        signals[f'am-{a}'] = np.interp(loc,np.arange(lo,hi),am[lo:hi])
    folder=base.FIELD/'korean-readback/bandwidth-control'
    authored=read(base.checked(folder/'frozen.json',FLEURS_META))
    row,=[v for v in authored['utterances'] if v['prompt_id']=='1566']
    crop=slice(row['start_sample'],row['end_sample'])
    stock=authored['files']['stock']
    signals['control-stock']=waveform(folder/stock['path'],stock['sha256'])[crop]
    signals['control-drm']=waveform(shipped/'fleurs/candidate.wav',FLEURS)[crop]
    previous=read(base.WORK/'readback/inputs.json')
    rows={}
    for key, x in signals.items():
        y=resample_poly(x,1,2)
        scale=min(.1/np.sqrt(np.mean(y*y)),.95/np.max(abs(y)))
        dest=out/(key+'.wav')
        wavfile.write(dest,16000,np.rint(32768*scale*y).astype('<i2'))
        pin=base.digest(dest)
        if (key.startswith('am-') or key=='control-stock') and pin!=previous[key]['wav_sha256']:
            raise ValueError('reference conversion changed')
        rows[key]=dict(wav_sha256=pin, seconds=len(y)/16000, gain=float(scale))
    save(out/'inputs.json',dict(protocol_sha256=PROTO, drm_sha256=SOURCE, am_sha256=base.AM, files=rows))

def recognize(out):
    base.checked(HERE/'protocol.md',PROTO)
    base.checked(WORK/'whisper.cpp-v1.7.6.tar.gz',TAR)
    model=base.checked(WORK/'ggml-large-v3-turbo-q5_0.bin',MODEL)
    exe=WORK/'build/bin/whisper-cli'
    inputs=read(out/'inputs.json')
    if inputs['protocol_sha256']!=PROTO:
        raise ValueError('wrong study')
    files={}
    for name, row in inputs['files'].items():
        original=base.checked(out/(name+'.wav'),row['wav_sha256'])
        files[name]={}
        for lang in MODES:
            prefix=out/(name+'-'+lang)
            logfile=prefix.with_suffix('.log')
            tokenfile=prefix.with_suffix('.json')
            done=prefix.with_suffix('.done')
            if not done.exists():
                args=[str(exe),'-m',str(model),'-t','2','-ng','-bo','1','-bs','1','-mc','0','-nf','-l',lang,'-ojf','-of',str(prefix),'-f',str(original)]
                with logfile.open('wb') as f:
                    subprocess.run(args,check=True,stdout=f,stderr=subprocess.STDOUT)
                done.write_text(base.digest(tokenfile)+'\n')
            base.checked(tokenfile,done.read_text().strip())
            js=json.loads(tokenfile.read_bytes().decode('utf8','surrogateescape'),strict=False)
            if js['params']['language'] != lang or js['params']['translate']:
                raise ValueError('different decoding parameters')
            info={'sha256':base.digest(tokenfile),'log_sha256':base.digest(logfile),'file':tokenfile.name,'language':js['result']['language']}
            if lang=='auto':
                capture=re.search(r'auto-detected language: (\S+) \(p = ([0-9.]+)\)', logfile.read_text(errors='replace'))
                if not capture or capture[1]!=info['language']:
                    raise ValueError('missing auto-language result')
                info['probability']=float(capture[2])
            files[name][lang]=info
            print('sealed',name,lang,flush=True)
    save(out/'hypotheses.json',dict(protocol_sha256=PROTO,model_sha256=MODEL,binary_sha256=base.digest(exe),script_sha256=base.digest(Path(__file__)),inputs_sha256=base.digest(out/'inputs.json'),files=files))

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('action',choices=['prepare','recognize'])
    p.add_argument('--directory',type=Path,default=OUT)
    a=p.parse_args()
    {'prepare':prepare,'recognize':recognize}[a.action](a.directory)
