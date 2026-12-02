"""Locate the one signed-count disagreement after advancing the phase RNG alone."""
import argparse
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

import numpy as np
from threadpoolctl import threadpool_limits

from freeze import Engine, causal, save, source
from carrier import schedule

TARGET, SAMPLE = 2634491690, 144


def context(name, engine):
    words, coords, _=source(name)
    run=next(run for run in np.split(np.arange(len(coords)),np.flatnonzero(np.diff(coords)!=1)+1)
             if coords[run[0]]<=TARGET<=coords[run[-1]])
    orig=int(coords[run[0]])
    a,b,_,_=next(schedule(orig,int(coords[run[-1]])+1,False,TARGET,TARGET+1))
    ix=int(run[0])+a-orig
    values=engine.acoustic(words[ix:ix+b-a])
    i=TARGET-a
    # Output sample 144 is in the first half of this word, inside the overlap
    # of this word's spectral frame and its immediate predecessor.
    bands,carrier,eligible=values
    report=dict(run_first=orig,run_last=int(coords[run[-1]]),context_first=a,context_exclusive_stop=b,
                signed_sample=int(engine.waveform(values,a)[i,SAMPLE]))
    return bands[i-1:i+1],carrier[(i-1)*640-320:(i+1)*640+320],eligible[i-1:i+1],report


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output",type=Path)
    args=parser.parse_args()
    with threadpool_limits(limits=1), TemporaryDirectory() as tmp:
        engine=Engine()
        kernel=causal.native_render(Path(tmp))
        with patch.object(causal,"native_render",lambda directory:kernel):
            a=context("member",engine); b=context("peer",engine)
    result=dict(native_word=TARGET,sample=SAMPLE,member=a[-1],peer=b[-1],
                eligible_identical=bool(np.array_equal(a[2],b[2])),two_frame_eligibility=a[2].tolist(),
                two_frames_band_count=a[0].size,different_band_values=int(np.count_nonzero(a[0]!=b[0])),
                max_band_abs_diff=float(np.max(np.abs(a[0].astype(float)-b[0]))),
                compared_carrier_samples=len(a[1]),different_carrier_samples=int(np.count_nonzero(a[1]!=b[1])),
                max_carrier_abs_diff=float(np.max(np.abs(a[1]-b[1]))))
    save(args.output,result)
