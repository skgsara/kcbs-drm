"""Count actual signed AUDIO-AR constraints on the fixed real comparison clocks."""
import json
import numpy as np
from threadpoolctl import threadpool_limits
import render as h
g=h.g

def main():
    provenance=json.loads((g.HERE.parent/'gsc-spectral-pulses/speech-overlay/exposure.json').read_bytes())['sources']
    books=g.tables(g.WORK/'public.bin')
    ranks={}; cache={}
    rows={}
    cuts_by_name={'nov28-cf32':[(6,12),(57,76),(95,114)],'nov27-3205':[(2.4,14.4),(14.4,26.4)],
                  '3205-diversity':[],'6140-diversity':[]}
    for n,times in cuts_by_name.items():
        meta=provenance[n]
        path=g.ROOT/meta['path']
        if g.digest(path)!=meta['sha256']:raise ValueError(f'Different reception: {n}')
        with np.load(path,allow_pickle=False) as z:
            w,m=(z[k].reshape(-1,33) for k in ('direct_octets','direct_octet_mask'))
            coords=np.repeat(z['ticks'],20)*20+np.tile(np.arange(20),len(z['ticks']))
        origin=meta['native_origin']
        seen=m[:,0]
        selected=np.zeros(len(w),bool)
        for i,(a,b) in enumerate(zip(w,m)):
            key=g.key(a,b)
            if key is None or key[0]!=1:continue
            if key not in cache:cache[key]=g.describe(key,books,ranks)
            selected[i]=cache[key]['joint_signed_norm']>1e-6
        intervals=[]
        for lo,hi in times:
            which=(coords>=origin+round(lo*50))&(coords<origin+round(hi*50))
            intervals.append(dict(receiver_seconds=[lo,hi],observed_words=int(seen[which].sum()),signed_words=int(selected[which].sum())))
        rows[n]=dict(projection_sha256=meta['sha256'],origin=origin,observed_words=int(seen.sum()),signed_words=int(selected.sum()),intervals=intervals)
    with (h.WORK/'air-coverage.json').open('x') as fd:json.dump(rows,fd,indent=2);fd.write('\n')

if __name__=='__main__':
    with threadpool_limits(1):main()
