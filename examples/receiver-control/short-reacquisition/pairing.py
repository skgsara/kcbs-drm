"""Cross-witness fully received MSC units in independently acquired native traces of one recording."""
from collections import defaultdict
from hashlib import sha256
from itertools import combinations
from pathlib import Path
import struct

import numpy as np

import run
import anchors
from drm_row_alignment import read_msc,valid_packets,witnessed_pairs

PROTOCOL='e2ef174190400cd31b56d4a7cb75c27d16f2bc36d174742253c26f05db4d36f8'


def join(rows):
    # Apply stricter header and data-unit integrity rejection before proposing any matches.
    rows=[[r if anchors.physical(r) is not None else b'' for r in source] for source in rows]
    blocks=[[valid_packets(r) for r in source] for source in rows]
    mapping=[[[] for _ in source] for source in rows]
    links=0
    for a,b in combinations(range(len(rows)),2):
        pairs,stats=witnessed_pairs(rows[a],rows[b])
        idx=dict(pairs)
        for i,j in pairs:
            shared=blocks[a][i].keys()&blocks[b][j].keys()
            if len(shared)<2:
                continue
            if not all(any(idx.get(i+k*side)==j+k*side for k in range(1,7)) for side in (-1,1)):
                continue
            links+=1
            mapping[a][i].append((b,j));mapping[b][j].append((a,i))
    proofs=defaultdict(lambda:defaultdict(list))
    bad=0
    for a,source in enumerate(blocks):
        merged=[]
        for i,row in enumerate(source):
            positions=defaultdict(lambda:defaultdict(set))
            for other,k in [(a,i),*mapping[a][i]]:
                for q,wire in blocks[other][k].items():
                    positions[q][wire].add((other,k))
            conflict=any(len(by_wire)>1 for by_wire in positions.values())
            if not rows[a][i] or conflict:
                merged.append(None)
                bad+=int(conflict)
                continue
            packets={q:next(iter(v)) for q,v in positions.items()}
            phase=packets[0][2]>>4 if 0 in packets else None
            counter=int.from_bytes(packets[3][128:132],'big') if phase==0 and 3 in packets else None
            body=b''.join(packets[q][1:180] for q in range(4)) if len(packets)==4 else None
            if body is not None and not anchors.intact_crc(body):
                merged.append(None)
                bad+=1
                continue
            refs={q:sorted(positions[q][w]) for q,w in packets.items()}
            merged.append((phase,counter,body,refs))
        # Establish counters only under the ordinary phase-zero, intact triple or adjacent-anchor rule.
        locations=defaultdict(set)
        for i,r in enumerate(merged):
            if r is not None and r[1] is not None:
                locations[i].add((r[1],0))
            group=merged[i:i+3]
            if len(group)<3 or any(x is None for x in group) or [x[0] for x in group]!=[0,1,2]:
                continue
            counter=group[0][1]
            if counter is None:
                continue
            complete=all(x[2] is not None for x in group)
            after=merged[i+3] if i+3<len(merged) else None
            bracket=after is not None and after[1]==(counter+1)%2**32
            if complete or bracket:
                for phase in range(3):
                    locations[i+phase].add((counter,phase))
        for i,poss in locations.items():
            if len(poss)!=1 or not merged[i] or merged[i][2] is None:
                continue
            c,p=next(iter(poss))
            proofs[3*c+p][merged[i][2]].append((a,i,merged[i][3]))
    out,witnesses={},{}
    conflicts=0
    for t,bodies in proofs.items():
        if len(bodies)!=1:
            conflicts+=1
            continue
        body,refs=next(iter(bodies.items()))
        if len({a for a,i,r in refs})>=2:
            out[t]=body
            witnesses[t]=refs
    return out,witnesses,dict(traces=len(rows),accepted_strengthened_pairs=links,
                              quarantined_composite_rows=bad,conflicting_coordinate_bodies=conflicts)


def sample():
    rng=np.random.default_rng(134)
    def checksum(data):
        from binascii import crc_hqx
        return (crc_hqx(data,0xffff)^0xffff).to_bytes(2,'big')
    def good(c,p):
        x=bytearray(rng.integers(0,256,714,dtype=np.uint8).tobytes())
        x[1]=(p<<4)|(x[1]&15)
        if not p:x[664:668]=c.to_bytes(4,'big')
        body=bytes(x)+checksum(x)
        packet=[]
        for q,h in enumerate(anchors.HEADERS):
            wire=bytes([h])+body[179*q:179*(q+1)]
            packet.append(wire+checksum(wire))
        return b''.join(packet),body
    rows,bodies=zip(*(good(398+i//3,i%3) for i in range(15)))
    a,b=list(rows),list(rows)
    def missing(row,q):
        return row[:182*q]+bytes(182)+row[182*(q+1):]
    a[7]=missing(a[7],1);b[7]=missing(b[7],3)
    joined,_,_=join([a,b])
    tick=3*(398+7//3)+7%3
    assert joined[tick]==bodies[7]
    # A competing valid ordinal breaks the direct row match.
    alt,_=good(400,1)
    b[7]=b[7][:364]+alt[364:546]+b[7][546:]
    negative,_,_=join([a,b])
    assert tick not in negative
    return dict(complementary_missing_wires_exact=True,contradictory_wire_rejected=True)


def test(trial,name):
    std,freq,sets=anchors.paths(trial,name)
    cache={}
    snaps=[run.checked_snapshot(std/'base/transport',cache),run.checked_snapshot(freq/'combined/transport',cache)]
    result={}
    for label,paths,baseline in [('ordinary',sets[0],snaps[0]),('all',sets[0]+sets[1],snaps[1])]:
        data,proofs,stats=join([read_msc(p) for p in paths])
        outcome=anchors.union(baseline,data)
        extra=sorted(set(data)-set(baseline.units))
        proof_file=run.WORK/'pairing'/trial/(name+'-'+label+'.json')
        proof_file.parent.mkdir(parents=True,exist_ok=True)
        normalized_names=[str(p.relative_to(run.ROOT)).replace('/'+trial+'/','/TRIAL/') for p in paths]
        evidence={str(t):[[a,i,[[q,refs] for q,refs in sorted(r.items())]] for a,i,r in proofs[t]] for t in extra}
        run.save(proof_file,dict(native_mscs=normalized_names,native_sha256=[run.sha(p) for p in paths],
                                 witnesses=evidence,unit_sha256=outcome['additions']))
        result[label]=dict(**stats,**outcome,additional_units=len(extra),witness_ledger_sha256=run.sha(proof_file))
    return result


def main():
    if run.sha(run.HERE/'pairing-protocol.md')!=PROTOCOL:raise ValueError('protocol changed')
    control=sample()
    cases={}
    for n in run.PINS:
        first,repeat=(test(t,n) for t in ('first','repeat'))
        if first!=repeat: raise ValueError('replayed native evidence differs')
        cases[n]=first
        print(n,[(k,v['packets'],v['units'],v['groups'],v['additional_units']) for k,v in first.items()],flush=True)
    run.save(run.WORK/'pairing-result.json',dict(protocol_sha256=PROTOCOL,implementation_sha256=run.sha(Path(__file__)),control=control,
                                                sources=cases,identical_replay=True))


if __name__=='__main__':
    main()
