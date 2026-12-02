"""Independently audit long-capture word coverage, core counts, and both signed PCM timelines."""
from collections import Counter
from hashlib import file_digest
import json
from pathlib import Path
import sys

import numpy as np
import soundfile as sf

HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[2]
sys.path[:0]=[str(HERE.parent/'reacquisition'),str(ROOT/'examples/dec01/direct-acoustics/korean-readback/mode-survey')]
from check import checked_snapshot, projected_octets, read_packet_snapshot
from survey import decode_header,stock_signalling_table

FIELD=ROOT/'work/dec02-spectrum'
SOURCES={'nov27':('long-broadcast','c2c23a6768d836a71a25086ea0a6e4155a3657fab132e4ace0d132e3aa93560e',21400576,12000),
         'nov28':('nov28-3205-long','bda3f500aaab2032de0e93c493e87650767be1504b29085679cf7082e4b5b952',60341413,44100)}


def digest(p):
    with p.open('rb') as f:
        return file_digest(f,'sha256').hexdigest()


def read(path):
    return json.loads(path.read_bytes())


def composition(directory,projection,table,cache):
    native=checked_snapshot(directory,cache)
    with np.load(projection,allow_pickle=False) as z:
        ticks=z['ticks']; words=z['direct_octets']; mask=z['direct_octet_mask']
    native_ticks, bodies, flags = read_packet_snapshot(directory/'packets.npz')
    reconstructed, _, direct = projected_octets(bodies, flags)
    for saved, expected in ((ticks, native_ticks), (words, reconstructed), (mask, direct)):
        np.testing.assert_array_equal(saved, expected)
    classification=Counter()
    bands=Counter()
    for counter in native.groups:
        t=int(counter)*3+np.arange(3)
        rows=np.searchsorted(ticks,t)
        if np.any(rows>=len(ticks)) or not np.array_equal(ticks[rows],t) or not mask[rows,:,0].all():
            raise ValueError('complete group has missing mode header')
        parsed=[decode_header(int(value),table) for value in words[rows,:,0].ravel()]
        bands.update(r[0] for r in parsed)
        kinds={r[1] for r in parsed}
        if kinds=={'TCX20'}:
            key='all_tcx20'
        elif kinds=={'HQ'}:
            key='all_hq'
        elif kinds=={'TCX20','HQ'}:
            key='mixed_tcx20_hq'
        elif kinds<={'TCX20','HQ','ACELP'} and 'ACELP' in kinds:
            key='contains_acelp'
        else:
            key='has_other_or_unknown_core'
        classification[key]+=1
    classes=('all_tcx20','all_hq','mixed_tcx20_hq','contains_acelp','has_other_or_unknown_core')
    full=(mask.sum(axis=-1)==22)
    coords=(ticks[:,None]*20+np.arange(20))[full]
    return dict(complete_groups=len(native.groups),accepted_units=len(native.units),assigned_packets=len(native.packets),
                checked_native_wires=native.wire_checks,classes={k:classification[k] for k in classes},
                transform_only=sum(classification[k] for k in classes[:3]),complete_group_bandwidth=dict(bands),
                projection_sha256=digest(projection),confirmed_direct_octets=int(mask.sum()),
                fully_observed_words=len(coords)),coords


def audit(key,spec,table):
    folder,pin,pairs,rate=spec
    out=FIELD/folder/'receiver'
    iq=FIELD/folder/'3205.wav'
    report=read(out/'report.json')
    if (digest(iq)!=pin or sf.info(iq).frames!=pairs or sf.info(iq).samplerate!=rate or report['consumed_sample_pairs']!=pairs
            or report['sample_pairs']!=pairs or report['sample_rate_hz']!=rate or Path(report['source']).resolve()!=iq):
        raise ValueError('complete original IQ, sample rate or hash mismatch')
    passes={}
    cache={}
    selection=report.get('diversity',{})
    if selection.get('status')!='combined':
        raise ValueError('expanded assembly did not independently identify the service')
    for name,assembly,path in [('primary',report,out/'transport'),('combined',selection,out/selection['transport_directory'])]:
        result,coords=composition(path,out/assembly['direct_slots']['file'],table,cache)
        if result['complete_groups']!=assembly['unique_complete_counters'] or result['accepted_units']!=assembly['crc_valid_assigned_units']:
            raise ValueError('different verified transport count')
        passes[name]=result
    if not len(coords) or (int(coords[-1])-int(coords[0])+1)/50 > pairs/rate:
        raise ValueError('received native time span exceeds the input capture duration')
    delivered={}
    for arm in ('estimated_speech','estimated_music'):
        report_path=out/report[arm]['report_file']; forecast=read(report_path)
        if forecast['projection_sha256']!=passes['combined']['projection_sha256'] or forecast['received_slots']!=len(coords):
            raise ValueError('playback did not use the verified expanded reception')
        witness=[]
        files=[]
        for file in forecast['files']:
            wave=report_path.parent/file['file']
            active=np.zeros(file['timeline_slots'],bool)
            for a,n in file['received_ranges']:
                active[a:a+n]=True
            with sf.SoundFile(wave) as src:
                if len(src)!=len(active)*640 or src.subtype!='PCM_16' or src.samplerate!=32000 or src.channels!=1:
                    raise ValueError('different PCM grid or word clock')
                gaps=np.flatnonzero(~active)
                for group in np.split(gaps,np.flatnonzero(np.diff(gaps)!=1)+1):
                    if len(group):
                        src.seek(int(group[0])*640)
                        if np.any(src.read(len(group)*640,dtype='int16')):
                            raise ValueError('unexpected nonzero sample in reception gap')
            first=file['first_native_tick']*20+file['first_slot']
            witness.extend(first+np.flatnonzero(active))
            if digest(wave)!=file['sha256'] or file['silence_samples']!=int((~active).sum())*640:
                raise ValueError('incorrect playback receipt')
            files.append(dict(name=file['file'],timeline_seconds=len(active)/50,sha256=file['sha256']))
        np.testing.assert_array_equal(coords,witness)
        delivered[arm]=dict(estimated_seconds=forecast['estimated_samples']/32000,gap_seconds=forecast['silence_samples']/32000,files=files)
    return dict(source_sha256=pin,raw_pairs=pairs,source_rate=rate,source_seconds=pairs/rate,services=report['services'],
                verified_words=report['audio']['supplied_words'],coverage=passes,outputs=delivered)


if __name__=='__main__':
    import argparse
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--out',type=Path,required=True)
    args=parser.parse_args()
    table=stock_signalling_table()
    result={k:audit(k,v,table) for k,v in SOURCES.items()}
    content=json.dumps(result,indent=2,allow_nan=False)+'\n'
    with args.out.open('x') as f:
        f.write(content)
