"""Corroborate newly received pilot-centered word values across independent RF recordings."""
import argparse
from hashlib import file_digest
import json
from pathlib import Path

import numpy as np

HERE=Path(__file__).resolve().parent
PIN="3884d61ad7f1bd4ef9db66140ca158f8ef2b655dc578b1934903f2ef5d825c05"
MASK=np.arange(33)%3!=1


def digest(path):
    with path.open("rb") as f:
        return file_digest(f,"sha256").hexdigest()


def read(root):
    receipt=json.loads((root/"report.json").read_bytes())
    radio=root/receipt["receiver_report"]
    if digest(radio)!=receipt["receiver_report_sha256"]:
        raise ValueError("Native receipt changed")
    selected=json.loads(radio.read_bytes())["diversity"]
    path=radio.parent/selected["direct_slots"]["file"]
    if digest(path)!=receipt["music"]["projection_sha256"]:
        raise ValueError("Different music/native sources")
    with np.load(path,allow_pickle=False) as f:
        ticks=f["ticks"].astype("i8")
        words=f["direct_octets"][:,:,MASK].reshape(-1,22)
        mask=f["direct_octet_mask"][:,:,MASK].reshape(-1,22)
    coords=(20*ticks[:,None]+np.arange(20)).ravel()
    return dict(input=receipt["iq_sha256"],projection=digest(path),coords=coords,words=words,mask=mask)


def aligned(src,coords):
    idx=np.searchsorted(src["coords"],coords)
    ok=idx<len(src["coords"])
    ok[ok]=src["coords"][idx[ok]]==coords[ok]
    mask=np.zeros((len(coords),22),bool)
    word=np.zeros((len(coords),22),np.uint8)
    mask[ok]=src["mask"][idx[ok]]
    word[ok]=src["words"][idx[ok]]
    return word,mask


def run(base,dest):
    if digest(HERE/"independent-pilots.md")!=PIN:
        raise ValueError("Changed comparison protocol")
    profiles={name:read(path) for name,path in {
        "m0":base/"programme-listening/member","m1":base/"programme-listening/member-centered",
        "e0":base/"programme-listening/expanded/edogawa","e1":base/"fade-recovery/delivered/edogawa"}.items()}
    if profiles["m0"]["input"]!=profiles["m1"]["input"] or profiles["e0"]["input"]!=profiles["e1"]["input"] or profiles["m0"]["input"]==profiles["e0"]["input"]:
        raise ValueError("Input identity changed")
    coords=np.union1d(profiles["m1"]["coords"],profiles["e1"]["coords"])
    data={k:aligned(v,coords) for k,v in profiles.items()}
    for k in ("m","e"):
        old,om=data[k+"0"];new,nm=data[k+"1"]
        if np.any(om&~nm) or np.any(old[om]!=new[om]):
            raise ValueError("Previously received octets lost or changed")
    stages=[]
    for name in ("0","1"):
        a,ma=data["m"+name];b,mb=data["e"+name]
        common=ma&mb
        disagreements=int(np.count_nonzero(a[common]!=b[common]))
        if disagreements:
            raise ValueError(f"{disagreements} contradictions at shared native octets")
        stages.append(common)
    c0,c1=stages
    complete_new=c1.all(1)&~c0.all(1)
    m=data["m0"][1].all(1);e=data["e0"][1].all(1)
    shifted,shiftmask=aligned(profiles["e1"],coords+1)
    ix=complete_new&shiftmask.all(1)
    both=data["m1"][0][ix];wrong=shifted[ix]
    if c0.all(1).sum()!=6319:
        raise ValueError("Previously published peer overlap changed")
    out=dict(protocol=PIN,script=digest(Path(__file__)),
        inputs={k:{x:v[x] for x in ("input","projection")} for k,v in profiles.items()},
        old_shared_octets=int(c0.sum()),new_shared_octets=int(c1.sum()),additional_common_octets=int((c1&~c0).sum()),
        old_shared_complete=int(c0.all(1).sum()),new_shared_complete=int(c1.all(1).sum()),additional_shared_complete=int(complete_new.sum()),
        previously_missing_member_only=int((complete_new&~m&e).sum()),previously_missing_edogawa_only=int((complete_new&m&~e).sum()),
        previously_missing_both=int((complete_new&~m&~e).sum()),at_same_clock_differing_octets=0,
        displaced_subset=dict(words=int(ix.sum()),same_time_matching_words=int(ix.sum()),
            plus_one_word_matching_whole_words=int(np.all(both==wrong,axis=1).sum()),plus_one_word_differing_octets=int((both!=wrong).sum()),
            plus_one_word_matching_mode_octets=int((both[:,0]==wrong[:,0]).sum())),
        newly_corroborated_native_words=coords[complete_new].tolist())
    dest.write_text(json.dumps(out,indent=2)+"\n")


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("base",type=Path);p.add_argument("dest",type=Path)
    a=p.parse_args();run(a.base,a.dest)
