"""Fit in part two using RF-only coverage, confirm there and transfer its clock to part one."""
from pathlib import Path
import sys

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
from evaluate import CLOCK, HELD, CELLS, compare, mode_timing, receiver_modes, register
from listen import digest, read, save

PIN='1fa95ce5fd480924a6baa3b9522acd4e7dcd23756cb5041730ceef1169eb92c3'
HELD2=((152,190),(200,238),(248,286))
CELLS2=(152,171,200,219,248,267)


def observations(folder):
    rows=read(folder/'seal.json')['speech']
    if not rows:
        return None
    row=rows[0]
    return receiver_modes(folder,row,row['samples']//640)


def coverage(modes,starts=(12,52,92)):
    t=np.load(CLOCK/'mode-templates.npy',allow_pickle=False)
    available=np.isfinite(t[np.maximum(modes,0)]).all(axis=1)&(modes>=0)
    record={}
    for start in starts:
        skip=start*50
        sl=np.zeros(1950, bool)
        observed=available[skip:skip+len(sl)]
        sl[:len(observed)]=observed
        accepted=sl.reshape(-1,10).sum(axis=1)>=5
        half=len(accepted)/2
        bins=np.flatnonzero(accepted)
        counts=[int((bins<half).sum()),int((bins>=half).sum())]
        record[start]=dict(usable_bins=int(accepted.sum()),both_halves=counts,
                           eligible=bool(accepted.sum()>=np.ceil(.65*len(accepted)) and min(counts)>=25))
    return record


def main(source):
    assert digest(HERE/'protocol.md')==PIN
    folders=[source/'digital-results'/k for k in ('7l4iou','7l4iou-part02')]
    references=[source/'recordings/offline-am'/f.name for f in folders]
    m,s,orig1=observations(folders[0])
    old=read(HERE.parent/'results.json')['sites']['7l4iou']
    second=observations(folders[1])
    result=dict(protocol=PIN,code=digest(Path(__file__)),original_abstention=old['status'],new_data=read(folders[1]/'input.json'),
                second_listener=read(folders[1]/'seal.json')['report_sha256'])
    if second is None:
        result['status']='second_receiver_has_no_speech'
    else:
        m2,_,orig2=second
        support=coverage(m2)
        result['native_only_training_support']=support
        chosen=next((k for k,v in support.items() if v['eligible']),None)
        boundaries=[read(f/'input.json')['clock'] for f in folders]
        off2=boundaries[1]['first_direct_pair_and_ns'][0]-boundaries[0]['end_pair_and_ns'][0]
        step=boundaries[1]['first_direct_pair_and_ns'][1]-boundaries[0]['end_pair_and_ns'][1]-round(off2*1e9/48000)
        result['boundary']=dict(native_origin_first=orig1,native_origin_second=orig2,native_seconds_apart=(orig2-orig1)/50,
                                timestamp_residual_ns=step,pair_delta=off2,valid=abs(step)<1e9/48000 and off2==0)
        result['selected_training_start']=chosen
        if chosen is None:
            result['status']='no_registered_calibration_has_sufficient_rf'
        else:
            off,fit,passed,_=register(m2,references[1],(chosen,chosen+39))
            result.update(status='clock_checked',new_part_offset_20ms=off,fit=fit,training_pass=passed)
            if off is not None:
                projected=off+300*50-(orig2-orig1)
                result['transferred_part1_lag_20ms']=projected
                result['adjacent_part']=compare(folders[1],references[1],HELD2,CELLS2,(off,fit,passed))
                result['original_part']=compare(folders[0],references[0],HELD,CELLS,(projected,fit,passed and result['boundary']['valid']))
    save(HERE/'results.json',result)
    for k in ('adjacent_part','original_part'):
        if k in result:print(k,result[k]['status'],result[k]['qualified_cells'],flush=True)
    print(result['status'],flush=True)


if __name__=='__main__':
    main(Path(sys.argv[1]))
