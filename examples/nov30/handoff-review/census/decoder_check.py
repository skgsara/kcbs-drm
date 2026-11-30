"""Control: does the mode-byte family agree with the reference decoder's own signalling read-out?

Decodes the role-0 frames (exact, unmasked with text-derived ks[0..10]) of every complete group that has a
full ks[0..15] in the Nov 25-26 contrib dumps, with roles 1-3 erased, and tabulates decoder core /
coder_type / bwidth / hq_core_type against the clear mode byte's family.
"""
import collections, json, os, sys
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE); sys.path.insert(0, '/home/user/kcbs-drm/scripts')
import census as C
from evs_candidates import CandidateDecoder, group_frames_from_du, CORE_NAMES, CODER_TYPE_NAMES

files, groups, origin, _ = C.pool()
keys = C.load_keys()
keyed = sorted(c for c in groups if c in keys and keys[c][1])
tab = collections.Counter()
flags = collections.Counter()
good_role = np.zeros(60, bool); good_role[0::4] = True
with CandidateDecoder(rate=16000, jobs=1) as dec:
    prev = None
    for c in keyed:
        if prev is None or c != prev + 1:
            dec.reset()
        prev = c
        du = np.frombuffer(groups[c], np.uint8).reshape(3, 716)
        fr = group_frames_from_du(du)
        fr[0::4, 1 + np.arange(0, 32, 3)] ^= keys[c][0][:11]
        pcm, diag = dec.feed(fr, good_role)
        for f in range(0, 60, 4):
            d = diag[f]
            fam = C.family(int(fr[f, 0]))
            core = CORE_NAMES.get(int(d['core']), str(d['core']))
            ct = CODER_TYPE_NAMES.get(int(d['coder_type']), str(d['coder_type'])) if core == 'ACELP' else '-'
            hq = int(d['hq_core_type']) if core == 'HQ' else '-'
            tab[(fam, core, ct, int(d['bwidth']), hq)] += 1
            flags[(fam, int(d['bfi_out']), int(d['ber_detect']))] += 1
out = dict(groups=len(keyed), frames=sum(tab.values()),
           family_vs_decoder=[dict(family=k[0], core=k[1], coder_type=k[2], bwidth=k[3], hq_core_type=k[4], frames=v)
                              for k, v in sorted(tab.items(), key=lambda x: -x[1])],
           flags=[dict(family=k[0], bfi_out=k[1], ber_detect=k[2], frames=v) for k, v in sorted(flags.items(), key=lambda x: -x[1])])
json.dump(out, open(os.path.join(HERE, 'decoder_check.json'), 'w'), indent=1)
for r in out['family_vs_decoder']:
    print(r)
for r in out['flags']:
    print(r)
