"""Locate complete native CRC-valid units between two consecutive counter-bearing phase-zero anchors."""
from binascii import crc_hqx
from collections import defaultdict
from hashlib import sha256
from pathlib import Path
import sys

import numpy as np

import run
from drm_row_alignment import read_msc

PROTO='fda340efb2ce5690f57bbb851848fd46904bd87f29c7ea035019bf3fabcb4840'
HEADERS=(0x80,0x01,0x02,0x43)


def intact_crc(data):
    return (crc_hqx(data[:-2],0xffff)^0xffff)==int.from_bytes(data[-2:],'big')


def physical(row):
    if len(row)!=728:
        return None
    wires=[row[i:i+182] for i in range(0,728,182)]
    good=[intact_crc(w) for w in wires]
    if any(w[0]!=q for q,w,ok in zip(HEADERS,wires,good,strict=True) if ok):
        return None
    body=b''.join(w[1:180] for w in wires)
    if all(good) and not intact_crc(body):
        return None
    phase=body[1]>>4 if good[0] else None
    counter=int.from_bytes(body[664:668],'big') if phase==0 and good[3] else None
    return phase,counter,body if all(good) else None


def witnessed(path):
    rows=[physical(row) for row in read_msc(path)]
    for start in range(len(rows)-3):
        group=rows[start:start+4]
        if any(r is None for r in group):
            continue
        a,b,c,d=group
        if a[1] is None or d[1]!=(a[1]+1)%2**32 or b[0] not in (1,None) or c[0] not in (2,None):
            continue
        for phase,row in ((1,b),(2,c)):
            if row[0]==phase and row[2] is not None:
                yield a[1],phase,row[2],(start,start+phase,start+3)


def paths(trial,name):
    standard=run.WORK/trial/name
    freq=run.WORK/'frequency'/trial/name
    src,old=run.source(name)
    prior=run.read(old/'report.json')
    if name in run.RAW:
        diversity=prior['diversity']
        base=[old/p['directory'] for p in diversity['passes']+diversity['reacquisition_windows'] if p.get('identity_accepted',True) and p['native_rows']]
    else:
        base=[old,standard/'whole-linear-time',standard/'whole-linear-time-modmetric']
    windows=[standard/r['directory'] for r in run.read(standard/'result.json')['windows'] if r['fac_accepted'] and r['native_rows']]
    extra=[freq/r['directory'] for r in run.read(freq/'result.json')['profiles'] if r['fac_accepted'] and r['native_rows']]
    return standard,freq,([run.confirmed(p) for p in base],[run.confirmed(p) for p in windows+extra])


def union(snapshot,bodies):
    packets=dict(snapshot.packets)
    units=dict(snapshot.units)
    for tick,body in bodies.items():
        if tick in units and units[tick]!=body:
            raise ValueError('disagreeing old unit')
        for ordinal in range(4):
            key=tick,ordinal
            payload=body[179*ordinal:179*(ordinal+1)]
            if packets.setdefault(key,payload)!=payload:
                raise ValueError('disagreeing old wire')
        units[tick]=body
    groups={tick//3 for tick in units if tick%3==0 and tick+1 in units and tick+2 in units}
    if not set(snapshot.groups).issubset(groups):
        raise ValueError('old group lost')
    tickset=sorted({t for t,_ in packets})
    counts=np.array([[((t,q) in packets) for q in range(4)] for t in tickset])
    from project_evs_group import projected_octets
    _,_,mask=projected_octets(np.zeros((len(tickset),4*179),np.uint8),counts)
    return dict(packets=len(packets),units=len(units),groups=len(groups),complete_direct_words=int((mask.sum(axis=-1)==22).sum()),
                new_groups=sorted(groups-set(snapshot.groups)),additions={str(t):sha256(bodies[t]).hexdigest() for t in sorted(set(bodies)-snapshot.units.keys())})


def examine(trial,name):
    standard,freq,stages=paths(trial,name)
    sender,_=run.source(name)
    if run.sha(sender)!=run.PINS[name]:
        raise ValueError('IQ identity differs')
    base=run.checked_snapshot(standard/'base/transport',{})
    final=run.checked_snapshot(freq/'combined/transport',{})
    bodies={}
    available=defaultdict(list)
    out={}
    for key,group,snapshot in zip(('ordinary','all'),stages,(base,final),strict=True):
        for p in group:
            label=str(p.relative_to(run.ROOT)).replace(f'/short-reacquisition/{trial}/','/short-reacquisition/TRIAL/').replace(
                        f'/short-reacquisition/frequency/{trial}/','/short-reacquisition/frequency/TRIAL/')
            for counter,phase,body,indices in witnessed(p):
                tick=3*counter+phase
                if bodies.setdefault(tick,body)!=body:
                    raise ValueError('conflicting counter-bracket witnesses')
                available[tick].append([label,*indices])
        observed=union(snapshot,bodies)
        observed['new_unit_witnesses']={t:available[int(t)].copy() for t in observed['additions']}
        out[key]=observed
    return out


def main():
    if run.sha(run.HERE/'anchor-protocol.md')!=PROTO:
        raise ValueError('different protocol')
    cases={}
    for n in run.PINS:
        first,again=(examine(t,n) for t in ('first','repeat'))
        if first!=again:
            raise ValueError('independent acquisitions differ')
        cases[n]=first
        print(n,[(k,x['packets'],x['units'],x['groups'],len(x['additions'])) for k,x in first.items()],flush=True)
    run.save(run.WORK/'anchor-result.json',dict(protocol_sha256=PROTO,implementation_sha256=run.sha(Path(__file__)),sources=cases,identical_replay=True))


if __name__=='__main__':
    main()
