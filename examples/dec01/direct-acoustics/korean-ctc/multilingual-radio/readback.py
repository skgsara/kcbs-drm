"""Run fixed multilingual language ID and timed Korean readback on sealed waveforms."""
import argparse
from hashlib import file_digest
import json
from pathlib import Path
import re
import subprocess
import unicodedata

import numpy as np
from scipy.io import wavfile
from scipy.signal import resample_poly

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[4]
FIELD = ROOT/'work/dec02-spectrum'
WORK = FIELD/'multilingual-radio'
MODEL = '60ed5bc3dd14eea856493d334349b405782ddcaf0028d4b5df4088345fba2efe'
TARBALL = '06eed84de310fdf5408527e41e863ac3b80b8603576ba0521177464b1b341a3a'
DRM = 'b9ea54c7423a390d7a803ee7e3aeac2f595c9630ad0aa7b7b78dc6682efb00d4'
AM = '2ddf965b43aaa1eaa454e5e50a7c1bc1e44e455cfc589978f2c8492d2ef7907d'
WINDOWS = ((57,76),(95,114),(6,12),(38,51),(54,57),(76,95))


def digest(path):
    with path.open('rb') as f:
        return file_digest(f,'sha256').hexdigest()


def checked(path, expected):
    if digest(path) != expected:
        raise ValueError(f'different input: {path}')
    return path


def read_inputs():
    loc = FIELD/'simulcast-validation'
    rate, drm = wavfile.read(checked(loc/'receiver-waveform/estimated-speech/estimate-001.wav', DRM))
    am = np.load(checked(loc/'sideband-reference/reference.npy', AM), allow_pickle=False)
    if rate != 32000 or drm.dtype != np.int16 or drm.shape != (9497600,) or am.shape != (3600000,):
        raise ValueError('received wav clock differs')
    for start,end in WINDOWS:
        wave = drm[start*rate:end*rate].astype(float)/32768
        grid = start*12000-63120-326*15/16 + np.arange(len(wave))*3/8
        lo, hi = int(np.floor(grid[0])), int(np.ceil(grid[-1]))+1
        for name,track in [('drm',wave),('am',np.interp(grid,np.arange(lo,hi),am[lo:hi]))]:
            yield f'{name}-{start}', track
            yield f'{name}-{start}-reverse', track[::-1]
    folder = FIELD/'korean-readback/bandwidth-control'
    seal = json.loads((folder/'frozen.json').read_bytes())
    row, = [v for v in seal['utterances'] if v['prompt_id']=='1566']
    for name in ('stock','waveform'):
        record = seal['files'][name]
        sr, wave = wavfile.read(checked(folder/record['path'],record['sha256']))
        if sr != rate or wave.dtype != np.int16:
            raise ValueError('invalid authored control')
        yield 'control-'+name,wave[row['start_sample']:row['end_sample']].astype(float)/32768


def timed_words(js):
    # The upstream output writes literal UTF-8 byte pieces. Reassemble Korean characters before normalization.
    words = []
    for segment in js['transcription']:
        items = [t for t in segment['tokens'] if t['id'] < 50257]
        data = bytearray()
        times = []
        for t in items:
            piece = t['text'].encode('utf8','surrogateescape')
            where = t.get('offsets')
            if not where:
                raise ValueError('per-token times missing')
            data.extend(piece)
            times.extend([(where['from'],where['to'])]*len(piece))
        reconstructed = data.decode('utf8',errors='replace').strip()
        if reconstructed != segment['text'].strip().encode('utf8','surrogateescape').decode('utf8',errors='replace'):
            raise ValueError('timed pieces disagree with transcript')
        for m in re.finditer(rb'\S+', bytes(data)):
            word = ''.join(c for c in unicodedata.normalize('NFC',m.group().decode('utf8',errors='replace')) if '가' <= c <= '힣')
            if word:
                words.append((word,(times[m.start()][0]+times[m.end()-1][1])/2000))
    return words


def pair(reference, estimate):
    unused = set(range(len(estimate)))
    hits = []
    for word,t in reference:
        options = [i for i in unused if estimate[i][0] == word and abs(estimate[i][1]-t) <= 1]
        if options:
            matched = min(options,key=lambda i:(abs(estimate[i][1]-t),i))
            hits.append(word)
            unused.remove(matched)
    return dict(occurrences=len(hits),distinct_multisyllabic=len({w for w in hits if len(w)>=2}),
                monosyllables=sorted({w for w in hits if len(w)==1}))


def run(out):
    out.mkdir(parents=True,exist_ok=True)
    exe = WORK/'whisper.cpp-1.5.4/main'
    checked(WORK/'whisper.cpp-v1.5.4.tar.gz',TARBALL)
    model = checked(WORK/'model/ggml-base.bin',MODEL)
    files = {}
    for name,wave in read_inputs():
        audio = resample_poly(wave,1,2)
        gain = min(.1 / np.sqrt(np.mean(audio**2)),.95/np.max(abs(audio)))
        dest = out/(name+'.wav')
        wavfile.write(dest,16000,np.rint(32768*gain*audio).astype('<i2'))
        files[name] = {'wav_sha256':digest(dest),'gain':float(gain)}
    # Seal input conversions before either model pass.
    (out/'inputs.json').write_text(json.dumps(files,indent=2)+'\n')
    streams = {}
    for name,row in files.items():
        wav = out/(name+'.wav')
        args = [str(exe),'-m',str(model),'-t','2','-ng','-bo','1','-bs','1','-mc','0','-nf','-f',str(wav)]
        for mode,options in [('identify',['-l','auto','-dl']),('korean',['-l','ko','-ojf','-of',str(out/name)])]:
            log = out/(name+'-'+mode+'.log')
            with log.open('wb') as f:
                subprocess.run(args+options,stdout=f,stderr=subprocess.STDOUT,check=True)
            if mode == 'identify':
                logline = log.read_text(errors='replace')
                m = re.search(r'auto-detected language: (\S+) \(p = ([0-9.]+)\)',logline)
                if not m:
                    raise ValueError('missing language ID '+name)
                row['unprompted_language'], row['language_probability'] = m.group(1),float(m.group(2))
            else:
                js = json.loads((out/(name+'.json')).read_bytes().decode('utf8','surrogateescape'),strict=False)
                tokens = timed_words(js)
                row['timed_word_count'] = len(tokens)
                streams[name] = tokens
        print('completed', name, flush=True)
    rows = {}
    for start,end in WINDOWS:
        ref = streams[f'am-{start}']
        record = {k:pair(ref,streams[name]) for k,name in [('matched',f'drm-{start}'),('reversed_drm',f'drm-{start}-reverse')]}
        if start in (57,95):
            record['exchanged']=pair(ref,streams['drm-95' if start==57 else 'drm-57'])
        rows[start] = record
    control = {n:dict(contains_korean_percent=any('퍼센트' in w for w,t in streams[n]),
                      contains_registered_word=any(w=='퍼센트가' for w,t in streams[n])) for n in ('control-stock','control-waveform')}
    report = dict(protocol_sha256=digest(HERE/'protocol.md'),script_sha256=digest(Path(__file__)),binary_sha256=digest(exe),
                  model_sha256=MODEL,tarball_sha256=TARBALL,recordings=files,matched_words=rows,authored_controls=control)
    (out/'result.json').write_text(json.dumps(report,ensure_ascii=False,allow_nan=False,indent=2)+'\n')


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('output',type=Path)
    run(p.parse_args().output)
