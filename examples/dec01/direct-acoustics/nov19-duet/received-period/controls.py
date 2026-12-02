"""Test each November 19 reception mask against two known November 27 locations."""
from pathlib import Path
import numpy as np

from search import Match, arrays, best, range_query
from study import ALBUM, HERE, MUSIC, WORK, PROTO, checked, digest, read, save


def main():
    forecast=read(WORK/'queries.json')
    source_record=read(checked(ALBUM/'queries.json',digest(MUSIC/'album-acoustics/queries.json')))['queries']
    track_record=read(checked(ALBUM/'features.json',digest(MUSIC/'album-acoustics/features.json')))['tracks']
    tracks={str(row['track']):arrays(ALBUM/'features',row) for row in track_record if row['track'] in (1,7)}
    controls={name:arrays(ALBUM,source_record['3205-'+name]) for name in ('primary','disjoint')}
    results={}
    for source,rec in forecast['sources'].items():
        with np.load(checked(WORK/rec['query_file'],rec['query_sha256']),allow_pickle=False) as z:
            measured={k:z[k] for k in z.files}
        rows=[]
        for item in rec['windows']:
            if not item['eligible']:
                rows.append(dict(**item,qualified=False,known_source=[]))
                continue
            start=item['relative_start_word']
            actual=range_query(measured,start,start+500)
            tests=[]
            for name,expected in [('primary',127.253),('disjoint',140.253)]:
                sample=range_query(controls[name],0,500)
                # Simulate the new IQ mask on an independently acquired, known source.
                q=dict(rhythm=sample['rhythm'],valid=actual['valid'],hz=sample['hz'],
                       mask=sample['mask']&actual['observed'])
                metrics={key:Match(q,v).scores() for key,v in tracks.items()}
                m=best(metrics,item['metric'])
                enough=(item['metric']=='rhythm' or int(q['mask'].sum())>=30)
                tests.append(dict(passage=name,expected_seconds=expected,support=int(q['mask'].sum()),
                                  result=m,passed=bool(enough and m['track']=='1' and abs(m['start_seconds']-expected)<=.30)))
            rows.append(dict(**item,qualified=all(v['passed'] for v in tests),known_source=tests))
        results[source]=rows
    save(WORK/'controls.json',dict(protocol_sha256=PROTO,queries_sha256=digest(WORK/'queries.json'),
                                   search_sha256=digest(HERE/'search.py'),control_sha256=digest(Path(__file__)),
                                   album_features_sha256=digest(ALBUM/'features.json'),results=results))
    print({k:(sum(v['qualified'] for v in rows),len(rows)) for k,rows in results.items()})


if __name__=='__main__':
    main()
