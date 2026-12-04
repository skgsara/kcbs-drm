"""Review check v1: D5 tie audio and the scoring of DEV A/B/C64 picks (light, no decoder).
Independent of the critic's c1 script: band rule written out here from analyse.py's definition."""
import numpy as np, json, collections
T = np.load('work/v4-k256-prep/dev-k256/ties/dev.npz')
R = np.load('work/v4-k64/critique/dev-per-role.npz')
caps = list(T['caps'])
out = {}
# tie table facts
xr = T['xor']; pe = T['pcm_equal']
out['n_keys'] = int(len(xr))
out['n_roles'] = int(len(set(zip(T['cap'].tolist(), T['gid'].tolist()))))
out['roles_by_cap'] = {caps[c]: int(len(set(T['gid'][T['cap'] == c].tolist()))) for c in range(2)}
out['pcm_equal_iff_xor1'] = bool(((xr == 1) == pe).all())
out['n_pcm_equal'] = int(pe.sum())
out['all_lsf_equal_all'] = bool(T['lsf_equal_all'].all())
out['all_inactive_only'] = bool(T['inactive_only'].all())
ne = ~pe
out['snr_nonident'] = [float(T['snr_db'][ne].min()), float(T['snr_db'][ne].max())]
out['ndiff_nonident'] = [int(T['n_diff_frames'][ne].min()), int(T['n_diff_frames'][ne].max())]
out['snr_by_xor'] = {int(x): [round(float(T['snr_db'][xr == x].min()), 1), round(float(np.median(T['snr_db'][xr == x])), 1), round(float(T['snr_db'][xr == x].max()), 1)] for x in range(2, 8)}
tie = {(caps[c], int(g), int(k)): (bool(p), int(x), float(s)) for c, g, k, p, x, s in zip(T['cap'], T['gid'], T['key'], pe, xr, T['snr_db'])}
truth = {(caps[c], int(g)): int(t) for c, g, t in zip(T['cap'], T['gid'], T['truth'])}
for V in 'ABC':
    cap, gid, pick, hit = R[f'{V}_cap'], R[f'{V}_gid'], R[f'{V}_pick'], R[f'{V}_hit']
    xs, snrs, pcm = [], [], 0
    for c, g, p, h in zip(cap, gid, pick, hit):
        if h: continue
        t = tie.get((str(c), int(g), int(p)))
        if t is None: continue
        xs.append(t[1]); snrs.append(t[2]); pcm += t[0]
    out[V] = dict(n_lsf_wrong=len(xs), xor_counts=dict(sorted(collections.Counter(xs).items())),
                  n_pcm_identical=pcm, snr_min=round(min(snrs), 1), snr_med=round(float(np.median(snrs)), 1), snr_max=round(max(snrs), 1))
print(json.dumps(out, indent=1))
json.dump(out, open('work/v4-k256-prep/synth/v1_ties.json', 'w'), indent=1)
