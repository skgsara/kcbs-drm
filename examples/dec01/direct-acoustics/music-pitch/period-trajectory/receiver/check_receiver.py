"""Verify native-clock tracks, signed waveform delivery, gaps and study window."""
import argparse
import json
from pathlib import Path
import wave

import numpy as np

import receive
from estimate_kcbs_speech import digest,observed


def inspect(root):
    report=json.loads((root/'report.json').read_bytes())
    native=json.loads((root/'radio/report.json').read_bytes())
    if not receive.kcbs_identity(native['services']): raise ValueError('Missing registered FAC identity')
    entry=native.get('diversity',{}).get('direct_slots') or native['direct_slots']
    file=root/'radio'/entry['file']
    coords,_=observed(file)
    if report['requested_native_start'] is not None:
        first=report['requested_native_start'];coords=coords[coords>=first]
    else:
        first=int(coords[0]) if len(coords) else 0
    if report['requested_duration_words'] is not None:coords=coords[coords<first+report['requested_duration_words']]
    path=root/'repeat-rate'
    with np.load(path/report['track_file'],allow_pickle=False) as z:
        np.testing.assert_array_equal(coords,z['native_word']); ix=z['grid_index']; freq=z['repeat_hz']
        np.testing.assert_array_equal(freq,receive.rt.HZ[ix])
    if digest(file)!=report['projection_sha256'] or report['received_words']!=len(coords):
        raise ValueError('Projection mismatch')
    checked=[];silence=0
    for item in report['files']:
        name=path/item['file']
        if digest(name)!=item['sha256']: raise ValueError('Changed delivery WAV')
        clock=item['first_native_tick']*20+item['first_slot']
        with wave.open(str(name)) as f:
            if (f.getsampwidth(),f.getnchannels(),f.getframerate(),f.getnframes())!=(2,1,32000,item['timeline_slots']*640):
                raise ValueError('Wrong audio clock or duration')
            cursor=0
            for offset,count in item['received_ranges']:
                gap=offset-cursor
                if gap<0 or any(f.readframes(gap*640)): raise ValueError('Non-silent or overlapping gap')
                silence+=gap*640
                f.setpos((offset+count)*640);cursor=offset+count
                checked.extend(range(clock+offset,clock+offset+count))
            if cursor!=item['timeline_slots']: raise ValueError('Unaccounted WAV tail')
    np.testing.assert_array_equal(coords,checked)
    if silence!=report['silence_samples']:raise ValueError('Wrong gap total')
    return report,coords,ix


def main(work,out):
    sets={n:inspect(work/n) for n in ('3205-crop','3205-full','6140-full','170052','nov28')}
    crop=sets['3205-crop']
    if crop[0]['files'][0]['sha256']!=digest(receive.rt.HERE.parent/'3205-repeat-rate.wav'):
        raise ValueError('Registered passage was not reproduced')
    rows={}
    for name in ('3205-full','6140-full'):
        report,coords,states=sets[name];idx=np.searchsorted(coords,crop[1])
        np.testing.assert_array_equal(coords[idx],crop[1])
        mismatch=np.flatnonzero(states[idx]!=crop[2])
        rows[name]=dict(agrees_on=int(len(idx)-len(mismatch)),compared_words=len(idx),
                        differing_offsets_from_crop_start=mismatch.tolist())
    common,ia,ib=np.intersect1d(sets['3205-full'][1],sets['6140-full'][1],return_indices=True)
    both=np.count_nonzero(sets['3205-full'][2][ia]==sets['6140-full'][2][ib])
    result=dict(receptions={n:s[0] for n,s in sets.items()},all_native_coordinates_verified=True,
                all_gap_samples_zero=True,unconditional_versus_registered_crop=rows,
                full_rf_common_words=len(common),full_rf_identical_states=int(both))
    with out.open('x') as f:f.write(json.dumps(result,indent=2)+'\n')


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('work',type=Path);p.add_argument('out',type=Path)
    a=p.parse_args();main(a.work,a.out)
