"""Freeze an annotation-free sonority detector and its complete held-speech and radio outputs."""
from hashlib import sha256
from io import BytesIO
from itertools import product
from math import gcd
from pathlib import Path
import re
import sys
import tarfile
from zipfile import ZipFile

import numpy as np
from scipy.fft import rfft
from scipy.ndimage import gaussian_filter1d
from scipy.signal import find_peaks, resample_poly

HERE = Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent))
from read_continuous import DRM, OUT, WINDOWS, raw, strong

PIN = 'f5c4dff6e811e7d4a8d71629fc5147e29783bd5929406c1191fafdf454a2a0cb'
WORK = OUT/'syllable-timing'
AC = HERE.parents[3]
CORPUS = raw.FIELD.parent/'dec01-iq/seoul-speech'
PROVENANCE = AC/'vowel-korean/result.json'
LABELS = '63c3f8ffa6976307a732689d6c5be7b2db4ec20f14bf276faf98c886add0d24b'
DEV = ('s01','s06','s11','s16','s21','s26','s31','s36')
HELD = ('s02','s07','s12','s17','s22','s27','s32','s37')
VOWELS = frozenset('aa ee ii oo uu vv xx xi wa we wi wv ya ye yo yu yv'.split())
TOL = {'nucleus':.060,'onset':.050}


def envelope(x,rate):
    common = gcd(rate,8000)
    wave = resample_poly(x,8000//common,rate//common).astype('f4')
    frames = np.lib.stride_tricks.sliding_window_view(np.pad(wave,(120,120)),240)[::80]
    freq = np.fft.rfftfreq(240,1/8000)
    band = (freq>=250)&(freq<=3500)
    spectral = rfft(frames*np.hanning(240).astype('f4'),axis=1)
    energy = np.sum(np.abs(spectral[:,band])**2,axis=1)
    return gaussian_filter1d(10*np.log10(np.maximum(energy,1e-12)),2)


def events(contour,params):
    distance,prominence,threshold = params
    peaks,_ = find_peaks(contour,distance=distance,prominence=prominence,height=float(np.percentile(contour,90))+threshold)
    onsets = []
    for j,p in enumerate(peaks):
        low = max(0,p-15,int(peaks[j-1])+1 if j else 0)
        region = contour[low:p+1]
        below = np.flatnonzero(region<=contour[p]-4.)
        at = low+int(below[-1])+1 if len(below) else low+int(np.argmin(region))
        onsets.append(max(low,at-1))
    return {'nucleus':peaks/100,'onset':np.asarray(onsets)/100}


def pairs(first,second,tol):
    """Earliest feasible monotonic one-to-one assignment, with inclusive tolerance."""
    i=j=0; output=[]
    while i<len(first) and j<len(second):
        x,y=first[i],second[j]
        if y<x-tol-1e-10:
            j+=1
        elif x<y-tol-1e-10:
            i+=1
        else:
            output.append((x,y));i+=1;j+=1
    return np.asarray(output,dtype=float).reshape(-1,2)


def masked(times,regions):
    if not len(times) or not len(regions):
        return np.array([],float)
    at = np.searchsorted(regions[:,0],times,side='right')-1
    return times[(at>=0)&(times<regions[at,1])]


def read_annotation(archive,speaker,source):
    name=source['recording']+'.TextGrid'
    blob=archive.read(name)
    if sha256(blob).hexdigest()!=source['label_sha256']:
        raise ValueError('Different annotation: '+name)
    tiers = re.split(r'item \[\d+\]:',blob.decode('utf-16'))
    phon, = [s for s in tiers if 'name = "phoneme"' in s]
    words, = [s for s in tiers if 'name = "pWord.prono."' in s and re.search(r'text = "[a-z0-9-]+"',s)]
    def rows(s):
        data=[(float(a),float(b),v) for a,b,v in re.findall(r'intervals \[\d+\]:\s*xmin = ([\d.]+)\s*xmax = ([\d.]+)\s*text = "([^"]*)"',s)]
        if len(data)!=int(re.search(r'intervals: size = (\d+)',s)[1]):
            raise ValueError('Incomplete TextGrid tier')
        return data
    ph=rows(phon);mid=np.array([(a+b)/2 for a,b,_ in ph]);regions=[];nuclei=[];onsets=[];eligible=accepted=0
    for a,b,txt in rows(words):
        if not 0<=a<b<=240 or not re.fullmatch('[a-z0-9]+(?:-[a-z0-9]+)*',txt):
            continue
        eligible+=1
        seq=txt.split('-')
        if any(len(s)%2 for s in seq):
            continue
        chunks=[[s[i:i+2] for i in range(0,len(s),2)] for s in seq]
        if any(sum(v in VOWELS for v in sy)!=1 for sy in chunks):
            continue
        p,q=np.searchsorted(mid,[a,b]); native=ph[p:q]
        expected=[v for sy in chunks for v in sy]
        if ([v for _,_,v in native]!=expected or abs(native[0][0]-a)>.001 or abs(native[-1][1]-b)>.001):
            continue
        regions.append((a,b)); pos=0;accepted+=1
        for sy in chunks:
            w=next(i for i,v in enumerate(sy) if v in VOWELS)
            onsets.append(native[pos][0]); nuclei.append(sum(native[pos+w][:2])/2);pos+=len(sy)
    return dict(regions=np.array(regions).reshape(-1,2),nucleus=np.array(nuclei),onset=np.array(onsets),
                eligible_words=eligible,accepted_words=accepted)


def annotations(speakers,provenance):
    archive=raw.checked(CORPUS/'label.tgz',LABELS)
    with tarfile.open(archive) as tar, ZipFile(BytesIO(tar.extractfile('label-TextGrid.zip').read())) as zip_file:
        return {s:read_annotation(zip_file,s,provenance[s]) for s in speakers}


def donor(s,provenance):
    path=CORPUS/'prepared'/s/'input.pcm'
    x=np.fromfile(raw.checked(path,provenance[s]['files']['input.pcm']),'<i2')
    if len(x)!=240*32000:
        raise ValueError('Unexpected donor duration: '+s)
    return envelope(x.astype(float)/32768,32000)


def score(detected,labels):
    result={}
    for key,tol in TOL.items():
        ref=labels[key]; hypothesis=masked(detected[key],labels['regions'])
        m=len(pairs(ref,hypothesis,tol));result[key]=2*m/max(1,len(ref)+len(hypothesis))
    return result


def main():
    raw.checked(HERE/'protocol.md',PIN)
    WORK.mkdir(parents=True,exist_ok=True)
    origin=strong.read(PROVENANCE)['provenance']
    gold=annotations(DEV,origin)
    contours={s:donor(s,origin) for s in DEV}
    trials=[]
    for params in product((7,9,11),(1.5,2.5,3.5),(-18,-24,-30)):
        speakers={s:score(events(contours[s],params),gold[s]) for s in DEV}
        val=np.mean([v for row in speakers.values() for v in row.values()])
        trials.append(dict(params=params,score=float(val),speakers=speakers))
    selected=max(trials,key=lambda x:x['score'])['params']
    del contours,gold
    strong.save(WORK/'development.json',dict(protocol=PIN,code=raw.digest(Path(__file__)),selected=selected,trials=trials))
    points={}; inputs={}
    def record(name,track):
        for kind,v in events(track,selected).items():
            points[name+'_'+kind]=v
    for s in HELD:
        record(s,donor(s,origin)); inputs[s]=origin[s]['files']['input.pcm']
    pitch=raw.FIELD/'broadcast-prosody'
    mix=strong.read(raw.checked(pitch/'mix-seal.json','a7b11fa96d37e66ae49b1f429d2367e805752226fe75841517ff05c40cd53a8c'))['files']['nov28']
    files={'untreated':(DRM,strong.SOURCE),**{k:(pitch/f'nov28-selected-{k}.wav',v['sha256']) for k,v in mix['arms'].items()}}
    for name,(path,pin) in files.items():
        record(name,envelope(strong.waveform(path,pin),32000));inputs[name]=pin
    np.savez_compressed(WORK/'events.npz',**points)
    strong.save(WORK/'receiver-seal.json',dict(protocol=PIN,code=raw.digest(Path(__file__)),
             selection=raw.digest(WORK/'development.json'),events=raw.digest(WORK/'events.npz'),
             original_signed_pcm_or_wav=inputs,counts={name:len(v) for name,v in points.items()}))


if __name__=='__main__':main()
