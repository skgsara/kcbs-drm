"""Replay every fixed and displaced test using hashes and timestamps alone."""
import json
from pathlib import Path
from hashlib import sha256

HERE = Path(__file__).resolve().parent


def read(name):
    return json.loads((HERE/name).read_bytes())


def digest(name):
    return sha256((HERE/name).read_bytes()).hexdigest()


def joined(arrays, combinations):
    """Anchor each word, then visit only occurrences within its time neighborhood."""
    choices=[]
    for roles in combinations:
        first,*remaining=roles
        for word,at in arrays[first]:
            partial=[[(first,at)]]
            for role in remaining:
                candidates=[(role,t) for label,t in arrays[role] if label==word and abs(t-at)<=.5]
                partial=[prefix+[item] for prefix in partial for item in candidates
                         if all(abs(item[1]-prior[1])<=.5 for prior in prefix)]
            for entry in partial:
                times=[t for _,t in entry]
                choices.append((max(times)-min(times),at,word,tuple(entry)))
    selected=set()
    hits=[]
    for _,at,word,roles in sorted(choices):
        keys={(role,word,t) for role,t in roles}
        if not keys.intersection(selected):
            selected.update(keys)
            hits.append((word,at))
    return hits


def run():
    results=read('results.json')
    for member,key in [('protocol.md','protocol'),('query.json','receiving'),('archive.json','archive'),('eligible.json','eligible'),('score.py','scorer')]:
        assert digest(member)==results[key]
    assert read('archive.json')['query_seal']==digest('query.json')
    full=read('eligible.json')
    counts=0
    for bounds,row in results['panels'].items():
        lo,hi=map(float,bounds.split('-'))
        for shift,rec in row['offset_seconds'].items():
            s=int(shift)
            def inside(arr,lag):
                return [(w,t-lag) for w,t in arr if lo<=t-lag<hi]
            arms={f'r-{m}':inside(v,0) for m,v in full['receiver'].items()}
            arms.update({f'a-{m}':inside(v,s) for m,v in full['archive'].items()})
            arms['anchor-whisper']=inside(full['archive']['whisper'],0)
            assert {m:len(arms['a-'+m]) for m in full['archive']} == rec['archive_eligible']
            if s == 0:
                receiver_hits = joined(arms, [['r-ctc','r-vosk']])
                receiver_summary = dict(events=len(receiver_hits), spellings=len({w for w,_ in receiver_hits}),
                                       ten_second_blocks=len({int(t//10) for _,t in receiver_hits}))
                assert receiver_summary == rec['receiver_pair']
            for field in ('paired','archive_pair_counts'):
                for roles,expected in rec[field].items():
                    assert len(joined(arms,[roles.split(',')]))==expected
                    counts+=1
            for m,n in rec['any_receiver_with_two_archive'].items():
                assert len(joined(arms,[['r-'+m,'a-whisper','a-'+k] for k in ('ctc','vosk')]))==n
                counts+=1
            for name,roles in [('strict',[['r-ctc','r-vosk','a-whisper','a-'+k] for k in ('ctc','vosk')]),
                               ('archive_only',[['anchor-whisper','a-'+k] for k in ('ctc','vosk')])]:
                hits=joined(arms,roles)
                assert len(hits)==rec[name]['events'] and len({w for w,_ in hits})==rec[name]['spellings']
                assert len({int(t//10) for _,t in hits})==rec[name]['ten_second_blocks']
                counts+=1
        for name, minimum in [('strict',2),('archive_only',3)]:
            fixed = row['offset_seconds']['0'][name]
            displaced = [rec[name]['events'] for shift,rec in row['offset_seconds'].items() if int(shift)]
            passed = fixed['ten_second_blocks'] >= 2 and fixed['spellings'] >= minimum and fixed['events'] > max(displaced)
            assert passed == row['gate'][name]
    print(f'{counts} event comparisons agree across all halves, full span and seven clocks.')


if __name__=='__main__':
    run()
