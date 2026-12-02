"""Score sealed GENERIC speech additions on held utterances and the dual-sideband AM clock."""
import numpy as np
import soundfile as sf
from scipy.io import wavfile

from fit import FIELD, HERE, OUT, PIN, ROOT, WORK, checked, read, save, sha
from forecast import PANELS
from score_mix import COHORT, readings
from voiced_score import accuracy, estoi, word_pitch


def pitch_scores(family,ref,estimates):
    scores={}
    for key,mask in [('all',family>0),('one_branch',family==1),('estimated_branch',family==2)]:
        scores[key]=dict(words=int(mask.sum()),**accuracy({a:q[mask] for a,q in estimates.items()},ref[mask]))
    return scores


def on_added(schedules,waves):
    at=np.flatnonzero(schedules['family']>0)
    audio={a:word_pitch(y,at) for a,y in waves.items()}
    return at,dict(native=schedules['received'][at],**audio)


def authored(name,waves,schedules):
    summary=readings(name,waves)
    utterances=summary['estoi']
    rotation=[v['received']-v['rotated'] for v in utterances.values()]
    summary.update(paired_median_over_rotated=float(np.median(rotation)),improved_over_rotated=int((np.asarray(rotation)>0).sum()))
    directory,pin,_=COHORT[name]
    folder=FIELD/directory
    reg=read(checked(folder/'frozen.json',pin))
    file=reg['files']['stock']
    stock,fs=sf.read(checked(folder/file['path'],file['sha256']))
    assert fs==32000
    at,q=on_added(schedules,waves)
    summary['added_pitch']=pitch_scores(schedules['family'][at],word_pitch(stock,at),q)
    return summary


def broadcast(waves,schedules):
    info=read(ROOT/'examples/receiver-control/estimated-speech/waveform-scores.json')
    am,fs=sf.read(checked(FIELD/'simulcast-validation/comparison/6100.wav',info['am_sha256']))
    assert fs==12000
    at,q=on_added(schedules,waves)
    outcomes={}
    with np.load(checked(WORK/'measurements.npz',read(WORK/'result.json')['measurements'])) as z:
        for a,b in PANELS:
            name=f'{a}-{b}'
            in_panel=(at>=a*50)&(at<b*50)
            pos=at[in_panel]
            ref=z[name+'_reference'][pos-50*a]
            pitch=pitch_scores(schedules['family'][pos],ref,{key:arr[in_panel] for key,arr in q.items()})
            clock=12000*a-63120-326*15/16+np.arange((b-a)*32000)*3/8
            lo,hi=int(np.floor(clock[0])),int(np.ceil(clock[-1]))+1
            reference=np.interp(clock,np.arange(lo,hi),am[lo:hi])
            quality={key:estoi(reference,x[a*32000:b*32000]) for key,x in waves.items()}
            outcomes[name]=dict(seconds=b-a,pitch=pitch,estoi=quality,
                      gain=quality['received']-quality['baseline'],gain_over_rotated=quality['received']-quality['rotated'])
    return outcomes


def main():
    seal=read(HERE/'forecasts.json')
    assert seal['protocol']==PIN and seal['training']==sha(HERE/'training.json')
    cohorts={}
    for name,meta in seal['files'].items():
        base=checked(WORK/f'{name}-selected-received.wav',meta['baseline'])
        waves={'baseline':wavfile.read(base,mmap=True)[1]}
        for arm,row in meta['arms'].items():
            waves[arm]=wavfile.read(checked(OUT/f'{name}-{arm}.wav',row['sha256']),mmap=True)[1]
        with np.load(checked(OUT/f'{name}-pitch.npz',meta['fields'])) as data:
            if name=='nov28':
                radio=broadcast(waves,data)
            else:
                cohorts[name]=authored(name,waves,data)
        print(name,flush=True)
    primary=['57-76','95-114']
    primary_pitch=[radio[k]['pitch']['all'] for k in primary]
    gates=dict(held_medians=all(r['paired_median']>0 for r in cohorts.values()),
               primary_estoi=all(radio[k]['gain']>=0 for k in primary) and np.mean([radio[k]['gain'] for k in primary])>=.005,
               remaining_estoi=sum(v['gain']*v['seconds'] for k,v in radio.items() if k not in primary)>0,
               primary_pitch=all(p['received']['denominator']>=50 and
                  p['received']['hits']-p[arm]['hits']>=.1*p['received']['denominator']
                  for p in primary_pitch for arm in ('baseline','rotated')),
               headroom=all(m['maximum_signed_magnitude']<=31456 and m['filled_silent_words']==0 for
                            f in seal['files'].values() for m in f['arms'].values()))
    save(HERE/'results.json',dict(protocol=PIN,seal=sha(HERE/'forecasts.json'),scorer=sha(HERE/'score.py'),
                   cohorts=cohorts,radio=radio,gates={k:bool(v) for k,v in gates.items()},passes=bool(all(gates.values()))))


if __name__=='__main__':
    main()
