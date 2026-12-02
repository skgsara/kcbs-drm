"""Export ranked transform evidence using only directly received radio words."""
import argparse
from hashlib import sha256
import json
from pathlib import Path

import numpy as np

from ranked import from_tail


HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
PRIOR = HERE.parent / "hq-harmonic-suffix/census.json"
ARCHIVES = ("3205-final","6140-final","nov19-final","nov19-170940","nov27-3205-long","nov28-3205-long",
            "nov27-061722-3205","nov27-061722-6140","edogawa-6140-peer")
PIN = "260885f18dbc392ebe205a35c57c7b7b14ccf8225494841bfe8e0c798e09c056"


def sha(path):
    return sha256(path.read_bytes()).hexdigest()


def run(output, receipt):
    if sha(HERE/"protocol.md") != PIN:
        raise ValueError("Protocol changed")
    output.mkdir(parents=True,exist_ok=False)
    cache = {(m,k):from_tail(m,k) for m in (248,249) for k in range(256)}
    result = {}
    for key in ARCHIVES:
        item = json.loads(PRIOR.read_bytes())["sources"][key]
        native = ROOT / "work/dec02-spectrum" / item["receiver"]
        report = json.loads((native/"report.json").read_bytes())
        if [s["service_id"] for s in report["services"]] != ["A00002"]:
            raise ValueError("Service identity changed")
        spec = "combined" if "combined" in item["passes"] else "primary"
        ref = report["diversity"] if spec=="combined" else report
        path = native/ref["direct_slots"]["file"]
        if sha(path) != item["passes"][spec]["projection_sha256"]:
            raise ValueError("Projection changed")
        with np.load(path, allow_pickle=False) as z:
            mode = z["direct_octets"][:,:,0]
            tail = z["direct_octets"][:,:,32]
            mask = z["direct_octet_mask"]
            ticks = z["ticks"].astype(np.int64)
        row,slot = np.where(mask[:,:,0] & np.isin(mode,[248,249]) & mask[:,:,32])
        m, t = mode[row,slot], tail[row,slot]
        observed = [cache[int(a),int(b)] for a,b in zip(m,t)]
        def array(field, tail_shape, dtype):
            return np.asarray([s[field] for s in observed],dtype=dtype).reshape(-1,*tail_shape)
        selectors = array("selectors",(4,),np.int8)
        gain = array("gains",(4,2),np.float32)
        count = array("positive_count",(2,),np.uint8)
        absolute = 20*ticks[row] + slot
        out = output/(key+".npz")
        np.savez_compressed(out,native_word=absolute,mode=m,selector=selectors,amplitude_bounds=gain,
                            positive_count_bounds=count)
        modes = {}
        for val in (248,249):
            active = m==val
            idx = selectors[active]
            n = count[active]
            g = gain[active]
            modes[f"{val:02x}"]=dict(observed_mode=int(np.sum(mask[:,:,0] & (mode==val))),
              tail=int(active.sum()),exact_selector_by_rank=np.sum(idx>=0,axis=0).tolist(),
              exact_gain_by_rank=(g[:,:,0]==g[:,:,1]).sum(axis=0).tolist(),
              positive_selectors_by_rank=(idx==1).sum(axis=0).tolist(),
              guaranteed_nonzero_bands=int(n[:,0].sum()),words_with_guaranteed_support=int((n[:,0]>0).sum()),
              words_with_exact_positive_count=int((n[:,0]==n[:,1]).sum()),
              words_with_narrowed_count=int(((n[:,0]>0)|(n[:,1]<4)).sum()))
        result[key]=dict(iq_sha256=item["iq_sha256"],projection_sha256=sha(path),receiver_pass=spec,
                         export_sha256=sha(out),modes=modes)
    with receipt.open("x") as f:
        json.dump(dict(protocol_sha256=PIN,earlier_receipt_sha256=sha(PRIOR),sources=result),f,indent=2)
        f.write("\n")


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("new_folder",type=Path)
    p.add_argument("new_receipt",type=Path)
    a=p.parse_args();run(a.new_folder,a.new_receipt)
