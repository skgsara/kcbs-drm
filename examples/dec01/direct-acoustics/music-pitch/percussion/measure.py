"""Freeze drum-onset cues from the signed receiver, then form independent reference cues."""
from hashlib import file_digest
import json
from pathlib import Path

import numpy as np
from scipy.ndimage import median_filter, binary_erosion
from scipy.signal import find_peaks, resample_poly
from scipy.io import wavfile

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[4]
FIELD = ROOT/'work/dec02-spectrum'
OUT = FIELD/'percussion'
CAL = FIELD/'music-period-trajectory/performance-stems'
PRIOR = HERE.parent/'period-trajectory'
PROTOCOL = '2947ad8775c65a269ab7a3c3ba2961f655f3edfdb31e9314b19e2830d1eb22c2'
SECTIONS = {
    'solo': ('solo',0.,147.95,5500),
    'duet': ('duet',20.,3.96,2000),
    'cd-primary': ('instrumental',2.4,127.2531875,600),
    'cd-second': ('instrumental',14.4,139.2531875,600),
}
DEST = dict(solo='nov19-solo-reacquire',duet='nov19-duet-reacquire',instrumental='expanded/nov27')
WINDOW = np.hanning(640)
BAND = (np.fft.rfftfreq(1024,1/16000)>=60) & (np.fft.rfftfreq(1024,1/16000)<=7500)


def sha(path):
    with Path(path).open('rb') as f:
        return file_digest(f,'sha256').hexdigest()


def read(path):
    return json.loads(path.read_bytes())


def save(path,value):
    path.write_text(json.dumps(value,indent=2,allow_nan=False)+'\n')


def check(path,digest):
    if sha(path)!=digest:
        raise ValueError(f'Expected different digest for {path}')
    return path


def flux(x,start,words,percussive):
    margin=12
    first=round(start*16000)+160 - 320*margin-320
    samples=(words+2*margin-1)*320+640
    begin,end=max(0,first),min(len(x),first+samples)
    cut=np.pad(x[begin:end],(begin-first,first+samples-end))
    frames=np.lib.stride_tricks.sliding_window_view(cut,640)[::320]
    amp=np.abs(np.fft.rfft(frames*WINDOW,n=1024))
    if percussive:
        harmonic=median_filter(amp,size=(9,1),mode='nearest')
        transient=median_filter(amp,size=(1,17),mode='nearest')
        amp*=transient**2/np.maximum(1e-20,transient**2+harmonic**2)
    levels=np.log1p(1000*amp[:,BAND]/WINDOW.sum())
    onset=np.maximum(0,np.diff(levels,axis=0,prepend=levels[:1])).mean(axis=1)
    return np.convolve(onset,[.25,.5,.25],mode='same')[margin:margin+words]


def hits(onset,mask):
    selected=np.zeros(len(mask),bool)
    if not np.any(mask): return selected
    threshold=np.percentile(onset[mask],75)
    index=np.flatnonzero(mask)
    for run in np.split(index,np.flatnonzero(np.diff(index)!=1)+1):
        peaks,_=find_peaks(onset[run],height=threshold,distance=5)
        selected[run[peaks]]=True
    return selected


def query():
    check(HERE/'protocol.md',PROTOCOL)
    OUT.mkdir(parents=True,exist_ok=True)
    pins=read(PRIOR/'performance-stems/queries.json')['rows']
    solo=read(PRIOR/'pcm-fingerprints/solo/queries.json')
    rows={}
    for label,(group,start,ref,words) in SECTIONS.items():
        folder=FIELD/'programme-listening'/DEST[group]
        r=read(folder/'report.json'); f=r['music']['files'][0]
        pin=(solo['whole_listening_files'][f['file']] if group=='solo' else
             pins['duet-20' if group=='duet' else label]['waveform'])
        iq=(solo['iq_sha256'] if group=='solo' else pins['duet-20' if group=='duet' else label]['iq'])
        proj=(solo['projection'] if group=='solo' else pins['duet-20' if group=='duet' else label]['projection'])
        path=check(folder/f['file'],pin)
        assert r['iq_sha256']==iq and r['music']['projection_sha256']==proj and f['sha256']==pin
        rate,a=wavfile.read(path)
        assert rate==32000 and a.dtype==np.int16 and a.shape==(f['timeline_slots']*640,)
        valid=np.zeros(f['timeline_slots'],bool)
        for off,n in f['received_ranges']: valid[off:off+n]=True
        assert not a.reshape(-1,640)[~valid].any()
        safe=binary_erosion(valid,structure=np.ones(15,bool))
        ix=round(start*50); sel=slice(ix,ix+words)
        x=resample_poly(a.astype('f8')/32768,1,2)
        cue=flux(x,start,words,True)
        expected=solo['first_native_word'] if group=='solo' else pins['duet-20' if group=='duet' else label]['native_first']
        native_first=20*f['first_native_tick']+f['first_slot']+ix
        assert native_first==expected
        dest=OUT/(label+'-query.npz')
        np.savez(dest,onset=cue,eligible=safe[sel],observed=valid[sel],hits=hits(cue,safe[sel]))
        rows[label]=dict(iq_sha256=iq,projection_sha256=proj,pcm_wav_sha256=pin,native_first=native_first,
                         elapsed=start,reference_start=ref,words=words,eligible=int(safe[sel].sum()),
                         observed=int(valid[sel].sum()),query_sha256=sha(dest),events=int(hits(cue,safe[sel]).sum()))
    save(OUT/'queries.json',dict(protocol=PROTOCOL,reader=sha(__file__),rows=rows))


if __name__=='__main__':
    query()
