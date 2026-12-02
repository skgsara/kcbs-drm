"""Register reference flags and native coverage without reading any scored waveform."""
import csv
import gzip
from hashlib import file_digest, sha256
import json
from pathlib import Path
import struct

import numpy as np

HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[4]
STUDY=ROOT/'work/dec02-spectrum/music-donor-spectrum'
OUTPUT=STUDY/'extended'
NOV=ROOT/'examples/nov27'
RX=ROOT/'work/dec01-iq/nov27-research'
PROTOCOL='f3795dac0bec5fe5325bef27d404099819771808a5d57373e958a38266937c8a'
SEAL='4fbd0911621964331c3f18b2599508ef483d2685ab58590e205d6266b12ee0e9'
CHANNELS=('3205','6140')


def digest(path):
    with path.open('rb') as f:
        return file_digest(f,'sha256').hexdigest()


def check(path,pin):
    if digest(path)!=pin:
        raise ValueError(f'Checksum mismatch: {path}')
    return path


def read(p):
    return json.loads(p.read_bytes())


def dump(p,item):
    p.write_text(json.dumps(item,indent=2,allow_nan=False)+'\n')


def runs(mask):
    idx=np.flatnonzero(mask)
    if not len(idx):
        return []
    return [[int(q[0]),int(q[-1])+1] for q in np.split(idx,np.flatnonzero(np.diff(idx)!=1)+1)]


def geometry():
    check(HERE/'protocol.md',PROTOCOL)
    seal=read(check(STUDY/'forecasts/seal.json',SEAL))
    pin=read(NOV/'replay.json');p=pin['streams']['programme']
    ledger=check(NOV/'frames.csv',pin['frames_csv_sha256'])
    with ledger.open() as f:
        rows=list(csv.DictReader(f))
    coord=np.array([int(r['counter'])*60+int(r['phase'])*20+int(r['cycle'])*4+int(r['position'])-1 for r in rows])
    classes=np.array([r['source'] for r in rows])
    payload=gzip.decompress(check(NOV/'programme.192.gz',p['compressed_sha256']).read_bytes())
    if sha256(payload).hexdigest()!=p['g192_sha256'] or len(coord)!=1500 or not np.all(np.diff(coord)==1):
        raise ValueError('Unexpected historical programme or clock')
    clear=np.zeros((len(coord),33),dtype=np.uint8)
    good=np.zeros(len(coord),bool)
    pos=0
    for n in range(len(coord)):
        sync,bits=struct.unpack_from('<HH',payload,pos);pos+=4
        if (sync,bits)==(0x6b21,264):
            symbols=np.frombuffer(payload,'<u2',264,pos);pos+=528
            if not np.isin(symbols,[127,129]).all():
                raise ValueError('Bad G.192 symbols')
            clear[n]=np.packbits(symbols==129);good[n]=True
        elif (sync,bits)!=(0x6b20,0):
            raise ValueError('Bad G.192 header')
    if pos!=len(payload) or np.any(good!=(classes!='erasure')):
        raise ValueError('Historical loss flags differ')
    outside=(np.arange(1500)<260)|(np.arange(1500)>=860)
    supplied=outside & good
    forward=supplied & np.r_[supplied[1:],False]
    duration=np.zeros(len(coord),int)
    for a,b in runs(supplied):
        duration[a:b]=np.arange(b-a)
    receivers={};contexts={};columns=np.arange(33)%3!=1
    previous=read(NOV/'validation/iq-projection-score.json')
    for ch in CHANNELS:
        row=seal['sources'][ch]
        with np.load(check(STUDY/'forecasts'/row['file'],row['sha256']),allow_pickle=False) as z:
            forecast_coord=z['coordinates']
        source=RX/f'rf-{ch}/transport/direct-slots.npz'
        with np.load(check(source,previous['receivers'][ch]['input']['sha256']),allow_pickle=False) as z:
            mask=z['direct_octet_mask'][:,:,columns].all(axis=2)
            rx=(z['ticks'][:,None]*20+np.arange(20))[mask]
            value=z['direct_octets'][mask][:,columns]
        np.testing.assert_array_equal(rx,forecast_coord)
        at=rx-coord[0]
        if (at<0).any() or (at>=len(coord)).any():
            raise ValueError('Received clock outside historical ledger')
        jointly_supplied=good[at]
        np.testing.assert_array_equal(value[jointly_supplied],clear[at[jointly_supplied]][:,columns])
        received=np.zeros(len(coord),bool);received[at]=True
        context=np.zeros_like(received)
        for a,b in runs(received):
            context[a+64:max(a+64,b-64)]=True
        contexts[ch]=context
        receivers[ch]=dict(received_runs=runs(received),context_runs=runs(context),
                original_good_and_received=int(jointly_supplied.sum()),matched_visible_bits=int(jointly_supplied.sum())*176,
                outside_with_context_and_forward_good=runs(context&forward))
    common=contexts['3205'] & contexts['6140']
    history={str(h):runs(common & forward & (duration>=h)) for h in (0,5,10,25,50)}
    primary=[span for span in history['10'] if span[1]-span[0]>=25]
    return dict(protocol_sha256=PROTOCOL,forecast_seal_sha256=SEAL,native_word_zero=int(coord[0]),
                ledger_original_good=int(good.sum()),outside_original_good=int(supplied.sum()),
                outside_original_good_runs=runs(supplied),outside_forward_good=int(forward.sum()),
                receivers=receivers,common_context_runs=runs(common),primary=primary,
                common_history_runs=history,outside_historical_evidence={c:int(((classes==c)&outside).sum()) for c in np.unique(classes)})


if __name__=='__main__':
    OUTPUT.mkdir(parents=True,exist_ok=True)
    dump(OUTPUT/'geometry.json',geometry())
