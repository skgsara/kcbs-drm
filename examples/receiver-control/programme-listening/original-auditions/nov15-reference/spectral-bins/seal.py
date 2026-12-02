"""Seal received high-band coordinates independently of all programme-reference audio."""
from hashlib import file_digest
import json
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[5]
FIELD = ROOT/'work/dec02-spectrum'
GSC = ROOT/'examples/dec01/direct-acoustics/gsc-inactive-spectrum'
PIN = '11dbac5a1bf5dca5b6564dc5439baab23c274de2370b3946d9b913f5359a6bfc'


def sha(path):
    with path.open('rb') as source:
        return file_digest(source,'sha256').hexdigest()


def read(path):
    return json.loads(path.read_bytes())


def save(path, value):
    path.write_text(json.dumps(value,indent=2,allow_nan=False)+'\n')


def extracted(archive,origin,duration):
    with np.load(archive,allow_pickle=False) as z:
        coords=20*z['ticks'].astype(np.int64)+z['slots']
        bins=z['physical_bin'].astype(int)
        np.testing.assert_array_equal(bins,16*z['group'].astype(int)+z['rank'])
        np.testing.assert_array_equal(z['center_hz'],(bins+.5)*25)
        if np.any(np.diff(coords)<=0) or np.any(~np.isin(bins//16,[7,8])):
            raise ValueError('Unexpected spectral groups or nonmonotone native clock')
    local=coords-origin
    keep=(local>=0)&(local<duration*50)
    return local[keep],bins[keep]


def main():
    if sha(HERE/'protocol.md')!=PIN:
        raise ValueError('Different frequency test')
    old=read(HERE.parent/'query.json')
    path=FIELD/'broadcast-prosody/current-3205'
    entry=read(path/'report.json')
    assert entry['iq_sha256']==old['iq']
    radio=path/entry['receiver_report']
    assert sha(radio)==entry['receiver_report_sha256']
    meta=read(radio)['diversity']
    rf=radio.parent/meta['direct_gsc_inactive_pulses']['file']
    assert sha(radio.parent/meta['direct_slots']['file'])==old['waves']['speech']['projection']
    root28=FIELD/'gsc-inactive-spectrum/ordinary-final-nov28'
    test28=root28/read(root28/'report.json')['direct_gsc_inactive_pulses']['file']
    hist=read(GSC/'bin-control.json')
    assert sha(test28)==hist['source_archive_sha256']
    orig28=read(GSC/'midpoint-seal.json')['origin']
    rows={}
    out={}
    for key,archive,origin,duration in [('nov15',rf,old['first_native_word'],old['seconds']),
        ('nov28',test28,orig28,296.8)]:
        native,bins=extracted(archive,origin,duration)
        out[key+'_local_words']=native
        out[key+'_physical_bin']=bins
        rows[key]=dict(archive=sha(archive),origin=origin,duration=duration,observations=len(native),
                       group_sizes=[int((bins//16==k).sum()) for k in (7,8)])
    np.savez_compressed(HERE/'queries.npz',**out)
    save(HERE/'seal.json',dict(protocol=PIN,extractor=sha(HERE/'seal.py'),queries=sha(HERE/'queries.npz'),
        radio_receipt=sha(radio),source_iq=old['iq'],original_query=sha(HERE.parent/'query.json'),sources=rows))


if __name__=='__main__':
    main()
