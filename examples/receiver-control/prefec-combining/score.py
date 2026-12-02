"""Measure only original FEC output with independently checked native packet CRCs."""
import argparse
from collections import Counter, defaultdict
from hashlib import sha256
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import numpy as np
import sys

from experiment import CAPTURES,HERE,ROOT,PIN,digest
sys.path.insert(0,str(ROOT/'scripts'))
from drm_row_alignment import parse_msc, valid_packets, witnessed_pairs
from drm_diversity import data_unit, integrity_barrier
from inspect_drm_signalling import inspect_file
from salvage_msc_packets import salvage


def radio(path):
    raw=path.read_bytes(); rows=parse_msc(raw)
    packets=[valid_packets(r) for r in rows]
    return rows,packets,dict(rows=len(rows),row_sizes=dict(Counter(map(len,rows))),
        valid_observations=sum(map(len,packets)),valid_distinct=len({(i,b) for v in packets for i,b in v.items()}),
        complete_du=sum(data_unit(p) is not None for p in packets),sha256=digest(path))


def native(run, rows):
    tags=[tuple(map(int,r.split())) for r in (run/'service.tsv').read_text().splitlines()]
    assert len(tags)==len(rows)
    for fields,row in zip(tags,rows):
        selected,service,stream,packet,mode,length,npack,bits=fields
        assert (selected,service,stream,packet,mode,length,npack)==(0,0xa00002,0,0,1,179,4),fields
        assert len(row)==bits//8==728
    sig=inspect_file(run/'signalling.bin')
    assert any(r['service_id']=='A00002' and r['service']=='data' for r in sig['fac_services'])
    return dict(row_service_counts={','.join(map(str,k)):v for k,v in Counter(tags).items()},fac=sig['fac_services'],
                sdc=sig['sdc_entity_counts'],metadata=digest(run/'service.tsv'),signalling=digest(run/'signalling.bin'))


def anchor(run):
    lines=[l.split() for l in (run/'anchor.log').read_text().splitlines()]; assert all(l[0] in ('RESET','PAIR','SKIP') for l in lines)
    tuples=[list(map(int,r[1:])) for r in lines if r[0]=='PAIR']; assert len(tuples)>0
    assert len({(x[0],x[1]) for x in tuples})==len(tuples)
    cells=[list(map(int,l.split())) for l in (run/'mix.log').read_text().splitlines()]
    assert len(cells)==len(tuples)
    if run.name=='control-linear': assert all(t[4] for t in tuples)
    if run.name=='mixed': assert sum(c[3] for c in cells)>0
    else: assert not any(c[2] or c[3] for c in cells)
    return dict(epochs=sum(r[0]=='RESET' for r in lines),aligned_symbols=len(tuples),
        primary_linear_identity=sum(t[4] for t in tuples),compared_raw_carriers=sum(t[3] for t in tuples),
        guaranteed_msc=sum(c[1] for c in cells),applied=sum(c[2] for c in cells),changed=sum(c[3] for c in cells),
        skips=sum(r[0]=='SKIP' for r in lines),anchor_log=digest(run/'anchor.log'),mix_log=digest(run/'mix.log'))


def archive_sites(name,source,info):
    # Both previously measured widest frequency profiles and the current
    # full acquisition/fade/window profiles are from this same input file.
    bases=[ROOT/f'work/dec02-spectrum/{name}-wide-replay', ROOT/f'work/dec02-spectrum/broadcast-prosody/current-{name}/radio']
    for p in bases:
        report=json.loads((p/'report.json').read_bytes())
        assert Path(report['source']).name==source.name and report['sample_pairs']==info['source_frames']
        assert digest(Path(report['source']))==info['source']
        for path in sorted(p.rglob('msc.bin')):
            yield path.relative_to(ROOT).as_posix(),path

    more=json.loads((HERE/'anchor/wider-history.json').read_bytes())['sources'][name]
    for rec in more:
        path=ROOT/rec['path']
        assert digest(path)==rec['sha256']
        yield rec['path'],path


def assigned(directory):
    packets={}; units={}
    with np.load(directory/'packets.npz',allow_pickle=False) as z:
        for tick,wire,mask in zip(z['ticks'],z['packets'],z['packet_ok']):
            for q in np.flatnonzero(mask): packets[int(tick),int(q)]=wire[q].tobytes()
    with np.load(directory/'data_units.npz',allow_pickle=False) as z:
        for c,p,du in zip(z['counters'],z['phases'],z['du']): units[3*int(c)+int(p)]=du.tobytes()
    return packets,units


def coordinates(d,name,arm):
    base=ROOT/f'work/dec02-spectrum/broadcast-prosody/current-{name}/radio'
    original=base/'diversity/transport'; oldp,oldd=assigned(original)
    inputs=sorted(base.rglob('msc.bin'))
    with TemporaryDirectory(dir=d) as temp:
        work=Path(temp)
        salvage(inputs,work/'ordinary',transport_only=True,save_packets=True)
        assert assigned(work/'ordinary')==(oldp,oldd)
        salvage(inputs+[d/arm/'msc.bin'],work/'mixed',transport_only=True,save_packets=True)
        newp,newd=assigned(work/'mixed'); proof=json.loads((work/'mixed/provenance.json').read_bytes())
        report=json.loads((work/'mixed/report.json').read_bytes()); old_report=json.loads((original/'report.json').read_bytes())
    assert all(newp[k]==v for k,v in oldp.items()) and all(newd[k]==v for k,v in oldd.items())
    extra=[]
    for t,q in sorted(newp.keys()-oldp.keys()):
        where=proof[f'{t//3},{t%3},{q}']; extra.append(dict(tick=t,ordinal=q,body_sha256=sha256(newp[t,q]).hexdigest(),
                    witnesses=[dict(source=arm if Path(p)==d/arm/'msc.bin' else str(Path(p).relative_to(ROOT)),row=i) for p,i in where]))
    return dict(existing_passes=len(inputs),ordinary_packets=len(oldp),combined_packets=len(newp),ordinary_dus=len(oldd),
                combined_dus=len(newd),conflicting_units_before=old_report['conflicting_data_units'],
                conflicting_units_after=report['conflicting_data_units'],extra_packets=extra,extra_du_ticks=sorted(newd.keys()-oldd.keys()))


def measure(path,name,src,source):
    d=path/name; scans={}; rows,pc,cm=radio(d/'mixed/msc.bin')
    cm['service']=native(d/'mixed',rows); cm['anchors']=anchor(d/'mixed')
    historical={}; base_wires=set(); historical_wires=set(); historical_dus=set(); current={}; evidence=defaultdict(list)
    for arm in ('wiener','linear'):
        site=d/('stock-'+arm)/'msc.bin'; rr,pp,meta=radio(site); ctrl=d/('control-'+arm)
        assert site.read_bytes()==(ctrl/'msc.bin').read_bytes(); meta['control']=anchor(ctrl);meta['native']=native(ctrl,rr)
        scans[arm]=meta; current[arm]=(site,rr,pp)
    assert scans['wiener']['control']['anchor_log']==cm['anchors']['anchor_log']
    seen=set()
    listed=[(k,s) for k,(s,_,_) in current.items()]+list(archive_sites(name,src,source))
    for label,site in listed:
        h=digest(site)
        rr,pp,meta=radio(site)
        if label not in current:
            historical_wires.update((q,b) for row in pp for q,b in row.items())
            historical_dus.update(unit for row in pp if (unit:=data_unit(row)) is not None)
        if h in seen: continue
        seen.add(h)
        if label not in current: historical[label]=meta
        for q in pp: base_wires.update(q.items())
        pairs,stat=witnessed_pairs(rows,rr)
        for i,j in pairs: evidence[i].append((label,j,pp[j]))
    stock_wires={(q,wire) for _,_,pk in current.values() for row in pk for q,wire in row.items()}
    fixed_extra=[]
    mix_locations=defaultdict(list)
    for i,row in enumerate(pc):
        for q,b in row.items(): mix_locations[q,b].append(i)
    for label,(_,rr,pp) in current.items():
        for i,v in enumerate(pp):
            for k,b in v.items():
                if (k,b) not in historical_wires:
                    fixed_extra.append(dict(arm=label,row=i,ordinal=k,wire=b.hex(),sha256=sha256(b).hexdigest(),
                        native_row=rr[i].hex(),native_complete_du=bool(data_unit(v)),also_in_mixed=mix_locations[k,b]))
    stories=[]; novel=set(); two_arm=set(); seven=[]; unique_unanchored=set(); ambiguities=0
    for i,v in enumerate(pc):
        for k,wire in v.items():
            if (k,wire) not in stock_wires:
                two_arm.add((k,wire))
                matches=[]
                for label,j,other in evidence[i]:
                    if k in other and other[k]==wire:
                        matches.append(dict(site=label,row=j,other_siblings=sorted((v.keys()&other.keys())-{k})))
                seven.append(dict(row=i,ordinal=k,wire=wire.hex(),sha256=sha256(wire).hexdigest(),
                                  row_sha256=sha256(rows[i]).hexdigest(),native_complete_du=data_unit(v) is not None,
                                  historical_receipts=matches))
            if (k,wire) in base_wires: continue
            novel.add((k,wire)); matches=evidence[i]; merged=dict(v); conflict=False
            for _,_,other in matches:
                for q,b in other.items():
                    if q in merged and merged[q]!=b: conflict=True
                    merged[q]=b
            if not matches: unique_unanchored.add((k,wire))
            if conflict: ambiguities+=1
            whole=data_unit(merged) if not conflict else None
            natives=data_unit(v)
            stories.append(dict(row=i,ordinal=k,wire=wire.hex(),wire_sha256=sha256(wire).hexdigest(),
                row_sha256=sha256(rows[i]).hexdigest(),native_du=bool(natives),merged_du=bool(whole),
                conflict=conflict,matched=[dict(site=l,row=j,siblings=sorted(v.keys()&p.keys())) for l,j,p in matches],
                supported=bool(matches) and not conflict and not integrity_barrier(rows[i],v) and whole is not None))
    native_units={unit for row in pc if (unit:=data_unit(row)) is not None}
    unknown_dus=[dict(sha256=sha256(unit).hexdigest(),row=i) for i,v in enumerate(pc)
                 if (unit:=data_unit(v)) is not None and unit not in historical_dus]
    return dict(input=source,standalone=scans,historical=historical,combined=cm,
         wider_history=digest(HERE/'anchor/wider-history.json'),historical_distinct_intact_dus=len(historical_dus),
         mixed_distinct_intact_dus=len(native_units),mixed_intact_dus_not_in_history=unknown_dus,
         receiver_coordinates=coordinates(d,name,'mixed'),fixed_wiener_coordinates=coordinates(d,name,'stock-wiener'),historical_union=len(historical_wires),standalone_beyond_history=fixed_extra,fixed_two_new=seven,native_wires_union=len(base_wires),new_vs_two_distinct=len(two_arm),new_vs_all_distinct=len(novel),
         no_sibling_distinct=len(unique_unanchored),conflicts=ambiguities,
         sibling_and_complete_du_distinct=len({r['wire_sha256'] for r in stories if r['supported']}),evidence=stories)


def main(path):
    sources=json.loads((path/'sources.json').read_bytes()); cases={}
    for name,src in CAPTURES.items(): cases[name]=measure(path,name,src,sources[name])
    out=dict(protocol=PIN,experimental_binary=digest(path/'build/dream'),sources=cases,
             code={str(p.relative_to(HERE)):digest(p) for p in HERE.rglob('*') if p.suffix in ('.py','.patch','.inc','.h')})
    (HERE/'results.json').write_text(json.dumps(out,indent=2)+'\n')


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('scratch',type=Path);main(p.parse_args().scratch)
