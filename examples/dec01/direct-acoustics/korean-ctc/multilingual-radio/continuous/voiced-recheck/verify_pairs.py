"""Enumerate the prospective token pairs and four-stream strict upper bound independently."""
from hashlib import file_digest
from itertools import product
import json
from pathlib import Path
import sys
import unicodedata

HERE = Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent))
from read_continuous import OUT, WINDOWS, strong
import verify as whisper_times


def read(path, digest=None):
    if digest:
        with path.open('rb') as f:
            if file_digest(f,'sha256').hexdigest()!=digest:
                raise ValueError(f'Changed input {path}')
    return json.loads(path.read_bytes())


def normalize(word):
    return ''.join(c for c in unicodedata.normalize('NFC',word) if '가'<=c<='힣')


def run():
    folder = OUT/'voiced-recheck'
    result = read(folder/'results.json')
    am = read(OUT/'am/hypotheses.json',result['am_hypotheses'])
    audit = {}
    for name,pin in result['hypotheses'].items():
        data = read(folder/f'{name}-hypotheses.json',pin)
        audit[name] = {}
        for arm,entry in data['arms'].items():
            counts = {}
            for a,b in WINDOWS:
                candidate = entry['panels'][str(a)]['tokens']
                hypotheses = [[(normalize(w),(s+e)/2) for s,e,w in candidate[m] if 0<=(s+e)/2<b-a]
                               for m in ('ctc','vosk')]
                reference = {}
                for mode,src in am['files'][f'am-{a}']['trials'].items():
                    path = OUT/'am'/src['file']
                    with path.open('rb') as f:
                        assert file_digest(f,'sha256').hexdigest()==src['sha256']
                    reference[mode] = whisper_times.parsed(path,b-a)
                raw_pairs = [0,0]; hits = [0,0]; strict_bound = 0
                for word,t in reference['ko']:
                    if len(word)<2:
                        continue
                    near = [[u for w,u in seq if w==word and abs(t-u)<=1] for seq in (*hypotheses,reference['auto'])]
                    for m in range(2):
                        raw_pairs[m] += len(near[m])
                        hits[m] += bool(near[m])
                    strict_bound += any(max(t,*times)-min(t,*times)<=1 for times in product(*near))
                registered = result['treatments'][name]['panels'][str(a)][arm]
                assert [registered['am_whisper_matches'][m]['occurrences'] for m in ('ctc','vosk')]==hits
                assert registered['strict']['occurrences']<=strict_bound
                counts[a] = dict(all_possible_ctc_vosk_pairs=raw_pairs,matched_am_occurrences=hits,
                                 maximum_strict_before_independent_am=strict_bound)
            audit[name][arm] = counts
    with (folder/'pair-audit.json').open('x') as f:
        json.dump(dict(verifier_sha256=strong.base.digest(Path(__file__)),results=strong.base.digest(folder/'results.json'),
                       panels=audit),f,indent=2)
        f.write('\n')


if __name__=='__main__':
    run()
