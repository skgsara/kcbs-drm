"""Read literal final-packet tails and count received codec fields using native witnesses."""
from collections import Counter
from contextlib import redirect_stdout
from hashlib import file_digest, sha256
import json
from pathlib import Path
import struct
import sys
from tempfile import TemporaryDirectory

import numpy as np

HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[3]
sys.path[:0]=[str(ROOT/'scripts'),str(HERE.parent),str(ROOT/'examples/receiver-control/reacquisition')]
from assembled_text_control import make_control, SERVICE, TEXT
from check import checked_snapshot, parse_row, has_coordinate_witness
from direct_kcbs_text import TICK_PERIOD, kcbs_identity
from drm_row_alignment import read_msc
from inspect_drm_signalling import inspect_file
from parse_text_records import scan_records
from project_evs_group import projected_octets
from received_evs_packets import read_packet_snapshot
from salvage_msc_packets import salvage

PIN='3a983cb4fa4a7f3ddc71feb4eb27b74874b595ec5969c2c77b9ea3c498dfad15'
FIELD=ROOT/'work/dec02-spectrum/narrow-runtime'


def sha(path):
    with path.open('rb') as f: return file_digest(f,'sha256').hexdigest()


def read(path):
    return json.loads(path.read_bytes())


def sorted_ticks(keys):
    ticks=np.array(sorted(keys),dtype=np.int64)
    large=np.flatnonzero(np.diff(ticks)>TICK_PERIOD//2)
    if len(large):
        ticks=np.roll(ticks,-int(large[0])-1)
    return ticks


def scan(blocks):
    ticks=sorted_ticks(blocks)
    cut=np.flatnonzero(np.diff(ticks)%TICK_PERIOD!=1)+1
    runs=[v for v in np.split(ticks,cut) if len(v)]
    summary={}
    for extended in (False,True):
        out=[]
        for row in runs:
            payload=b''.join(blocks[int(i)] for i in row)
            for record in scan_records(payload,extended=extended):
                i=record.offset//16
                n=record.size//16
                pos=record.offset+2+record.body_length
                out.append(dict(ticks=row[i:i+n].tolist(),text=record.text,crc=payload[pos:pos+2].hex(),header=record.header_hex))
        summary['extended' if extended else 'strict']=out
    return dict(blocks=len(ticks),runs=len(runs),longest=max(map(len,runs),default=0),records=summary)


def literals(directory,signal_sources):
    ticks,units,flags=read_packet_snapshot(directory/'packets.npz')
    ledger=read(directory/'provenance.json')
    assert all(kcbs_identity(s) for s in signal_sources.values())
    rows={}
    all_tails={}
    complete={}
    extra=[]
    witness_checks=0
    for i in np.flatnonzero(flags[:,3]):
        tick=int(ticks[i]); counter,phase=divmod(tick,3)
        expected=units[i,3*179:4*179].tobytes()
        witnesses=ledger[f'{counter},{phase},3']
        assert witnesses
        for name,index in witnesses:
            src=Path(name)
            assert src in signal_sources
            if src not in rows: rows[src]=[parse_row(row) for row in read_msc(src)]
            assert has_coordinate_witness(rows[src],index,counter,phase)
            assert rows[src][index][0][3]==expected
            witness_checks+=1
        all_tails[tick]=expected[161:177]
        assert all_tails[tick]==units[i,698:714].tobytes()
        if flags[i].all(): complete[tick]=all_tails[tick]
        else: extra.append(dict(counter=counter,phase=phase,tick=tick,received_packet_ordinals=np.flatnonzero(flags[i]).tolist(),
                                witnesses=len(witnesses),literal_tail_sha256=sha256(all_tails[tick]).hexdigest()))
    return dict(complete=scan(complete),terminal_packet=scan(all_tails),extra=extra,
                assigned_ticks=len(ticks),partial_without_last_packet=int(np.count_nonzero(~flags[:,3])),
                packet3_witness_checks=witness_checks)


def controls(temp):
    answer={}
    for label in ('authored','wrong_text_crc','packet3_loss'):
        case=temp/label;case.mkdir()
        _,sources=make_control(case,wrong_text_crc=label=='wrong_text_crc')
        src=next(iter(sources))
        if label=='packet3_loss':
            rows=read_msc(src)
            target=bytearray(rows[2]); target[3*182+1]^=1
            rows[2]=bytes(target)
            src=case/'packet3-loss.msc'
            src.write_bytes(b''.join(struct.pack('<I',len(row))+row for row in rows))
        out=case/'partial'
        with (case/'log').open('w') as log, redirect_stdout(log):
            salvage([src],out,transport_only=True,save_packets=True)
        result=literals(out,{src:SERVICE}); records=result['terminal_packet']['records']['strict']
        assert not result['complete']['records']['strict']
        assert [r['text'] for r in records]==([TEXT] if label=='authored' else [])
        if label=='authored': assert records[0]['crc']=='c792' and records[0]['ticks']==[TICK_PERIOD-1,0]
        answer[label]=result
    return answer


def capture(name):
    folder=FIELD/name
    doc=read(folder/'report.json')
    radio=read(folder/'radio/report.json')
    assert not doc['verified_audio_words'] and not doc['verified_audio_files'] and kcbs_identity(radio['services'])
    src=Path(radio['source'])
    assert sha(src)==doc['iq_sha256'] and sha(folder/'radio/report.json')==doc['receiver_report_sha256']
    directory=folder/'radio/diversity/transport'
    provenance=read(directory/'provenance.json')
    paths={Path(p) for witnesses in provenance.values() for p,i in witnesses}
    assert all(p.is_relative_to(folder/'radio') for p in paths)
    services={p:inspect_file(p.with_name('signalling.bits'))['fac_services'] for p in paths}
    result=literals(directory,services)
    cert=read(directory/'assembled-text.json')
    assert cert['packets_sha256']==sha(directory/'packets.npz') and cert['provenance_sha256']==sha(directory/'provenance.json')
    expected=[dict(ticks=r['ticks'],text=r['text'],crc=r['text_crc'],header=r['header_hex']) for r in cert['records']]
    assert result['complete']['records']['strict']==expected and result['complete']['blocks']==cert['blocks_checked']
    snap=checked_snapshot(directory,{})
    ticks,units,flags=read_packet_snapshot(directory/'packets.npz')
    words,received,direct=projected_octets(units,flags)
    with np.load(directory/'direct-slots.npz',allow_pickle=False) as z:
        for key,value in (('ticks',ticks),('packet_ok',flags),('direct_octets',words),('direct_octet_mask',direct),('received_octet_mask',received)):
            np.testing.assert_array_equal(z[key],value)
    mode=words[:,:,0]&0xfc
    rows={}
    for role in range(4):
        sel=np.broadcast_to(np.arange(20)%4==role,direct.shape[:2])
        full=sel & (direct.sum(axis=2)==22)
        tagged=full & np.isin(mode,[0x50,0x58])
        rows[str(role)]=dict(full_direct_22octet_words=int(full.sum()),
                              complete_33octet_words=int((sel&direct.all(axis=2)).sum()),
                              issue4_supported_mode_family_on_full_direct=int(tagged.sum()),
                              all_three_early_octets_direct=int((tagged&direct[:,:,[1,4,7]].all(axis=2)).sum()),
                              any_of_three_direct=int((tagged&direct[:,:,[1,4,7]].any(axis=2)).sum()))
    return dict(input_sha256=doc['iq_sha256'],source=src.name,service=radio['services'],paths=len(paths),
                packet_witnesses=snap.wire_checks,packets=len(snap.packets),complete_units=len(snap.units),complete_groups=len(snap.groups),
                total_usable_22octet_words=int((direct.sum(axis=2)==22).sum()), direct_octet_indices=np.flatnonzero(direct.any(axis=(0,1))).tolist(),
                literals=result,roles=rows,verified_codec_words=doc['verified_audio_words'],native_audio=radio['audio'],
                certificate=sha(directory/'assembled-text.json'),packet_snapshot=sha(directory/'packets.npz'),
                native_ledger=sha(directory/'provenance.json'),projection=sha(directory/'direct-slots.npz'))


def main():
    assert sha(HERE/'protocol.md')==PIN
    with TemporaryDirectory() as t: cases=controls(Path(t))
    data={k:capture(k) for k in ('member','original-3205','original-6140')}
    res=dict(protocol=PIN,code=sha(Path(__file__)),controls=cases,inputs=data)
    (HERE/'results.json').write_text(json.dumps(res,ensure_ascii=False,indent=2,allow_nan=False)+'\n')


if __name__=='__main__': main()
