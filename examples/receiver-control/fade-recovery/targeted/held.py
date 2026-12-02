"""Replay the frozen raw-channel restart rule on the separate long recordings."""
import argparse
from pathlib import Path
from tempfile import TemporaryDirectory

import soundfile as sf

from selection import choose
from windows import BASE, HERE, study, verify_file

PIN="9c00995202a0913a400865b12ae7631970b77707cd84141665cecf4cb9a5beec"
TARGETS=("member-centered","nov27-centered")


def validate_selector():
    meta=study.read(BASE/"selection.json")
    for k,previous in meta["sources"].items():
        root=study.WORK/"delivered"/k/"radio"
        c=study.read(root/"report.json")
        duration=c["consumed_sample_pairs"]/c["sample_rate_hz"]
        product=choose(root/"diversity/transport",duration)
        for name,val in product.items():
            if val!=previous[name]:
                raise ValueError(f"Selector failed previously sealed {k}/{name}")


def select_all():
    dest=BASE/"held";dest.mkdir(exist_ok=True)
    picks={}
    for name in TARGETS:
        root=study.BASE/"programme-listening"/name/"radio"
        c=study.read(root/"report.json")
        src=Path(c["source"])
        result=choose(root/"diversity/transport",c["consumed_sample_pairs"]/c["sample_rate_hz"])
        picks[name]=dict(iq=study.sha(src),native_projection=c["diversity"]["direct_slots"]["file"],
                         projection_sha256=study.sha(root/c["diversity"]["direct_slots"]["file"]),**result)
    study.save(dest/"selection.json",dict(protocol=PIN,selector=study.sha(HERE/"selection.py"),sources=picks))
    print(picks,flush=True)


def process(name):
    dest=BASE/"held"/name;dest.mkdir()
    root=study.BASE/"programme-listening"/name/"radio"
    c=study.read(root/"report.json");sel=c["diversity"];tr=root/"diversity/transport"
    prior=study.read(BASE/"held/selection.json")
    expected=prior["sources"][name]
    verify_file(root/expected["native_projection"],expected["projection_sha256"])
    if prior["protocol"]!=PIN or prior["selector"]!=study.sha(HERE/"selection.py"):
        raise ValueError("Different preselected policy")
    src=verify_file(Path(c["source"]),expected["iq"])
    passes=sel["passes"]+sel["reacquisition_windows"]+sel["fade_recovery"]["passes"]
    dumps=[study.confirmed(root/p["directory"]) for p in passes if p["native_rows"] and p.get("identity_accepted",True)]
    cache={};old=study.checked_snapshot(tr,cache)
    runs=[];accepted=[]
    with TemporaryDirectory(dir=dest) as scratch:
        channel=src
        if (root/"channel.json").exists():
            channel=Path(scratch)/"channel.wav";study.extract(src,channel,0)
        for pick in expected["selected"]:
            start=pick["start"]
            out=dest/f"window-{start}";out.mkdir()
            _,observed=study.native_pass(channel,out,study.ROOT/"work/dream-clear-control/dream","wiener",1,window_start=start)
            ok=study.kcbs_identity(observed["services"]) and bool(observed["native_rows"])
            runs.append(dict(start=start,accepted=ok))
            if ok:
                accepted.append(study.confirmed(out))
        summary=study.new_snapshot(dest/"combined",dumps+accepted,old,cache)
        if summary["retention"]["gains"]["units"]:
            for path in accepted:
                folder=path.parents[1];start=int(folder.name.split("-")[1])
                rerun=dest/f"repeat-{start}";rerun.mkdir()
                _,o=study.native_pass(channel,rerun,study.ROOT/"work/dream-clear-control/dream","wiener",1,window_start=start)
                if not study.kcbs_identity(o["services"]):
                    raise ValueError("Replay lost the service")
                for f in ("rf/msc.bin","rf/signalling.bits"):
                    if study.sha(rerun/f)!=study.sha(folder/f):
                        raise ValueError("Repeated native observations differ")
    study.save(dest/"result.json",dict(source=expected,passes=runs,baseline=study.stats(tr,old),result=summary))


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("job",choices=["verify","select",*TARGETS])
    args=p.parse_args()
    verify_file(HERE/"held-protocol.md",PIN)
    if args.job=="verify":
        validate_selector()
    elif args.job=="select":
        validate_selector();select_all()
    else:
        process(args.job)
