import sys, collections
import numpy as np
frames = []; cur = None
for line in open(sys.argv[1]):
    if not line.startswith('HQT,'): continue
    _, k, a, b = line.strip().split(',')
    if k == 'entry':
        cur = {}; frames.append(cur)
    cur[k] = (int(a), int(b))
n = len(frames)
e = np.array([f['envend'][0] for f in frames]); fl = np.array([f['flagsend'][0] for f in frames])
for lim in (112, 120, 128, 136, 144):
    print('pointer <=', lim, ' envelope', int((e <= lim).sum()), ' env+flags', int((fl <= lim).sum()), 'of', n)
print('max env', e.max(), 'max flags', fl.max())
print('env>128 by (class,cmode):', collections.Counter((f['envstart'][1], f['cmode'][1]) for f in frames if f['envend'][0] > 128))
print('all by (class,cmode):', collections.Counter((f['envstart'][1], f['cmode'][1]) for f in frames))
# LSD floor: independent Gaussian noise at equal level, scored with the keyed-music lsd()
HOP, RATE = 640, 32000
def lsd(x, ref):
    win = np.hanning(HOP)
    db = lambda f: 20*np.log10(np.abs(np.fft.rfft(f*win, axis=1)) + 1)
    err = db(x) - db(ref); f = np.fft.rfftfreq(HOP, 1/RATE)
    return float(np.sqrt(np.mean(err[:, (f >= 50) & (f < 8000)]**2, axis=1)).mean())
rng = np.random.default_rng(1)
a = rng.standard_normal((2000, HOP))*3000; b = rng.standard_normal((2000, HOP))*3000
print('LSD independent noise, equal level: %.2f dB' % lsd(a, b))
print('LSD same noise, 3 dB gain error: %.2f dB' % lsd(a*10**(3/20), a))
print('LSD independent noise, 3 dB gain error: %.2f dB' % lsd(b*10**(3/20), a))
print('LSD independent noise, 6 dB gain error: %.2f dB' % lsd(b*10**(-6/20), a))
