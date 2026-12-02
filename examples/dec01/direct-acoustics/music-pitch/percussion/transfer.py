"""Transfer the two frozen, signed-WAV onset estimators to the revised music profile."""
from argparse import ArgumentParser
from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path
import sys

import numpy as np
from scipy.io import wavfile
from scipy.ndimage import binary_erosion
from scipy.signal import resample_poly
import soundfile as sf

from measure import DEST,FIELD,HERE,OUT,SECTIONS,check,flux,hits,read,save,sha
from score import evaluate,panel
from studio import feature

PIN='5ed85db8eec49cfd6f14eb47c322bba8fe7c414a2176766c616cca669b724079'
HALF=HERE.parents[1]/'music-donor-spectrum/artist-diversity/half-hop'
WORK=OUT/'half-hop'
RIDGE='ee55e38fdee27cd3fd5377e4b97206de48cb9ebed453b8295a5992b88ac19e44'


def forecast():
    sys.path.insert(0,str(HALF))
    spec=spec_from_file_location('halfhop_research_receiver',HALF/'receive.py')
    module=module_from_spec(spec);spec.loader.exec_module(module)
    chunks,h,render,WEIGHTS=module.chunks,module.h,module.render,module.WEIGHTS
    old=read(HERE/'results.json')['query']['rows']
    WORK.mkdir(parents=True,exist_ok=True)
    with np.load(check(HALF/'weights.npz',WEIGHTS)) as z:weights=dict(z)
    with np.load(check(HERE/'onset-model.npz',RIDGE)) as z:ridge=dict(z)
    assets=h.models(); rows={}
    for group,dest in DEST.items():
        normal=FIELD/'programme-listening'/dest
        original=read(normal/'report.json')
        nat=normal/'radio'; r=read(nat/'report.json')
        sel=r.get('diversity',{}).get('direct_slots') or r['direct_slots']
        proj=check(nat/sel['file'],original['music']['projection_sha256'])
        directory=WORK/group
        manifest=WORK/(group+'-music.json')
        if manifest.is_file():
            music=read(manifest)
            assert music['projection_sha256']==sha(proj) and music['half_hop_weights']==WEIGHTS
        else:
            music=render(proj,directory,(assets,weights),chunks,h.B.MODEL_SHA256,refinement_sha256=h.artist.ARTIST_SHA)
            music['half_hop_weights']=WEIGHTS
            save(manifest,music)
        item,=music['files']; before,=original['music']['files']
        for key in ('first_native_tick','first_slot','timeline_slots','received_ranges','silence_samples'):
            assert item[key]==before[key]
        fs,w=wavfile.read(check(directory/item['file'],item['sha256']))
        assert fs==32000 and w.dtype==np.int16 and len(w)==item['timeline_slots']*640
        observed=np.zeros(item['timeline_slots'],bool)
        for i,n in item['received_ranges']: observed[i:i+n]=True
        assert not w.reshape(-1,640)[~observed].any()
        x=resample_poly(w.astype(float)/32768,1,2)
        for name,(kind,start,_,words) in SECTIONS.items():
            if kind!=group:continue
            info=old[name]; native_first=20*item['first_native_tick']+item['first_slot']+round(start*50)
            assert info['native_first']==native_first and original['iq_sha256']==info['iq_sha256'] and info['projection_sha256']==sha(proj)
            part=slice(round(50*start),round(50*start)+words)
            pred={}
            for arm,margin in [('fixed',7),('learned',10)]:
                if arm=='learned':
                    strength=((feature(x,start,words)-ridge['mean'])/ridge['scale'])@ridge['coeff']
                    prev=OUT/'studio'/(name+'-forecast.npz')
                    maskkey='mask'
                else:
                    strength=flux(x,start,words,True)
                    prev=OUT/(name+'-query.npz')
                    maskkey='eligible'
                mask=binary_erosion(observed,structure=np.ones(2*margin+1,bool))[part]
                with np.load(prev) as baseline:np.testing.assert_array_equal(mask,baseline[maskkey])
                pred[arm]=strength;pred[arm+'_mask']=mask;pred[arm+'_hits']=hits(strength,mask)
            path=WORK/(name+'-queries.npz')
            np.savez(path,**pred)
            rows[name]=dict(iq=info['iq_sha256'],projection=sha(proj),waveform=item['sha256'],previous_waveform=before['sha256'],
                native_first=native_first,word_count=words,forecast=sha(path))
        print('signed revised receiver cues',group,flush=True)
    save(WORK/'frozen.json',dict(protocol=PIN,reader=sha(__file__),rows=rows,model=RIDGE,weights=WEIGHTS))


def score():
    baseline=read(HERE/'results.json')
    source=read(WORK/'frozen.json')
    assert source['reader']==sha(__file__)
    by_arm={}
    for arm in ('fixed','learned'):
        p={}
        for name in SECTIONS:
            with np.load(check(WORK/(name+'-queries.npz'),source['rows'][name]['forecast'])) as a, \
                 np.load(check(OUT/(name+'-reference.npz'),baseline['reference']['rows'][name]['sha256'])) as r:
                p[name]=panel(a[arm],a[arm+'_mask'],a[arm+'_hits'],r['drum'],r['non_drum'])
        rows={}
        for name,keys in [*[(k,[k]) for k in SECTIONS],('cd-pooled',['cd-primary','cd-second'])]:
            stats=evaluate([p[k] for k in keys]);stats['drum_timing_attributed']=stats['meets_performance_criteria'] and baseline['calibration']['passed']
            if stats['drum_timing_attributed']:
                click=np.rint(11000*np.sin(2*np.pi*1100*np.arange(640)/32000)*np.hanning(640)).astype('<i2')
                phases=[]
                for k in keys:
                    tr=p[k];assert tr['mask'][tr['qhits']].all()
                    y=np.zeros((len(tr['q']),640),dtype='<i2');y[tr['qhits']]=click;phases.append(y.ravel())
                y=np.concatenate(phases); path=HERE/(name+'-revised-'+arm+'-onsets.flac')
                sf.write(path,y,32000,subtype='PCM_16'); yy,fs=sf.read(path,dtype='int16')
                assert fs==32000;np.testing.assert_array_equal(y,yy)
                stats['clicks']=dict(file=path.name,sha256=sha(path),seconds=len(y)/32000)
            rows[name]=stats
        by_arm[arm]=rows
    save(HERE/'half-hop-results.json',dict(coverage=source,performance=by_arm,source_references=baseline['reference']))


if __name__=='__main__':
    p=ArgumentParser();p.add_argument('step',choices=['forecast','score'])
    a=p.parse_args(); check(HERE/'half-hop-protocol.md',PIN)
    forecast() if a.step=='forecast' else score()
