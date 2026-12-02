"""Run the unmodified public CLI on each original source in a fresh destination."""
from concurrent.futures import ThreadPoolExecutor
import argparse
import os
import subprocess
import sys

from run import BASE,ROOT,WORK,PINS,read

def job(item):
    name,flag,label=item
    old=PINS[name][1]
    source=read(old/"report.json")["source"]
    parent=WORK/label
    parent.mkdir(parents=True,exist_ok=True)
    out=parent/name
    env=dict(os.environ,OMP_NUM_THREADS="1",OPENBLAS_NUM_THREADS="1",PYTHONDONTWRITEBYTECODE="1",
             PYTHONPATH=os.pathsep.join(map(str,(BASE/"vocoder-tools",BASE/"contextual-speech/tools"))))
    args=[sys.executable,"-B",str(ROOT/"scripts/listen_kcbs_iq.py"),source,str(out),flag,"--contextual-speech","--prior-music",
          "--dream",str(ROOT/"work/dream-clear-control/dream")]
    with (parent/(name+".log")).open("x") as f:
        subprocess.run(args,env=env,stdout=f,stderr=subprocess.STDOUT,check=True)
    print(name,flag,read(out/"report.json")["verified_audio_words"],flush=True)

if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("label")
    parser.add_argument("--nominal",action="store_true")
    parser.add_argument("sources",choices=PINS,nargs="+")
    args=parser.parse_args()
    with ThreadPoolExecutor(max_workers=2) as pool:
        list(pool.map(job,[(n,"--reacquire" if args.nominal else "--recover-fades",args.label) for n in args.sources]))
