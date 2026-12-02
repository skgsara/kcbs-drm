"""Classify only the fixed, original 2013/2022 archival radio intervals."""
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from zipfile import ZipFile
import json
import re
import subprocess
import sys

import numpy as np
from source_screen import HERE,ROOT,WORK,NORTH,FIELD,check,sha,session,decode,KaldiRecognizer,Model,SetLogLevel

REG='420b3fda6cf9430461a75415f56e000b2ed074a2dda128907ad55816afa301b9'
YAM='4d8b4a53282dc83ef04e3e7dbc4fbc98082e34e44ed798e16c3a0cdd4c584faf'
SPANS={'oct08':(720,900),'oct09':(780,960),'hourly':(0,132),'oct04_3205':(0,240),'oct04_6140':(0,240)}
DEPS=WORK/'secondary-deps'
sys.path.insert(0,str(DEPS/'py'))
from ai_edge_litert.interpreter import Interpreter


def one(task):
    name,original,model=task
    path=check(ROOT/original['path'],original['sha256'])
    rate=int(subprocess.check_output(['ffprobe','-v','error','-select_streams','a:0','-show_entries','stream=sample_rate',
                                     '-of','default=noprint_wrappers=1:nokey=1',path]).decode().strip())
    begin,end=SPANS[name]
    buf=np.frombuffer(subprocess.check_output(['ffmpeg','-v','error','-nostdin','-i',path,'-ss',str(begin),'-t',
                                              str(end-begin),'-map','0:a:0','-ar','16000','-ac','1','-f','s16le','-']),'<i2')
    assert len(buf)==(end-begin)*16000
    y=buf.astype('f4')/32768; gain=min(.1/np.sqrt(np.mean(y.astype('f8')**2)),10**(-1/20)/np.max(abs(y)))
    y=np.array(y*gain,dtype='f4')
    m=Interpreter(model_path=str(check(DEPS/'yamnet.tflite',YAM)),num_threads=1)
    m.allocate_tensors();inp,=m.get_input_details();out,=m.get_output_details()
    assert tuple(inp['shape'])==(15600,)
    with ZipFile(DEPS/'yamnet.tflite') as f:labels=f.read('yamnet_label_list.txt').decode().splitlines()
    speech=[labels.index(k) for k in ('Speech','Conversation','Narration, monologue')];music=[labels.index(k) for k in ('Music','Singing')]
    tags=[]
    for i in range(0,len(y)-15599,7680):
        m.set_tensor(inp['index'],y[i:i+15600]);m.invoke();pred=m.get_tensor(out['index']).reshape(-1)
        if max(pred[speech])>=.2 and max(pred[speech])>max(pred[music]):tags.append(begin+(i+7800)/16000)
    sil=session('silero');state=np.zeros((2,1,128),'f4');vad=[]
    padded=np.pad(y,(64,0))
    for i in range(0,len(y)-511,512):
        p,state=sil.run(None,dict(input=padded[None,i:i+576],state=state,sr=np.array(16000,np.int64)))
        if float(p.item())>=.5:vad.append(begin+(i+256)/16000)
    rec=KaldiRecognizer(model,16000);rec.SetWords(True)
    pcm=np.rint(y*32768).astype('<i2');words=[]
    for i in range(0,len(pcm),4000):
        if rec.AcceptWaveform(pcm[i:i+4000].tobytes()):words.extend(json.loads(rec.Result()).get('result',[]))
    words.extend(json.loads(rec.FinalResult()).get('result',[]))
    times=[begin+(w['start']+w['end'])/2 for w in words if w['conf']>=.65 and re.search('[가-힣]',w['word'])]
    def counts(arr,edges):
        a=np.array(arr)
        return np.array([np.sum((a>=l)&(a<r)) for l,r in zip(edges[:-1],edges[1:])])
    rows=[]
    for i in range(int((end-begin-24)/1.2+1e-7)+1):
        start=round(begin+1.2*i,3);edges=start+np.array([0,8,16,24])
        ym=counts(tags,edges)*.48; sm=counts(vad,edges)*.032;vs=counts(times,edges)
        ok=sum(ym)>=12 and min(ym)>=2.4 and (sum(sm)>=6 or (vs.sum()>=4 and sum(vs>0)>=2))
        rows.append(dict(start=start,end=round(start+24,3),speech_seconds_by_third=ym.tolist(),
                         silero_seconds=sm.tolist(),vosk_counts=vs.tolist(),passed=bool(ok)))
    chosen=next((r for r in rows if r['passed']),None)
    result=dict(source_sha256=original['sha256'],source_url=original['url'],source_rate=rate,screen_span=[begin,end],
                screen_gain=float(gain),chosen=chosen,all_candidates=rows)
    print(name,'eligible',sum(r['passed'] for r in rows),'first',chosen,flush=True)
    return name,result


if __name__=='__main__':
    check(HERE/'second-protocol.md',REG)
    for n,pin in json.loads((NORTH/'speech-screen-model.json').read_bytes())['file_hashes'].items():check(FIELD/'open-speech'/n,pin)
    SetLogLevel(-1);model=Model(str(FIELD/'open-speech/vosk-model-small-ko-0.22'))
    originals=json.loads((WORK/'originals.json').read_bytes())
    with ThreadPoolExecutor(2) as pool:rows=dict(pool.map(one,[(k,originals[k],model) for k in SPANS]))
    admit=[k for k,r in rows.items() if r['chosen'] and not(k=='oct04_6140' and rows['oct04_3205']['chosen'])]
    result=dict(protocol_sha256=REG,originals_sha256=sha(WORK/'originals.json'),screen_sha256=sha(Path(__file__)),
                yamnet_sha256=YAM,silero_sha256=sha(FIELD/'north-korean-narration/models/silero.onnx'),
                vosk_pins_sha256=sha(NORTH/'speech-screen-model.json'),sources=rows,admitted=admit)
    (WORK/'second-screen.json').write_text(json.dumps(result,indent=2,allow_nan=False)+'\n')
