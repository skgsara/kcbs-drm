"""Independently check all cluster and permutation counts using unsorted pairwise offsets."""
import argparse
import itertools
import json
from pathlib import Path
from hashlib import sha256

import numpy as np


def count(times, elapsed):
    # At each track and draw, count neighbours above every independently chosen anchor.
    origins=times[None,:,:]-elapsed[:,None,:]
    best=np.zeros(origins.shape[:2],dtype='i2')
    for i in range(origins.shape[2]):
        dist=origins-origins[:,:,i,None]
        best=np.maximum(best,((dist>=0)&(dist<=15)).sum(axis=2))
    return best


def hist(vals):
    k,n=np.unique(vals,return_counts=True)
    return dict(zip(map(str,k),map(int,n)))


def check(folder,result):
    locpath=folder/'locations.json'
    loc=json.loads(locpath.read_bytes())
    summary=json.loads((folder/'result.json').read_bytes())
    assert sha256(locpath.read_bytes()).hexdigest()==summary['locations_sha256']
    names=['170940','173139']
    tracks=names+[f'W{i:02d}' for i in range(1,19)]
    elapsed={};times={};rows={}
    for name in names:
        rec=loc['captures'][name]
        elapsed[name]=np.array(rec['elapsed_words'])
        times[name]=np.array([[r['reference_word'] for r in rec['panel'][t]['best']] for t in tracks])
        expected=summary['captures'][name]
        direct=count(times[name],elapsed[name][None,:])[0]
        np.testing.assert_array_equal(direct,[expected['per_track_counts'][t] for t in tracks])
        far_counts={}
        for i,t in enumerate(tracks):
            entry=rec['panel'][t]
            original=times[name][i]-elapsed[name]
            # Independently enumerate all inclusion-maximal sets by choosing both endpoints.
            candidates={(min(a,b),max(a,b)) for a in original for b in original if abs(a-b)<=15}
            cap=direct[i]
            spans=sorted((lo,hi) for lo,hi in candidates if np.sum((original>=lo)&(original<=hi))==cap)
            recorded=[(d['low'],d['high']) for d in entry['clock']['clocks']]
            assert spans==recorded
            low,high=spans[0]
            outside=original[(original<low-200)|(original>high+200)]
            orig_far=max([sum((outside>=a)&(outside<=a+15)) for a in outside],default=0)
            assert orig_far==entry['distant_original_best']['maximum']
            alternative=np.array(entry['forced_distant_best_reference_words'])
            assert np.all((alternative-elapsed[name]<low-200)|(alternative-elapsed[name]>high+200))
            rerank=count(alternative[None,:],elapsed[name][None,:])[0,0]
            assert rerank==entry['forced_distant_clock']['maximum']
            far_counts[t]=int(rerank)
        named=rec['panel'][name]['clock']['clocks'][0]['query_starts']
        info={}
        for e in named:
            j=rec['elapsed_words'].index(e)
            rank=1+sum(rec['panel'][t]['best'][j]['score']>rec['panel'][name]['best'][j]['score'] for t in tracks)
            info[str(e)]=rank
        rows[name]=dict(correct_performance_rank_for_each_clock_member=info,
                        independently_recounted_20_tracks=True,distant_retrievals_excluded_for_all_tracks=True)
    first=names[0]
    exact=np.array(list(itertools.permutations(elapsed[first])))
    h=hist(count(times[first],exact).max(axis=1))
    assert h==summary['captures'][first]['exact_720']['panel_max_histogram']
    rng=np.random.Generator(np.random.PCG64(2026120411))
    joint=[]
    for start in range(0,9999,128):
        cases={n:[] for n in names}
        for _ in range(min(128,9999-start)):
            for n in names:
                cases[n].append(rng.permutation(elapsed[n]))
        m=[count(times[n],np.asarray(cases[n])).max(axis=1) for n in names]
        joint.extend(np.maximum(*m).tolist())
    assert hist(joint)==summary['joint_9999_max_histogram']
    for n in names:
        r=summary['captures'][n]
        ge=sum(v>=r['named_count'] for v in joint)
        assert r['mc_joint_p']==(ge+1)/10000
    with result.open('x') as f:
        json.dump(dict(locations_sha256=summary['locations_sha256'],exact_720_panel_hash_verified=True,
                       joint_9999_histogram=hist(joint),captures=rows),f,indent=2)
        f.write('\n')


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('primary',type=Path)
    p.add_argument('new_result',type=Path)
    a=p.parse_args()
    check(a.primary,a.new_result)
