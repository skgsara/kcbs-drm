"""Check native wire witnesses, retained direct slots and independent short-window replays."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import sys

import numpy as np

HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[2]
sys.path.insert(0,str(HERE.parent/'reacquisition'))
from check import checked_snapshot, compare, projected_octets, read_packet_snapshot

WORK=ROOT/'work/dec02-spectrum/short-reacquisition'
ORIGINAL={
    '170052':('work/dec02-spectrum/nov19-170052/receiver/diversity/transport','5a5b742ee3aacc388700b48098a40e05ab0c05ae99c0084d56976a9d0ef0df20'),
    '170940':('work/dec02-spectrum/nov19-duet/receiver/diversity/transport','a9b6ee4f68798d075f3435bffcb7f248ce233486e3a8eb94a0b7b321a9b55c21'),
    '3205':('work/dec01-iq/nov27-research/rf-3205/transport','14278c29def1ddaaf3a56a9e9b3ba6c6751873c444c4f3cc88aa11880ef3ff06'),
    '6140':('work/dec01-iq/nov27-research/rf-6140/transport','8b4cd5ad3caa7ca69fe1240158d1d437df0ab35d3fa78e7a1312deaede12346c'),
}


def verify_directory(directory,cache):
    snapshot=checked_snapshot(directory,cache)
    ticks,packed,packet_ok=read_packet_snapshot(directory/'packets.npz')
    direct,received,known=projected_octets(packed,packet_ok)
    arrays={'ticks':ticks,'packet_ok':packet_ok,'direct_octets':direct,
            'received_octet_mask':received,'direct_octet_mask':known}
    with np.load(directory/'direct-slots.npz',allow_pickle=False) as z:
        if set(z.files)!=set(arrays):
            raise ValueError(f'{directory}: wrong direct-slot schema')
        for key,a in arrays.items():
            if z[key].dtype!=a.dtype or not np.array_equal(z[key],a):
                raise ValueError(f'{directory}: direct-slot {key} differs from witnessed packets')
    if len(np.unique(ticks))!=len(ticks) or np.any(np.diff(ticks)<=0):
        raise ValueError('Unordered or repeated native ticks')
    full=known[...,np.arange(33)%3!=1].all(axis=-1)
    snapshot.coverage.update(complete_unit_slots=20*len(snapshot.units),complete_direct_words=int(full.sum()),
                             received_octets=int(received.sum()))
    return snapshot,arrays


def retained(before,after,*,identical=False):
    left,a=before;right,b=after
    report=compare(left,right)
    index=np.searchsorted(b['ticks'],a['ticks'])
    if np.any(index>=len(b['ticks'])) or not np.array_equal(a['ticks'],b['ticks'][index]):
        raise ValueError('Old direct-slot tick missing')
    for key in ('packet_ok','received_octet_mask','direct_octet_mask'):
        if np.any(a[key]&~b[key][index]):
            raise ValueError(f'Lost bits from old {key}')
    known=a['direct_octet_mask']
    if not np.array_equal(a['direct_octets'][known],b['direct_octets'][index][known]):
        raise ValueError('Direct octet changed at a previously received coordinate')
    if identical and any(not np.array_equal(a[k],b[k]) for k in a):
        raise ValueError('Replay direct arrays differ')
    if identical and any(x['added'] for x in report['byte_comparisons'].values()):
        raise ValueError('Replay added distinct accepted transport coordinates')
    report['old_direct_octets_bit_equal']=int(known.sum())
    report['old_native_ticks_retained']=len(index)
    return report


def run(work,old_only,frequency=False):
    out={};cache={}
    for name,(path,pin) in ORIGINAL.items():
        previous=ROOT/path
        if sha256((previous/'direct-slots.npz').read_bytes()).hexdigest()!=pin:
            raise ValueError('Previously measured input changed')
        old=verify_directory(previous,cache)
        row=dict(original_coverage=old[0].coverage,original_wire_witnesses=old[0].wire_checks)
        if not old_only:
            results={}
            for attempt in ('first','repeat'):
                original_base=verify_directory(work/attempt/name/'base/transport',cache)
                old_to_base=retained(old,original_base,identical=name.startswith('17'))
                if frequency:
                    previous=verify_directory(work/attempt/name/'combined/transport',cache)
                    base=verify_directory(work/'frequency'/attempt/name/'full/transport',cache)
                    new=verify_directory(work/'frequency'/attempt/name/'combined/transport',cache)
                    row[attempt]=dict(previous_windows_to_new_full=retained(previous,base),
                                      new_full_to_new_windows=retained(base,new),
                                      original_base_to_all=retained(original_base,new))
                else:
                    base=original_base
                    new=verify_directory(work/attempt/name/'combined/transport',cache)
                    row[attempt]=dict(old_to_three_pass=old_to_base,baseline_to_combined=retained(base,new))
                results[attempt]=(base,new)
            row['replay']={label:retained(results['first'][i],results['repeat'][i],identical=True)
                           for i,label in enumerate(('full' if frequency else 'base','combined'))}
        out[name]=row
    return dict(verifier_sha256=sha256(Path(__file__).read_bytes()).hexdigest(),sources=out)


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--work',type=Path,default=WORK)
    p.add_argument('--old-only',action='store_true')
    p.add_argument('--frequency',action='store_true',help='Verify the follow-on frequency interpolators against every preceding restart')
    p.add_argument('--output',type=Path,help='Print JSON to stdout when omitted')
    a=p.parse_args()
    report=json.dumps(run(a.work,a.old_only,a.frequency),indent=2,allow_nan=False)+'\n'
    if a.output is None:
        print(report,end='')
    else:
        a.output.write_text(report)
