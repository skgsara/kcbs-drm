"""Direct-field acoustic carrier and 32-band synthesis for the registered GSC study."""
import numpy as np
from scipy.signal import resample_poly


def voiced_carrier(lags, gains, corrections, positions, signs, seed):
    periods = np.sqrt(lags[:, :, 0] * lags[:, :, 1])
    frames = len(periods)
    noise = np.random.default_rng([42613, seed]).normal(size=(frames, 4, 64))
    # sf0,1,2 have two innovation pulses; sf3 has four. We observe 0,0,1,2.
    drive = noise * np.sqrt(2 / 64)
    # In sf2 the entire odd track is known. In sf3 tracks 2 and 3 are
    # known. Put the residual energy only on the other 32 samples.
    drive[:, 2, 1::2] = 0
    drive[:, 3, 2::4] = 0
    drive[:, 3, 3::4] = 0
    drive[:, 3, ::4] *= np.sqrt(2)
    drive[:, 3, 1::4] *= np.sqrt(2)
    for col, sf in ((0,2), (1,3), (2,3)):
        drive[np.arange(frames), sf, positions[:,col]] += signs[:,col]
    adaptive = np.clip(gains[:, [0,1,2,2]], 0, .90)
    drive *= corrections[:, [0,1,2,2], None]
    waves = np.zeros(frames * 256 + 234, dtype=np.float64)
    pos = 234
    for frame in range(frames):
        for sf in range(4):
            period = float(periods[frame,sf])
            integer = int(np.floor(period))
            frac = period - integer
            gain = adaptive[frame,sf]
            for sample in drive[frame,sf]:
                delayed = (1-frac)*waves[pos-integer] + frac*waves[pos-integer-1]
                waves[pos] = sample + gain*delayed
                pos += 1
    return resample_poly(waves[234:], 5, 2)


def synthesize(bands, carrier, edges, seed, prior):
    """Use common seeded phase outside the measured pitch band, with fixed overlap-add."""
    rng = np.random.default_rng([20261202, seed])
    n = len(bands)
    out = np.zeros(n*prior.HOP+prior.HOP)
    norm = np.zeros_like(out)
    if carrier is not None:
        padded = np.pad(carrier, (prior.HOP//2, prior.HOP//2))
        framed = np.lib.stride_tricks.sliding_window_view(padded, prior.WIDTH)[::prior.HOP]
        spectra = np.fft.rfft(framed*prior.WINDOW)
    hz = np.fft.rfftfreq(prior.WIDTH, 1/prior.RATE)
    for i, row in enumerate(bands):
        magnitude = np.exp(np.interp(prior.BIN_MEL, prior.CENTERS, row))
        phase = rng.uniform(-np.pi, np.pi, len(hz))
        phase[[0,-1]] = np.where(phase[[0,-1]] >= 0, 0, np.pi)
        if carrier is not None:
            use = ((hz > 0) & (hz <= min(edges[i],6000)) &
                   (np.abs(spectra[i]) > max(1e-9, 1e-6*np.abs(spectra[i]).max())))
            phase[use] = np.angle(spectra[i,use])
        win = slice(i*prior.HOP, i*prior.HOP+prior.WIDTH)
        out[win] += np.fft.irfft(magnitude*np.exp(1j*phase))*prior.WINDOW
        norm[win] += prior.WINDOW**2
    take = slice(prior.HOP//2,prior.HOP//2+n*prior.HOP)
    return out[take]/norm[take]
