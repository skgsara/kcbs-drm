"""Independently check the union of constant and time-varying carrier corrections."""
import argparse
from run import WORK,PINS,HERE,PROTO,read,save,confirmed,checked_snapshot,new_snapshot,sha,stats


def main(name,trial):
    pin,old=PINS[name]
    root=WORK/trial/name
    r=read(root/"result.json")
    if r["iq_sha256"]!=pin or sha(HERE/"rotation-controls.md")!="a7aa8003f50ffd1835205fafd7ebe621e5230e299dafbe6240501f62f5c1efb4":
        raise ValueError("source or registration differs")
    base=read(old/"report.json")["diversity"]
    dumps=[confirmed(old/q["directory"]) for q in base["passes"]+base["reacquisition_windows"]
           if q.get("identity_accepted",True) and q["native_rows"]]
    for method in ("constant","tracked"):
        arm=r["arms"][method]
        dumps.extend(confirmed(root/method/q["profile"]) for q in arm.get("native",[]) if q["identity"] and q["msc_sha256"])
    cache={}
    prior=checked_snapshot(old/"diversity/transport",cache)
    v=new_snapshot(root/"both",dumps,prior,cache)
    save(root/"both.json",v)
    print(name,v["packets"],v["units"],v["groups"],v["all_direct_words"],v["longest_run"])

if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("trial")
    p.add_argument("names",choices=PINS,nargs="+")
    a=p.parse_args()
    for n in a.names:
        main(n,a.trial)
