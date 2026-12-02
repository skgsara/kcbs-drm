"""Score the independent evening reception at the frozen mode and energy clocks."""
from pathlib import Path
import sys

import numpy as np
from scipy.io import wavfile

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent))
sys.path.insert(0,str(HERE.parent/'direct-energy'))
from evaluate import CELLS, HELD, RATE, am_health, compare, find_projection, receiver_modes, speech_rows
from energy import fields as decode_energy, measure, nominate, reference
from listen import ROOT, digest, read, save


def score_cells(base, refs, offset, passed):
    sys.path.insert(0,str(ROOT/'examples/dec01/direct-acoustics/open-korean-recognition'))
    import recognize as korean
    from vosk import Model,SetLogLevel
    from pystoi import stoi
    modeldir=ROOT/'work/dec02-spectrum/open-speech/vosk-model-small-ko-0.22'
    korean.model_check(modeldir)
    SetLogLevel(-1)
    model=Model(str(modeldir)) if passed else None
    row=read(base/'seal.json')['speech'][0]
    path=base/'listen'/row['file']
    assert digest(path)==row['sha256']
    rate,audio=wavfile.read(path,mmap=True)
    assert rate==32000
    timeline=np.zeros(row['timeline_slots'],bool)
    for start,n in row['received_ranges']:
        timeline[start:start+n]=True
    out=[]
    for a in CELLS:
        window=next((w for w in passed if w[0]<=a and a+19<=w[1]),None)
        lag=offset/50
        count=int(timeline[a*50:(a+19)*50].sum())
        cell=dict(start=a,received=count,desired=950,covered=count>=855,qualified_window=window is not None,
                  speech_qualified=False)
        out.append(cell)
        if not window or count<855 or a+19>len(audio)/rate or a+lag<0 or a+19+lag+10>len(refs['upper'])/RATE:
            continue
        left=round((a+lag)*RATE)
        words=speech_rows(model,refs['upper'][left:left+19*RATE])
        cell['reference_open_set_words']=words
        cell['at_least_065']=sum(w['conf']>=.65 for w in words)
        if cell['at_least_065']<4:
            continue
        cell['speech_qualified']=True
        cell['upper_am_estoi']={}
        x=audio[a*rate:(a+19)*rate].astype(float)
        for shift in (0,5,10):
            positions=(a+lag+shift)*RATE+np.arange(len(x))*RATE/rate
            reference=np.interp(positions,np.arange(len(refs['upper'])),refs['upper'])
            np.random.seed(20261202)
            cell['upper_am_estoi'][str(shift)]=float(stoi(reference,x,rate,extended=True))
    return out


def main(work, fixed=False):
    base=work/'digital-results/7l4iou'
    am=work/'recordings/offline-am/7l4iou'
    if fixed:
        assert read(HERE/'prefix-carrier.json')['passed']
        am=work/'fixed-carrier-reference'
    info=read(base/'input.json')
    # The pin identifies this capture, whose recorder reported no material jump.
    assert info['source_part']['sha256']=='77556a5221febb8d6117c18210bcdb8978aa2880c8e731ed3e60c1b4d9c47929'
    assert not any(abs(ns)>=20_000_000 for _,ns in info['clock']['discontinuities_over_one_pair'])
    mode=compare(base,am,cells=())
    positive=read(HERE.parent/'direct-energy/positive.json')
    assert positive['passed'] and all(v['passed'] for v in positive['panels'].values())
    result=dict(protocol_sha256=digest(HERE/'protocol.md'),code_sha256=digest(Path(__file__)),
                positive_energy_sha256=digest(HERE.parent/'direct-energy/positive.json'),
                mode=mode,energy={'status':'no_received_speech'})
    if read(base/'seal.json')['speech']:
        refs={}
        for key in ('upper','lower-common','upper-common'):
            path=am/(key+'.wav')
            assert digest(path)==mode['am']['tracks'][key]['wav_sha256']
            rate,refs[key]=wavfile.read(path,mmap=True)
            assert rate==RATE
        if mode['lag_in_slots'] is not None:
            mode_windows=[w for w in HELD if mode['windows'][f'{w[0]}-{w[1]}']['qualified']]
            cells=score_cells(base,refs,mode['lag_in_slots'],mode_windows)
            mode['cells']={str(c['start']):c for c in cells}
            mode['qualified_cells']=[c['start'] for c in cells if c['speech_qualified']]
            if mode['qualified_cells']:
                mode['status']='scored_qualified_held_speech'
        row=read(base/'seal.json')['speech'][0]
        n=row['samples']//640
        modes,_,origin=receiver_modes(base,row,n)
        sys.path.insert(0,str(HERE.parent/'adjacent'))
        from compare_parts import coverage
        mode['native_only_calibration_support']=coverage(modes,[12])[12]
        fields,classes=decode_energy(find_projection(base),origin,n)
        r=reference(refs['upper'])
        fit=nominate(fields,classes,r)
        energy=result['energy']=dict(status='no_eligible_calibration',native_origin=origin,nomination=fit,cells=[])
        if fit:
            off=fit['lag']
            cal=measure(fields,classes,r,12,51,off)
            m_held=bool(mode.get('training_pass') and any(w['timing']['pass_all'] for w in mode['windows'].values()))
            agree=not m_held or abs(mode['lag_in_slots']-off)<=5
            windows={}
            for a,b in HELD:
                s=measure(fields,classes,r,a,b,off)
                health=am_health(refs,a+off/50,b+off/50)
                in_range=a+off/50>=0 and b+off/50<=len(refs['upper'])/RATE and b<=len(fields)/50
                windows[a,b]=dict(timing=s,sideband=health,fully_covered=bool(in_range))
            global_gate=cal['passed'] and abs(off)<590 and agree and sum(v['timing']['passed'] for v in windows.values())>=2
            good=[w for w,v in windows.items() if global_gate and v['timing']['passed'] and v['sideband']['passed'] and v['fully_covered']]
            energy.update(status='checked',calibration=cal,agrees_with_qualified_mode=agree,
                          clock_pass=bool(global_gate),windows={f'{a}-{b}':v for (a,b),v in windows.items()},
                          cells=score_cells(base,refs,off,good))
    if fixed:
        result['prefix_carrier_protocol_sha256']=digest(HERE/'prefix-carrier.md')
    save(HERE/('prefix-carrier-programme.json' if fixed else 'results.json'),result)
    print(mode['status'],result['energy']['status'])

if __name__=='__main__':
    main(Path(sys.argv[1]),'--prefix-carrier' in sys.argv[2:])
