"""For each hidden byte, swap in all 256 values (others at the claimed key); count flag-free decodes.
Also record per-candidate PCM distance from the claimed decode for the zero-flag alternatives."""
import numpy as np, sys, json
sys.path.insert(0,'.')
from load import *
from evs_candidates import CandidateDecoder, unmask_group, KEYED
G, KS = load_groups()
fr = group_frames_from_du(G[TARGET]); M = claim_mask()
plain = unmask_group(fr, M, np.ones((4,11),bool))
c = TARGET-1; f = group_frames_from_du(G[c]); m,k = known_mask_from_text(KS[c][0])
hp = unmask_group(f, m, k); hg = np.zeros(60,bool); hg[0::4]=True
hidden = [(1,j) for j in range(5,11)] + [(2,j) for j in range(11)] + [(3,j) for j in range(10)]
out = []
with CandidateDecoder(rate=16000) as dec:
    dec.feed(hp, hg)
    for (r,j) in hidden:
        cands = np.repeat(plain[None], 256, 0)
        delta = np.arange(256, dtype=np.uint8)            # XOR offset from the claimed byte
        cands[:, r::4, 1+KEYED[j]] ^= delta[:, None]
        res = dec.eval(cands, np.ones((256,60),bool))
        d = res.diag
        bad = (d['bfi_out'] != 0) | (d['ber_detect'] != 0)
        nflag = bad.sum(1)
        zero = np.where(nflag == 0)[0]
        ref = res.pcm[0].astype(np.float64)
        dist = {int(v): float(np.abs(res.pcm[v].astype(np.float64)-ref).mean()) for v in zero}
        identical = [v for v in zero if v and dist[v] == 0.0]
        row = dict(role=r, j=j, claimed=int(M[r,j]), n_zero_flag=int(len(zero)), n_identical_pcm=len(identical),
                   flagged_frames_hist=np.bincount(nflag, minlength=16)[:16].tolist(),
                   zero_flag_values=[int(M[r,j]^v) for v in zero][:300],
                   mean_abs_pcm_diff_zero_flag=sorted(dist.values())[:10])
        out.append(row)
        print(r, j, 'claimed %02x' % M[r,j], 'zero-flag values:', len(zero), 'identical PCM:', len(identical), flush=True)
json.dump(out, open('byte_sweep.json','w'), indent=1)
