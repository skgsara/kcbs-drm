"""Independent real-donor and synthetic checks of spectral model loss, gradients and sampling."""
import argparse
from pathlib import Path
from unittest.mock import patch

import numpy as np
from scipy.special import logsumexp, xlogy
from threadpoolctl import threadpool_limits

import network as net
import train
from network import h

HERE = Path(__file__).resolve().parent
GROUPS = (slice(0,19), slice(19,40), slice(40,68))
CONTEXT = (-4,-2,0,2,4)
SEED = 48319


def smoothed_teacher(post, odds):
    # Compute an explicit five-point weighted mean at every index, including both boundaries.
    post = np.vstack((post, post[-1])).astype(float)
    odds = np.r_[odds,odds[-1]].astype(float)
    strength = .15 + .85/(1+np.exp(-odds))
    indices = np.clip(np.arange(len(post))[:,None]+np.arange(-2,3), 0, len(post)-1)
    kernel = np.array([1,2,3,2,1])/9.
    weights = kernel*strength[indices]
    return np.einsum('nw,nwk->nk',weights,post[indices])/weights.sum(1)[:,None], weights.sum(1)


def independent_loss(x, base, truth, post, confidence, w, probe, auxiliary):
    hidden = np.tanh(np.einsum('ntd,dh->nth',x,w['w1'])+w['b1'])
    candidate = base.copy()
    candidate[:,:,1:] += 3*np.tanh(np.einsum('nth,hc->ntc',hidden,w['w2'])+w['b2'])
    center = np.arange(4, 36)
    residual = candidate[:,center,1:]-truth[:,:,1:]
    spectral = np.mean(residual**2)
    delta = np.mean((residual[:,1:]-residual[:,:-1])**2)
    gathered = np.take(candidate, center[:,None]+np.array(CONTEXT), axis=1).reshape(len(x),32,120)
    clipped = np.clip(gathered,-5,5)
    hp = np.tanh(np.einsum('ntc,ch->nth',clipped,probe['w1'])+probe['b1'])
    logits = np.einsum('nth,hu->ntu',hp,probe['w2'])+probe['b2']
    families = []
    for group in GROUPS:
        logs = logits[:,:,group]-logsumexp(logits[:,:,group],axis=2,keepdims=True)
        q = post[:,:,group]
        per_item = np.sum(xlogy(q,q) - q*logs, axis=2)
        families.append(float(np.average(per_item,weights=confidence)))
    return (float(spectral + .4*delta + auxiliary*np.mean(families)), families,
            int(np.count_nonzero(np.abs(gathered)>5)))


def test_math():
    data = train.block('s01','part-0','small','small')
    folder = net.WORK/'teacher/s01'
    ledger = h.read(folder/'small.json')
    with np.load(h.check(folder/'small.npz',ledger['posterior_file_sha256'])) as f:
        post, odds = f['posterior'], f['activity']
        target, confidence = smoothed_teacher(post,odds)
    teacher_difference = float(np.max(np.abs(target-data['post'])))
    confidence_difference = float(np.max(np.abs(confidence-data['confidence'])))
    assert teacher_difference<2e-6 and confidence_difference<2e-6
    assert data['x'].shape == (3000,5*24+117+117+48)
    # Expose repeated physical native rows and repeated 40-word sequences to the Jacobian.
    starts = np.array([103,103,110,288])
    sample_ids = starts[:,None] + np.arange(-4,36)
    central_ids = sample_ids[:,4:-4]
    x_data = data['x'].astype(float)
    target_data = data['target'].astype(float)
    mean = target_data[10:-10].mean(0)
    sd = np.maximum(.3,target_data[10:-10].std(0))
    x = np.clip((x_data[sample_ids]-x_data[10:-10].mean(0))/np.maximum(.1,x_data[10:-10].std(0)),-5,5)
    base = (data['base'][sample_ids].astype(float)-mean)/sd
    truth = (target_data[central_ids]-mean)/sd
    q = data['post'][central_ids].astype(float)
    conf = data['confidence'][central_ids].astype(float)
    rng = np.random.default_rng(SEED)
    weights = {k:v.astype(float) for k,v in net.initial(402,23,423,False).items()}
    probe = {k:v.astype(float) for k,v in net.initial(120,68,948,False).items()}
    # Use separate real donor bases with an artificial high magnitude to exercise the clipping Jacobian.
    base[2,0::4,15] += 7.
    records = []
    for aux in (0., .35):
        def forward():
            return independent_loss(x,base,truth,q,conf,weights,probe,aux)
        ours, families, clips = forward()
        value, grads = net.receiver_step(x,base,truth,q,conf,weights,probe,aux)
        assert abs(ours-value)<1e-10
        max_relative, max_absolute = 0., 0.
        for name, matrix in weights.items():
            original = matrix.copy()
            directions = [rng.normal(size=matrix.shape)]
            coordinate = np.zeros_like(matrix)
            coordinate.flat[np.argmax(np.abs(grads[name]))] = 1
            directions.append(coordinate)
            for direction in directions:
                direction /= np.linalg.norm(direction)
                eps = 1e-5
                matrix[:] = original + eps*direction
                upward = forward()[0]
                matrix[:] = original - eps*direction
                downward = forward()[0]
                matrix[:] = original
                finite = (upward-downward)/(2*eps)
                exact = float(np.sum(direction*grads[name]))
                err = abs(finite-exact)
                relative = err/max(abs(finite),abs(exact),1e-5)
                max_absolute = max(max_absolute,err)
                max_relative = max(max_relative,relative)
        assert max_absolute<2e-8 and max_relative<3e-5 and clips>0
        # Repeating the same sequence does not change normalized loss or any gradient.
        one = [a[:1] for a in (x,base,truth,q,conf)]
        twice = [np.repeat(a,2,axis=0) for a in one]
        a, ga = net.receiver_step(*one,weights,probe,aux)
        b, gb = net.receiver_step(*twice,weights,probe,aux)
        duplicate_error = max(float(np.max(np.abs(ga[k]-gb[k]))) for k in ga)
        assert abs(a-b)<1e-12 and duplicate_error<1e-12
        records.append(dict(auxiliary=aux, family_kl=families, loss=value, forward_error=abs(ours-value),
                            probe_items_beyond_clip=clips, measured_directions=8, max_gradient_absolute_error=max_absolute,
                            max_gradient_relative_error=max_relative, repeated_sequence_gradient_difference=duplicate_error))
    return dict(speaker='s01', isolated_fitting_words=len(x_data), small_teacher_file_sha256=ledger['posterior_file_sha256'],
                feature_receipt_sha256=h.digest(net.WORK/'boundary/s01/small/features.json'), rng_seed=SEED,
                receiver_columns=x.shape[2], predicted_coefficients=weights['w2'].shape[1], probe_input_columns=probe['w1'].shape[0],
                context_offsets=CONTEXT, family_sizes=[19,21,28], sampled_words_per_sequence=x.shape[1],
                learning_words_per_sequence=len(central_ids[0]), distinct_native_words=int(np.unique(sample_ids).size),
                read_native_words=int(sample_ids.size), independently_smoothed_teacher_max_error=teacher_difference,
                independent_smoothed_confidence_max_error=confidence_difference, checks=records)


def test_sampling(size):
    counts = {}
    calls = []
    def simulated(speaker, part, teacher, prefix=None):
        length = 12000
        # Synthetic values only; actual production bounds and rows come from train.training_bank.
        v=np.zeros((length,1),'f4')
        calls.append((speaker,part,teacher,prefix))
        return dict(x=v,base=v,target=v,post=v,confidence=v[:,0],pins={})
    with patch.object(train,'block',side_effect=simulated):
        bank,_,_=train.training_bank(size)
    start, centers, shift = [], [], []
    cursor=0
    for s in range(16):
        lengths = (3000,) if size=='small' else (12000,10500)
        by_source=[]
        for length in lengths:
            use=length-20
            expected_centers=range(cursor+4,cursor+use-4)
            valid_starts=range(cursor+4,cursor+use-35)
            centers.extend(expected_centers);start.extend(valid_starts)
            shift.extend(cursor + ((i-100)%use) for i in range(use))
            by_source.append(len(valid_starts))
            cursor+=use
        counts[s]=sum(by_source)
    assert len(bank['x'])==cursor and len(set(counts.values()))==1
    np.testing.assert_array_equal(bank['centers'],centers)
    np.testing.assert_array_equal(bank['starts'],start)
    np.testing.assert_array_equal(bank['shift'],shift)
    expected_calls=[(s,'part-0','small','small') for s in net.NAMES] if size=='small' else [
            c for s in net.NAMES for c in ((s,'part-0','part-0',None),(s,'part-1','part-1','large'))]
    assert calls==expected_calls
    rng=np.random.default_rng(2026120335)
    seen=np.zeros(cursor, bool)
    for _ in range(1200):
        sample=rng.choice(bank['starts'],8)
        seen[sample[:,None]+np.arange(32)] = True
    rng=np.random.default_rng(2026120333)
    probe=np.zeros(cursor, bool)
    for _ in range(1200):
        probe[rng.choice(bank['centers'],256)] = True
    return dict(available_fitting_words=cursor, eligible_probe_centers=len(centers), eligible_receiver_starts=len(start),
                equally_weighted_speakers=len(counts), starts_per_speaker=counts[0], center_exposures=1200*8*32,
                probe_exposures=1200*256, unique_native_centers_receiver=int(seen.sum()), unique_native_centers_probe=int(probe.sum()))


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--out',type=Path,default=HERE/'numerical-check.json')
    args=p.parse_args()
    h.check(HERE/'protocol.md',net.PROTOCOL)
    h.check(HERE/'fit-boundary.md',train.BOUNDARY)
    with threadpool_limits(limits=1):
        result=dict(protocol_sha256=net.PROTOCOL,boundary_sha256=train.BOUNDARY,
                    receiver_implementation_sha256=h.digest(HERE/'network.py'),training_implementation_sha256=h.digest(HERE/'train.py'),
                    checker_sha256=h.digest(Path(__file__)),math=test_math(),sampling={s:test_sampling(s) for s in ('small','large')})
    h.write(args.out,result)
