"""Fit bass amplitudes on seven donors, then render six independent direct projections."""
import argparse
from pathlib import Path
import sys

import numpy as np
from sklearn.ensemble import ExtraTreesRegressor
from threadpoolctl import threadpool_limits

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / 'harmonic'))
from render import coarse_for
from predict import BASE, WORK, VISIBLE, digest, features, fit, periods, raw, write_json

SR, HOP, WINDOW = 32000, 640, np.hanning(2560)
FREQ = np.fft.rfftfreq(len(WINDOW), 1 / SR)
LOW = FREQ <= 450
HARMONICS = np.arange(1, 8)
PROTOCOL = '07d4de973da093ba8204d8594e9c0e6cd44626bbb2ea4f61eeabe05337fe9cd2'
PERIOD_SEAL = '1b1b642be74ece46382d301da5992a3015ea388a4212d950e158b067190a4481'
HARMONIC_SEAL = '2f64b3bd28c294a717f41461f7491197a1af1e43b94c4206116c64ecef576093'
# The first 20 ms word is centered at sample 320.
PAD = (len(WINDOW) - HOP) // 2


def frames(wave):
    return np.lib.stride_tricks.sliding_window_view(np.pad(wave, PAD), len(WINDOW))[::HOP]


def donor_targets(pcm):
    x = pcm.astype(float).ravel()
    f, periodicity, level = periods(x, SR)
    active = (periodicity >= .55) & (level > level.max() * 10**(-50/20))
    windows = frames(x)
    amp = np.zeros((len(f), 7))
    residual = np.empty((len(f), LOW.sum()))
    time = (np.arange(len(WINDOW)) - len(WINDOW)//2) * (2 * np.pi / SR)
    for i, y in enumerate(windows):
        frequencies = f[i] * HARMONICS
        use = active[i] & (frequencies < 450)
        rem = y
        if np.any(use):
            phi = frequencies[use, None] * time
            basis = np.concatenate([np.cos(phi), np.sin(phi)])
            coeff = (basis @ (y * WINDOW)) * (2 / WINDOW.sum())
            rem = y - coeff @ basis
            amp[i, use] = np.hypot(*np.split(coeff, 2))
        residual[i] = abs(np.fft.rfft(rem * WINDOW))[LOW]
    return np.column_stack([np.log1p(amp / 64), np.log1p(residual)]), int(active.sum())


def train():
    registry = fit.load(BASE/'music-donor-spectrum/donors/manifest.json', fit.prior.DONORS)
    xs, ys, ws, receipt = [], [], [], {}
    for name, r in registry['sources'].items():
        path = BASE/'music-donor-spectrum/donors'/r['file']
        with np.load(fit.prior.verified(path, r['sha256']), allow_pickle=False) as z:
            w, pcm = z['words'], z['stock']
        if raw(w) != r['words_sha256'] or raw(pcm) != r['stock_pcm_sha256']:
            raise ValueError('Donor payload pin changed')
        y, active = donor_targets(pcm)
        xs.append(features(w))
        ys.append(y)
        ws.append(np.full(len(w), 1/len(w)))
        receipt[name] = dict(archive_sha256=r['sha256'], frames=len(w), harmonic_targets=active)
    x, y, weight = np.concatenate(xs), np.concatenate(ys), np.concatenate(ws)
    mean = np.average(y, weights=weight, axis=0)
    scale = np.maximum(1.e-6, np.average((y-mean)**2, weights=weight, axis=0)**.5)
    forest = ExtraTreesRegressor(n_estimators=96, max_depth=16, min_samples_leaf=6,
                                 max_features=.5, random_state=2026120311, n_jobs=1)
    forest.fit(x, (y - mean)/scale, sample_weight=weight)
    return forest, mean, scale, receipt


def render(base, f, targets, unity=False):
    if len(base) != len(f)*HOP or targets.shape != (len(f), 7 + LOW.sum()):
        raise ValueError('Expected contiguous, identically aligned input clocks')
    taper = np.clip(FREQ[LOW] / 50, 0, 1) * np.clip((450 - FREQ[LOW]) / 125, 0, 1)
    if unity:
        taper[:] = 0
    x = np.arange(len(base))
    centers = HOP * np.arange(len(f)) + HOP//2
    instantaneous = np.interp(x, centers, f)
    phase = np.cumsum(2*np.pi*instantaneous/SR)
    harmonic = np.zeros(len(base))
    for j, h in enumerate(HARMONICS):
        amplitude = np.maximum(0., 64*np.expm1(targets[:,j]))
        harmonic += (h*instantaneous < 450) * np.interp(x, centers, amplitude) * np.cos(h*phase)
    residual_magnitude = np.maximum(0., np.expm1(targets[:, 7:]))
    y = np.zeros(len(base)+2*PAD)
    norm = np.zeros_like(y)
    for i, (b, h) in enumerate(zip(frames(base.astype(float)), frames(harmonic), strict=True)):
        spec = np.fft.rfft(b*WINDOW)
        carrier = np.fft.rfft(h*WINDOW)[LOW]
        z = spec[LOW]
        unit = np.divide(z, abs(z), out=np.ones_like(z), where=abs(z)>0)
        spec[LOW] = z*(1-taper) + taper*(carrier + residual_magnitude[i]*unit)
        sl = slice(i*HOP, i*HOP+len(WINDOW))
        y[sl] += np.fft.irfft(spec)*WINDOW
        norm[sl] += WINDOW**2
    rounded = np.rint(y[PAD:-PAD] / norm[PAD:-PAD])
    if not np.all(np.isfinite(rounded)):
        raise ValueError('Nonfinite reconstruction')
    return np.clip(rounded, -32768, 32767).astype('<i2'), int(np.sum((rounded < -32768) | (rounded > 32767)))


def run(out):
    fit.prior.verified(HERE/'protocol.md', PROTOCOL)
    periods_seal = fit.load(WORK/'forecast/forecast.json', PERIOD_SEAL)
    old_seal = fit.load(WORK/'harmonic/forecast/forecast.json', HARMONIC_SEAL)
    out.mkdir(parents=True, exist_ok=False)
    model, mean, scale, donors = train()
    sources = {}
    for name, src, pin, start, size, wpin in fit.inputs():
        with np.load(fit.prior.verified(src, pin), allow_pickle=False) as z:
            coords = (20*z['ticks'][:,None] + np.arange(20)).ravel()
            use = (coords>=start) & (coords<start+size)
            words = z['direct_octets'].reshape(-1,33)[use]
            mask = z['direct_octet_mask'].reshape(-1,33)[use]
        p = periods_seal['forecasts'][name]
        if not np.all(mask==VISIBLE) or np.any(words[:,~VISIBLE]) or raw(words)!=p['words']:
            raise ValueError('Received words differ')
        if not np.array_equal(coords[use], np.arange(start,start+size)) or (wpin and wpin!=raw(words)):
            raise ValueError('Native run differs')
        with np.load(fit.prior.verified(WORK/'forecast'/p['file'], p['sha256'])) as z:
            frequency = z['sequence']
        coarse, coarse_pin = coarse_for(name,coords[use])
        o = old_seal['sources'][name]
        old = WORK/'harmonic/forecast'/(name+'.npz')
        with np.load(fit.prior.verified(old,o['file_sha256'])) as z:
            if not np.array_equal(coarse,z['coarse']):
                raise ValueError('Seven donor baseline changed')
            previous = z['ordered']
        predicted = model.predict(features(words))*scale+mean
        candidate, clip = render(coarse,frequency,predicted)
        shifted, sclip = render(coarse,np.roll(frequency,100),predicted)
        unity,_ = render(coarse,frequency,predicted,unity=True)
        if not np.array_equal(unity, coarse):
            raise ValueError('Zero intervention changed PCM')
        waves = dict(candidate=candidate, shifted=shifted, base=coarse, previous=previous)
        dest = out/(name+'.npz')
        with dest.open('xb') as handle:
            np.savez_compressed(handle, **waves)
        sources[name] = dict(file=dest.name, sha256=digest(dest), native_first=start,
                             complete_words=size, projection_sha256=pin, words_sha256=raw(words),
                             period_sha256=p['sha256'], coarse_sha256=coarse_pin,
                             learned_predictions_sha256=raw(predicted), before_clip_counts=[clip,sclip],
                             signed_pcm_sha256={k:raw(v) for k,v in waves.items()})
        print('Frozen',name,flush=True)
    for a,b in [('3205','6140'),('mixed-a','mixed-b'),('fresh-a','fresh-b')]:
        if sources[a]['signed_pcm_sha256'] != sources[b]['signed_pcm_sha256']:
            raise ValueError('Independent reception changed signed waveform')
    write_json(out/'forecast.json',dict(protocol_sha256=PROTOCOL,renderer_sha256=digest(Path(__file__)),
                                       donors=donors,sources=sources))


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('fresh_output',type=Path)
    with threadpool_limits(1):
        run(parser.parse_args().fresh_output)
