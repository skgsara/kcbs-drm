"""Inference of a spectral-envelope trajectory from a received-word sequence."""
from hashlib import file_digest
from importlib.util import module_from_spec, spec_from_file_location
import json
from pathlib import Path

import numpy as np
from scipy import fft


HERE = Path(__file__).resolve().parent
AC = HERE.parent
ROOT = HERE.parents[3]
FIELD = ROOT / 'work/dec02-spectrum'
WORK = FIELD / 'acoustic-unit-sequence'
PROTOCOL = 'eb518dc3604280dee369aed4b5d1bafab27742e17d1d25a8da57bb74f1735fec'
DONORS = 'bc21ed4caa58eaab68f0f378ea6a8865c8eb27e7ab1994441f05a8776a802ee8'
BASE = 'f7ca98d6b7a8851c829bf2da5c925ea28b4adff6f63e3bbf527aa2a97b5511a6'
fields_path = AC / 'low-band-categorical/fields.py'
spec = spec_from_file_location('received_acoustic_categories', fields_path)
categories = module_from_spec(spec)
spec.loader.exec_module(categories)
WORD = 640
HOP = 320
WIN = 1280
NFFT = 2048
K = 80
SEED = 2026120317
DOSES = (0., .25, .5, .75, 1.)
SPECTRAL_ARMS = ('candidate', 'independent', 'waveform', 'shuffled', 'prior')
WINDOW = np.hanning(WIN + 1)[:-1]
FREQ = fft.rfftfreq(NFFT, 1/32000)
MEL = 700 * np.expm1(np.linspace(0, np.log1p(12000/700), 102))
BANK = np.maximum(0, np.minimum((FREQ[:, None] - MEL[:-2]) / np.diff(MEL)[:-1],
                                 (MEL[2:] - FREQ[:, None]) / np.diff(MEL)[1:])).astype('f4')
BASIS = fft.idct(np.eye(100)[:24], type=2, norm='ortho', axis=1)
RESPONSE = np.stack([np.interp(FREQ, MEL[1:-1], row) for row in BASIS])
TAPER = np.clip((12000 - FREQ) / 3000, 0, 1)
BELOW = FREQ < 12000
NIBBLES = [i for i in np.flatnonzero(categories.DIRECT) if i not in (0, 2, 3, 5)]
CARDINALITIES = (*categories.CARDINALITIES, *(16 for _ in range(2*len(NIBBLES))))


def digest(path):
    with Path(path).open('rb') as handle:
        return file_digest(handle, 'sha256').hexdigest()


def check(path, pin):
    if digest(path) != pin:
        raise ValueError(f'Unexpected hash at {path}')
    return path


def read(path):
    return json.loads(Path(path).read_bytes())


def write(path, obj):
    with Path(path).open('x') as handle:
        json.dump(obj, handle, indent=2, allow_nan=False)
        handle.write('\n')


def frames(pcm):
    if pcm.dtype != np.int16 or pcm.ndim != 1 or not len(pcm) or len(pcm) % WORD:
        raise ValueError('Expected signed 32 kHz PCM on a complete 20 ms word grid')
    signal = np.pad(pcm.astype(float)/32768., WIN//2, mode='reflect')
    return np.lib.stride_tricks.sliding_window_view(signal, WIN)[::HOP]


def analyze(pcm):
    # Every second STFT hop, at the 20 ms word centre.
    windows = frames(pcm)[1::2]
    coeff = np.empty((len(windows), 24), dtype=np.float32)
    for a in range(0, len(windows), 512):
        region = slice(a, a + 512)
        spectrum = np.abs(fft.rfft(windows[region] * WINDOW, n=NFFT)).astype('f4')
        mel = np.log(np.maximum(spectrum @ BANK, 1e-7))
        coeff[region] = fft.dct(mel, type=2, norm='ortho', axis=1)[:, :24]
    return coeff


def observations(coeff):
    before = np.maximum(0, np.arange(len(coeff)) - 1)
    after = np.minimum(len(coeff)-1, np.arange(len(coeff)) + 1)
    return np.column_stack((coeff, (coeff[after, 1:13] - coeff[before, 1:13]) * .5))


def labels(words):
    if words.dtype != np.uint8 or words.shape[1] != 33 or np.any(words[:, ~categories.DIRECT]):
        raise ValueError('Expected only the received codec fields')
    nibble = words[:, NIBBLES]
    return np.column_stack((categories.keys(words), nibble >> 4, nibble & 15)).astype(np.int16)


def gold_unit(coeff, m):
    norm = np.clip((coeff - m['target_mean']) / m['target_sd'], -4, 4)
    norm[:, 0] *= .5
    centers = m['centers']
    return np.argmax(2 * norm @ centers.T - (centers**2).sum(axis=1), axis=1)


def evidence(words, coeff, m):
    obs = np.clip((observations(coeff) - m['obs_mean']) / m['obs_sd'], -5, 5)
    # The row-independent Gaussian constant cancels in normalization.
    inv = 1 / m['gauss_var']
    gaussian = .35*(obs @ (m['gauss_mean']*inv).T - .5*obs**2 @ inv.T -
                    .5*np.sum(m['gauss_mean']**2*inv + np.log(m['gauss_var']), axis=1))
    mode = words[:, 0]
    result = np.zeros_like(gaussian)
    family = mode >> 2
    codes = labels(words)
    for i in range(codes.shape[1]):
        v = codes[:, i]
        keep = v >= 0
        result[keep] += m['lookup_' + str(i)][family[keep], v[keep]]
    return gaussian, m['mode_log'][mode], .25 * result


def normalize(a):
    return a / a.sum(axis=-1, keepdims=True)


def posterior(emission, transition, occupancy, independent=False):
    likelihood = np.exp(np.maximum(emission - emission.max(axis=1, keepdims=True), -60)).astype(float)
    if independent:
        return normalize(likelihood * occupancy)
    forward = np.empty_like(likelihood)
    forward[0] = normalize(likelihood[0] * occupancy)
    for t in range(1, len(forward)):
        forward[t] = normalize(likelihood[t] * (forward[t-1] @ transition))
    backward = np.ones(likelihood.shape[1])
    for t in range(len(forward)-1, -1, -1):
        forward[t] = normalize(forward[t] * backward)
        if t:
            backward = normalize(transition @ (likelihood[t] * backward))
    return forward


def infer(words, coeff, m, arms):
    gaussian, mode, field = evidence(words, coeff, m)
    order = np.arange(len(words))
    if 'shuffled' in arms:
        for byte in np.unique(words[:, 0]):
            rows = np.flatnonzero(words[:, 0] == byte)
            order[rows] = np.random.default_rng(SEED+int(byte)).permutation(rows)
    for arm in arms:
        if arm == 'prior':
            p = np.broadcast_to(m['occupancy'], (len(words), K))
        else:
            scores = gaussian if arm == 'waveform' else gaussian + mode + (field[order] if arm == 'shuffled' else field)
            p = posterior(scores, m['transition'], m['occupancy'], independent=arm == 'independent')
        yield arm, p


def synthesize(pcm, correction, dose):
    if not dose:
        return pcm.copy(), 0
    windows = frames(pcm)
    # Word centres coincide with odd 10 ms hops. Replicate endpoint corrections.
    mid = np.arange(len(windows))
    a = np.clip((mid-1)//2, 0, len(correction)-1)
    b = np.clip(mid//2, 0, len(correction)-1)
    smooth = (correction[a] + correction[b]) * .5
    out = np.zeros((len(windows)-1)*HOP + WIN)
    norm = np.zeros_like(out)
    for start in range(0, len(windows), 256):
        end = min(len(windows), start+256)
        span = slice(start, end)
        kernel = fft.rfft(windows[span] * WINDOW, n=NFFT)
        delta = np.clip(dose*smooth[span, 1:] @ RESPONSE[1:], -np.log(3.), np.log(3.))
        gain = np.exp(delta * TAPER)
        power = np.abs(kernel[:, BELOW])**2
        factor = np.sqrt(np.maximum(power.sum(axis=1), 1e-16) /
                         np.maximum(np.sum(power * gain[:, BELOW]**2, axis=1), 1e-16))
        gain[:, BELOW] *= np.clip(factor, .5, 2.)[:, None]
        block = fft.irfft(kernel * (gain-1), n=NFFT)[:, :WIN] * WINDOW
        for j in range(WIN//HOP):
            take = slice(j*HOP, (j+1)*HOP)
            place = slice((start+j)*HOP, (end+j)*HOP)
            out[place].reshape(-1, HOP)[:] += block[:, take]
            norm[place].reshape(-1, HOP)[:] += WINDOW[take]**2
    cut = slice(WIN//2, WIN//2+len(pcm))
    raw = np.rint(pcm + (out[cut]/norm[cut])*32768.)
    raw.reshape(-1, WORD)[~np.any(pcm.reshape(-1, WORD), axis=1)] = 0.
    return np.clip(raw, -32768, 32767).astype('<i2'), int(np.count_nonzero((raw < -32768) | (raw > 32767)))


def selfcheck():
    rng = np.random.default_rng(SEED)
    x = rng.integers(-31000, 31001, size=WORD*9, dtype=np.int16)
    y, clipped = synthesize(x, np.zeros((9, 24)), 1.)
    if not np.array_equal(x, y) or clipped or len(analyze(x)) != 9:
        raise ValueError('Failed waveform identity or word clock')
    import itertools
    a = np.array([[.6,.3,.1],[.2,.5,.3],[.1,.6,.3]])
    pri = np.array([.35,.4,.25])
    logp = rng.normal(size=(5, 3))
    direct = np.zeros((5, 3))
    for path in itertools.product(range(3), repeat=5):
        w = pri[path[0]] * np.exp(np.sum(logp[np.arange(5), path])) * np.prod(a[path[:-1], path[1:]])
        direct[np.arange(5), path] += w
    error = np.max(np.abs(posterior(logp, a, pri) - normalize(direct)))
    if error > 1e-12:
        raise ValueError('Forward/backward disagrees with enumerating all possible paths')
    return dict(identity_signed_samples=len(x), brute_force_paths=3**5, posterior_max_error=float(error))
