"""Locate every complete transform-only member group in the single-IQ listening WAVs."""
import argparse
from bisect import bisect_right
from collections import Counter
import csv
from hashlib import sha256
import json
from pathlib import Path
import sys

import numpy as np

from verify import HERE, digest, load
sys.path.insert(0,str(HERE.parents[1]/'dec01/direct-acoustics/korean-readback/mode-survey'))
from survey import decode_header, stock_signalling_table


def run(root,csvfile,receipt,expected=None):
    if expected is None:
        expected=load(HERE.parent/'long-broadcast/receptions.json')['nov28']
    report=load(root/'report.json')
    if report['iq_sha256']!=expected['source_sha256']:
        raise ValueError('Different member recording')
    radio=root/'radio'
    directory=radio/'diversity/transport'
    native=directory/'direct-slots.npz'
    if digest(native)!=expected['coverage']['combined']['projection_sha256'] or report['music']['projection_sha256']!=digest(native):
        raise ValueError('Member native projection changed')
    with np.load(directory/'groups.npz',allow_pickle=False) as f:
        counters=f['counters']
    with np.load(native,allow_pickle=False) as f:
        ticks,octets,masks=f['ticks'],f['direct_octets'],f['direct_octet_mask']
    known=np.arange(33)%3!=1
    # Each interval spans received adjacent words in a single numbered listening file.
    intervals=[]
    for w in report['music']['files']:
        first=w['first_native_tick']*20+w['first_slot']
        for off,n in w['received_ranges']:
            intervals.append((first+off,first+off+n,w['file'],off*640))
    intervals.sort()
    starts=[entry[0] for entry in intervals]
    def spans(first):
        position=first
        parts=[]
        while position<first+60:
            i=bisect_right(starts,position)-1
            if i<0:
                raise ValueError('Missing listening range')
            a,b,f,sample=intervals[i]
            if not a<=position<b:
                raise ValueError('Complete group crosses an unreceived audio range')
            end=min(b,first+60)
            parts.append([f,sample+(position-a)*640,(end-position)*640])
            position=end
        return parts
    table=stock_signalling_table()
    records=[]
    classes=Counter()
    for v in counters:
        c=int(v)
        t=3*c+np.arange(3)
        ix=np.searchsorted(ticks,t)
        np.testing.assert_array_equal(ticks[ix],t)
        observed=masks[ix].reshape(60,33)
        if not (observed==known).all():
            raise ValueError('Incomplete directly carried octets in a complete native group')
        words=octets[ix].reshape(60,33)
        types=Counter(decode_header(int(mode),table)[1] for mode in words[:,0])
        if set(types)-{'TCX20','HQ'}:
            continue
        kind='mixed_tcx20_hq' if len(types)==2 else ('all_tcx20' if 'TCX20' in types else 'all_hq')
        classes[kind]+=1
        first=c*60
        records.append(dict(counter=c,first_native_word=first,group_class=kind,tcx20_words=types['TCX20'],hq_words=types['HQ'],
            music_wav_ranges=json.dumps(spans(first),separators=(',',':')),observed_octets_sha256=sha256(words[:,known].tobytes()).hexdigest()))
    counts=expected['coverage']['combined']
    if len(counters)!=counts['complete_groups'] or len(records)!=counts['transform_only'] or any(classes[k]!=counts['classes'][k] for k in classes):
        raise ValueError('Group classification differs from earlier independent receiver')
    with csvfile.open('w',newline='') as f:
        w=csv.DictWriter(f,fieldnames=records[0].keys(),lineterminator='\n')
        w.writeheader()
        w.writerows(records)
    receipt.write_text(json.dumps(dict(iq_sha256=report['iq_sha256'],projection_sha256=digest(native),
        complete_group_archive_sha256=digest(directory/'groups.npz'),group_count=len(counters),transform_only=len(records),
        classes=classes,reference_issue='https://github.com/skgsara/kcbs-drm/issues/4',music_wavs={w['file']:w['sha256'] for w in report['music']['files']},
        waveform_rate=32000,observed_octets_per_group=60*22,csv_sha256=digest(csvfile),scorer_sha256=digest(Path(__file__))),
        indent=2)+'\n')


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('member',type=Path)
    p.add_argument('ledger',type=Path)
    p.add_argument('receipt',type=Path)
    a=p.parse_args()
    run(a.member,a.ledger,a.receipt)
