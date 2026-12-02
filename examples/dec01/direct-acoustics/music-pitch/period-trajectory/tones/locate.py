"""Select sustained note candidates on one IQ and compare them to independent spectral peaks."""
import argparse
from functools import lru_cache
import json
from pathlib import Path
import sys

import numpy as np
from scipy.signal import find_peaks

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/'performance'))
from compare_cd import WORK,read_mono
from predict import digest,fit,write_json
TRACK=WORK/'performance/track01.flac'
WINDOW=np.hanning(5120)
FFT=32768
BIN=32000/FFT
TOL=2**(35/1200)
NAMES=('C','C♯','D','E♭','E','F','F♯','G','A♭','A','B♭','B')


def events(f,support):
    midi=69+12*np.log2(f/440)
    # The model's grid is exactly a quarter semitone. Round numerical noise before tie handling.
    midi=np.round(midi,6)
    codes=np.floor(midi+.5).astype(int)
    cuts=np.r_[0,1+np.flatnonzero(np.diff(codes)),len(codes)]
    rows=[]
    for lo,hi in zip(cuts[:-1],cuts[1:]):
        code=int(codes[lo])
        if hi-lo>=8 and np.mean(support[lo:hi])>=.5 and np.mean(abs(midi[lo:hi]-code)<=.35)>=.75:
            rows.append(dict(start_frame=int(lo),stop_frame_exclusive=int(hi),midi=code,
                             note=NAMES[code%12]+str(code//12-1),tcx_frames=int(support[lo:hi].sum())))
    return rows


def select(out):
    seal=json.loads((WORK/'forecast/forecast.json').read_bytes())
    selections={}
    for key in ('3205','6140'):
        meta=seal['forecasts'][key]
        with np.load(fit.prior.verified(WORK/'forecast'/meta['file'],meta['sha256'])) as z:
            selections[key]=events(z['sequence'],z['support'])
    if selections['3205']!=selections['6140']:
        raise ValueError('independent IQ events differ')
    write_json(out,dict(protocol_sha256=digest(HERE/'protocol.md'),forecasts_sha256=digest(WORK/'forecast/forecast.json'),
                 native_first_word=2631293400,registered_interval_radio_seconds=[5.2,17.2],events=selections['3205']))


def peaks(w):
    spectrum=np.abs(np.fft.rfft((w-w.mean())*WINDOW,FFT))
    db=20*np.log10(np.maximum(spectrum,1e-12))
    threshold=np.max(db[int(np.ceil(50/BIN)):int(2000/BIN)+1])
    indices=find_peaks(db,prominence=6)[0]
    indices=indices[(indices*BIN>40)&(indices*BIN<6500)&(db[indices]>threshold-30.01)]
    a,b,c=db[indices-1],db[indices],db[indices+1]
    frac=np.divide(.5*(a-c),a-2*b+c,out=np.zeros_like(a),where=(a-2*b+c)!=0)
    return (indices+frac)*BIN,b-.25*(a-c)*frac-threshold


def supports(data,code):
    hz,db=data
    f=440*2**((code-69)/12)
    def near(h,level):
        return np.any((hz>=h*f/TOL)&(hz<=h*f*TOL)&(db>=level))
    return bool(near(1,-15) and sum(near(h,-30) for h in (2,3,4,5))>=2)


def synthetic():
    t=np.arange(2*32000)/32000
    note=np.where(t<1,48,55)
    phase=np.cumsum(2*np.pi*440*2**((note-69)/12)/32000)
    wave=sum(np.sin(h*phase)/h for h in (1,2,3,4))
    rows=[]
    for center,code in [(16000,48),(48000,55)]:
        vals=peaks(wave[center-2560:center+2560])
        rows.append([supports(vals,code),supports(vals,code+1)])
    if rows!=[[True,False],[True,False]]:
        raise ValueError('harmonic peak or adjacent-note control failed')
    return rows


def longest(rows,flags):
    best=[];chain=[]
    for i,(rec,ok) in enumerate(zip(rows,flags)):
        if not ok:
            chain=[]
        elif chain and (rec['start_frame']-rows[chain[-1]]['stop_frame_exclusive']>30 or rec['midi'] in [rows[j]['midi'] for j in chain]):
            if rec['midi'] in [rows[j]['midi'] for j in chain] and rec['start_frame']-rows[chain[-1]]['stop_frame_exclusive']<=30:
                last=max(k for k,j in enumerate(chain) if rows[j]['midi']==rec['midi'])
                chain=chain[last+1:]+[i]
            else:
                chain=[i]
        else:
            chain.append(i)
        if len(chain)>len(best):best=chain.copy()
    return best


def compare(selection,out):
    selected=json.loads(selection.read_bytes())
    if selected['protocol_sha256']!=digest(HERE/'protocol.md'):
        raise ValueError('different event registration')
    positive=synthetic()
    cd,_=read_mono(TRACK)
    clock=json.loads((WORK/'performance/results.json').read_bytes())['registration_clock']['cd_minus_radio_samples']
    origin=2*(clock+83200)
    rows=selected['events']
    @lru_cache(maxsize=None)
    def snapshot(frame):
        center=origin+frame*640+320
        return peaks(cd[center-2560:center+2560])
    @lru_cache(maxsize=None)
    def hit(frame,code):
        return supports(snapshot(frame),code)
    def measure(shift,transpose):
        fractions=[]
        for r in rows:
            centers=range(r['start_frame']+3,r['stop_frame_exclusive']-3)
            fractions.append(float(np.mean([hit(t+50*shift,r['midi']+transpose) for t in centers])))
        passed=np.array(fractions)>=.6
        chain=longest(rows,passed)
        return dict(confirmed=int(passed.sum()),longest=len(chain),chain_indices=chain,fractions=fractions)
    matched=measure(0,0)
    wrong=[measure(0,s)['longest'] for s in range(-5,7) if s]
    offsets=[t for t in range(-60,61) if abs(t)>=2]
    times=[];joint=[]
    excluded=[]
    for dt in offsets:
        if any(origin+(r['start_frame']+3+50*dt)*640+320-2560<0 or
               origin+(r['stop_frame_exclusive']-4+50*dt)*640+320+2560>len(cd) for r in rows):
            excluded.append(dt)
            continue
        vals=[measure(dt,int(s))['longest'] for s in range(-5,7)]
        times.append(vals[5]);joint.append(max(vals))
    count=matched['longest']
    def control(v):
        return dict(maximum=max(v),q95=float(np.quantile(v,.95)),tail_fraction=(1+sum(x>=count for x in v))/(1+len(v)),draws=len(v))
    gate=bool(count>=3 and count>max(wrong) and count>np.quantile(times,.95))
    write_json(out,dict(protocol_sha256=digest(HERE/'protocol.md'),selection_sha256=digest(selection),code_sha256=digest(Path(__file__)),
                        cd_sha256=digest(TRACK),positive_control=positive,matched=matched,transposition_control=wrong,
                        out_of_cd_range_offsets_seconds=excluded,wrong_time=control(times),wrong_time_all_transpositions=control(joint),passes=gate))


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('action',choices=('select','score'));p.add_argument('output',type=Path)
    p.add_argument('--selection',type=Path)
    a=p.parse_args()
    if a.action=='select':select(a.output)
    else:compare(a.selection,a.output)
