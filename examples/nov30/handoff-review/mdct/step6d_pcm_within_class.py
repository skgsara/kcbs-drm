"""Step 6d: the step-5c PCM continuity measures for every value of the pulse-identical j10 sets
(role 1 j10 e0..e7, role 2 j10 40..47) -- can PCM continuity pick a member of the class?
   python3 work/handoff-check/mdct/step6d_pcm_within_class.py"""
import numpy as np
from common import Setup, PulseProbe, dump_json
from step5c_pcm import measures, RATE
from evs_candidates import CandidateDecoder

out = {}
with PulseProbe() as pp:
    S = Setup(pp)
with CandidateDecoder(rate=RATE, jobs=2) as dec:
    dec.feed(S.hist, S.hgood)
    for r, vals in ((1, list(range(0xe0, 0xe8))), (2, list(range(0x40, 0x48)))):
        m = np.repeat(S.M[None], len(vals), 0)
        m[:, r, 10] = vals
        cand = np.repeat(S.fr[None], len(vals), 0).copy()
        for k in range(len(vals)):
            for rr in range(4):
                for j in range(11):
                    cand[k, rr::4, 1 + 3*j] ^= m[k, rr, j]
        res = dec.eval(cand, None, pcm=True)
        lsd, scos = measures(res.pcm)
        flag = ((res.diag['bfi_out'] != 0) | (res.diag['ber_detect'] != 0)).sum(1)
        out['role%d' % r] = {'%02x' % v: dict(lsd=round(float(lsd[i]), 5), scos=round(float(scos[i]), 5), flagged=int(flag[i]),
                                               claimed=bool(v == S.M[r, 10])) for i, v in enumerate(vals)}
        print('role', r, out['role%d' % r], flush=True)
dump_json('step6d_pcm_within_class.json', out)
