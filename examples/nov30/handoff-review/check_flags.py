import numpy as np, sys
sys.path.insert(0,'.')
from load import *
from evs_candidates import CandidateDecoder, unmask_group, CORE_NAMES
G, KS = load_groups()
fr = group_frames_from_du(G[TARGET])
M = claim_mask()
known_all = np.ones((4,11),bool)
plain = unmask_group(fr, M, known_all)
# sanity: role0 & role1 j0..4 from our CRC keys
ks16 = KS[TARGET][0]
assert bytes(M.reshape(-1)[:16]) == bytes(ks16), 'ks16 mismatch'
prev = group_frames_from_du(G[TARGET-1]) if TARGET-1 in G else None
def hist():
    c = TARGET-1
    f = group_frames_from_du(G[c]); m,k = known_mask_from_text(KS[c][0])
    p = unmask_group(f, m, k); good = np.zeros(60,bool); good[0::4]=True
    return p, good
with CandidateDecoder(rate=48000) as dec:
    hp, hg = hist(); dec.feed(hp, hg)
    variants = {}
    variants['claimed_all4'] = (plain, np.ones(60,bool))
    g = np.zeros(60,bool); g[0::4]=True; variants['role0_only'] = (plain, g)
    res = dec.eval(np.stack([v[0] for v in variants.values()]), np.stack([v[1] for v in variants.values()]))
    for name, (k, d) in zip(variants, enumerate(res.diag)):
        d = res.diag[k]
        flagged = [(i, int(d['bfi_out'][i]), int(d['ber_detect'][i])) for i in range(60) if variants[name][1][i] and (d['bfi_out'][i] or d['ber_detect'][i])]
        print(name, 'status', res.status[k], 'supplied', int(variants[name][1].sum()), 'flagged', len(flagged), flagged[:10], 'clip', int(d['clip_count'].sum()))
    d = res.diag[0]
    print('per-frame core/coder (claimed):')
    print(' '.join('%d:%s/%d' % (i, CORE_NAMES.get(int(d['core'][i]),'?'), int(d['coder_type'][i])) for i in range(60)))
    np.save('pcm_claimed_all4.npy', res.pcm[0]); np.save('pcm_role0_only.npy', res.pcm[1])
