"""Select an entire original announcer excerpt using the predeclared source-only gate."""
from hashlib import file_digest
import json
from pathlib import Path
import re
import subprocess
import sys

import numpy as np

HERE=Path(__file__).resolve().parent
AC=HERE.parents[1]
ROOT=AC.parents[2]
FIELD=ROOT/'work/dec02-spectrum'
WORK=FIELD/'rank-one-envelope/aircheck'
NORTH=AC/'north-korean-narration'
sys.path[:0]=[str(FIELD/'vocoder-tools'),str(FIELD/'open-speech/python'),str(NORTH)]
from screen import session
from vosk import KaldiRecognizer,Model,SetLogLevel

PROTO='2ecdda86e4e81b06382e3beb880e6057c6edfc6323201f7f73b3f8948fc3ec36'
SOURCES={
    'williams': ('b5555332f487aaf4f87d96e3a2f3890ca4fe1c211b829c870a0d244ff985a511',90),
    'reiff': ('6871c1e7f0512e8dbbb4ff371073c25fc152e2de7199511693e30d8e5c3850c3',147.6)}
REFS=FIELD/'march-signon/references'


def sha(p):
    with p.open('rb') as f:return file_digest(f,'sha256').hexdigest()


def check(p,pin):
    if sha(p)!=pin:raise ValueError(f'Hash mismatch at {p}')
    return p


def decode(path,rate,encoding):
    buf=subprocess.check_output(['ffmpeg','-v','error','-nostdin','-i',path,'-map','0:a:0','-ar',str(rate),'-ac','1','-f',encoding,'-'])
    return np.frombuffer(buf,'<i2' if encoding=='s16le' else '<f4')


def run():
    check(HERE/'protocol.md',PROTO)
    upstream=json.loads(check(AC/'march-signon/reference/templates.json','c91c6003ea4bff1d76e3a32cc89f06e1d0848f1cd9dea6894589a7c2516b77a2').read_bytes())
    files=json.loads((NORTH/'speech-screen-model.json').read_bytes())['file_hashes']
    for fn,pin in files.items():check(FIELD/'open-speech'/fn,pin)
    vad=session('silero');SetLogLevel(-1); asr=Model(str(FIELD/'open-speech/vosk-model-small-ko-0.22'))
    runs={}
    for k,(pin,begin) in SOURCES.items():
        original=check(REFS/(k+'.mp3'),pin)
        assert upstream['sources'][k]['sha256']==pin
        pcm=decode(original,16000,'s16le')
        buf=np.pad(pcm.astype('f4')/32768,(64,0))
        state=np.zeros((2,1,128),np.float32); hits=[]
        for n in range(0,len(pcm)-511,512):
            prob,state=vad.run(None,dict(input=buf[None,n:n+576],sr=np.array(16000,np.int64),state=state))
            if float(prob.item())>=.5:hits.append((n+256)/16000)
        asr_one=KaldiRecognizer(asr,16000);asr_one.SetWords(True); words=[]
        for n in range(0,len(pcm),4000):
            if asr_one.AcceptWaveform(pcm[n:n+4000].tobytes()):
                words.extend(json.loads(asr_one.Result()).get('result',[]))
        words.extend(json.loads(asr_one.FinalResult()).get('result',[]))
        times=np.array([.5*(w['start']+w['end']) for w in words if w['conf']>=.65 and re.search('[가-힣]',w['word'])])
        hits=np.array(hits)
        rows=[]; chosen=None
        for duration,each in [(24,2.4),(16.8,2.)]:
            limit=min(len(pcm)/16000,begin+240)
            for j in range(max(0,int(np.floor((limit-begin-duration+1e-8)/1.2))+1)):
                start=round(begin+1.2*j,3); end=round(start+duration,3)
                edges=np.linspace(start,end,4)
                # Explicit half-open comparisons keep exact terminal midpoints in the following third.
                counts=lambda arr:[int(np.count_nonzero((arr>=l)&(arr<r))) for l,r in zip(edges[:-1],edges[1:])]
                thirds=np.array(counts(hits))*0.032; words3=counts(times)
                ok=bool(sum(thirds)>=12 and min(thirds)>=each and sum(words3)>=3 and sum(x>0 for x in words3)>=2)
                row=dict(start=start,end=end,speech_seconds_by_third=thirds.tolist(),eligible_token_counts_by_third=words3,passed=ok)
                rows.append(row)
                if ok and chosen is None:chosen=row
            if chosen is not None:break
        runs[k]=dict(original_sha256=pin,source_url=upstream['sources'][k]['url'],
                     source_rate=upstream['sources'][k]['source_rate'],whole_samples_16k=len(pcm),search_start=begin,
                     chosen=chosen,all_candidates=rows)
        print(k,'chosen',chosen,'eligible',sum(r['passed'] for r in rows),'tested',len(rows),flush=True)
    info=dict(protocol_sha256=PROTO,script_sha256=sha(Path(__file__)),source='original analogue MP3 only',sources=runs,
              vad_sha256=sha(FIELD/'north-korean-narration/models/silero.onnx'),vosk_source_pins_sha256=sha(NORTH/'speech-screen-model.json'))
    (WORK/'screen.json').write_text(json.dumps(info,indent=2,allow_nan=False)+'\n')


if __name__=='__main__':run()
