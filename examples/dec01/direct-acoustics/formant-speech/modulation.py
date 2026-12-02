"""Score localized 5-ms spectral-envelope modulation after the complete forecast seal."""
import numpy as np
import soundfile as sf
from threadpoolctl import threadpool_limits

import study
from envelope import RATE,deviation,spectrum

PROTOCOL = '66f650ff12f54b10c3396317cc059559db96431612687e494dd17743dcd96535'


def local(ref,waves,active):
    select = np.repeat(active,4)
    select[:11] = False
    select[-11:] = False
    target = deviation(spectrum(ref))[select]
    arms = {}
    for a,w in waves.items():
        error = (20/np.log(10))*(deviation(spectrum(w))[select]-target)
        arms[a] = dict(rms_error_db=float(np.sqrt(np.mean(error**2))),
                       rms_error_db_by_band=np.sqrt(np.mean(error**2,axis=0)).tolist())
    return dict(eligible_subframes=int(select.sum()),arms=arms)


def run():
    study.checked(study.HERE/'modulation-protocol.md',PROTOCOL)
    scored = study.read(study.WORK/'results.json')
    seal = study.read(study.checked(study.WORK/'sealed.json',scored['seal_sha256']))
    if tuple(seal['sources'])!=study.ALL or seal['protocol_sha256']!=study.PROTOCOL:
        raise ValueError('incomplete seal')
    records = {}
    for name in study.ALL:
        pins = seal['sources'][name]
        words,_,_ = study.inputs(name)
        active = np.isin(words[:,0]&0xfc,[0x50,0x58,0x98])
        waves = {a:study.pcm(study.WORK/name/(a+'.wav'),pins['arms'][a]['wav_sha256']) for a in study.ARMS}
        if name!='nov28':
            item = study.held_info()[name]
            ref = study.stock(study.HOLDOUTS/name/'speech.192',item['reference_stream_sha256'],item['reference_pcm_s16le_sha256'])
            records[name] = local(ref,waves,active)
        else:
            rel,_ = study.radio_info()
            am,rate = sf.read(study.checked(study.RF/'comparison/6100.wav',rel['am_sha256']))
            assert rate==12000
            records[name] = {}
            for lo,hi in [(57,76),(95,114)]:
                window = {a:y[lo*RATE:hi*RATE] for a,y in waves.items()}
                coord = lo*12000-63120-326*15/16+np.arange((hi-lo)*RATE)*3/8
                ref = np.interp(coord,np.arange(len(am)),am)*32768.
                records[name][f'{lo}-{hi}'] = {
                    k:local(r,window,active[lo*50:hi*50])
                    for k,r in [('fixed',ref),('shifted',np.roll(ref,5*RATE))]
                }
        print('envelope',name,flush=True)
    study.save(study.WORK/'modulation.json',dict(protocol_sha256=PROTOCOL,script_sha256=study.sha(study.HERE/'modulation.py'),
                                                 results_sha256=study.sha(study.WORK/'results.json'),sources=records))


if __name__=='__main__':
    with threadpool_limits(limits=1):
        run()
