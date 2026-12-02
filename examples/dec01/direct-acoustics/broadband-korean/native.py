"""Measure active native-source bands and natural EVS bandwidth from pinned Common Voice donors."""
import argparse
import json
from pathlib import Path
import numpy as np
from scipy import fft
import soundfile as sf

import study


def active_ratio(path):
    x,rate=sf.read(path,always_2d=True)
    x=x.mean(axis=1)
    n=round(.032*rate)
    frames=np.lib.stride_tricks.sliding_window_view(x,n)[::(n//2)]
    active=frames[np.mean(frames**2,axis=1)>1e-5]
    if not len(active):
        raise ValueError(f'No active speech frames: {path}')
    power=np.abs(fft.rfft(active*np.hanning(n),axis=1))**2
    freq=fft.rfftfreq(n,1/rate)
    lo=power[:,(freq>=100)&(freq<4000)].sum()
    hi=power[:,(freq>=8000)&(freq<15000)].sum()
    return 10*np.log10(hi/lo),len(active)


def run(output):
    src=study.HERE/'sources.json'
    j=json.loads(src.read_text())
    out=study.WORK/'prepared/manifest.json'
    coded=json.loads(out.read_text())
    rows={}
    for name, entries in j['speakers'].items():
        values=[active_ratio(study.checked(study.ROOT/e['path'],e['sha256'])) for e in entries]
        active=float(np.median([v for v,n in values]))
        record=coded['sources'][name]
        rows[name]=dict(source_files=len(entries),audio_seconds=j['summary'][name]['seconds'],
                        median_8k_15k_to_100_4k_db=j['summary'][name]['median_high_to_low_db'],
                        median_active_db=active,active_frames=sum(n for _,n in values),
                        encoded_seconds=record['hops']/100,natural_bandwidth=record['natural_bandwidth'],
                        swb_fraction=record['natural_swb'],passes=(active>-55 and record['natural_swb']>=.5
                          and min(e['sample_rate'] for e in entries)>=32000))
    study.save(output,dict(source_sha256=study.digest(src),source_manifest_sha256=study.digest(out),
               active_rms_dbfs_floor=-50,pass_speakers=sum(d['passes'] for d in rows.values()),speakers=rows))
if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--out',type=Path,default=study.WORK/'natural.json')
    run(parser.parse_args().out)
