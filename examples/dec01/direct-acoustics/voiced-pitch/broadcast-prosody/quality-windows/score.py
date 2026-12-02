"""Score the sealed excerpts against both independent AM sidebands at the registered clock."""
from hashlib import sha256
import sys

import numpy as np
from scipy.io import wavfile
from scipy.stats import binomtest

from freeze import AC, FIELD, FOLDER, HERE, PANELS, REG, SPEECH, checked, read, save, sha
from evaluate import load_module
from voiced_score import estoi

QUERY = 'cfa0a44686865f3b98e8c439473f3906801283ac20291459606a1fa0860e6f2e'
RATE = 32000
BRANCHES = ('lower', 'upper')


def levels(wave):
    return np.sqrt(np.mean(wave.astype(float).reshape(-1,640)**2, axis=1))


def reference_health(parts):
    lower, upper = (parts[k] for k in BRANCHES)
    identity = {k: estoi(parts[k], parts[k]) for k in BRANCHES}
    mutual = dict(lower_given_upper=estoi(upper,lower), upper_given_lower=estoi(lower,upper))
    return dict(identity=identity, mutual=mutual, reliable=min(identity.values())>.99 and min(mutual.values())>=.60)


def summary(values):
    if not len(values):
        return None
    return dict(min=float(np.min(values)), median=float(np.median(values)), max=float(np.max(values)))


def permutation_maxima(scores, eligible):
    rng = np.random.default_rng(2026112832)
    n = len(scores)
    ix = np.arange(n)
    seen = set()
    maxima = []
    counts = []
    observed_mask = eligible[ix,ix]
    observed = float(scores[ix,ix][observed_mask].max()) if np.any(observed_mask) else None
    for _ in range(499):
        while True:
            placement = rng.permutation(n)
            key = tuple(placement)
            if np.all(placement != ix) and key not in seen:
                seen.add(key)
                break
        valid = eligible[ix,placement]
        counts.append(int(valid.sum()))
        maxima.append(float(scores[ix,placement][valid].max()) if np.any(valid) else None)
    if observed is None:
        return dict(observed=None, eligible_counts=counts, maxima=maxima, p=None)
    # An empty placement cannot exceed an eligible observed score.
    exceed = sum(v is not None and v>=observed for v in maxima)
    ci = binomtest(exceed,len(maxima)).proportion_ci(method='exact')
    return dict(observed=observed, maxima=maxima, eligible_counts=counts, exceedances=exceed,
                p=(1+exceed)/(len(maxima)+1), exceedance_probability_ci95=[ci.low,ci.high])


def main():
    checked(HERE/'protocol.md', REG)
    seal = read(checked(HERE/'query.json',QUERY))
    fs, pcm = wavfile.read(checked(SPEECH,seal['speech']))
    assert fs==RATE
    delivery = read(checked(FOLDER/'report.json',seal['report']))['speech']['files'][0]
    mask = np.zeros(seal['whole_timeline_words'], bool)
    for start, count in delivery['received_ranges']:
        mask[start:start+count] = True
    sys.path.append(str(FIELD/'open-speech/python'))
    cmp = load_module('quality_windows_sidebands',AC/'simulcast-validation/sideband-reference/listening/compare.py')
    am = cmp.sidebands()

    def streams(start,end):
        n=(end-start)*RATE
        return {**{k: cmp.aligned(am[k],start,n) for k in BRANCHES},
                'listener': pcm[fs*start:fs*end]}

    panel_signals = {p:streams(*p) for p in sorted(PANELS)}
    thresholds = {k: float(np.percentile(np.concatenate([levels(v[k]) for v in panel_signals.values()]),95)*10**(-25/20))
                  for k in (*BRANCHES, 'listener')}
    whole = {}
    for (a,b),v in panel_signals.items():
        scores = {k:estoi(v[k],v['listener']) for k in BRANCHES}
        active = np.logical_and.reduce([levels(v[k])>thresholds[k] for k in v]) & mask[50*a:50*b]
        whole[f'{a}-{b}'] = dict(scores=scores, reference=reference_health(v), joint_active_cells=int(active.sum()),
                                  received=int(mask[50*a:50*b].sum()), words=50*(b-a))
    windows = seal['windows']
    segments = []
    targets = []
    activity = []
    health = []
    displaced = []
    for row in windows:
        a,b = row['start'],row['end']
        v = streams(a,b)
        y=v['listener']
        assert sha256(y.tobytes()).hexdigest()==row['signed_pcm_sha256']
        support=mask[50*a:50*b]
        assert int(support.sum())==row['received']
        segments.append(y)
        targets.append(v)
        active = {k:levels(v[k])>thresholds[k] for k in v}
        activity.append({**active,'received':support})
        health.append(reference_health(v))
        controls={}
        for d in (5,10):
            w = streams(a+d,b+d)
            ref = reference_health(w)
            scores = {k:estoi(w[k],y) for k in BRANCHES}
            joint = support & active['listener'] & np.logical_and.reduce([levels(w[k])>thresholds[k] for k in BRANCHES])
            controls[str(d)] = dict(scores=scores, min=min(scores.values()), joint_active_cells=int(joint.sum()),
                                    reference=ref, eligible=bool(ref['reliable'] and joint.sum()>=75))
        displaced.append(controls)
    n=len(windows)
    scores={k: np.zeros((n,n)) for k in BRANCHES}
    counts=np.zeros((n,n),dtype='u1')
    eligible=np.zeros((n,n),bool)
    for i in range(n):
        for j in range(n):
            for k in BRANCHES:
                scores[k][i,j]=estoi(targets[j][k],segments[i])
            joint=activity[i]['listener'] & activity[i]['received'] & activity[j]['lower'] & activity[j]['upper']
            counts[i,j]=joint.sum()
            eligible[i,j]=counts[i,j]>=75 and health[j]['reliable']
    paired=np.minimum(scores['upper'],scores['lower'])
    null=permutation_maxima(paired,eligible)
    matrix = HERE/'matrix.npz'
    np.savez_compressed(matrix, **scores, joint_cells=counts, eligible=eligible,
                        start=np.array([r['start'] for r in windows]))
    rows=[]
    for i, window in enumerate(windows):
        diag={k:float(scores[k][i,i]) for k in BRANCHES}
        strongest=max(d['min'] for d in displaced[i].values())
        rows.append(dict(start=window['start'],end=window['end'],parent=window['parent'],
                         active_cells={k:int(v.sum()) for k,v in activity[i].items()},
                         joint_active_cells=int(counts[i,i]), reference=health[i], eligible=bool(eligible[i,i]),
                         scores=diag, min=float(paired[i,i]), crossed_both=bool(paired[i,i]>=.60),
                         eligible_and_crossed=bool(eligible[i,i] and paired[i,i]>=.60),
                         exceeds_both_displacements=bool(paired[i,i]>strongest), displaced=displaced[i]))
    actual=eligible.diagonal()
    report=dict(protocol=REG,query=QUERY,scorer=sha(HERE/'score.py'),am_source=cmp.am.IQ,
                weighted_reference_verification=cmp.REFERENCE_PIN, matrix=sha(matrix),
                thresholds={**thresholds,'listener_units':'int16 PCM','am_units':'demodulated IQ units'},
                panels=whole,windows=rows,familywise=null,
                eligibility=dict(registered=n,qualified=int(actual.sum()),
                    both_active=int((counts.diagonal()>=75).sum()), references=sum(r['reliable'] for r in health),
                    all_cells=100*n,joint_active_cells=int(counts.diagonal().sum()),
                    two_side_crossings=int((paired.diagonal()>=.60).sum()),
                    qualifying_two_side_crossings=int(((paired.diagonal()>=.60)&actual).sum())),
                ranges={k:{'all':summary(v.diagonal()),'qualified':summary(v.diagonal()[actual])}
                        for k,v in {**scores,'smaller':paired}.items()})
    save(HERE/'results.json',report)


if __name__=='__main__':
    main()
