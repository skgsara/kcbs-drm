"""Check the archived 16 recording-2 donor bandwidths from directly received mode octets."""
import argparse
from collections import Counter
import json
from pathlib import Path
import numpy as np
import study
from prepare_seoul import REGISTRY


def run(out):
    root=study.FIELD/'speaker-diversity/donors'
    roster=json.loads(study.checked(root/'manifest.json',REGISTRY).read_bytes())
    short=study.FIELD/'spectrum-trajectory/donors/manifest.json'
    prior=json.loads(short.read_bytes())['sources']
    results={}
    for name in roster['familiar']+roster['fresh']:
        src=root/name
        m=json.loads(study.checked(src/'manifest.json',roster['source_manifests'][name]).read_bytes())
        if m['recording_number']!=2 or m['source_seconds']!=[240,480]:
            raise ValueError('unexpected original source extent')
        with np.load(study.checked(src/'features.npz',m['files']['features.npz']),allow_pickle=False) as z:
            words=z['words']
            if words.shape!=(12000,33) or np.any(words[:,~study.DIRECT]):
                raise ValueError('unavailable source octet filled or changed donor length')
            b=study.BANDS[words[:,0]>>3]
        earlier=Counter(b[:6000]);full=Counter(b)
        if dict(earlier)!=prior[name]['bandwidth']:
            raise ValueError('archived temporal-model census differs')
        results[name]=dict(seconds_240_360=dict(earlier),seconds_240_480=dict(full))
    cohorts={}
    for label in ['seconds_240_360','seconds_240_480']:
        total=sum((Counter(x[label]) for x in results.values()),Counter())
        cohorts[label]=dict(counts=dict(total),swb_fraction=total['SWB']/total.total(),
                            majority_swb=sum(x[label].get('SWB',0)>.5*sum(x[label].values()) for x in results.values()))
    study.save(out,dict(speakers=results,summary=cohorts,registry_sha256=REGISTRY,prior_sha256=study.digest(short)))
if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('out',type=Path)
    run(parser.parse_args().out)
