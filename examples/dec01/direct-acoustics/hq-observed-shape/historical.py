"""Compare previously sealed, direct rank bounds against a historical decoder."""
import argparse
import csv
import gzip
import json
from pathlib import Path

import numpy as np

from build_observer import ROOT, TOOL
from radio import sha
from stock import execute, traces


WINDOWS = {"primary_12s": (2631293400,2631294000),
           "disjoint_10s": (2631294050,2631294550),
           "whole_30s": (None,None)}


def main(work, manifests, output):
    radio = json.loads(manifests.read_bytes())
    frozen = {}
    for channel in ("3205", "6140"):
        source="nov27-061722-"+channel
        path=work/"received"/(source+".npz")
        if sha(path)!=radio["sources"][source]["export_sha256"]:
            raise ValueError("Direct export has changed")
        with np.load(path,allow_pickle=False) as z:
            frozen[channel]={k:z[k] for k in z.files}
    # The two bandwidths were demodulated from distinct public recording files.
    a,b=frozen.values()
    _,ia,ib=np.intersect1d(a["native_word"],b["native_word"],assume_unique=True,return_indices=True)
    for k in a:
        np.testing.assert_array_equal(a[k][ia],b[k][ib])
    old=ROOT/"examples/nov27/validation/iq-projection-score.json"
    evidence=json.loads(old.read_bytes())
    history=work/"comparison"
    history.mkdir(exist_ok=True)
    for name in ('ledger','stream'):
        item=evidence[name]
        assert sha(ROOT/item["file"])==item["sha256"]
    stream=history/"historical.192"
    stream.write_bytes(gzip.decompress((ROOT/evidence["stream"]["file"]).read_bytes()))
    for binary,name in ((work/"build/stock-dec","probe"),(TOOL/"EVS_dec","stock")):
        execute([binary, "-q", "-no_delay_cmp", "32", stream, history/(name+".pcm")],history/(name+".log"))
    assert sha(history/"probe.pcm")==sha(history/"stock.pcm")
    traced=traces(history/"probe.log","D")
    times={}
    supplied=[]
    with (ROOT/evidence["ledger"]["file"]).open() as f:
        for i,row in enumerate(csv.DictReader(f)):
            c,p,k,position=[int(row[q]) for q in ("counter","phase","cycle","position")]
            native=20*(3*c+p)+4*k+position-1
            assert native not in times
            times[native]=i
            supplied.append(row["source"]!="erasure")
    bounds={}
    for channel,arrays in frozen.items():
        bounds[channel]={}
        for label,(start,end) in WINDOWS.items():
            block=np.ones(len(arrays["mode"]),bool) if start is None else (
                 (arrays["native_word"]>=start)&(arrays["native_word"]<end))
            c=dict(direct_hq_words=int(block.sum()),historical_erasures=0,matched_words=0,
                   immediately_preceded_by_historical_erasure=0,exact_selectors=0,exact_positive_selectors=0,
                   contradicted_by_bit_inversion=0,rank_gain_bounds=0,nontrivial_gain_bounds=0,
                   count_intervals=0,nontrivial_count_intervals=0,certified_positive_bands=0,
                   stock_positive_bands=0)
            for i in np.flatnonzero(block):
                frame=times[int(arrays["native_word"][i])]
                if not supplied[frame]:
                    c["historical_erasures"]+=1
                    continue
                ranks=traced[frame]
                assert set(ranks)==set(range(4))
                indices=np.asarray([ranks[k]['index'] for k in range(4)])
                gains=np.asarray([ranks[k]['gain'] for k in range(4)])
                predicted=arrays['selector'][i]
                accepted=predicted!=-1
                np.testing.assert_array_equal(indices[accepted],predicted[accepted])
                interval=arrays['amplitude_bounds'][i]
                assert np.all(interval[:,0]<=gains) and np.all(gains<=interval[:,1])
                lo,hi=arrays['positive_count_bounds'][i].tolist()
                positives=int(indices.sum())
                assert lo<=positives<=hi
                c['matched_words']+=1
                c['immediately_preceded_by_historical_erasure']+=int(frame>0 and not supplied[frame-1])
                c['exact_selectors']+=int(accepted.sum())
                c['exact_positive_selectors']+=int(np.count_nonzero(predicted==1))
                c['contradicted_by_bit_inversion']+=int(np.count_nonzero(indices[accepted]!=(1-predicted[accepted])))
                c['rank_gain_bounds']+=4
                c['nontrivial_gain_bounds']+=int(np.sum((interval[:,0]>float.fromhex("0x1.8adp-1")) |
                                                         (interval[:,1]<float.fromhex("0x1.4bfcp+0"))))
                c['count_intervals']+=1
                c['nontrivial_count_intervals']+=int(lo>0 or hi<4)
                c['certified_positive_bands']+=lo
                c['stock_positive_bands']+=positives
            bounds[channel][label]=c
    result=dict(direct_receipt_sha256=sha(manifests),historical_evidence_sha256=sha(old),
                supplied=len(supplied)-supplied.count(False),erasures=supplied.count(False),
                stock_and_observed_pcm_sha256=sha(history/"stock.pcm"),windows=WINDOWS,
                shared_direct_hq_words=len(ia),checks=bounds)
    with output.open('x') as f:
        json.dump(result,f,indent=2)
        f.write('\n')


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("work",type=Path)
    p.add_argument("radio_receipt",type=Path)
    p.add_argument("new_receipt",type=Path)
    a=p.parse_args()
    main(a.work.resolve(),a.radio_receipt,a.new_receipt)
