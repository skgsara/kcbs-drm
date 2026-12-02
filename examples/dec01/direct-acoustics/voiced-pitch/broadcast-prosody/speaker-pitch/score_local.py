"""Score pitch levels and complete signed WAVs on independent stock speech and broadcast."""
from pathlib import Path
import numpy as np
from scipy.io import wavfile
from model import HERE,PARENT,ROOT,FIELD,OLD,WORK,REGISTER,checked,read,save,sha
from forecast import PANELS
from score_mix import broadcast,readings,COHORT
from voiced_score import word_pitch,accuracy

ARMS=('baseline','received','rotated')


def group_scores(derived,sched,ref,take):
    return dict(signed=accuracy({k:v[take] for k,v in derived.items()},ref[take]),
                direct=accuracy({k:v[take] for k,v in sched.items()},ref[take]),
                observed_words=int(take.sum()))


def run():
    sealed=read(checked(WORK/'seal.json',sha(HERE/'seal.json')));assert sealed['protocol']==REGISTER
    shapes={};panels={};cohorts={}
    for name,new in sealed['sources'].items():
        waves={}
        for arm in ARMS:
            fs,y=wavfile.read(checked(WORK/f'{name}-{arm}.wav',new['arms'][arm]['sha256']))
            assert fs==32000 and len(y)==new['words']*640 and y.dtype==np.int16
            waves[arm]=y
        with np.load(checked(WORK/f'{name}-schedule.npz',new['schedule'])) as z:
            family=z['family']; idx=np.flatnonzero(family>0)
            sched={k:z[k][idx] for k in ARMS}
        cls=family[idx]
        signed={k:word_pitch(x,idx) for k,x in waves.items()}
        silent=~waves['baseline'].reshape(-1,640).any(1)
        # A previous headroom change can make some extremely quiet observed words zero.
        # The receiver's actual silent observation mask is checked when freezing each file.
        shapes[name]={k:dict(peak=int(np.abs(y.astype('i4')).max()),
            rails=int(np.count_nonzero((y==-32768)|(y==32767))),zero_words=int((~y.reshape(-1,640).any(1)).sum()),
            filled_baseline_silence=int(y.reshape(-1,640)[silent].any(1).sum())) for k,y in waves.items()}
        if name=='nov28':
            panels=broadcast(waves)
            earlier=read(OLD/'result.json')
            with np.load(checked(OLD/'measurements.npz',earlier['measurements'])) as measure:
                for start,end in PANELS:
                    label=f'{start}-{end}';inside=(idx>=start*50)&(idx<end*50)
                    y=np.full(len(idx),np.nan);y[inside]=measure[label+'_reference'][idx[inside]-start*50]
                    subs={kind:group_scores(signed,sched,y,inside&sel) for kind,sel in
                          [('all',np.ones(len(idx),bool)),('voiced',cls==1),('generic',cls==2)]}
                    assert subs['all']['signed']==panels[label]['pitch']
                    panels[label]['families']=subs
        else:
            directory,pin,count=COHORT[name];folder=FIELD/directory
            declared=read(checked(folder/'frozen.json',pin))
            stock=declared['files']['stock'];fs,reference=wavfile.read(checked(folder/stock['path'],stock['sha256']))
            assert fs==32000 and len(reference)==len(waves['received'])
            y=word_pitch(reference,idx)
            e=readings(name,waves)
            e['median_estoi']={a:float(np.median([v[a] for v in e['estoi'].values()])) for a in ARMS}
            e['pitch']={k:group_scores(signed,sched,y,m) for k,m in
                        [('all',np.ones(len(idx),bool)),('voiced',cls==1),('generic',cls==2)]}
            by_read={}
            for u in declared['utterances']:
                centers=idx*640+560
                m=(centers>=u['start_sample'])&(centers<u['end_sample'])
                by_read[u['filename']]={k:group_scores(signed,sched,y,m&sel) for k,sel in
                    [('all',np.ones(len(idx),bool)),('voiced',cls==1)]}
            e['utterance_pitch']=by_read
            cohorts[name]=e
        print('scored',name,flush=True)
    primary=('57-76','95-114');other=('6-12','38-51','54-57','76-95')
    gain=np.array([panels[k]['gain'] for k in primary])
    weighted=sum(panels[k]['gain']*panels[k]['seconds'] for k in other)/sum(panels[k]['seconds'] for k in other)
    gates=dict(held_medians=all(v['paired_median']>0 for v in cohorts.values()),
        primary_floor=bool((gain>=0).all()),primary_mean=bool(gain.mean()>=.002),
        duration_weighted_other=weighted>0,
        primary_signed_pitch=all(panels[k]['pitch']['received']['hits']>panels[k]['pitch'][a]['hits'] for k in primary for a in ('baseline','rotated')),
        headroom_and_gaps=all(r['rails']==0 and r['filled_baseline_silence']==0 and r['peak']<=31456 for v in shapes.values() for r in v.values()))
    report=dict(protocol=REGISTER,seal=sha(HERE/'seal.json'),scorer=sha(Path(__file__)),existing_scorer=sha(PARENT/'score_mix.py'),
                training_choice=read(HERE/'selection.json')['forecast_choice'],levels=shapes,cohorts=cohorts,panels=panels,
                primary_mean_gain=float(gain.mean()),other_duration_weighted_gain=weighted,gates=gates,passed=all(gates.values()))
    save(WORK/'results.json',report);save(HERE/'results.json',report)
    print(gates,report['primary_mean_gain'],weighted,flush=True)
    for k in COHORT:print(k,cohorts[k]['median_estoi'],cohorts[k]['paired_median'],flush=True)


if __name__=='__main__':run()
