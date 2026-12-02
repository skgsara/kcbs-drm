"""Render the frozen acoustic displacement on two station panels and score separately."""
from importlib.util import spec_from_file_location,module_from_spec
from pathlib import Path
from tempfile import TemporaryDirectory
import json
import sys
import numpy as np
from scipy.io import wavfile
import soundfile as sf

from fit import CORPUS,HERE,WORK,digest_array,inputs,read_inputs,selector,sha,tables
from contrast import ROOT,bounded,motion
AC=HERE.parents[1]
PROSODY=AC/'voiced-pitch/broadcast-prosody'
STATION=PROSODY/'bundled-harmonics/station-transfer'
PANELS=((57,76),(95,114))
def load(path,name):
    spec=spec_from_file_location(name,path)
    module=module_from_spec(spec);spec.loader.exec_module(module)
    return module

def filtered(render,record,i,original,target):
    base=record[i*640:(i+1)*640]
    if np.allclose(original,target,rtol=0,atol=1e-9):
        return base
    a,b=render.lsf_to_lpc(original),render.lsf_to_lpc(target)
    ratio=np.maximum(abs(render.EVAL@a),1.e-8)/np.maximum(abs(render.EVAL@b),1.e-8)
    gain=10**(np.clip(20*np.log10(ratio),-3,3)*render.FADE/20)
    frame=np.zeros(2048)
    start=i*640
    frame[384:1664]=record[start-320:start+960]
    correction=np.fft.irfft(np.fft.rfft(frame)*(gain-1))[704:1344]*render.TAPER
    return np.rint(np.clip(base.astype(float)+np.where(base==0,0.,correction),-32767,32767)).astype('<i2')

def forecast(books):
    freeze=json.loads((STATION/'forecasts.json').read_text())['native_sources']['nov28']
    w=ROOT/'work/dec02-spectrum/broadcast-prosody/bundled-harmonics/station-transfer/nov28.wav'
    assert sha(w)==freeze['signed_wav_sha256']
    rate,signal=wavfile.read(w,mmap=True)
    assert rate==32000 and signal.dtype==np.int16
    spec=freeze['inputs']['direct'];path=ROOT/spec['path'];assert sha(path)==spec['sha256']
    first=freeze['inputs']['first'];total=len(signal)//640
    words=np.zeros((total,33),np.uint8);mask=np.zeros_like(words,bool)
    with np.load(path) as z:
        coords=(20*z['ticks'][:,None]+np.arange(20)-first).ravel()
        valid=(coords>=0)&(coords<total)
        words[coords[valid]]=z['direct_octets'].reshape(-1,33)[valid]
        mask[coords[valid]]=z['direct_octet_mask'].reshape(-1,33)[valid]
    train=[read_inputs(p,books,True) for p in sorted((CORPUS/'donors').glob('s[0-9][0-9]'))]
    samples=[]
    for start in (21,81):
        x=words[50*start:50*start+3000];m=mask[50*start:50*start+3000]
        item=inputs(x,m,np.arange(3000),books,True)
        item['labels']=selector(x,m,item['layout'],books)
        samples.append(item)
    target,ordered,changes=motion(train,samples)
    scale=json.loads((HERE/'contrast-results.json').read_text())['direct_gain']
    estimated={k:bounded(ordered,v,scale,target) for k,v in changes.items()}
    render=load(AC/'lsf-subspaces/synthesis/render.py','public_lsf_shape')
    receipt=dict(protocol_sha256=sha(HERE/'broadcast-sensitivity.md'),code_sha256=sha(Path(__file__)),
                 signed_source_sha256=sha(w),projection_sha256=sha(path),gain=scale,
                 earlier_contrast_sha256=sha(HERE/'contrast-results.json'),panels={})
    for n,((a,b),origin) in enumerate(zip(PANELS,(21,81))):
        arms={'baseline':signal[a*32000:b*32000].copy()}
        for k,lsf in estimated.items():
            wave=arms['baseline'].copy()
            for frame in range(a*50,b*50):
                j=n*3000+frame-50*origin
                if target['layout'][j]>=0:
                    wave[(frame-a*50)*640:(frame-a*50+1)*640]=filtered(render,signal,frame,ordered[j],lsf[j])
            arms[k]=wave
        panel=f'{a}-{b}';receipt['panels'][panel]={}
        for k,v in arms.items():
            assert not np.any(v[arms['baseline']==0])
            np.save(WORK/(panel+'-'+k+'.npy'),v)
            receipt['panels'][panel][k]=dict(pcm_sha256=digest_array(v),samples=len(v),
                    changed_samples=int(np.count_nonzero(v!=arms['baseline'])),
                    rails=int(np.sum((v==32767)|(v==-32768))))
    (HERE/'broadcast-forecasts.json').write_text(json.dumps(receipt,indent=2)+'\n')

def score():
    from pystoi import stoi
    receipt=json.loads((HERE/'broadcast-forecasts.json').read_text())
    recordings={}
    for panel,arms in receipt['panels'].items():
        recordings[panel]={}
        for k,pin in arms.items():
            wav=np.load(WORK/(panel+'-'+k+'.npy'))
            assert digest_array(wav)==pin['pcm_sha256']
            recordings[panel][k]=wav
    side=load(AC/'simulcast-validation/sideband-reference/listening/compare.py','receiver_am_sidebands')
    prior=json.loads((STATION/'results.json').read_text())
    full=ROOT/'work/dec02-spectrum/simulcast-validation/comparison/6100.wav'
    assert sha(full)==prior['references']['full_am_sha256']
    all_am,rate=sf.read(full);assert rate==12000
    result={}
    for name,ref in [('lower',side.sidebands()['lower']),('full',all_am)]:
        panels={}
        for a,b in PANELS:
            panel=f'{a}-{b}'
            target=side.aligned(ref,a,(b-a)*32000)
            values={}
            for k,x in recordings[panel].items():
                np.random.seed(20261202)
                values[k]=float(stoi(target.astype(float),x.astype(float),32000,extended=True))
            assert abs(values['baseline']-prior['radio'][name]['panels'][panel]['estoi']['received'])<1e-8
            panels[panel]=values
        result[name]=panels
    out=dict(forecasts_sha256=sha(HERE/'broadcast-forecasts.json'),references=prior['references'],estoi=result)
    (HERE/'broadcast-scores.json').write_text(json.dumps(out,indent=2)+'\n')
    print(result,flush=True)

if __name__=='__main__':
    if sys.argv[1]=='score':score()
    else:
        with TemporaryDirectory() as tmp:forecast(tables(Path(tmp)))
