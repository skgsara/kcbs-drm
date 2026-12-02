"""Measure fixed-clock pYIN tracks, including blinded native stereo-stem probes."""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess

import librosa
import numpy as np
from scipy.io import wavfile
from scipy.signal import resample_poly

HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[5]
FIELD=ROOT/'work/dec02-spectrum'
OUT=FIELD/'music-period-trajectory/performance-stems'
PROTO='81b15c74a7560bc32cb1e6a03ae3732bf7d1f820b767d8ddcc65a1198254b2a0'
PARAM={'voice':(85,800,.5),'bass':(40,350,.5),'query':(40,800,.2)}
CLIPS=[(f'duet-{t}', 'duet',t,t-16.04,500 if t<60 else 300) for t in (20,30,40,50,60)]
CLIPS.extend([('cd-primary','instrumental',2.4,1952851/16000+5.20,600),
              ('cd-second','instrumental',14.4,1952851/16000+17.20,600)])
RADIO={
    'duet':('programme-listening/nov19-duet-reacquire','ac5adab7820945328e30134ef62c22918f3bf539f7a2b8104084d780869cb815',
        'nov19-received-period/170940/estimated-repeat-rate','c55c244e47c514f95380f3c30605fa15b98b55af0fb25df330d6c482c034c938'),
    'instrumental':('programme-listening/expanded/nov27','3f749fa5ba862a87879a0afc99fd140ebd2f7c24cf263d438700e4d35b81c7f9',
        'programme-listening/nov27/radio/estimated-repeat-rate','072e08c3e00ed10e003b9e636f7e7af80c93723644743d319ff1b70c0352e31c')
}


def sha(path):
    with Path(path).open('rb') as f:
        return hashlib.file_digest(f,'sha256').hexdigest()


def read(path):
    return json.loads(Path(path).read_bytes())


def checked(path,pin):
    if sha(path)!=pin:
        raise ValueError(f'File changed: {path}')
    return path


def save(path,data):
    path.write_text(json.dumps(data,indent=2,allow_nan=False)+'\n')


def mono16(x):
    return resample_poly(x,160,441).astype(np.float32)


def frame_grid(x,start,words):
    # Include a second of context on both sides. pYIN's t=0 frame then lands
    # on the same physical phase across each compared source and signed query.
    first=round(16000*start)+160-16000
    final=first+(words+100)*320
    lo,hi=max(0,first),min(len(x),final)
    return np.pad(x[lo:hi],(lo-first,final-hi))


def local_rms(x):
    padded=np.pad(x.astype(float),1024)
    running=np.r_[0.,np.cumsum(padded*padded)]
    t=np.arange(0,len(x)+1,320)
    return np.sqrt(np.maximum(0.,(running[t+2048]-running[t])/2048))


def pitches(x,start,n,role,mix=None):
    cut=frame_grid(x,start,n)
    lo,hi,threshold=PARAM[role]
    hz,voiced,prob=librosa.pyin(cut,sr=16000,fmin=lo,fmax=hi,frame_length=2048,hop_length=320)
    keep=voiced & (prob>=threshold) & (local_rms(cut)>=10**(-70/20))
    if mix is not None:
        keep &= local_rms(cut)>=.2*local_rms(frame_grid(mix,start,n))
    return np.where(keep,hz,np.nan)[50:50+n]


def received():
    rows={}
    for kind,(folder,pin,track,tpin) in RADIO.items():
        d=FIELD/folder
        report=read(d/'report.json')
        item=report['music']['files'][0]
        assert report['music']['profile']=='119_source_spectrum_with_bass' and item['sha256']==pin
        path=checked(d/item['file'],pin)
        rate,pcm=wavfile.read(path)
        assert rate==32000 and pcm.dtype==np.int16
        signal=resample_poly(pcm.astype(float)/32768,1,2).astype(np.float32)
        origin=20*item['first_native_tick']+item['first_slot']
        words=item['timeline_slots']
        assert len(signal)==words*320
        available=np.zeros(words,bool)
        for i,k in item['received_ranges']:
            available[i:i+k]=True
        trackdir=FIELD/track
        trace=read(trackdir/'report.json')
        assert trace['projection_sha256']==report['music']['projection_sha256']
        path2=checked(trackdir/trace['track_file'],tpin)
        ordered=np.full(words,np.nan)
        support=np.zeros(words,bool)
        with np.load(path2,allow_pickle=False) as z:
            ix=z['native_word'].astype('i8')-origin
            ordered[ix]=z['repeat_hz']
            support[ix]=z['tcx_support']
        np.testing.assert_array_equal(available,np.isfinite(ordered))
        for key,group,t,ref,n in CLIPS:
            if group!=kind: continue
            ix=round(t*50); s=slice(ix,ix+n)
            hz=pitches(signal,t,n,'query')
            dest=OUT/(key+'-query.npz')
            np.savez(dest,signed=np.where(available[s],hz,np.nan),ordered=ordered[s],
                     tcx=np.where(support[s],ordered[s],np.nan),observed=available[s])
            rows[key]=dict(file=dest.name,sha256=sha(dest),waveform=pin,ordered=tpin,projection=trace['projection_sha256'],
                iq=report['iq_sha256'],native_first=origin+ix,reference_start_seconds=ref,words=n,
                source_kind=kind)
    save(OUT/'query-seal.json',dict(protocol=PROTO,code=sha(__file__),rows=rows))


def targets(which):
    seal=read(OUT/(which+'-seal.json'))
    assert seal['protocol_sha256']==PROTO
    rows={}
    for name,entry in seal['sources'].items():
        dest=checked(OUT/entry['file'],entry['sha256'])
        with np.load(dest) as z:
            mix=mono16(z['mix'])
            channels={k:mono16(z[k]) for k in ('voice','bass')}
        if which=='performance':
            clips=[(key,ref-entry['source_crop'][0],n) for key,kind,t,ref,n in CLIPS if kind==name]
        else:
            clips=[(name,0.,min(350,len(mix)//320))]
        for key,first,n in clips:
            f={role:pitches(x,first,n,role,mix) for role,x in channels.items()}
            path=OUT/(key+'-target.npz')
            np.savez(path,**f)
            rows[key]={'file':path.name,'sha256':sha(path),'separated':entry['sha256'],'words':n}
    save(OUT/(which+'-target-seal.json'),dict(code=sha(__file__),rows=rows))


def probes():
    # First freeze blind probe identifiers and PCM hashes. The pitch extractor below
    # sees a uniformly broad query range for all inputs and no stem-role label.
    kmap={}
    inputs={}
    sep=read(OUT/'controls-seal.json')
    for anon,item in read(OUT/'control-key.json').items():
        assert sep['sources'][anon]['source_sha256']==item['sha256']
        mp4=checked(OUT/item['file'],item['sha256'])
        for channel,role in [(2,'bass'),(4,'voice')]:
            key=hashlib.sha256((anon+'|'+role+'|probe').encode()).hexdigest()[:16]
            data=subprocess.check_output(['ffmpeg','-nostdin','-v','error','-i',str(mp4),'-map',f'0:a:{channel}',
                                        '-ac','2','-ar','44100','-t','7','-f','f32le','-'])
            pcm=np.frombuffer(data,'<f4').reshape(-1,2).mean(1)
            path=OUT/(key+'-probe.npy')
            np.save(path,mono16(pcm))
            inputs[key]={'file':path.name,'sha256':sha(path)}
            kmap[key]=dict(song=anon,role=role)
    save(OUT/'probe-key.json',kmap)
    rows={}
    for key,item in sorted(inputs.items()):
        x=np.load(checked(OUT/item['file'],item['sha256']),allow_pickle=False)
        hz=pitches(x,0.,min(350,len(x)//320),'query')
        dest=OUT/(key+'-pitch.npy')
        np.save(dest,hz)
        rows[key]={'file':dest.name,'sha256':sha(dest),'pcm':item['sha256']}
    save(OUT/'probe-seal.json',dict(code=sha(__file__),rows=rows))


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('stage',choices=['received','performance','controls','probes'])
    a=p.parse_args()
    checked(HERE/'protocol.md',PROTO)
    if a.stage=='received': received()
    elif a.stage=='probes': probes()
    else: targets(a.stage)
