"""Check live witness paths on default, no-service and separate clear-service deliveries."""
from collections import Counter
from pathlib import Path
import numpy as np

from run import HERE,WORK,BASE,sha,save,read
from check import parse_row,has_coordinate_witness,read_msc
from received_evs_packets import read_packet_snapshot


def verify_delivery(name,original):
    out=WORK/name
    r=read(out/"report.json")
    native=read(out/r["receiver_report"])
    old=read(original/"report.json")
    if r["iq_sha256"]!=old["iq_sha256"] or sha(out/r["receiver_report"])!=r["receiver_report_sha256"]:
        raise ValueError("source or native report differs")
    for k in ("music","speech"):
        scores=[f["sha256"] for f in r[k]["files"]]
        older=[f["sha256"] for f in old[k]["files"]]
        if scores!=older or scores!=[sha(out/f["file"]) for f in r[k]["files"]]:
            raise ValueError("ordinary estimated WAVs differ")
    if r["verified_audio_words"]!=old["verified_audio_words"] or r["verified_audio_files"]!=old["verified_audio_files"]:
        raise ValueError("clear source changed")
    for path in r["verified_audio_files"]:
        if sha(out/path)!=sha(original/path):
            raise ValueError("verified clear PCM differs")
    if name=="foreign-fade" and (native["diversity"]["status"]!="skipped" or native["diversity"]["passes"]):
        raise ValueError("foreign service used KCBS correction")
    checks=[]
    for t in (out/"radio/transport",out/"radio/diversity/transport"):
        ledger=t/"provenance.json"
        if not ledger.is_file():
            continue
        cert=t/"assembled-text.json"
        if cert.exists():
            txt=read(cert)
            if sha(ledger)!=txt["provenance_sha256"] or sha(t/"packets.npz")!=txt["packets_sha256"]:
                raise ValueError("stale sibling certificate")
        elif native["services"] and native["services"][0]["service_id"]=="A00002":
            raise ValueError("missing KCBS text certificate")
        wire_cache={}
        native_rows=0
        prov=read(ledger)
        ticks,bodies,m=read_packet_snapshot(t/"packets.npz")
        for tick,body,flags in zip(ticks,bodies,m):
            counter,phase=divmod(int(tick),3)
            for q in np.flatnonzero(flags):
                witnesses=prov[f"{counter},{phase},{q}"]
                for path,index in witnesses:
                    p=Path(path)
                    if not p.is_relative_to(out/"radio"):
                        raise ValueError("witness refers outside final delivery")
                    if p not in wire_cache:
                        wire_cache[p]=[parse_row(row) for row in read_msc(p)]
                    rows=wire_cache[p]
                    if not has_coordinate_witness(rows,index,counter,phase) or rows[index][0][q]!=body[179*q:179*(q+1)].tobytes():
                        raise ValueError("counter or packet wire mismatch")
                    native_rows+=1
        checks.append(dict(packets=int(m.sum()),witnesses=native_rows,witness_files=len(wire_cache),
                           text_certificate=cert.exists(),ledger_sha256=sha(ledger)))
    return dict(iq_sha256=r["iq_sha256"],status=r["receiver_status"],verified_words=r["verified_audio_words"],
                estimated_wavs={k:[x["sha256"] for x in r[k]["files"]] for k in ("music","speech")},
                verified_wavs=[sha(out/p) for p in r["verified_audio_files"]],
                diversity_status=native.get("diversity",{}).get("status"),ledgers=checks)


if __name__=="__main__":
    root=BASE/"programme-listening"
    d={n:verify_delivery(n,root/old) for n,old in
       (("default-nov27","expanded/nov27"),("empty-default","expanded/empty"),("foreign-fade","expanded/foreign"))}
    save(HERE/"delivery-evidence.json",d)
