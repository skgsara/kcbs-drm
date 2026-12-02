"""Compare the native-time envelope extension to stock and the earlier same-clock AM reference."""
import numpy as np
import soundfile as sf
from scipy.io import wavfile

from envelope import FIELD,HERE,OUT,PIN,ROOT,WORK,bands_from_pcm,checked,read,save,sha
from forecast import PANELS
from score_mix import COHORT,readings
from voiced_score import estoi


def compare(reference,arms,count):
    return {key:dict(median_db=float(np.median(np.abs(q[:,:count]-reference[:,:count]))),
                     mean_per_band_db=np.mean(np.abs(q[:,:count]-reference[:,:count]),axis=0).tolist())
            for key,q in arms.items()}


def main():
    seal=read(HERE/'forecasts.json')
    assert seal['protocol']==PIN and seal['selection']==sha(HERE/'selection.json')
    cohorts,radio={},{}

    for name,meta in seal['sources'].items():
        base=checked(WORK/f'{name}-selected-received.wav',meta['baseline'])
        wavs={'baseline':wavfile.read(base,mmap=True)[1]}
        for arm,m in meta['arms'].items():
            wavs[arm]=wavfile.read(checked(OUT/f'{name}-{arm}.wav',m['sha256']),mmap=True)[1]
        with np.load(checked(OUT/f'{name}-fields.npz',meta['fields'])) as z:
            idx=z['rows']
        ratios={key:bands_from_pcm(wave,idx) for key,wave in wavs.items()}
        if name in COHORT:
            directory,pin,_=COHORT[name]
            folder=FIELD/directory
            manifest=read(checked(folder/'frozen.json',pin))
            item=manifest['files']['stock']
            stock,fs=sf.read(checked(folder/item['path'],item['sha256']))
            assert fs==32000
            r=readings(name,wavs)
            r['words']=len(idx)
            r['band_error']=compare(bands_from_pcm(stock,idx),ratios,5)
            r['estoi_vs_rotated']=float(np.median([v['received']-v['rotated'] for v in r['estoi'].values()]))
            cohorts[name]=r
        else:
            info=read(ROOT/'examples/receiver-control/estimated-speech/waveform-scores.json')
            am,fs=sf.read(checked(FIELD/'simulcast-validation/comparison/6100.wav',info['am_sha256']))
            assert fs==12000
            for a,b in PANELS:
                k=f'{a}-{b}'
                clock=12000*a-63120-326*15/16+np.arange((b-a)*32000)*3/8
                left,right=int(np.floor(clock[0])),int(np.ceil(clock[-1]))+1
                reference=np.interp(clock,np.arange(left,right),am[left:right])
                in_panel=(idx>=50*a)&(idx<50*b)
                q={key:v[in_panel] for key,v in ratios.items()}
                quality={key:estoi(reference,v[a*32000:b*32000]) for key,v in wavs.items()}
                report=compare(bands_from_pcm(reference,idx[in_panel]-50*a),q,3)
                radio[k]=dict(words=int(in_panel.sum()),seconds=b-a,estoi=quality,band_error=report,
                          change=quality['received']-quality['baseline'],vs_rotated=quality['received']-quality['rotated'])
        print(name,flush=True)
    primary=['57-76','95-114']
    def better(result):
        e=result['band_error']
        return all(e['received']['median_db']<e[a]['median_db'] for a in ('baseline','rotated'))
    gates=dict(development=read(HERE/'selection.json')['selection_passed'],
          held_medians=all(r['paired_median']>0 for r in cohorts.values()),
          held_band_error=all(better(r) for r in cohorts.values()),
          radio_error=all(better(radio[k]) for k in primary),
          primary_estoi=all(radio[k]['change']>=0 for k in primary) and np.mean([radio[k]['change'] for k in primary])>=.005,
          remaining_estoi=sum(r['change']*r['seconds'] for k,r in radio.items() if k not in primary)>0,
          headroom=all(m['rails']==m['filled_silent_words']==0 for f in seal['sources'].values() for m in f['arms'].values()))
    save(HERE/'results.json',dict(protocol=PIN,forecasts=sha(HERE/'forecasts.json'),scorer=sha(HERE/'evaluate_envelope.py'),
                                  cohorts=cohorts,radio=radio,gates={k:bool(v) for k,v in gates.items()},passes=bool(all(gates.values()))))


if __name__=='__main__':
    main()
