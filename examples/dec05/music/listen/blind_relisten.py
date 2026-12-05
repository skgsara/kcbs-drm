"""Blind re-listen with proper anchors (Mythos order step 1, 2026-12-05).

    work/venv311/bin/python examples/dec05/music/listen/blind_relisten.py [--out DIR]

Mythos's correction to the first listen (docs/consult/mythos-keying-reply-2026-12-05.md): it may not have
been discriminating ("exact ~= f1 ~= f0.5"), the "good" commit arms were the IDEALIZED ones, and the arm
that must be heard is the DEPLOYABLE committer (role-1-only at broadcast eligibility). This builds a blind
test on two syn-dev music excerpts, four arms each, with a hidden reference and a deliberately-damaged
anchor so we can tell whether the ear is actually separating the arms.

Five arms per excerpt (truth exists; syn-dev):
  ref      exact decode (the hidden reference -- must be ranked best if the listen discriminates)
  near     FINE anchor: exact + light 12% i.i.d. frame erasure. If the owner cannot separate it from ref,
           the listen is coarse at the fine end -- which is exactly where "exact ~= f1 ~= f0.5" sits, so
           that earlier non-separation would not be trustworthy.
  commit   DEPLOYABLE committer: role 0 exact; roles 2,3 concealed; a fraction f1 of role-1 groups
           committed (TCX words j0..j8 exact + j9/j10 random, non-TCX of the committed role concealed),
           the rest of role 1 concealed. f1 = broadcast operating point (eligibility x recall ~ 0.41).
  conceal  role 0 exact, all hidden roles concealed (the current default gap fill)
  broken   FLOOR anchor: 90% i.i.d. frame erasure -- must be ranked worst if the listen works at all.

Arm order is SHUFFLED within each excerpt (fixed seed) and clips are named clip_<excerpt>_<slot>.wav so the
owner cannot infer the arm. The arm<->slot mapping and the machine metrics (LSD, MBLSD) go to
mapping_SPOILER.json -- do NOT open it until the scoring sheet is filled in. WAVs (32 kHz) go to --out and
stay out of the repo. Development data; descriptive; decides nothing -- the owner's ear decides.
"""
import argparse
import json
import sys
import wave
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
sys.path.insert(0, str(HERE.parent / 'ea'))
from ea import EADecoder                                   # noqa: E402

RATE, L = 32000, 640
KEY = 1 + 3 * np.arange(11)
WPG = 60
ERASURE = (0, 2, 5, 10, 25, 50, 75)
EXCERPTS = ('wangjaesan-02-seashore', 'nov27-programme')
OP_F1 = 0.41          # broadcast operating point: eligibility 0.52 (3205 kHz) x recall 0.78
WIN = (20.0, 45.0)    # 25 s listening window


def mel_fb(nbands=24, fmin=50, fmax=16000):
    bins = np.fft.rfftfreq(L, 1 / RATE)
    m = lambda f: 2595 * np.log10(1 + f / 700)
    mi = lambda x: 700 * (10 ** (x / 2595) - 1)
    edges = mi(np.linspace(m(fmin), m(fmax), nbands + 2))
    fb = np.zeros((nbands, len(bins)), np.float32)
    for k in range(nbands):
        lo, ce, hi = edges[k], edges[k + 1], edges[k + 2]
        up = (bins - lo) / (ce - lo); dn = (hi - bins) / (hi - ce)
        fb[k] = np.clip(np.minimum(up, dn), 0, None)
    return fb


FB = mel_fb()


def metrics(x, ref):
    nF = min(len(x), len(ref)) // L
    X = x[:nF * L].astype(np.float32).reshape(nF, L); R = ref[:nF * L].astype(np.float32).reshape(nF, L)
    a = (R ** 2).sum(1) > L * (32768 * 10 ** (-60 / 20)) ** 2
    if not a.any():
        return dict(lsd=0.0, mblsd=0.0)
    w = np.hanning(L).astype(np.float32)
    PX = np.abs(np.fft.rfft(X * w, axis=1)); PR = np.abs(np.fft.rfft(R * w, axis=1))
    fq = np.fft.rfftfreq(L, 1 / RATE); lo = (fq >= 50) & (fq < 8000)
    S = 20 * np.log10(PX + 1) - 20 * np.log10(PR + 1)
    lsd = float(np.sqrt((S[a][:, lo] ** 2).mean(1)).mean())
    bx = 10 * np.log10((PX[a] ** 2) @ FB.T + 1e-1); br = 10 * np.log10((PR[a] ** 2) @ FB.T + 1e-1)
    mblsd = float(np.sqrt(((bx - br) ** 2).mean(1)).mean())
    return dict(lsd=round(lsd, 2), mblsd=round(mblsd, 2))


def write_wav(path, pcm):
    a = np.clip(pcm, -32768, 32767).astype('<i2')
    w = wave.open(str(path), 'wb'); w.setnchannels(1); w.setsampwidth(2); w.setframerate(RATE)
    w.writeframes(a.tobytes()); w.close()


def render_arms(d, fr0):
    nG = len(fr0) // WPG; n = nG * WPG; fr0 = fr0[:n]
    idx = np.arange(n); role = idx % 4; grp = idx // WPG; tcx = fr0[:, 0] >= 0xFC
    allgood = np.ones(n, bool)
    truth = d.decode(fr0)[:n * L]
    arms = {'ref': truth, 'conceal': d.decode(fr0, role == 0)[:n * L]}
    # deployable role-1-only committer at the operating point (fixed seed)
    rng = np.random.default_rng([20261205, 1, int(OP_F1 * 1000)])
    f2 = fr0.copy(); good = allgood.copy(); good[(role == 2) | (role == 3)] = False
    for gg in range(nG):
        sel1 = (role == 1) & (grp == gg)
        if rng.random() < OP_F1:
            tsel = sel1 & tcx
            f2[np.ix_(tsel, KEY[9:])] ^= rng.integers(1, 256, (int(tsel.sum()), 2)).astype(np.uint8)
            good[sel1 & ~tcx] = False
        else:
            good[sel1] = False
    arms['commit'] = d.decode(f2, good)[:n * L]
    # FINE anchor: exact + light 12% i.i.d. frame erasure
    rng = np.random.default_rng([20261205, 3])
    g = allgood.copy(); g[rng.random(n) < 0.12] = False
    arms['near'] = d.decode(fr0, g)[:n * L]
    # FLOOR anchor: 90% i.i.d. frame erasure
    rng = np.random.default_rng([20261205, 2])
    g = allgood.copy(); g[rng.random(n) < 0.90] = False
    arms['broken'] = d.decode(fr0, g)[:n * L]
    return arms, truth


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--streams', default=str(ROOT / 'work/phase1/streams'))
    ap.add_argument('--out', default='/tmp/claude-0/s/820793773700/scratchpad/relisten')
    a = ap.parse_args()
    out = Path(a.out); out.mkdir(parents=True, exist_ok=True)
    lo, hi = int(WIN[0] * RATE), int(WIN[1] * RATE)
    shuf = np.random.default_rng([20261205, 99])
    mapping = {}
    with EADecoder(RATE) as d:
        for ei, name in enumerate(EXCERPTS, 1):
            fr0 = np.load(Path(a.streams, 'eval', f'{name}.npz'))['frames']
            arms, truth = render_arms(d, fr0)
            order = ['ref', 'near', 'commit', 'conceal', 'broken']
            slots = list(order); shuf.shuffle(slots)      # shuffle arm -> slot
            mapping[f'excerpt_{ei}'] = {'source': name, 'window_s': list(WIN), 'slots': {}}
            for slot_i, arm in enumerate(slots, 1):
                clip = arms[arm][lo:hi] if len(arms[arm]) >= hi else arms[arm]
                write_wav(out / f'clip_{ei}_{slot_i}.wav', clip)
                mapping[f'excerpt_{ei}']['slots'][f'slot_{slot_i}'] = dict(
                    arm=arm, **metrics(arms[arm][lo:hi] if len(arms[arm]) >= hi else arms[arm],
                                       truth[lo:hi] if len(truth) >= hi else truth))
            print(f'excerpt {ei} ({name}): clips clip_{ei}_1..5 written', flush=True)
    (out / 'mapping_SPOILER.json').write_text(json.dumps(mapping, indent=1))
    print(f'\nWAVs + mapping_SPOILER.json in {out}')
    print('Owner: rank the 5 clips within each excerpt (best->worst) BEFORE opening the spoiler.')


if __name__ == '__main__':
    main()
