"""Export the four acoustic copy maps and their independently received native words."""
from pathlib import Path
import json
import numpy as np

from common import DATA, HERE, ROOT, WORK, save, sha, source_bins

FIELD=DATA.parent
SOURCES=("nov19-final","nov19-170940","nov27-3205-long","nov28-3205-long")

def rows(path):
    with np.load(path) as z:
        known=z["direct_octet_mask"]
        octets=z["direct_octets"]
        keep=known[:,:,0] & known[:,:,32] & (octets[:,:,0]==249)
        r,s=np.where(keep)
        native=20*z["ticks"][r].astype(np.int64)+s
        tail=octets[r,s,32]
    return native, ((tail>>2)&3).astype(np.uint8), tail

def main():
    previous=json.loads((HERE.parent/"census.json").read_bytes())["sources"]
    allrows={}
    stock=json.loads((HERE/"stock.json").read_bytes())["natural"]
    assert stock["low_bins"]==256 and stock["high_bins"]==312
    maps=np.vstack([source_bins(i//2,i%2) for i in range(4)]).astype("i2")
    arrays=dict(destination_bin=np.arange(256,568,dtype="i2"),source_bin=maps,
                destination_hz=(np.arange(256,568)+.5)*25,source_hz=(maps+.5)*25)
    out={}
    for name in (*SOURCES,"member-listening"):
        if name=="member-listening":
            root=FIELD/"narrow-runtime/member/radio"
            report=json.loads((root/"report.json").read_bytes())
            iq=sha(Path(report["source"]))
        else:
            published=previous[name]
            root=FIELD/published["receiver"]
            report=json.loads((root/"report.json").read_bytes())
            assert sha(root/"report.json")==published["receiver_report_sha256"]
            iq=published["iq_sha256"]
        assert [k["service_id"] for k in report["services"]]==["A00002"]
        direct=root/report["diversity"]["direct_slots"]["file"]
        native,ids,tail=rows(direct)
        if name!="member-listening":
            check=published["passes"]["combined"]
            assert sha(direct)==check["projection_sha256"]
            expected=[r for r in check["f9_coordinates"] if r["octet32_observed"]]
            np.testing.assert_array_equal(native, [r["tick"]*20+r["slot"] for r in expected])
            np.testing.assert_array_equal(tail,[r["octet32"] for r in expected])
        for suffix,vector in (("word",native),("map_id",ids),("tail",tail)):
            arrays[name+"_"+suffix]=vector
        allrows[name]=dict(zip(map(int,native),map(int,tail)))
        out[name]=dict(source_sha256=iq,projection=sha(direct),words=len(ids),prefix_and_tail_sources=len(set(map(int,tail))),
                       map_counts=np.bincount(ids,minlength=4).tolist(),known_copy_positions=len(ids)*312,
                       known_shape_dimensions=len(ids)*100,exact_within_template_constraints=len(ids)*212)
    prior=allrows["nov28-3205-long"]
    current=allrows["member-listening"]
    assert all(current.get(k)==v for k,v in prior.items())
    np.savez_compressed(HERE/"radio.npz",**arrays)
    save(HERE/"radio.json",dict(export=sha(HERE/"radio.npz"),code=sha(Path(__file__)),model_free=True,
         sources=out,member_prior_words_all_retained=True,new_member_coordinates=sorted(set(current)-set(prior)),
         distinct_source_bins_per_pattern=[len(set(m)) for m in maps], spatial_template_rank=[100]*4))
if __name__=="__main__":
    main()
