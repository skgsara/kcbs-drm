"""Time the two unmodified context schedules on one 60-second held-out direct projection."""
import argparse
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from time import process_time
from unittest.mock import patch

from threadpoolctl import threadpool_limits
from freeze import Engine, causal, source, estimate, save

if __name__ == "__main__":
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("out",type=Path);args=p.parse_args()
    words,coords,info=source("s05")
    start,stop=int(coords[0]),int(coords[-1])+1
    times={}
    with threadpool_limits(limits=1), TemporaryDirectory() as tmp:
        engine=Engine()
        kernel=causal.native_render(Path(tmp))
        with patch.object(causal,"native_render",lambda directory:kernel):
            for name,aligned in (("original_context",False),("stable_context",True)):
                t=process_time()
                pcm,_=estimate(words,coords,engine,aligned,start,stop)
                times[name]=dict(cpu_seconds=process_time()-t,word_count=len(pcm))
    save(args.out,dict(**info,times=times,scope="One numerical thread; includes feature and synthesis passes, excludes imports/model load and one-time native compilation."))
