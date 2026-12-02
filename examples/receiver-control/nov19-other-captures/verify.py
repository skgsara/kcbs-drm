"""Verify native wire evidence and two independent single-file replays on two November 19 CS8s."""
import argparse
from hashlib import file_digest
import json
from pathlib import Path
import sys

import numpy as np
from scipy.io import wavfile

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0,str(HERE.parent/'reacquisition'))
from check import checked_snapshot

SOURCES = {'170940':('nov19-duet','ebfab80f511044e48966836b70516505c8ecccfce31c49277c9eae92908b3042'),
           '170052':('nov19-170052','59cc8ec14ca8c7ac3c55e740e07367a04fb31fdd42654f40989b1018a28d77e3')}


def read(path):
    return json.loads(path.read_bytes())


def digest(path):
    with path.open('rb') as file:
        return file_digest(file,'sha256').hexdigest()


def verify_run(path,source,pin):
    report=read(path/'report.json')
    pairs=source.stat().st_size//2
    if (digest(source)!=pin or report['consumed_sample_pairs']!=pairs or report['sample_pairs']!=pairs
            or report['sample_rate_hz']!=912000 or Path(report['source']).resolve()!=source.resolve()):
        raise ValueError('input, receiver extent or sample clock changed')
    if report['audio']['supplied_words'] or report['audio']['pcm_samples']:
        raise ValueError('complete audio count differs from the reported transport-only outcome')
    diversity=report['diversity']
    native=checked_snapshot(path/diversity['transport_directory'],{})
    if len(native.groups)!=diversity['unique_complete_counters'] or len(native.units)!=diversity['crc_valid_assigned_units']:
        raise ValueError('group or unit coverage differs from CRC evidence')
    projection=path/diversity['direct_slots']['file']
    with np.load(projection,allow_pickle=False) as z:
        ticks=z['ticks']; masks=z['direct_octet_mask']
        coords=(ticks[:,None]*20+np.arange(20))[masks.sum(axis=-1)==22]
    outputs={}
    for key in ('estimated_music','estimated_speech'):
        details=read(path/report[key]['report_file'])
        if details['projection_sha256']!=digest(projection) or details['received_slots']!=len(coords):
            raise ValueError('forecast did not use the verified projection')
        reproduced=[]
        for file in details['files']:
            folder=(path/report[key]['report_file']).parent
            wave=folder/file['file']
            rate,pcm=wavfile.read(wave)
            if rate!=32000 or len(pcm)!=file['timeline_slots']*640 or digest(wave)!=file['sha256']:
                raise ValueError('delivered audio differs from its native-clock receipt')
            active=np.zeros(file['timeline_slots'],bool)
            for start,length in file['received_ranges']:
                active[start:start+length]=True
            if pcm.reshape(-1,640)[~active].any() or (~active).sum()*640!=file['silence_samples']:
                raise ValueError('unobserved slots are not exact digital silence')
            first=file['first_native_tick']*20+file['first_slot']
            reproduced.extend((first+np.flatnonzero(active)).tolist())
        np.testing.assert_array_equal(reproduced,coords)
        outputs[key]=dict(estimate_seconds=details['estimated_samples']/32000,gap_seconds=details['silence_samples']/32000,
                          files=[dict(wav_sha256=r['sha256'],first_native_tick=r['first_native_tick'],first_slot=r['first_slot'],
                                      timeline_words=r['timeline_slots']) for r in details['files']])
    return dict(source_sha256=pin,consumed_pairs=pairs,rate_hz=912000,duration_seconds=pairs/912000,
                services=sorted({s['service_id'] for s in report['services']}),complete_groups=len(native.groups),
                accepted_units=len(native.units),accepted_packets=len(native.packets),checked_native_wires=native.wire_checks,
                fully_observed_22_octet_words=len(coords),complete_evs_words=report['audio']['supplied_words'],
                projection_sha256=digest(projection),outputs=outputs)


def verify(base):
    results={}
    for name,(directory,pin) in SOURCES.items():
        folder=base/directory
        source=folder/(name+'.cs8')
        first=verify_run(folder/'receiver',source,pin)
        second=verify_run(folder/'repeat',source,pin)
        if first!=second:
            raise ValueError('independent receive command did not reproduce')
        results[name]=first
    return results


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--base',type=Path,default=ROOT/'work/dec02-spectrum')
    parser.add_argument('--out',type=Path,required=True)
    a=parser.parse_args()
    result=verify(a.base)
    with a.out.open('x') as f:
        json.dump(result,f,indent=2,allow_nan=False)
        f.write('\n')
