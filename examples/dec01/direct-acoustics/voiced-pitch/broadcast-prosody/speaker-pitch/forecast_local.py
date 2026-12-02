"""Seal complete signed speech streams before reading held stock or the AM comparator."""
import numpy as np
from scipy.io import wavfile
from model import *
from harmonic import components,render
from held_mix import known_pitch

def inputs(name):
    if name=='nov28':
        normal=FIELD/'programme-listening/expanded/cf32'
        listener=read(normal/'report.json')
        r=read(checked(normal/listener['receiver_report'],listener['receiver_report_sha256']))
        tr=r.get('diversity',{}).get('direct_slots') or r['direct_slots']
        path=checked(normal/'radio'/tr['file'],listener['music']['projection_sha256'])
    else:
        d=FIELD/('kss-readback-labelled' if name=='kss' else 'korean-readback/bandwidth-control')
        r=read(d/'frozen.json')
        path=checked(d/('programme-slots.npz' if name=='kss' else 'a/programme-slots.npz'),r['projection_sha256'])
    with np.load(path) as z:
        ticks=z['ticks'].astype('i8')
        words=z['direct_octets'].reshape(-1,33); mask=z['direct_octet_mask'].reshape(-1,33)
    c=(ticks[:,None]*20+np.arange(20)).ravel()
    return schedules(words,mask,c),sha(path)


def run():
    checked(HERE/'protocol.md',REGISTER)
    training=read(HERE/'selection.json')
    assert training['estimator']==sha(HERE/'model.py')
    with np.load(checked(WORK/'model.npz',training['weights'])) as z:model=dict(z)
    selected=read(OLD/'mix-seal.json')
    assert selected['selected']==dict(upper=4000,power=1.)
    lowband=read(AC/'contextual-speech/waveform-objective/headroom/forecasts.json')['sources']
    records={}
    for name in ('kss','fleurs','nov28'):
        source=lowband[name]['candidate'];file=checked(ROOT/source['path'],source['sha256'])
        rate,wave=wavfile.read(file);size=len(wave)//640;assert rate==32000 and len(wave)==size*640
        origin,prior,previous_evidence=known_pitch(name,size)
        s,pin=inputs(name)
        pos=s['coord']-origin
        v=s['vi'];g=s['gi']
        assert np.all((pos[np.r_[v,g]]>=0)&(pos[np.r_[v,g]]<size))
        def timeline(values):
            y=np.full(size,np.nan); within=(pos>=0)&(pos<size);y[pos[within]]=values[within];return y
        current,_=corrected(s,np.zeros(len(v)))
        np.testing.assert_array_equal(timeline(current),prior)
        candidate,delta=corrected(s,float(model['strength'])*predict(predictors(s),model))
        scrambled,perm=corrected(s,np.roll(delta,len(delta)//2))
        family=np.zeros(size,dtype='u1');family[pos[v]]=1;family[pos[g]]=2
        kind={a:timeline(y) for a,y in [('baseline',current),('received',candidate),('rotated',scrambled)]}
        assert all(np.array_equal(np.isfinite(z),np.isfinite(prior)) for z in kind.values())
        assert all(np.array_equal(z[family==2],prior[family==2]) for z in kind.values())
        if name=='nov28':
            assert int((family!=0).sum())==3150
            with np.load(OLD/'pitch.npz') as q:np.testing.assert_array_equal(q['family'],family)
        schedule_path=WORK/(name+'-schedule.npz')
        np.savez_compressed(schedule_path,first=origin,family=family,**kind,voiced_coord=s['coord'][v],
            lag_low=s['lo'],lag_high=s['hi'],baseline_lags=s['base'],shift=delta,rotated_shift=perm)
        arms={}
        for arm,hz in kind.items():
            y,levels=render(wave,components(wave,hz,origin,4000),1.)
            path=WORK/(name+'-'+arm+'.wav');wavfile.write(path,32000,y)
            silence=~wave.reshape(-1,640).any(axis=1)
            assert not y.reshape(-1,640)[silence].any() and np.abs(y.astype('i4')).max()<=31456
            if arm=='baseline':
                checked(path,selected['files'][name]['arms']['received']['sha256'])
            arms[arm]=dict(sha256=sha(path),peak=int(np.abs(y.astype('i4')).max()),zero_gap_words=int(silence.sum()),**levels)
        records[name]=dict(origin=int(origin),words=size,families=dict(voiced=int(len(v)),generic=int(len(g))),
            changed_voiced=int(np.count_nonzero(np.abs(delta)>1e-8)),stock_input=False,projection=pin,
            previous_pitch_evidence=previous_evidence,source_waveform=sha(file),schedule=sha(schedule_path),arms=arms)
        print('sealed',name,records[name]['families'],flush=True)
    info=dict(protocol=REGISTER,training=sha(HERE/'selection.json'),model=training['weights'],
              forecaster=sha(__file__ if isinstance(__file__,Path) else Path(__file__)),renderer=sha(PARENT/'harmonic.py'),sources=records)
    save(WORK/'seal.json',info);save(HERE/'seal.json',info)


if __name__=='__main__':run()
