"""Seal INACTIVE pulse coordinates from native direct IQ projections, without audio references."""
import json
from pathlib import Path
import sys
import numpy as np

from read import HERE,ROOT,read
sys.path.insert(0,str(HERE.parent/'gsc-spectral-pulses'))
from broadcast import FILES
from reader import digest

WORK=ROOT/'work/dec02-spectrum/gsc-inactive-spectrum'
STREAMS={**{k:v for k,v in FILES.items() if k!='ordinary-6140'},
         'ordinary-recovery':WORK.parent/'gsc-spectral-pulses/adjacent/recover-6140'}


def seal():
    summary={}
    for n,folder in STREAMS.items():
        rep=json.loads((folder/'report.json').read_bytes())
        q=rep.get('diversity',{}).get('direct_slots') or rep['direct_slots']
        path=folder/q['file']
        with np.load(path) as z:
            w,m,t=z['direct_octets'],z['direct_octet_mask'],z['ticks']
        f=read(w.reshape(-1,33),m.reshape(-1,33))
        coords=(20*t[:,None].astype(np.int64)+np.arange(20)).ravel()
        native=coords[f.pop('row')]
        out=WORK/(n+'.npz')
        np.savez_compressed(out,native=native,**f)
        g,counts=np.unique(f['group'][f['pulse']!=0],return_counts=True)
        summary[n]=dict(source=Path(rep['source']).name,source_sha256=digest(Path(rep['source'])),
                        projection_sha256=digest(path),output_sha256=digest(out),native_origin=int(coords[0]),
                        observed_words=int(m.any(axis=-1).sum()),known_layout=len(native),
                        certified=int((f['pulse']!=0).sum()),groups={str(a):int(b) for a,b in zip(g,counts)})
    report=dict(protocol_sha256=digest(HERE/'protocol.md'),scoring_sha256=digest(HERE/'scoring.md'),
                reader_sha256=digest(HERE/'read.py'),sources=summary)
    payload=json.dumps(report,sort_keys=True,indent=2)+'\n'
    (WORK/'sealed.json').write_text(payload)
    (HERE/'sealed.json').write_text(payload)


if __name__=='__main__':
    seal()
