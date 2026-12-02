"""Verify the native-mode clock and AM reception before opening signed speech for scoring."""
from pathlib import Path
import sys

import numpy as np
from scipy.io import wavfile

from fetch import HERE, PIN, SITES
from listen import ROOT, digest, read, save

CLOCK = ROOT/'examples/nov28/four-frequency/member-100239'
sys.path.insert(0,str(CLOCK))
import mode_timing

HELD = ((76,114),(138,201),(225,287))
CELLS = (76,95,138,157,176,225,244,263)
RATE = 12000


def correlation(x,y):
    x,y=x-x.mean(),y-y.mean()
    return float(np.sum(x*y) / max(1e-25,np.linalg.norm(x)*np.linalg.norm(y)))


def find_projection(folder):
    seal=read(folder/'seal.json')
    radio=read(folder/'listen/radio/report.json')
    for entry in (radio.get('diversity',{}).get('direct_slots',{}),radio.get('direct_slots',{})):
        if entry.get('file'):
            source=folder/'listen/radio'/entry['file']
            if source.is_file() and digest(source)==seal['native_sha256']:
                return source
    raise ValueError('The native projection that produced this signed receiver waveform is absent')


def receiver_modes(folder,row,total):
    source=find_projection(folder)
    with np.load(source,allow_pickle=False) as src:
        ticks,words,mask=(src[k] for k in ('ticks','direct_octets','direct_octet_mask'))
    origin=20*row['first_native_tick'] + row['first_slot']
    coords=(ticks.astype('i8')[:,None]*20+np.arange(20)-origin).ravel()
    modes=np.full(total,-1)
    keep=mask[:,:,0].ravel() & (coords>=0) & (coords<total)
    modes[coords[keep]]=words[:,:,0].ravel()[keep]
    rx_support=np.zeros(total,bool)
    for first,count in row['received_ranges']:
        rx_support[first:first+count]=True
    return modes,rx_support,origin


def am_health(ref,start,end):
    scale=RATE
    a,b=round(start*scale),round(end*scale)
    x,y=(ref[k][a:b].astype(float) for k in ('upper-common','lower-common'))
    scores,control=[],[]
    for i in range(0,len(x)-2*scale+1,2*scale):
        v,w=x[i:i+2*scale],y[i:i+2*scale]
        scores.append(correlation(v,w))
        control.append(correlation(v,np.roll(w,scale//2)))
    if not scores:
        return {'passed':False,'two_second_cells':0}
    a=np.array(scores);b=np.array(control)
    return dict(two_second_cells=len(a),cells_r_at_least_050=int((a>=.5).sum()), median_r=float(np.median(a)),
                displaced_median_r=float(np.median(b)),median_advantage=float(np.median(a-b)),
                passed=bool((a>=.5).mean()>=.5 and np.median(a-b)>=.1))


def register(modes,root,training_interval=(12,51)):
    templates=CLOCK/'mode-templates.npy'
    assert mode_timing.verify_hash(templates,mode_timing.TEMPLATE_HASH)
    timing=mode_timing.Measurement(modes,np.load(templates,allow_pickle=False),mode_timing.am_features(root/'upper.wav'))
    trials=[]
    for off in range(-600,601):
        fit=timing.score(*training_interval,off)
        if fit['coverage_pass']:
            trials.append((fit['score'],-abs(off),-off,off,fit))
    if not trials:
        return None,None,None,timing
    _,_,_,off,train=max(trials)
    return off,train,bool(train['score']>=.16 and abs(off)<=590),timing


def speech_rows(model,x):
    import json
    from scipy.signal import resample_poly
    from vosk import KaldiRecognizer
    rec=KaldiRecognizer(model,16000)
    rec.SetWords(True)
    signed=np.clip(np.rint(resample_poly(x.astype(float),4,3)), -32768,32767).astype('<i2')
    words=[]
    for a in range(0,len(signed),4000):
        if rec.AcceptWaveform(signed[a:a+4000].tobytes()):
            words.extend(json.loads(rec.Result()).get('result',[]))
    words.extend(json.loads(rec.FinalResult()).get('result',[]))
    return words


def compare(folder,root,held=HELD,cells=CELLS,clock=None):
    seal=read(folder/'seal.json')
    orig=read(folder/'input.json')
    report=read(folder/'listen/report.json')
    radio=read(folder/'listen/radio/report.json')
    am=read(root/'am.json')
    assert digest(folder/'listen/report.json')==seal['report_sha256'] and report['iq_sha256']==orig['digital_wav_sha256']
    refs={}
    for key,v in am['tracks'].items():
        f=root/(key+'.wav');assert digest(f)==v['wav_sha256']
        rate,refs[key]=wavfile.read(f,mmap=True)
        assert rate==RATE and len(refs[key])==3600000
    base=dict(input=orig,listener_receipt_sha256=seal['report_sha256'],am=am,seconds=seal['seconds'],services=radio['services'],
              native_rows=radio['native_rows'],crc_valid_packets=radio['crc_valid_packets'],crc_units=radio['crc_valid_assigned_units'],
              complete_counters=radio['unique_complete_counters'],verified_complete_evs_words=report['verified_audio_words'],qualified_cells=[])
    if not seal['speech']:
        base.update(status='no_received_speech_wave', nominal_am_health=[am_health(refs,a,b) for a,b in held])
        return base
    row=seal['speech'][0]
    signed=folder/'listen'/row['file']
    assert digest(signed)==row['sha256']
    count=row['samples']//640
    modes,supported,origin=receiver_modes(folder,row,count)
    if clock is None:
        off,training,training_pass,timing=register(modes,root)
    else:
        off,training,training_pass=clock
        templates=CLOCK/'mode-templates.npy'
        assert digest(templates)==mode_timing.TEMPLATE_HASH
        timing=mode_timing.Measurement(modes,np.load(templates,allow_pickle=False),mode_timing.am_features(root/'upper.wav'))
    base.update(native_origin=origin,received_mode_seconds=float((modes>=0).sum()/50),received_crc_word_seconds=float(supported.sum()/50),
                native_span_seconds=count/50,speech_sha256=row['sha256'],projection_sha256=seal['native_sha256'],lag_in_slots=off,
                training=training,training_pass=training_pass,windows={},cells={},status='timing_gate_checked')
    if off is None:
        return base
    lag=off/50
    for a,b in held:
        okay=(b<=len(modes)/50 and a+lag>=0 and b+lag<=300)
        observation=timing.score(a,b,off,displacements=True)
        quality=am_health(refs,a+lag,b+lag)
        base['windows'][f'{a}-{b}']=dict(timing=observation,am_health=quality,fully_covered=okay,
              qualified=bool(okay and training_pass and observation.get('pass_all') and quality['passed']))
    base['status']='tested_zero_qualified_cells'
    ready=[]
    for a in cells:
        window=next((f'{lo}-{hi}' for lo,hi in held if lo<=a and a+19<=hi),None)
        if window is None:
            raise ValueError('Unregistered cell')
        eligible=supported[a*50:(a+19)*50]
        quality=base['windows'][window]['qualified']
        n=int(eligible.sum())
        base['cells'][str(a)]=dict(start=a,end=a+19,received=n,desired=950,qualified_window=quality,coverage_pass=n>=855)
        if quality and n>=855:
            ready.append(a)
    if ready:
        sys.path.insert(0,str(ROOT/'examples/dec01/direct-acoustics/open-korean-recognition'))
        import recognize as korean
        from vosk import Model,SetLogLevel
        modeldir=ROOT/'work/dec02-spectrum/open-speech/vosk-model-small-ko-0.22'
        korean.model_check(modeldir);SetLogLevel(-1)
        model=Model(str(modeldir))
        base['vosk_model']=korean.ZIP_SHA
        for a in ready:
            left=round((a+lag)*RATE)
            s=speech_rows(model,refs['upper'][left:left+19*RATE])
            confident=[t for t in s if t['conf']>=.65]
            cell=base['cells'][str(a)]
            cell.update(reference_open_set_words=s,at_least_065=len(confident),speech_pass=len(confident)>=4)
            if len(confident)>=4:
                base['qualified_cells'].append(a)
    if base['qualified_cells']:
        sys.path.insert(0,str(ROOT/'examples/dec01/direct-acoustics/voiced-pitch/broadcast-prosody'))
        from pystoi import stoi
        rate,audio=wavfile.read(signed,mmap=True)
        assert rate==32000 and len(audio)==count*640
        for a in base['qualified_cells']:
            seg=audio[a*rate:(a+19)*rate]
            scores={}
            for shift in (0,5,10):
                positions=(a+lag+shift)*RATE+np.arange(len(seg))*RATE/rate
                assert positions[-1]<len(refs['upper'])
                ref=np.interp(positions,np.arange(len(refs['upper'])),refs['upper'])
                np.random.seed(20261202)
                scores[str(shift)]=float(stoi(ref.astype(float),seg.astype(float),32000,extended=True))
            base['cells'][str(a)]['upper_am_estoi']=scores
        base['status']='scored_qualified_held_speech'
    return base


if __name__=='__main__':
    assert digest(HERE/'protocol.md')==PIN
    source=Path(sys.argv[1])
    result={}
    for site in SITES:
        result[site]=compare(source/'digital-results'/site,source/'recordings/offline-am'/site)
        print(site,result[site]['status'],result[site]['qualified_cells'],flush=True)
    save(HERE/'results.json',dict(protocol=PIN,code={n:digest(HERE/n) for n in ('reference.py','listen.py','evaluate.py','guard/sitecustomize.py')},
                                  frozen_clock_template=mode_timing.TEMPLATE_HASH,sites=result))
