"""Restart finite Dream at fixed source-clock offsets and verify the CRC-anchored packet union."""
import argparse
from concurrent.futures import ProcessPoolExecutor
from hashlib import file_digest
import json
from pathlib import Path
import sys

import numpy as np
import soundfile as sf

HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[2]
sys.path[:0]=[str(ROOT/'scripts'),str(HERE.parent/'reacquisition')]
from check import checked_snapshot,compare
from receive_drm_iq import assemble,kcbs_identity,native_pass,save_packet_projection
from inspect_drm_signalling import inspect_file
from resample_iq import convert_cs8

BASE=ROOT/'work/dec02-spectrum'
WIDE=ROOT/'work/dec01-iq/nov27-research'
WORK=BASE/'short-reacquisition'
PROTOCOL='9aaefced0a477c2a2fd4bb740724974c46f1652af98fe98e9216e817d83cb88f'
DREAM=ROOT/'work/dream-clear-control/dream'
PINS={
    '170052':'59cc8ec14ca8c7ac3c55e740e07367a04fb31fdd42654f40989b1018a28d77e3',
    '170940':'ebfab80f511044e48966836b70516505c8ecccfce31c49277c9eae92908b3042',
    '3205':'c3a47ab1cbe110e3cb428660273dc3204acad4dd489a1a2d0509b5c49fa7190c',
    '6140':'9f708e4e206605ad934d9dcddeb183b7f0a011f631b7a998674aa74c5662c6ab',
}
RAW={'170052':'nov19-170052','170940':'nov19-duet'}
OFFSETS=(1.25,3.5,6.,18.,30.,42.,54.)


def sha(path):
    with path.open('rb') as f:
        return file_digest(f,'sha256').hexdigest()


def read(path):
    return json.loads(path.read_bytes())


def save(path,obj):
    with path.open('x') as f:
        json.dump(obj,f,indent=2,allow_nan=False)
        f.write('\n')


def schedule(frames,rate):
    if 20*rate<=frames<=72*rate:
        return [offset for offset in OFFSETS if round((offset+12)*rate)<=frames]
    return []


def source(name):
    if name in RAW:
        path=BASE/RAW[name]
        return path/(name+'.cs8'),path/'receiver'
    return WIDE/f'KCBS2_20261127T061722Z_{name}kHz_IQ.wav',WIDE/('rf-'+name)


def row(iq,dest,profile,iterations,start,source_rate,source_length):
    dest.mkdir()
    _,result=native_pass(iq,dest,DREAM,profile,iterations,window_start=start)
    got=dest/'rf'
    ident=got/'signalling.bits'
    msc=got/'msc.bin'
    onair=inspect_file(ident)['fac_services'] if ident.exists() else []
    if result['services']!=onair:
        raise ValueError('service mismatch')
    origin=0 if start is None else round(start*source_rate)
    extent=source_length-origin if start is None else min(round(64*source_rate),source_length-origin)
    return dict(profile=profile,iterations=iterations,start_seconds=start,directory=dest.name,
                original_sample_range=[origin,origin+extent],fac_accepted=kcbs_identity(onair),native_rows=result['native_rows'],
                wire_crc_hits=result['crc_valid_packets'],services=onair,msc_sha256=sha(msc) if msc.is_file() else None,
                signalling_sha256=sha(ident) if ident.is_file() else None)


def confirmed(d):
    p=d/'rf/msc.bin'
    s=d/'rf/signalling.bits'
    signals=inspect_file(s)['fac_services'] if s.exists() else []
    if not kcbs_identity(signals):
        raise ValueError(f'baseline service no longer qualified: {d}')
    return p


def snapshot(paths,out,cache):
    out.mkdir()
    assemble(paths,out)
    t=out/'transport'
    save_packet_projection(t/'packets.npz',t/'direct-slots.npz')
    snap=checked_snapshot(t,cache)
    with np.load(t/'direct-slots.npz',allow_pickle=False) as z:
        direct=z['direct_octet_mask']
        fully=np.sum(direct.sum(axis=2)==22)
    return snap,dict(**snap.coverage,complete_direct_words=int(fully),
                     hashes={p:sha(t/p) for p in ('packets.npz','data_units.npz','groups.npz','direct-slots.npz')},
                     checked_wire_witnesses=snap.wire_checks)


def acquire(job):
    trial,name=job
    dest=WORK/trial/name
    dest.mkdir(parents=True,exist_ok=False)
    original,previous=source(name)
    report=read(previous/'report.json')
    rate,pairs=report['sample_rate_hz'],report['sample_pairs']
    if sha(original)!=PINS[name] or Path(report['source'])!=original or Path(report['dream'])!=DREAM:
        raise ValueError('source or Dream identity differs')
    iq=original
    if name in RAW:
        iq=dest/'centered-48k.wav'
        if convert_cs8(original,iq,rate,48000,0.,0,pairs)!=(pairs*48000+rate-1)//rate:
            raise ValueError('incomplete input conversion')
        old=report['diversity']
        dumped=[confirmed(previous/p['directory']) for p in old['passes']+old['reacquisition_windows']
                if p.get('identity_accepted',True) and p['native_rows']]
    else:
        dumped=[confirmed(previous)]
    nominal=row(iq,dest/'nominal','wiener',1,None,rate,pairs)
    if (nominal['msc_sha256']!=sha(previous/'rf/msc.bin') or
            nominal['signalling_sha256']!=sha(previous/'rf/signalling.bits') or not nominal['fac_accepted']):
        raise ValueError('nominal replay differs')
    full=[]
    if name not in RAW:
        for profile in ('linear-time','linear-time-modmetric'):
            folder=dest/('whole-'+profile)
            r=row(iq,folder,profile,2,None,rate,pairs)
            if not r['fac_accepted']:
                raise ValueError('ordinary three-pass identity did not qualify')
            full.append(r)
            dumped.append(confirmed(folder))
    cache={}
    base,baseline=snapshot(dumped,dest/'base',cache)
    if name in RAW:
        saved=checked_snapshot(previous/'diversity/transport',cache)
        c=compare(saved,base)
        if any(it['added'] for it in c['byte_comparisons'].values()):
            raise ValueError('ordinary receiver coverage did not reproduce')
    print(trial,name,'baseline',baseline['packets'],baseline['units'],baseline['groups'],flush=True)
    windows=[]
    for offset in schedule(pairs,rate):
        for profile,iters in [('wiener',1),('linear-time',2)]:
            folder=dest/f'start-{int(offset*100):05d}-{profile}'
            r=row(iq,folder,profile,iters,offset,rate,pairs)
            if r['fac_accepted'] and r['native_rows']:
                dumped.append(folder/'rf/msc.bin')
            windows.append(r)
    after,combined=snapshot(dumped,dest/'combined',cache)
    check=compare(base,after)
    established=set(base.packets)
    for w in windows:
        p=str(dest/w['directory']/'rf/msc.bin')
        qualified={k for k,origins in after.witnesses.items() if p in origins}
        w['new_packets_in_fixed_schedule_order']=len(qualified-established)
        w['witnessed_assigned_packets']=len(qualified)
        established.update(qualified)
    if established!=set(after.packets):
        raise ValueError('packet sources do not account for gains')
    if PINS[name]!=sha(original):
        raise ValueError('IQ source changed')
    out=dict(source_sha256=PINS[name],source_sample_rate=rate,source_samples=pairs,dream_sha256=sha(DREAM),
             centered_iq_sha256=sha(iq),protocol_sha256=PROTOCOL,implementation_sha256=sha(Path(__file__)),
             native_wiener_control=nominal,additional_full_baseline=full,baseline=baseline,windows=windows,combined=combined,
             comparisons=check)
    save(dest/'result.json',out)
    print(trial,name,'combined',combined['packets'],combined['units'],combined['groups'],combined['complete_direct_words'],flush=True)


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('trial',choices=['first','repeat'])
    p.add_argument('source',nargs='*',choices=tuple(PINS))
    p.add_argument('--workers',type=int,choices=range(1,5),default=3)
    args=p.parse_args()
    if sha(HERE/'protocol.md')!=PROTOCOL or sha(DREAM)!='3f24768b2a3075ad8cd4be6ada18dadaf695f69ffbb90b6fd38a175459471a82':
        raise ValueError('protocol or native Dream changed')
    with ProcessPoolExecutor(max_workers=args.workers) as pool:
        list(pool.map(acquire,[(args.trial,n) for n in (args.source or PINS)]))
