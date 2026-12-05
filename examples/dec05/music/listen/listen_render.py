"""Render the music anchor arms for an owner listen, with a second non-saturating metric (2026-12-05).

    work/venv311/bin/python examples/dec05/music/listen/listen_render.py [--out DIR] [--source wangjaesan-02-seashore]

Mythos's #1 next step (docs/consult/mythos-evening-reply-2026-12-05.md, Q8): no music go/no-go should rest on the
equivalent-erasure scale until a human has heard the anchor arms and confirmed the scale orders them the way the
ear does. This renders the arms on a syn-dev music source (truth exists) and reports, per arm, the LSD equivalent
erasure AND a second, non-saturating metric -- a mel-band log-spectral distance (MBLSD, dB) that stays finite for
silence/concealment, unlike equivalent erasure which saturates above ~75%.

Two sets on the same source:
  Set A (gapless -- what hidden-byte knowledge buys): exact, commit_f1, commit_f0.5, conceal. Same content, so the
    owner can hear whether eq-erasure 0 -> ~28 -> ~48 -> ~64 sounds as different as the numbers claim. commit_f*
    are the IDEALIZED arms (all hidden roles, HQ/ACELP left exact) -- the span, not the deployable policy
    (deployable is role-1-only ~62%, policy_price_r1.py).
  Set B (real Dec-4 gap pattern -- what the coverage fills buy): conceal (role-0 exact + hidden concealed, PLC in
    missing = arm a), estimator (arm b), hybrid (arm c, the adopted policy), vs exact.

WAVs (32 kHz mono) go to --out (default: scratchpad; raw audio stays out of the repo). A metrics JSON and a table
go beside them. Development data; syn-dev; descriptive; decides nothing -- the owner's ear decides.
"""
import argparse
import json
import shutil
import sys
import tempfile
import wave
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
sys.path.insert(0, str(HERE.parent / 'ea'))
sys.path.insert(0, str(ROOT / 'scripts'))
from ea import EADecoder                                   # noqa: E402
from estimate_kcbs_speech import DIRECT                    # noqa: E402
import estimate_kcbs_music as MUS                          # noqa: E402

RATE, L = 32000, 640
KEY = 1 + 3 * np.arange(11)
WPG = 60
ERASURE = (0, 2, 5, 10, 25, 50, 75)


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
    """LSD 50-8000 Hz (mean over active frames) and MBLSD (mel-band log-spectral distance, dB), both vs ref."""
    nF = min(len(x), len(ref)) // L
    X = x[:nF * L].astype(np.float32).reshape(nF, L)
    R = ref[:nF * L].astype(np.float32).reshape(nF, L)
    fr = (R ** 2).sum(1)
    a = fr > L * (32768 * 10 ** (-60 / 20)) ** 2
    if not a.any():
        return None
    w = np.hanning(L).astype(np.float32)
    PX = np.abs(np.fft.rfft(X * w, axis=1)); PR = np.abs(np.fft.rfft(R * w, axis=1))
    fq = np.fft.rfftfreq(L, 1 / RATE)
    lo = (fq >= 50) & (fq < 8000)
    S = 20 * np.log10(PX + 1) - 20 * np.log10(PR + 1)
    lsd = float(np.sqrt((S[a][:, lo] ** 2).mean(1)).mean())
    # mel-band log energies (dB, floored), non-saturating distance
    bx = 10 * np.log10((PX[a] ** 2) @ FB.T + 1e-1)
    br = 10 * np.log10((PR[a] ** 2) @ FB.T + 1e-1)
    mblsd = float(np.sqrt(((bx - br) ** 2).mean(1)).mean())
    return dict(lsd=lsd, mblsd=mblsd, n=int(a.sum()))


def eq(v, curve):
    yy = np.maximum.accumulate(np.array(curve))
    return float(np.interp(v, yy, ERASURE)) if v <= yy[-1] else float('inf')


def pattern_states(name):
    d = np.load(ROOT / f'work/devsets/{name}.npz', allow_pickle=True)
    ctr = np.unique(d['counters'].astype(np.int64))
    acc = np.unique(d['counters'].astype(np.int64)[d['accepted'].astype(bool)])
    lo, hi = int(ctr[0]), int(ctr[-1])
    st = np.zeros(hi - lo + 1, np.int8)
    st[ctr - lo] = 1
    acc = acc[(acc >= lo) & (acc <= hi)]
    st[acc - lo] = 2
    return st


def estimator_pcm(frames, received, tmp):
    from kcbs_music_waveform import iter_run, load_model
    n = len(frames) // 20 * 20
    nt = n // 20
    oct_ = frames[:n].reshape(nt, 20, 33).astype(np.uint8)
    mask = np.zeros((nt, 20, 33), bool)
    mask[:, :, DIRECT] = received[:n].reshape(nt, 20)[:, :, None]
    proj = Path(tmp) / 'proj.npz'
    np.savez(proj, ticks=np.arange(nt, dtype=np.int64), direct_octets=oct_, direct_octet_mask=mask)
    out = Path(tmp) / 'est'; shutil.rmtree(out, ignore_errors=True)
    info = MUS.render(proj, out, load_model(MUS.MODEL), iter_run, MUS.digest(MUS.MODEL))
    pcm = np.zeros(len(frames) * L, np.int16)
    for f in info['files']:
        w = wave.open(str(out / f['file']))
        arr = np.frombuffer(w.readframes(w.getnframes()), '<i2')
        off = (f['first_native_tick'] * 20 + f['first_slot']) * L
        pcm[off:off + min(len(arr), len(pcm) - off)] = arr[:len(pcm) - off]
    return pcm.astype(np.float32)


def write_wav(path, pcm):
    a = np.clip(pcm, -32768, 32767).astype('<i2')
    w = wave.open(str(path), 'wb'); w.setnchannels(1); w.setsampwidth(2); w.setframerate(RATE)
    w.writeframes(a.tobytes()); w.close()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--source', default='wangjaesan-02-seashore')
    ap.add_argument('--pattern', default='dev0448')
    ap.add_argument('--streams', default=str(ROOT / 'work/phase1/streams'))
    ap.add_argument('--out', default='/tmp/claude-0/s/820793773700/scratchpad/listen')
    a = ap.parse_args()
    out = Path(a.out); out.mkdir(parents=True, exist_ok=True)
    fr = np.load(Path(a.streams, 'eval', f'{a.source}.npz'))['frames']
    nG = len(fr) // WPG; n = nG * WPG; fr = fr[:n]
    role = np.arange(n) % 4; grp = np.arange(n) // WPG; tcx = fr[:, 0] >= 0xFC
    allgood = np.ones(n, bool)
    clips = {}
    with EADecoder(RATE) as d, tempfile.TemporaryDirectory(dir=ROOT / 'work') as tmp:
        truth = d.decode(fr)[:n * L]
        # calibration curves (LSD, MBLSD) from i.i.d. all-frame erasure
        cl, cm = [], []
        for p in ERASURE:
            lv, mv = [], []
            for draw in range(3):
                rng = np.random.default_rng([20261205, 9, draw, p])
                g = allgood.copy(); g[rng.random(n) < p / 100] = False
                mm = metrics(d.decode(fr, g)[:n * L], truth)
                lv.append(mm['lsd']); mv.append(mm['mblsd'])
            cl.append(float(np.mean(lv))); cm.append(float(np.mean(mv)))
        clips['exact'] = truth
        # Set A: gapless hidden-byte knowledge
        clips['conceal'] = d.decode(fr, role == 0)[:n * L]
        for tag, f1 in (('commit_f1', 1.0), ('commit_f0.5', 0.5)):
            rng = np.random.default_rng([20261205, 10, int(f1 * 10)])
            f2 = fr.copy(); good = allgood.copy()
            for gg in range(nG):
                hid = (role >= 1) & (grp == gg)
                if rng.random() < f1:
                    ts = hid & tcx
                    f2[np.ix_(ts, KEY[9:])] ^= rng.integers(1, 256, (int(ts.sum()), 2)).astype(np.uint8)
                else:
                    good[hid] = False
            clips[tag] = d.decode(f2, good)[:n * L]
        # Set B: real Dec-4 gap pattern
        st = pattern_states(a.pattern)
        gstate = st[np.arange(nG) % len(st)]
        ws = np.repeat(gstate, WPG)
        keyed = ws == 2; received = ws >= 1; unkeyed = received & ~keyed
        pa = d.decode(fr, keyed & (role == 0))[:n * L]
        pe = estimator_pcm(fr, received, tmp)[:n * L]
        pc = np.where(np.repeat(unkeyed, L), pe, pa)
        clips['gap_conceal'] = pa; clips['gap_estimator'] = pe; clips['gap_hybrid'] = pc
        cov = float(received.mean()); kf = float(keyed.mean())
    order = ['exact', 'commit_f1', 'commit_f0.5', 'conceal', 'gap_conceal', 'gap_estimator', 'gap_hybrid']
    table = []
    for tag in order:
        write_wav(out / f'{tag}.wav', clips[tag])
        mm = metrics(clips[tag], truth)
        row = dict(arm=tag, lsd=round(mm['lsd'], 2), mblsd=round(mm['mblsd'], 2),
                   eq_lsd=round(eq(mm['lsd'], cl), 1))
        table.append(row)
    meta = dict(source=a.source, pattern=a.pattern, rate=RATE, seconds=round(n * L / RATE, 1),
                coverage=round(cov, 3), keyed_frac=round(kf, 3), arms=table,
                calibration=dict(erasure=list(ERASURE), lsd=cl, mblsd=cm))
    (out / 'metrics.json').write_text(json.dumps(meta, indent=1))
    (HERE / 'metrics.json').write_text(json.dumps(meta, indent=1))
    print(f"source {a.source}  {meta['seconds']}s  pattern {a.pattern} (coverage {cov:.2f}, keyed {kf:.2f})\n")
    print(f"  {'arm':14s} {'eq-erasure%(LSD)':>16s} {'raw LSD':>8s} {'MBLSD dB (2nd metric)':>22s}")
    for r in table:
        print(f"  {r['arm']:14s} {r['eq_lsd']:16} {r['lsd']:8} {r['mblsd']:22}")
    print(f"\nWAVs + metrics.json in {out}")


if __name__ == '__main__':
    main()
