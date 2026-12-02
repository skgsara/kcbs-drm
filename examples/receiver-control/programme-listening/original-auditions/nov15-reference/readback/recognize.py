"""Seal receiver words before opening the fixed-clock speech comparison."""
import argparse
import hashlib
import importlib.util
import json
import subprocess
from pathlib import Path

import numpy as np
import onnxruntime as ort
from scipy.io import wavfile
from scipy.signal import resample_poly
import soundfile as sf

HERE = Path(__file__).resolve().parent
ROOT = next(p for p in HERE.parents if (p/'.git').is_dir())
FIELD = ROOT/'work/dec02-spectrum'
WORK = FIELD/'original-nov15-reference/readback'
AC = ROOT/'examples/dec01/direct-acoustics'
PROTO = 'e6edde9e0198b6ceb263b8bbe3d4975eadb4604a0b958a86350c85ca149be724'
REPORT = 'ced7aa4ada23184430c952c0e4ab76ab8100f0b10a510eae367f4b6456b1fdb7'
ARCHIVE = 'dfbb17d96066335030e563af33a2055002bacb5dbc25fb6e5dc9309bbb5f5b8d'
MODEL = '394221709cd5ad1f40c46e6031ca61bce88931e6e088c188294c6d5a55ffa7e2'
STRONG = FIELD/'multilingual-radio/strong-model'
DURATION = 393600  # 24.6 seconds at 16 kHz
CONTEXT = 12000
RATE = 16000


def module(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    result = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(result)
    return result


def digest(path):
    with path.open('rb') as f:
        return hashlib.file_digest(f,'sha256').hexdigest()


def checked(path, pin):
    if digest(path) != pin:
        raise ValueError(f'Unexpected digest for {path}')
    return path


def read(path):
    return json.loads(path.read_bytes())


def save(path, data):
    blob = (json.dumps(data,ensure_ascii=False,indent=2,allow_nan=False)+'\n').encode()
    if path.exists() and path.read_bytes()!=blob:
        raise ValueError(f'Seal changed: {path}')
    path.write_bytes(blob)


def models():
    c = module('nov15_ctc',AC/'korean-ctc/recognize.py')
    v = module('nov15_vosk',AC/'open-korean-recognition/recognize.py')
    opts=ort.SessionOptions()
    opts.intra_op_num_threads=opts.inter_op_num_threads=1
    session=ort.InferenceSession(str(checked(c.WORK/'model.onnx',c.MODEL)),opts,providers=['CPUExecutionProvider'])
    vocab={i:k for k,i in read(checked(c.WORK/'vocab.json',c.VOCAB)).items()}
    folder=FIELD/'open-speech/vosk-model-small-ko-0.22'
    v.model_check(folder)
    v.SetLogLevel(-1)
    model=v.Model(str(folder))
    def decode(pcm):
        ctc=c.recognize(session,vocab,pcm.astype(float)/32768,RATE)
        rec=v.KaldiRecognizer(model,RATE)
        rec.SetWords(True)
        words=[]
        for at in range(0,len(pcm),4000):
            if rec.AcceptWaveform(pcm[at:at+4000].tobytes()):
                words.extend(json.loads(rec.Result()).get('result',[]))
        words.extend(json.loads(rec.FinalResult()).get('result',[]))
        return dict(ctc=ctc['words'],ctc_labels=ctc['labels_sha256'],
                    vosk=[[r['start'],r['end'],r['word'],r['conf']] for r in words])
    return decode,dict(ctc=c.MODEL,ctc_code=digest(Path(c.__file__)),vocab=c.VOCAB,
                       vosk=v.ZIP_SHA,vosk_verification=digest(Path(v.__file__)))


def whisper(pcm, index, model, exe):
    base=WORK/f'archive-{index:+03d}'
    path=base.with_suffix('.wav')
    wavfile.write(path,RATE,pcm)
    dest=base.with_suffix('.json')
    done=base.with_suffix('.done')
    if not done.exists():
        with base.with_suffix('.log').open('wb') as log:
            subprocess.run([str(exe),'-m',str(model),'-t','2','-ng','-bo','1','-bs','1','-mc','0','-nf','-l','ko',
                            '-ojf','-of',str(base),'-f',str(path)],check=True,stdout=log,stderr=subprocess.STDOUT)
        save(done,dict(result=digest(dest),wav=digest(path),model=MODEL,cli=digest(exe)))
    meta=read(done)
    if (meta['wav'],meta['model'],meta['cli'])!=(digest(path),MODEL,digest(exe)):
        raise ValueError('Whisper cache mismatch')
    doc=json.loads(checked(dest,meta['result']).read_bytes().decode('utf8','surrogateescape'),strict=False)
    if doc['params']['language']!='ko' or doc['params']['translate']:
        raise ValueError('Changed Whisper configuration')
    words=[]
    for segment in doc['transcription']:
        lexemes=[(r['text'].encode('utf8','surrogateescape'),r['offsets']) for r in segment['tokens'] if r['id']<50257]
        text=b''.join(s for s,_ in lexemes)
        offsets=[span for s,span in lexemes for _ in s]
        pos=0
        for block in text.split():
            left=text.index(block,pos)
            pos=left+len(block)
            words.append([offsets[left]['from']/1000,offsets[pos-1]['to']/1000,block.decode('utf8','replace')])
    return dict(whisper=words,whisper_raw=meta['result'])


def run(which):
    checked(HERE/'protocol.md',PROTO)
    WORK.mkdir(parents=True,exist_ok=True)
    report=read(checked(FIELD/'broadcast-prosody/current-3205/report.json',REPORT))
    entry,=report['speech']['files']
    if which=='query':
        source=FIELD/'broadcast-prosody/current-3205'/entry['file']
        pin=entry['sha256']
        indices=range(8)
        anchor=0
    else:
        query=read(HERE/'query.json')
        checked(WORK/'query.json',query['raw_sha256'])
        if query['protocol']!=PROTO or query['source']!=entry['sha256']:
            raise ValueError('Unsealed query')
        source=FIELD/'original-nov15-reference/kst-48000-stereo.flac'
        indices=range(-1,9)
        pin=ARCHIVE
        anchor=1356000  # 84.75s
    audio,sr=sf.read(checked(source,pin),always_2d=True)
    if audio.shape!=((6297600,1) if which=='query' else (19200000,2)) or sr!=(32000 if which=='query' else 48000):
        raise ValueError('Different waveform properties')
    x=resample_poly(audio.mean(axis=1),1,sr//RATE)
    decode, signatures=models()
    if which=='archive':
        model=checked(STRONG/'ggml-large-v3-turbo-q5_0.bin',MODEL)
        exe=STRONG/'build/bin/whisper-cli'
        signatures.update(whisper=MODEL,cli=digest(exe))
    chunks={}
    for idx in indices:
        a=anchor+idx*DURATION
        left=max(0,a-CONTEXT)
        right=min(len(x),a+DURATION+CONTEXT)
        segment=x[left:right]
        gain=min(.1/max(1e-12,np.sqrt(np.mean(segment**2))),.95/max(1e-12,np.max(abs(segment))))
        pcm=np.rint(32768*gain*segment).astype('<i2')
        tokens=decode(pcm)
        if which=='archive':
            tokens.update(whisper(pcm,idx,model,exe))
        chunks[idx]=dict(left=(left-anchor)/RATE,right=(right-anchor)/RATE,
                         center=[idx*DURATION/RATE,(idx+1)*DURATION/RATE],
                         pcm=hashlib.sha256(pcm.tobytes()).hexdigest(),tokens=tokens)
        print(which,idx,'complete',flush=True)
    raw=WORK/f'{which}.json'
    save(raw,dict(chunks=chunks))
    seal=dict(protocol=PROTO,code=digest(Path(__file__)),source=pin,report=REPORT,models=signatures,raw_sha256=digest(raw),
              chunk_pcm={i:r['pcm'] for i,r in chunks.items()},received_ranges=entry['received_ranges'])
    if which=='archive':
        seal['query_seal']=digest(HERE/'query.json')
    save(HERE/f'{which}.json',seal)
    print(which,digest(HERE/f'{which}.json'),flush=True)


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('which',choices=['query','archive'])
    run(parser.parse_args().which)
