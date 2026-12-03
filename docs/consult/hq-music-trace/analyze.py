import sys, collections
import numpy as np
bits = np.fromfile(sys.argv[1], '<u2').reshape(-1, 266)
assert (bits[:, 0] == 0x6b21).all() and (bits[:, 1] == 264).all()
words = np.packbits(bits[:, 2:] == 0x81, axis=1)
print('mode byte histogram (top):', collections.Counter(words[:, 0].tolist()).most_common(12))
frames = []; cur = None
for line in open(sys.argv[2]):
    if not line.startswith('HQT,'): continue
    _, k, a, b = line.strip().split(',')
    if k == 'entry':
        cur = {}; frames.append(cur)
    cur[k] = (int(a), int(b))
print('HQ frames', len(frames), ' HQ-mode-byte frames', int(np.isin(words[:, 0], [0xF8, 0xF9, 0xFA, 0xFB]).sum()))
hq_idx = np.flatnonzero(np.isin(words[:, 0], [0xF8, 0xF9, 0xFA, 0xFB]))
if len(hq_idx) == len(frames):
    c = collections.Counter((int(words[i, 0]), f['envstart'][1]) for i, f in zip(hq_idx, frames))
    print('(mode byte, hqswb_clas):', sorted(c.items()))
print('entry pos', collections.Counter(f['entry'] for f in frames))
print('envstart pos', collections.Counter(f['envstart'][0] for f in frames))
for cls, name in ((0, 'NORMAL'), (1, 'TRANSIENT'), (2, 'HARMONIC')):
    fs = [f for f in frames if f['envstart'][1] == cls]
    if not fs: continue
    e = np.array([f['envend'][0] for f in fs]); fl = np.array([f['flagsend'][0] for f in fs if 'flagsend' in f])
    print(name, 'n', len(fs), 'cmode1 frac', np.mean([f['cmode'][1] for f in fs]))
    for nm, v in (('envend', e), ('flagsend', fl)):
        print('  ', nm, 'min/p50/p90/p99/max', v.min(), *np.percentile(v, [50, 90, 99]).tolist(), v.max(),
              ' frac<=112', float((v <= 112).mean()), ' frac<=128', float((v <= 128).mean()), ' frac<=136', float((v <= 136).mean()), 'frac>136', float((v > 136).mean()))
    ls = np.array([f['lsbstart'][0] for f in fs if 'lsbstart' in f])
    if len(ls): print('   lsbstart min/p50/max', ls.min(), np.median(ls), ls.max(), 'n', len(ls))
    print('   tcqstart', collections.Counter(f['tcqstart'][0] - f['flagsend'][0] for f in fs if 'tcqstart' in f),
          'tcq budget p50', np.median([f['tcqstart'][1] for f in fs if 'tcqstart' in f]))
    print('   tcqend-(tcqstart+budget)', collections.Counter(f['tcqend'][0] - f['tcqstart'][0] - f['tcqstart'][1] for f in fs if 'tcqend' in f))
    print('   fgend-tcqend', collections.Counter(f['fgend'][0] - f['tcqend'][0] for f in fs if 'fgend' in f))
    print('   bweend pos', collections.Counter(f['bweend'][0] for f in fs if 'bweend' in f).most_common(8))
    print('   bweend-fgend', collections.Counter(f['bweend'][0] - f['fgend'][0] for f in fs if 'bweend' in f))
    print('   fgend pos', collections.Counter(f['fgend'][0] for f in fs if 'fgend' in f).most_common(8))
