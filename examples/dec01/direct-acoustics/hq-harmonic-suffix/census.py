"""Read mode evidence and suffix receipts only from known KCBS native projections."""
from argparse import ArgumentParser
from hashlib import file_digest
import json
from pathlib import Path

import numpy as np

HERE=Path(__file__).resolve().parent
BASE=HERE.parents[3]/'work/dec02-spectrum'
COLS=np.arange(33)%3!=1
SOURCES={**{n+'-final':'receiver/'+n+'-transition' for n in ['3205','6140','nov19','nov28']},
 'nov27-3205-long':'long-broadcast/receiver','nov28-3205-long':'nov28-3205-long/receiver',
 'nov19-170052':'nov19-170052/receiver','nov19-170940':'nov19-duet/receiver',
 'nov27-061722-3205':'music-period-trajectory/bass-synthesis/real-crop/radio',
 'nov27-061722-6140':'music-period-trajectory/bass-synthesis/6140-crop/radio',
 'nov28-6140-100239':'simulcast-validation/receiver','paired-3205-cf32':'paired-cf32/native',
 'edogawa-6140-peer':'edogawa-6140/receiver'}


def sha(p):
    with p.open('rb') as f:return file_digest(f,'sha256').hexdigest()


def tally(file):
    with np.load(file,allow_pickle=False) as z:
        tick,d,m=z['ticks'],z['direct_octets'],z['direct_octet_mask']
    if np.any(m[:,:,~COLS]) or np.any(d[~m]):
        raise ValueError('Unexpected hidden slot values')
    mode=m[:,:,0]
    full=m[:,:,COLS].all(axis=2)
    word=d[:,:,0]
    rr,ss=np.where(mode&(word==0xf9))
    return dict(projection_sha256=sha(file),observed_mode_slots=int(mode.sum()),
                complete_direct_slots=int(full.sum()),mode_counts={
                format(k,'02X'):int(np.sum(mode&(word==k))) for k in range(0xf8,0xfc)},
                f9_coordinates=[dict(tick=int(tick[i]),slot=int(j),complete_direct=bool(full[i,j]),
                    octet32_observed=bool(m[i,j,32]),octet32=int(d[i,j,32]) if m[i,j,32] else None)
                    for i,j in zip(rr,ss)])


def run(dest):
    by_source={}
    for key,where in SOURCES.items():
        root=BASE/where
        report_path=root/'report.json'
        r=json.loads(report_path.read_bytes())
        services=[s['service_id'] for s in r['services']]
        signals={}
        for name,rec in [('primary',r),('combined',r.get('diversity',{}))]:
            if 'direct_slots' in rec:
                if services!=['A00002']:
                    raise ValueError('Cannot assign a projection to this service')
                signals[name]=tally(root/rec['direct_slots']['file'])
        by_source[key]=dict(receiver=where,services=services,receiver_report_sha256=sha(report_path),
                            iq_sha256=sha(Path(r['source'])),passes=signals)
    doc=dict(protocol_sha256=sha(HERE/'protocol.md'),scorer_sha256=sha(Path(__file__)),sources=by_source)
    with dest.open('x') as f:json.dump(doc,f,indent=2);f.write('\n')


if __name__=='__main__':
    p=ArgumentParser(description=__doc__);p.add_argument('new_result',type=Path)
    run(p.parse_args().new_result)
