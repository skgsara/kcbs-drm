"""Compare qualified independently demodulated native packet coordinates and bytes."""
from concurrent.futures import ProcessPoolExecutor
from hashlib import file_digest
import argparse
import json
from pathlib import Path
import sys

import numpy as np
import soundfile as sf

from front_end import observations,write_frontend

HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[2]
BASE=ROOT/"work/dec02-spectrum"
WORK=BASE/"fade-recovery"
sys.path[:0]=[str(ROOT/"scripts"),str(HERE.parent/"reacquisition")]
from receive_drm_iq import native_pass,assemble,kcbs_identity,save_packet_projection
from inspect_drm_signalling import inspect_file
from extract_iq_channel import extract
from check import checked_snapshot,compare

PINS={"3205":("39d8c862b82af3797531f4df53c374c220f89e6d95e8c1746000c445633959f0",BASE/"receiver/3205-transition"),
      "6140":("b89fe1a2e518064c59fbd8fa4c97a8f297337ab8ac49044879d7d6d3c7c6718b",BASE/"receiver/6140-transition"),
      "edogawa":("e04f6ff1cd41eb3cfe84046f04de425ee129268494667ce4e76246365445f9df",BASE/"edogawa-6140/receiver")}
PROTO="bdb373a79c23d8d21f5b7c9a4174c65789037d05c048b08fbecfc0931e8e21ff"


def sha(p):
    with p.open("rb") as f:
        return file_digest(f,"sha256").hexdigest()


def read(p):
    return json.loads(p.read_bytes())


def save(p,x):
    p.write_text(json.dumps(x,ensure_ascii=False,indent=2,allow_nan=False)+"\n")


def stats(t,snap):
    with np.load(t/"direct-slots.npz",allow_pickle=False) as z:
        r,s=np.nonzero(z["direct_octet_mask"].sum(axis=2)==22)
        words=z["ticks"][r]*20+s
        clusters=np.split(words,np.flatnonzero(np.diff(words)!=1)+1) if len(words) else []
    return dict(**snap.coverage,all_direct_words=len(words),longest_run=max(map(len,clusters),default=0),
                wire_witnesses=snap.wire_checks,hashes={name:sha(t/name) for name in ("packets.npz","data_units.npz","groups.npz","direct-slots.npz")})


def confirmed(path):
    id_record=path/"rf/signalling.bits"
    if not kcbs_identity(inspect_file(id_record)["fac_services"]):
        raise ValueError("inconsistent native FAC")
    return path/"rf/msc.bin"


def new_snapshot(dest,paths,prior,cache):
    dest.mkdir()
    assemble(paths,dest)
    t=dest/"transport"
    save_packet_projection(t/"packets.npz",t/"direct-slots.npz")
    s=checked_snapshot(t,cache)
    diff=compare(prior,s)
    return dict(**stats(t,s),retention=diff)


def job(args):
    trial,name,methods=args
    pin,old=PINS[name]
    out=WORK/trial/name
    out.mkdir(parents=True,exist_ok=False)
    report=read(old/"report.json")
    src=Path(report["source"])
    if sha(src)!=pin:raise ValueError("different radio IQ")
    native=report["diversity"]
    oldpaths=[confirmed(old/r["directory"]) for r in native["passes"]+native["reacquisition_windows"]
              if r.get("identity_accepted",True) and r["native_rows"]]
    srcinfo=sf.info(src)
    iq=src
    if abs(srcinfo.samplerate-12000)>3 and srcinfo.samplerate!=48000:
        iq=out/"centered.wav"
        extract(src,iq,0)
    curve,amp,survey=observations(iq)
    oldtransport=old/"diversity/transport"
    cache={}
    prior=checked_snapshot(oldtransport,cache)
    result=dict(source=src.name,iq_sha256=pin,protocol_sha256=PROTO,source_frames=srcinfo.frames,
                source_rate=srcinfo.samplerate,centered_sha256=sha(iq),survey=survey,
                baseline=stats(oldtransport,prior),arms={})
    save(out/"result.json",result)
    for m in methods:
        dest=out/m
        dest.mkdir()
        wav=dest/"treated.wav"
        front=write_frontend(iq,wav,m,curve,amp,survey)
        r=dict(front_end=front)
        if front["applied"]:
            r["iq_sha256"]=sha(wav)
            paths=oldpaths.copy()
            profiles=[]
            for profile,it in (("wiener",1),("linear-time",2)):
                d=dest/profile
                d.mkdir()
                _,counts=native_pass(wav,d,ROOT/"work/dream-clear-control/dream",profile,it)
                sig=d/"rf/signalling.bits"
                msc=d/"rf/msc.bin"
                accepted=kcbs_identity(counts["services"])
                profiles.append(dict(profile=profile,crc_valid_wire_packets=counts["crc_valid_packets"],identity=accepted,
                                     msc_sha256=sha(msc) if msc.exists() else None,signalling_sha256=sha(sig) if sig.exists() else None))
                if accepted and counts["native_rows"]:paths.append(confirmed(d))
            r.update(native=profiles,combined=new_snapshot(dest/"combined",paths,prior,cache))
        result["arms"][m]=r
        save(out/"result.json",result)
        print(trial,name,m,[(k,v) for k,v in r.get("combined",{}).items() if k in ("packets","units","groups","all_direct_words","longest_run")],front,flush=True)
    if sha(src)!=pin:raise ValueError("original mutated")


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("trial")
    p.add_argument("--methods",nargs="+",choices=("tracked","limited","constant"),default=("tracked","limited"))
    p.add_argument("--sources",nargs="+",choices=PINS,default=list(PINS))
    p.add_argument("--workers",type=int,default=2)
    a=p.parse_args()
    if sha(HERE/"protocol.md")!=PROTO:raise ValueError("changed registration")
    with ProcessPoolExecutor(max_workers=a.workers) as ex:
        list(ex.map(job,[(a.trial,n,a.methods) for n in a.sources]))
