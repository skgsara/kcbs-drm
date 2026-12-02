"""Locate already witnessed native gains on the fixed early/held survey clock."""
from collections import Counter, defaultdict
from hashlib import file_digest
from pathlib import Path
import json
import sys

import numpy as np

HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[4]
sys.path[:0]=[str(ROOT/"examples/receiver-control/reacquisition"),str(ROOT/"scripts")]
from check import checked_snapshot
from project_evs_group import WORD_OFFSETS, DIRECT_COLUMNS


def sha(path):
    with path.open("rb") as stream:return file_digest(stream,"sha256").hexdigest()


def word_geometry(packets):
    by_tick=defaultdict(set)
    for tick,ordinal in packets:
        by_tick[tick].add(ordinal)
    need=[set(r[DIRECT_COLUMNS]//179) for r in WORD_OFFSETS]
    words={t*20+i for t,qs in by_tick.items() for i,req in enumerate(need) if req<=qs}
    units={t for t,qs in by_tick.items() if len(qs)==4}
    groups={t//3 for t in units if t%3==0 and t+1 in units and t+2 in units}
    return units,groups,words


def main():
    native_file=HERE.parent/"guard-harmonics/pilot-native.json"
    timing_file=ROOT/"work/dec02-spectrum/fade-recovery/targeted/selection.json"
    orig=ROOT/"work/dec02-spectrum/narrow-runtime/original-6140/radio/diversity/transport"
    strong=ROOT/"work/dec02-spectrum/fade-recovery/targeted/6140/all/transport"
    native=json.loads(native_file.read_bytes())
    timing=json.loads(timing_file.read_bytes())["sources"]["6140"]
    assert timing["source_sha"]==native["source"] and timing["centered_sha"]==native["centered"]
    cache={}
    low=checked_snapshot(orig,cache)
    high=checked_snapshot(strong,cache)
    assert all(high.packets[k]==p for k,p in low.packets.items())
    assert set(low.units)<=set(high.units) and all(high.units[k]==u for k,u in low.units.items())
    assert set(low.groups)<=set(high.groups) and all(high.groups[k]==u for k,u in low.groups.items())
    origin=timing["native_origin"]
    lower,upper=timing["origin_source_seconds_bounds"]
    windows=[("early",0.,144.),("held_late",144.,304.),("tail",304.,316.534422)]
    def split(spans,relative_error=0.):
        counts=Counter()
        for w,n in spans:
            a=lower+(w-origin)*.02*(1-relative_error)
            b=upper+(w+n-origin)*.02*(1+relative_error)
            hit=next((k for k,start,end in windows if a>=start and b<=end),"boundary_unresolved")
            counts[hit]+=1
        return {k:counts[k] for k in [*(n for n,_,_ in windows),"boundary_unresolved"]}
    def spans(packets,units,groups,words,relative_error=0.):
        return dict(packets=split(((20*t,20) for t,q in packets),relative_error),units=split(((20*t,20) for t in units),relative_error),
                    groups=split(((60*c,60) for c in groups),relative_error),words=split(((w,1) for w in words),relative_error))
    branches={}
    for name in ("measured","opposite"):
        arm=native["arms"][name]
        packets={tuple(v) for rows in arm["new_packets_by_profile"].values() for v in rows}
        units=set(arm["new_units"]);groups=set(arm["combined"]["retention"]["added_group_counters"])
        words=set(arm["direct"]["extra_words"])
        ledgers={}
        for label,earlier in (("nominal",low),("stronger_targeted",high)):
            old=set(earlier.packets)
            du,gr,w=word_geometry(old)
            assert du==set(earlier.units) and gr==set(earlier.groups)
            full_d,full_g,full_w=word_geometry(old|packets)
            newset=packets-old
            newdu=full_d-du; newgr=full_g-gr; neww=full_w-w
            # Distinguish packets jointly completing a unit without its own published DU CRC observation.
            cross=newdu-units
            cross_groups=newgr-groups
            ledgers[label]=dict(base=dict(packets=len(old),units=len(du),groups=len(gr),words=len(w)),
                 total=dict(packets=len(old|packets),units=len(full_d),groups=len(full_g),words=len(full_w)),
                 additions=dict(packets=len(newset),units=len(newdu),groups=len(newgr),words=len(neww)),
                 newly_joined_units_without_preexisting_complete_crc_receipt=sorted(cross),
                 newly_joined_groups_missing_native_combined_receipt=sorted(cross_groups),
                 all_verified_gains_timing=spans(newset,newdu-cross,newgr-cross_groups,neww),
                 sensitivity_2000ppm=spans(newset,newdu-cross,newgr-cross_groups,neww,.002))
            assert not cross and not cross_groups
            if label=="nominal":
                assert newdu==units and newgr==groups and neww==words
        branches[name]=ledgers
    data=dict(code=sha(Path(__file__)),pilot_native=sha(native_file),source_time_receipt=sha(timing_file),
        iq_sha256=native["source"],word_origin=origin,origin_source_seconds_bounds=[lower,upper],
        timing_intervals=windows,baseline_packets_sha256=sha(orig/"packets.npz"),stronger_packets_sha256=sha(strong/"packets.npz"),
        baseline_wire_witnesses=low.wire_checks,stronger_wire_witnesses=high.wire_checks,arms=branches)
    (HERE/"timing.json").write_text(json.dumps(data,indent=2,allow_nan=False)+"\n")


if __name__=="__main__":main()
