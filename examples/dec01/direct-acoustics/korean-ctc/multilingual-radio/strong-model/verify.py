"""Count all exact time-coincident pairs directly, before occurrence assignment."""
from collections import Counter
import json
from pathlib import Path
import unicodedata

import readback as study

def parsed(path,seconds):
    doc=json.loads(path.read_bytes().decode('utf8','surrogateescape'),strict=False)
    words=[]
    for row in doc['transcription']:
        lexemes=[(x['text'].encode('utf8','surrogateescape'),x['offsets']) for x in row['tokens'] if x['id']<50257]
        accumulated=b''.join(piece for piece, _ in lexemes)
        offsets=[]
        for piece, span in lexemes:
            offsets.extend([span]*len(piece))
        position=0
        for block in accumulated.split():
            left=accumulated.index(block,position)
            right=left+len(block)-1
            position=right+1
            text=''.join(c for c in unicodedata.normalize('NFC',block.decode('utf-8','replace')) if '가'<=c<='힣')
            mid=(offsets[left]['from']+offsets[right]['to'])/2000
            if text and 0<=mid<seconds:
                words.append((text,mid))
    return words

def run():
    files=study.OUT
    seal=study.read(study.base.checked(files/'hypotheses.json','f36b1bf696056afac0d990b5193f32aadb5a5862600c7400b0f789c649a2d7e8'))
    result={}
    for a,b in study.WINDOWS:
        length=b-a
        result[a]={}
        for lang in study.MODES:
            def words(key):
                meta=seal['files'][key][lang]
                return parsed(study.base.checked(files/meta['file'],meta['sha256']), length)
            ordered=words(f'drm-{a}')
            am=words(f'am-{a}')
            counts=Counter(w for w,t in ordered)
            n_possible={}
            for key, seq in [('matched',ordered), ('half_rotated',[(w,(t+length/2)%length) for w,t in ordered]),
                             ('reversed',words(f'drm-{a}-reverse')),('exchanged',words('drm-95' if a==57 else 'drm-57'))]:
                n_possible[key]=sum(aw==dw and abs(at-dt)<=1 for aw,at in am for dw,dt in seq)
            result[a][lang]=dict(receiver_count=len(ordered),distinct_receiver_words=len(counts),
                largest_receiver_repetition_count=max(counts.values(),default=0),am_count=len(am),all_eligible_pairs=n_possible)
    return dict(hypotheses_sha256=study.base.digest(files/'hypotheses.json'),script_sha256=study.base.digest(Path(__file__)),
        definition='All matching word/time pairs before one-to-one assignment; zero certifies zero potential assignments.',intervals=result)

if __name__=='__main__':
    import argparse
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('fresh_output',type=Path)
    study.save(p.parse_args().fresh_output,run())
