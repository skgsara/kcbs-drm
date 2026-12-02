"""Verify both native transport layers, listening clocks and signed excerpts after an original-IQ CLI run."""
import argparse
from hashlib import file_digest, sha256
import json
from pathlib import Path
import sys

import numpy as np
import soundfile as sf

HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[4]
sys.path[:0]=[str(ROOT/'scripts'),str(ROOT/'examples/receiver-control/reacquisition')]
from check import checked_snapshot
from direct_kcbs_text import kcbs_identity, scan_assembled_text
from inspect_drm_signalling import inspect_file
from project_evs_group import projected_octets
from received_evs_packets import read_packet_snapshot

REG='7788dba3707b00d4bb4f6c151857be26948c021c652a864d27fdc33c3621ab0d'
SOURCE=ROOT/'work/dec02-spectrum'
PRIOR=SOURCE/'narrow-runtime'
SCRATCH=SOURCE/'original-bundled-stable-audit'
ROLES=('speech','music')
PROFILES=dict(speech='pitch_synchronous_bundled_speech',music='119_source_spectrum_with_locally_anchored_bass_and_10ms_correction')


def digest(path):
    with path.open('rb') as f:
        return file_digest(f,'sha256').hexdigest()


def canonical(value):
    return sha256(json.dumps(value,sort_keys=True,ensure_ascii=False,separators=(',',':')).encode()).hexdigest()


def read(path):
    return json.loads(path.read_bytes())


def save(path,value):
    path.write_text(json.dumps(value,ensure_ascii=False,indent=2,allow_nan=False)+'\n')


def ledger(folder, directory):
    raw=read(directory/'provenance.json')
    files={Path(path) for rows in raw.values() for path,index in rows}
    local={}
    services={}
    for p in sorted(files):
        assert p.is_relative_to(folder/'radio') and p.name=='msc.bin'
        rel=str(p.relative_to(folder))
        signals=p.with_name('signalling.bits')
        services[p]=inspect_file(signals)['fac_services']
        assert kcbs_identity(services[p])
        local[rel]=dict(msc=digest(p),signalling=digest(signals))
    normalized={k: sorted((str(Path(p).relative_to(folder)),i) for p,i in rows) for k,rows in raw.items()}
    cert=read(directory/'assembled-text.json')
    assert cert==scan_assembled_text(directory,services)
    assert cert['provenance_sha256']==digest(directory/'provenance.json')
    assert cert['packets_sha256']==digest(directory/'packets.npz')
    stable=dict(ledger=canonical(normalized),wire_files=local,text=canonical({k:v for k,v in cert.items() if k!='provenance_sha256'}))
    return stable,dict(provenance=cert['provenance_sha256'],text_certificate=digest(directory/'assembled-text.json'),
                       checked_units=cert['blocks_checked'],literal_messages=len(cert['records']))


def transport(old,new,sub):
    both=[]
    entries=[]
    for destination in (old,new):
        directory=destination/'radio'/sub
        snapshot=checked_snapshot(directory,{})
        origin,issued=ledger(destination,directory)
        t,u,flags=read_packet_snapshot(directory/'packets.npz')
        values,received,direct=projected_octets(u,flags)
        with np.load(directory/'direct-slots.npz',allow_pickle=False) as z:
            for key,arr in (('ticks',t),('packet_ok',flags),('direct_octets',values),('received_octet_mask',received),('direct_octet_mask',direct)):
                np.testing.assert_array_equal(z[key],arr)
        row,slot=np.nonzero(direct.sum(axis=2)==22)
        coordinates=t[row]*20+slot
        stats=dict(**snapshot.coverage, wire_witnesses=snapshot.wire_checks, fully_observed_22octet_words=len(coordinates),
                   sha256={f:digest(directory/f) for f in ('packets.npz','data_units.npz','groups.npz','direct-slots.npz')})
        both.append((snapshot,coordinates,origin,stats))
        entries.append(issued)
    a,b=both
    assert a[0].packets==b[0].packets and a[0].units==b[0].units and a[0].groups==b[0].groups
    np.testing.assert_array_equal(a[1],b[1])
    assert a[2]==b[2] and a[3]==b[3]
    return dict(**b[3],relative_witnesses_sha256=b[2]['ledger'],normalized_text_sha256=b[2]['text'],
                wire_files=b[2]['wire_files'], previous=entries[0], fresh=entries[1]), b[1]


def waveform(folder,old,role,coords,excerpt):
    meta=read(folder/'report.json')[role]
    base=read(old/'report.json')[role]
    item,=meta['files']
    previous,=base['files']
    assert meta['profile']==PROFILES[role] and item['received_ranges']==previous['received_ranges']
    assert meta['projection_sha256']==base['projection_sha256']==digest(folder/'radio/diversity/transport/direct-slots.npz')
    start=20*item['first_native_tick']+item['first_slot']
    assert start==20*previous['first_native_tick']+previous['first_slot']
    src=folder/item['file']
    assert item['sha256']==digest(src)
    wave,fs=sf.read(src,dtype='int16')
    assert fs==32000 and wave.ndim==1
    words=wave.reshape(-1,640)
    mask=np.zeros(len(words),bool)
    for offset,count in item['received_ranges']:
        assert not mask[offset:offset+count].any()
        mask[offset:offset+count]=True
    np.testing.assert_array_equal(np.flatnonzero(mask)+start,coords)
    assert not words[~mask].any() and item['silence_samples']==640*int((~mask).sum())
    peak=int(np.max(np.abs(wave.astype(np.int32))))
    rails=int(np.sum((wave==-32768)|(wave==32767)))
    assert peak<32767 and rails==0
    record=dict(profile=meta['profile'],sha256=digest(src),previous_sha256=previous['sha256'],samples=len(wave),
                first_native_word=start,ranges=len(item['received_ranges']),range_sha256=canonical(item['received_ranges']),
                received_words=int(mask.sum()),absent_words=int((~mask).sum()),missing_word_samples=int(words[~mask].size),
                nonzero_gap_samples=int(np.count_nonzero(words[~mask])),peak=peak,rails=rails)
    if role=='speech':
        assert item['maximum_signed_magnitude']==peak and 0<item['gain']<=1 and not meta['saturated_samples']
        base_speech=read(folder/'radio/estimated-speech/report.json')['files'][0]
        assert item['bundled_sha256']==base_speech['sha256']
        record.update(whole_file_gain=item['gain'],harmonic_words=item['harmonic_words'],
                      bundled_input_sha256=item['bundled_sha256'],bundled_input_rails=item['bundled_saturated_samples'])
    else:
        assert meta['bass_phase_policy']=='broadband_anchored_quadrature_120ms' and not meta['pcm_rail_samples']
        record['bass_phase_policy']=meta['bass_phase_policy']
    if role==excerpt['role']:
        first=excerpt['first_native_word']
        duration=excerpt['supported_words']
        lo=first-start
        assert mask[lo:lo+duration].all() and lo/50==excerpt['seconds_into_listening_file']
        samples=words[lo:lo+duration].ravel()
        dest=HERE/excerpt['flac']
        sf.write(dest,samples,fs,subtype='PCM_16')
        recovered,rate=sf.read(dest,dtype='int16')
        assert rate==fs
        np.testing.assert_array_equal(recovered,samples)
        record['excerpt']=dict(name=dest.name,first_native_word=first,offset_seconds=lo/50,seconds=duration/50,words=duration,
                               samples=len(samples),pcm_sha256=sha256(samples.astype('<i2',copy=False).tobytes()).hexdigest(),
                               flac_sha256=digest(dest),nonzero_samples=int(np.count_nonzero(samples)))
    return record


def audit(name,path):
    assert digest(HERE/'protocol.md')==REG
    excerpt=read(HERE.parent/'excerpts.json')[name]
    old=PRIOR/('original-'+name)
    doc=read(path/'report.json')
    previous=read(old/'report.json')
    for key in ('receiver_status','services','sample_rate_hz','consumed_sample_pairs','iq_sha256','verified_audio_words','verified_audio_files'):
        assert doc[key]==previous[key]
    assert doc['verified_audio_words']==0 and not doc['verified_audio_files']
    rx=read(path/'radio/report.json')
    reference=read(old/'radio/report.json')
    assert doc['receiver_report_sha256']==digest(path/'radio/report.json')
    iq=Path(rx['source'])
    assert iq.name==excerpt['source_iq_name'] and digest(iq)==doc['iq_sha256']==excerpt['source_iq_sha256']
    assert rx['diversity']['fade_recovery']['narrow_lines']==reference['diversity']['fade_recovery']['narrow_lines']
    for entry,old_entry in ((rx,reference),(rx['diversity'],reference['diversity'])):
        for key in ('crc_valid_assigned_units','unique_complete_counters','coverage','direct_slots','assembled_text'):
            assert entry[key]==old_entry[key]
    transports={}
    for sub in ('transport','diversity/transport'):
        transports[sub],coords=transport(old,path,sub)
    audio={r:waveform(path,old,r,coords,excerpt) for r in ROLES}
    assert audio['speech']['range_sha256']==audio['music']['range_sha256']
    report=dict(protocol=REG,iq=doc['iq_sha256'],source=iq.name,consumed_sample_pairs=doc['consumed_sample_pairs'],
                sample_rate_hz=doc['sample_rate_hz'],coverage_seconds=len(coords)/50,complete_codec_words=0,
                narrow_lines=rx['diversity']['fade_recovery']['narrow_lines'],audio=audio,transports=transports,
                receiver_report=doc['receiver_report_sha256'],delivery_report=digest(path/'report.json'),
                prior_delivery_report=digest(old/'report.json'),dream=digest(Path(rx['dream'])), verifier=digest(Path(__file__)),
                runtime_manifest=digest(HERE.parents[1]/'runtime-files.json'),graph_guard=digest(HERE/'no_graph/sitecustomize.py'))
    save(HERE/f'{name}.json',report)


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('name',choices=('3205','6140'))
    p.add_argument('delivery',type=Path)
    a=p.parse_args()
    audit(a.name,a.delivery.resolve(strict=True))
