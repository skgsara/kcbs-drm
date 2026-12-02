"""Compare sealed unprompted Korean word timings without changing the clock."""
from collections import defaultdict
from itertools import product
from math import floor
import re
import unicodedata
from hashlib import sha256

from recognize import HERE, WORK, PROTO, read, checked, digest, save

OFFSETS = (0,-5,5,-15,15,-24,24)
HALVES = ((0.,98.4),(98.4,196.8),(0.,196.8))


def clean(text):
    text=unicodedata.normalize('NFC',text).strip()
    while text and unicodedata.category(text[0]).startswith('P'):
        text=text[1:]
    while text and unicodedata.category(text[-1]).startswith('P'):
        text=text[:-1]
    return text if re.fullmatch('[가-힣]+',text) else ''


def load(which, seal_dir=HERE, raw_dir=WORK):
    seal=read(seal_dir/f'{which}.json')
    if seal['protocol']!=PROTO:
        raise ValueError('Changed protocol')
    raw=read(checked(raw_dir/f'{which}.json',seal['raw_sha256']))
    runs=[(start*.02,(start+count)*.02) for start,count in seal['received_ranges']]
    words=defaultdict(list)
    counts=defaultdict(lambda: defaultdict(list))
    for idx,chunk in raw['chunks'].items():
        start,stop=chunk['center']
        left,right=chunk['left'],chunk['right']
        for model in ('ctc','vosk','whisper'):
            for r in chunk['tokens'].get(model,[]):
                lo,hi=left+r[0],left+r[1]
                t=(lo+hi)/2
                w=clean(r[2])
                if not start<=t<stop:
                    continue
                counts[model]['core_words'].append(t)
                if not w or lo<left+.25 or hi>right-.25 or lo>hi:
                    continue
                if which=='query' and not any(lo>=a+.10 and hi<=b-.10 for a,b in runs):
                    continue
                counts[model]['supported_hangul'].append(t)
                if len(w)<2 or (model=='vosk' and r[3]<.70):
                    continue
                words[model].append((w,t))
                counts[model]['eligible_multisyllabic'].append(t)
    return words,counts


def index(records,lo,hi,offset):
    groups=defaultdict(list)
    for word,t in records:
        t-=offset
        if lo<=t<hi:
            groups[word].append(t)
    return groups


def match(indexes, rolesets):
    """Unique occurrence per side and engine, including alternative corroborating engines."""
    candidates=[]
    for roles in rolesets:
        common=set.intersection(*(set(indexes[r]) for r in roles))
        for word in common:
            for times in product(*(indexes[r][word] for r in roles)):
                spread=max(times)-min(times)
                if spread<=.5:
                    candidates.append((spread,times[0],word,tuple(zip(roles,times))))
    used=set()
    accepted=[]
    for _,t,word,occ in sorted(candidates):
        keys={(role,word,time) for role,time in occ}
        if used.isdisjoint(keys):
            used.update(keys)
            accepted.append((word,t))
    return accepted


def summary(events):
    return dict(events=len(events),spellings=len(set(w for w,_ in events)),
                ten_second_blocks=len(set(floor(t/10) for _,t in events)))


def gated(summary_at, controls, need):
    return (summary_at['spellings']>=need and summary_at['ten_second_blocks']>=2
            and summary_at['events']>max(controls))


def run():
    checked(HERE/'protocol.md',PROTO)
    archive_seal=read(HERE/'archive.json')
    checked(HERE/'query.json',archive_seal['query_seal'])
    receiver,rc=load('query')
    archive,ac=load('archive')
    hashed={role:{model:[[sha256(w.encode()).hexdigest(),t] for w,t in entries]
                  for model,entries in models.items()} for role,models in [('receiver',receiver),('archive',archive)]}
    save(HERE/'eligible.json',hashed)
    panels={}
    for left,right in HALVES:
        offsets={}
        counts={}
        for role,c in [('receiver',rc),('archive',ac)]:
            counts[role]={m:{k:sum(left<=t<right for t in ts) for k,ts in cols.items()} for m,cols in c.items()}
        for shift in OFFSETS:
            models={f'r-{m}':index(receiver[m],left,right,0) for m in ('ctc','vosk')}
            models.update({f'a-{m}':index(archive[m],left,right,shift) for m in ('ctc','vosk','whisper')})
            models['anchor-whisper']=index(archive['whisper'],left,right,0)
            arma=[('anchor-whisper','a-'+m) for m in ('ctc','vosk')]
            archive_only=match(models,arma)
            strict=match(models,[('r-ctc','r-vosk','a-whisper','a-'+m) for m in ('ctc','vosk')])
            pair_roles=[('r-'+a,'a-'+b) for a in ('ctc','vosk') for b in ('ctc','vosk','whisper')]
            pairs={','.join(rs):len(match(models,[rs])) for rs in pair_roles}
            archive_pairs={','.join(rs):len(match(models,[rs])) for rs in arma}
            cross_three={m:len(match(models,[('r-'+m,'a-whisper','a-'+n) for n in ('ctc','vosk')])) for m in ('ctc','vosk')}
            offsets[shift]=dict(strict=summary(strict),paired=pairs,any_receiver_with_two_archive=cross_three,
                                archive_eligible={m:sum(map(len,models['a-'+m].values())) for m in ('ctc','vosk','whisper')},
                                archive_only=summary(archive_only),archive_pair_counts=archive_pairs)
            if shift==0:
                offsets[0]['receiver_pair']=summary(match(models,[('r-ctc','r-vosk')]))
                offsets[0]['strict_matches']=[dict(spelling_sha256=sha256(w.encode()).hexdigest(),native_mid_s=t) for w,t in strict]
        passed={k:gated(offsets[0][k],[offsets[s][k]['events'] for s in OFFSETS[1:]],n)
                for k,n in (('strict',2),('archive_only',3))}
        panels[f'{left:g}-{right:g}']=dict(counts=counts,offset_seconds=offsets,gate=passed)
    result=dict(protocol=PROTO,receiving=digest(HERE/'query.json'),archive=digest(HERE/'archive.json'),
                scorer=digest(HERE/'score.py'),eligible=digest(HERE/'eligible.json'),panels=panels)
    save(HERE/'results.json',result)
    for key,data in panels.items():
        print(key,data['gate'],data['offset_seconds'][0],flush=True)


if __name__=='__main__':
    run()
