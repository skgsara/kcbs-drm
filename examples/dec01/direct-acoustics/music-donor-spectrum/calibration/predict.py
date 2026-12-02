"""Render and freeze the donor-selected prescriptions before comparison scoring."""
import argparse
from pathlib import Path

import numpy as np
from threadpoolctl import threadpool_limits

import level as lev
from select_strength import c, controls, fixed, OUT, PROTOCOL


def run(out,tx_dir,choice_file,level_file):
    lev.cv.register(); c.checked(lev.cv.HERE/'level-protocol.md',lev.REGISTRATION)
    choice=c.read(choice_file); shelf=c.read(level_file); tx=c.read(tx_dir/'transmitter.json')
    if (choice['protocol_sha256']!=PROTOCOL or shelf['protocol_sha256']!=lev.REGISTRATION
            or shelf['original_selection_sha256']!=c.digest(choice_file) or tx['protocol_sha256']!=PROTOCOL):
        raise ValueError('Invalid source or training receipt')
    weights_sha=c.read(c.checked(c.WORK/'models/manifest.json',lev.cv.MODEL_SEAL))['fits']['3-candidate']['sha256']
    with np.load(c.checked(c.WORK/'models/3-candidate.npz',weights_sha),allow_pickle=False) as z:
        weights={key:z[key] for key in z.files}
    old=c.read(c.checked(c.WORK/'forecasts/seal.json','4fbd0911621964331c3f18b2599508ef483d2685ab58590e205d6266b12ee0e9'))
    out.mkdir(parents=True,exist_ok=True)
    roster={}
    for name in ('3205','6140','fresh-a','fresh-b'):
        if name in tx['variants']:
            rec=tx['variants'][name];folder=tx_dir/name
            iq_pin=rec['iq_sha256']; native_pin=rec['native_sha256']
            c.checked(folder/'challenge.wav',iq_pin); c.checked(folder/'native/direct-slots.npz',native_pin)
            with np.load(c.checked(folder/'programme.npz',rec['projection_sha256']),allow_pickle=False) as z:
                words,coords=z['words'],z['coordinates']
            if c.raw(words)!=rec['words_sha256'] or len(words)!=4000:raise ValueError('Changed authored source')
            bands=c.released._predict_bands(words,c.released.load_model())[1]
        else:
            coords,words,bands,_,_,scope=fixed.input_for(name)
            iq_pin,native_pin=scope['iq_sha256'],scope['native_sha256']
        arms=('released','previous','selected','level')
        pcm={k:np.empty((len(words),640),'<i2') for k in arms}
        clips={k:np.empty(len(words),'<i4') for k in arms}
        for rows in np.split(np.arange(len(words)),np.flatnonzero(np.diff(coords)!=1)+1):
            prior,increment=controls(words[rows],coords[rows],bands[rows],weights)
            requested={'released':np.zeros_like(increment),'previous':.65*increment,
                       'selected':choice['selected_strength']*increment,
                       'level':shelf['strength']*increment+shelf['shelf_db']*lev.SHELF}
            for k,signal in c.old.run_wave(prior,requested):
                rounded=np.rint(signal*(10.**(shelf['gain_db']/20) if k=='level' else 1.))
                clips[k][rows]=np.count_nonzero((rounded<-32768)|(rounded>32767),axis=1)
                pcm[k][rows]=np.clip(rounded,-32768,32767).astype('<i2')
        if name in old['sources']:
            entry=old['sources'][name]
            with np.load(c.checked(c.WORK/'forecasts'/entry['file'],entry['sha256']),allow_pickle=False) as z:
                np.testing.assert_array_equal(pcm['released'],z['baseline']);np.testing.assert_array_equal(pcm['previous'],z['candidate'])
        else:
            reference=c.released.estimate_run(words,coords,c.released.load_model())
            np.testing.assert_array_equal(pcm['released'],reference)
        file=out/(name+'.npz')
        with file.open('xb') as handle:np.savez_compressed(handle,coordinates=coords,**pcm,**{k+'_clip_count':v for k,v in clips.items()})
        roster[name]=dict(file=file.name,sha256=c.digest(file),iq_sha256=iq_pin,native_sha256=native_pin,words_sha256=c.raw(words),
                          complete_pcm_sha256={k:c.raw(v) for k,v in pcm.items()},rows=len(words),weights_sha256=weights_sha)
        print('Sealed calibrated research waveforms',name,flush=True)
    c.save(out/'seal.json',dict(protocol_sha256=PROTOCOL,level_protocol_sha256=lev.REGISTRATION,code_sha256=c.digest(Path(__file__)),
           selection_sha256=c.digest(choice_file),level_selection_sha256=c.digest(level_file),transmitter_sha256=c.digest(tx_dir/'transmitter.json'),
           selected_strength=choice['selected_strength'],level_strength=shelf['strength'],level_shelf_db=shelf['shelf_db'],level_gain_db=shelf['gain_db'],sources=roster))


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__); p.add_argument('--out',type=Path,default=OUT/'forecasts')
    p.add_argument('--controls',type=Path,default=OUT/'controls');p.add_argument('--choose',type=Path,default=OUT/'cv/selection.json')
    p.add_argument('--level',type=Path,default=OUT/'level.json');a=p.parse_args()
    with threadpool_limits(limits=1):run(a.out,a.controls,a.choose,a.level)
