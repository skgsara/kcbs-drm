"""Check frozen difference-excitation limits and the separate mixed core on authored signals."""
import json
from pathlib import Path
import sys

import numpy as np

from bound import HERE,PREFIX,OUT,REG,project,engine,prefix,read,digest
sys.path.insert(0,str(PREFIX.parent/'next-band'))
from stock import authored_words,KNOWN,OUT as STOCKDIR


def check(fn,name):
    w,m,base_trace=authored_words(name)
    native=np.arange(len(w))
    f=read(w,m)
    keep=f['start']==98
    data=prefix(w,m,f['start'][keep],f['row'][keep],fn)[98]
    fields=project(w,m,native,data)
    rows=fields['native']
    ix={int(n):i for i,n in enumerate(rows)}
    intervals=fields['interval']
    axes=fields['axis']
    d,e=np.full(len(rows),np.nan),np.full(len(rows),np.nan)
    path=base_trace.with_name(name+'-gain.trace')
    for line in path.open():
        if line.startswith(('D ','E ')):
            t=line.split()
            n=int(t[1])
            if n not in ix:
                continue
            i=ix[n]
            values=np.array([float.fromhex(v) for v in t[2+80:2+96]])
            (d if t[0]=='D' else e)[i]=values@axes[i]
    assert np.isfinite(d).all() and np.isfinite(e).all()
    lo,hi=intervals.T
    err=np.maximum.reduce([lo-d,d-hi,np.zeros(len(d))])
    tolerance=np.maximum(1e-6,1e-5*np.maximum.reduce([abs(lo),abs(hi),abs(d)]))
    assert (err<=tolerance).all(),(name,err.max())
    positive=lo>0
    maximum=int(np.argmax(d)) if len(d) else None
    minimum=int(np.argmin(d)) if len(d) else None
    def row(i):
        return (dict(native=int(rows[i]),difference=float(d[i]),interval=intervals[i].tolist(),mixed=float(e[i]))
                if i is not None else None)
    return dict(words=len(rows),source_trace_sha256=digest(path),positive=int(positive.sum()),crossing=int((~positive).sum()),
                stock_difference_negative=int((d<0).sum()),stock_mixed_negative=int((e<0).sum()),
                stock_positive_bounds_with_negative_mixed=int((positive&(e<0)).sum()),
                mixed_outside_difference_bound=int(((e<lo)|(e>hi)).sum()),mixed_opposite=int((e*d<0).sum()),
                worst_raw_interval_violation=float(err.max(initial=0)),minimum=row(minimum),maximum=row(maximum))


def main():
    seal=json.loads((HERE/'sealed.json').read_bytes())
    assert seal['protocol_sha256']==REG and digest(HERE/'bound.py')==seal['implementation_sha256']
    assert digest(OUT/'nov28.npz')==seal['archive_sha256']
    fn=engine()
    results={n:check(fn,n) for n in KNOWN}
    rec=dict(forecast_sha256=digest(HERE/'sealed.json'),verifier_sha256=digest(Path(__file__)),
             sources=results)
    (HERE/'stock.json').write_text(json.dumps(rec,indent=2)+'\n')


if __name__=='__main__':
    main()
