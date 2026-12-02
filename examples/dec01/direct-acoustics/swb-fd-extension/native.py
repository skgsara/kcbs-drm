"""Compare a fresh standard Nov19 IQ replay to promotion-free native snapshots."""
import csv
import json
import numpy as np
from observe import WORK, HERE, ROOT, digest
from measure import fields, LUT_FILE, BWE_CLASS
from evs_direct_hq_harmonic import hq_harmonic_suffix

NEW = WORK/"receiver-nov19"
OLD = ROOT/"work/dec02-spectrum/receiver/nov19-transition"
COLS = ("counter","phase","cycle","position")
BANDS = ("fd_bwe_level_6150_6550_hz","fd_bwe_level_7150_7550_hz","fd_bwe_level_8150_8550_hz")


def rows(path):
    with path.open(newline="") as f:
        parser=csv.DictReader(f)
        columns=parser.fieldnames
        rows={}
        for r in parser:
            key=tuple(int(r[c]) for c in COLS)
            if key in rows: raise ValueError("repeated coordinate")
            rows[key]=r
    return columns,rows


def main():
    raw=ROOT/"work/dec01-iq/nov19-level/original.cs8"
    assert digest(raw)=="0764eb4f22d318efdda8572efe78269796f6ae8bd6257b63738537c95617486f"
    report=json.loads((NEW/"report.json").read_bytes())
    assert report["sample_pairs"]==298538240 and report["consumed_sample_pairs"]==298538240
    assert {s["service_id"] for s in report["services"]}=={"A00002"}
    unchanged={}
    for key in ("rf/signalling.bits","rf/msc.bin","transport/packets.npz","transport/data_units.npz",
                "transport/groups.npz","transport/direct-slots.npz"):
        if digest(NEW/key)!=digest(OLD/key): raise ValueError("baseline mismatch "+key)
        unchanged[key]=digest(NEW/key)
    destination=report["direct_acoustics"]["file"]
    old_columns,old=rows(OLD/destination)
    new_columns,current=rows(NEW/destination)
    if old_columns!=new_columns[:len(old_columns)]: raise ValueError("old column order changed")
    for coord,val in old.items():
        if coord not in current or val!={k:current[coord][k] for k in old_columns}:
            raise ValueError(f"old observation changed at {coord}")
    with np.load(NEW/"transport/direct-slots.npz",allow_pickle=False) as z:
        ticks,ww,mm=(z[k] for k in ("ticks","direct_octets","direct_octet_mask"))
    with np.load(LUT_FILE,allow_pickle=False) as z:
        lut=z["q1"]
    direct=fields(ww,mm,lut)
    ns=nt=nh=0
    for row,tick in enumerate(ticks):
        for slot in range(20):
            coord=(*divmod(int(tick),3),slot//4,slot%4+1)
            cls=int(direct["bwe_class"][row,slot])
            target=current.get(coord,{})
            if cls>=0:
                assert target["fd_bwe_class"]==BWE_CLASS[cls]
                for name,level in zip(BANDS,direct["spectral_levels_q1"][row,slot]):
                    if level>=0:
                        assert float(target[name])==level*0.5
                        ns+=1
                    else:
                        assert not target[name]
                for j,i in enumerate(direct["time_indices"][row,slot]):
                    if i>=0:
                        assert float(target[f"fd_bwe_transient_gain_sf{j}"])==2**int(i)
                        nt+=1
                    else:
                        assert not target[f"fd_bwe_transient_gain_sf{j}"]
            else: assert not target.get("fd_bwe_class")
            suffix=hq_harmonic_suffix(ww[row,slot],mm[row,slot])
            if suffix:
                assert all(float(target["hq_harmonic_"+k])==v for k,v in suffix.items())
                nh+=1
            else: assert not target.get("hq_harmonic_lag_0")
    result=dict(source_sha256=digest(raw),source_pairs=report["sample_pairs"],service="A00002",unchanged=unchanged,
                previous_fields_rows=len(old),current_fields_rows=len(current),retained_columns=len(old_columns),
                columns_since_earlier_snapshot=new_columns[len(old_columns):],fd_bwe_class_rows=int((direct["bwe_class"]>=0).sum()),
                exact_spectral_levels=ns,exact_time_gains=nt,harmonic_hq_complete_suffixes=nh,
                csv_sha256=digest(NEW/destination))
    (HERE/"native.json").write_text(json.dumps(result,indent=2)+"\n")


if __name__=="__main__":
    main()
