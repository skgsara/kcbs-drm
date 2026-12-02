"""Measure the sample-clock error from a single, centered stereo DRM I/Q file."""
from collections import Counter, deque
from contextlib import ExitStack
from fractions import Fraction
from math import gcd
from tempfile import TemporaryFile

import numpy as np
from scipy.signal import resample_poly
import soundfile as sf

RATE = 12000
SYMBOL = 320
WINDOW = 16
PILOTS = (750, 2250, 3000)
PAIRS = ((0, 1), (0, 2), (1, 2))
MODES = {'A': 288, 'B': 256}


def _guard(signal, useful):
    length = SYMBOL - useful
    x = signal[2*SYMBOL:-2*SYMBOL]
    count = (len(x)-useful)//SYMBOL*SYMBOL
    a, b = x[:count], x[useful:useful+count]

    def rolling(vals):
        fold = vals.reshape(-1, SYMBOL).sum(axis=0)
        return np.convolve(np.r_[fold, fold[:length-1]], np.ones(length), 'valid')

    score = abs(rolling(a.conj()*b)) / np.maximum(np.sqrt(rolling(abs(a)**2)*rolling(abs(b)**2)), 1e-30)
    phase = int(np.argmax(score))
    return phase, score[phase], score[phase]-np.median(score)


def _guard_position(x):
    measured = {mode:_guard(x, useful) for mode, useful in MODES.items()}
    mode, other = sorted(MODES, key=lambda m:measured[m][2], reverse=True)
    phase, coherence, contrast = measured[mode]
    if coherence >= .20 and contrast >= .10 and contrast >= 1.5*measured[other][2]:
        return mode, phase
    return None, None


def _peak(power, index):
    a, b, c = np.log(np.maximum(power[index-1:index+2], 1e-100))
    denominator = 2*(a-2*b+c)
    return index + (np.clip((a-c)/denominator, -.5, .5) if denominator else 0.)


def _common_offset(x):
    # Search a shared tune offset in each eight-second half before measuring
    # differences among the three references on the independent 16 s spectrum.
    power = abs(np.fft.fft(x*np.hanning(len(x))))**2
    offsets = []
    for hz in PILOTS:
        index = hz*8
        band = np.arange(index-35*8, index+35*8+1)
        peak = int(band[np.argmax(power[band])])
        region = np.arange(index-60*8, index+60*8+1)
        floor = np.median(power[region[abs(region-peak)>3*8]])
        if floor>0 and power[peak]>=10*floor:
            offsets.append(float(_peak(power, peak)/8-hz))
    supported = [[v for v in offsets if abs(v-(a+b)/2)<=.75]
                 for i,a in enumerate(offsets) for b in offsets[:i] if abs(a-b)<=.75]
    return float(np.median(max(supported, key=len))) if supported else None


def _pilot_offsets(x):
    tuning = [v for chunk in np.split(x, 2) if (v:=_common_offset(chunk)) is not None]
    if not tuning:
        return [None]*3
    common = np.median(tuning)
    power = abs(np.fft.fft(x*np.hanning(len(x))))**2
    result = []
    for hz in PILOTS:
        center = (hz+common)*WINDOW
        band = np.arange(int(np.ceil(center-2.5*WINDOW)), int(np.floor(center+2.5*WINDOW))+1)
        peak = int(band[np.argmax(power[band])])
        region = np.arange(round(center-12*WINDOW), round(center+12*WINDOW)+1)
        floor = np.median(power[region[abs(region-center)>=3*WINDOW]])
        good = peak not in (band[0],band[-1]) and floor>0 and power[peak]>=10**1.2*floor
        result.append(float(_peak(power,peak)/WINDOW-hz) if good else None)
    return result


class _Boundary:
    """Exact slope histogram: at most 48 lag values and bounded integer displacement."""
    def __init__(self):
        self.recent = deque()
        self.slopes = Counter()

    def update(self, seconds, phase):
        prior = self.recent
        if phase is None:
            prior.clear()
            return
        if prior:
            delta = (phase-prior[-1][1]+160)%320-160
            if seconds-prior[-1][0]!=2 or abs(delta)>40:
                prior.clear()
        position = prior[-1][2]+delta if prior else phase
        while prior and seconds-prior[0][0]>96:
            prior.popleft()
        for t, _, old in prior:
            elapsed = seconds-t
            if elapsed>=24:
                self.slopes[-1e6*(position-old)/(RATE*elapsed)] += 1
        prior.append((seconds,phase,position))

    def summary(self):
        if not self.slopes:
            return dict(pairs=0, ppm=None, p10_p90=[])
        values = sorted(self.slopes)
        ranks = np.cumsum([self.slopes[v] for v in values])
        total = int(ranks[-1])
        estimates = []
        for q in (.1,.5,.9):
            index = q*(total-1)
            a, b = np.searchsorted(ranks, [int(np.floor(index)), int(np.ceil(index))], side='right')
            estimates.append(float(values[a]+(index-np.floor(index))*(values[b]-values[a])))
        return dict(pairs=total,ppm=estimates[1],p10_p90=[estimates[0],estimates[2]])


def _qualify(support, timing, pairs):
    early = timing['early']['ppm']
    wide = pairs['early']['750-3000']['median']
    late_wide = pairs['late']['750-3000']['median']
    pair_rows = [v for half in pairs.values() for v in half.values()]
    enough_pairs = all(r['n']>=4 for r in pair_rows)

    def close(v, target, absolute, relative):
        return (v is not None and target is not None and v*target>0
                and abs(v-target)<=max(absolute,relative*abs(target)))

    guard = dict(guard_support=support>=.6 and all(v['pairs']>=30 for v in timing.values()),
                 usable_scale=early is not None and 10<=abs(early)<=1000,
                 guard_replication=close(timing['late']['ppm'],early,6,.15), spectral_support=enough_pairs,
                 spectral_replication=all(close(v['median'],early,10,.30) for v in pair_rows))
    pilot = dict(mode_support=support>=.6, spectral_support=enough_pairs,
                 usable_scale=wide is not None and 200<=abs(wide)<=1000,
                 spectral_replication=all(close(v['median'],wide,25,.10) for v in pair_rows),
                 wide_pair_replication=close(late_wide,wide,10,.05))
    name, ppm = None, None
    if all(guard.values()):
        name, ppm = 'guard_and_pilots', early
    elif all(pilot.values()):
        name, ppm = 'pilot_spacing', wide
    ratio = Fraction(1+ppm/1e6).limit_denominator(100000) if ppm is not None else None
    return dict(qualified=name is not None,qualification=name,discovery_ppm=ppm,gates=guard,
                pilot_spacing_gates=pilot,correction_ratio=[ratio.numerator,ratio.denominator] if ratio else None)


def _pair_summary(col):
    # Sorting the contiguous half-column in place keeps exact order statistics
    # with only a small fixed amount of extra RAM even for a multi-day file.
    col.sort()
    n = int(np.searchsorted(col,np.nan))
    if not n:
        return dict(n=0,median=None,p10_p90=[])
    q = []
    for p in (.1,.5,.9):
        index = p*(n-1)
        a, b = col[int(np.floor(index))],col[int(np.ceil(index))]
        q.append(float(a+(index-np.floor(index))*(b-a)))
    return dict(n=n,median=q[1],p10_p90=[q[0],q[2]])


def survey(channel_path):
    """Survey all complete 16 s windows of the supplied centered I/Q container.

    The input must have I on the left and Q on the right. Its declared sample
    rate sets the nominal clock. The result's ppm corrects sample count by
    (1 + ppm/1e6), approximated by `correction_ratio`. A short file or a failed
    physical gate returns no correction. Trailing partial windows are ignored.
    """
    with sf.SoundFile(channel_path) as source, ExitStack() as resources:
        if source.channels!=2 or source.samplerate<=2*(max(PILOTS)+60):
            raise ValueError('expected centered stereo I/Q with Nyquist frequency above the 3000 Hz pilot')
        rate = source.samplerate
        block = WINDOW*rate
        windows = len(source)//block
        half = windows//2
        common = gcd(rate,RATE)
        states = {key:{m:_Boundary() for m in MODES} for key in ('early','late')}
        mode_counts = Counter()
        # Only three scalars per 16 s window. Use disk-backed order statistics
        # for long captures; IQ and spectra never span more than one window.
        shape = (len(PAIRS),windows)
        if windows>8192:
            scratch = resources.enter_context(TemporaryFile())
            offsets = np.memmap(scratch,mode='w+',dtype=np.float64,shape=shape)
        else:
            offsets = np.empty(shape)
        for i in range(windows):
            samples = source.read(block,dtype='float64')
            if len(samples)!=block or not np.isfinite(samples).all():
                raise ValueError('truncated or nonfinite sample-clock survey input')
            x = samples[:,0]+1j*samples[:,1]
            if rate!=RATE:
                x = resample_poly(x,RATE//common,rate//common)
            sample = _pilot_offsets(x)
            for p,(a,b) in enumerate(PAIRS):
                offsets[p,i] = ((sample[b]-sample[a])*1e6/(PILOTS[b]-PILOTS[a])
                                if sample[a] is not None and sample[b] is not None else np.nan)
            panel = states['early' if i<half else 'late']
            for j,small in enumerate(np.split(x,8)):
                mode, phase = _guard_position(small)
                mode_counts[mode] += 1
                for m,state in panel.items():
                    state.update(WINDOW*i+2*j,phase if m==mode else None)
        mode = max(MODES,key=lambda m:mode_counts[m])
        support = mode_counts[mode]/(windows*8) if windows else 0.
        timing = {k:collection[mode].summary() for k,collection in states.items()}
        pairs = {k:{f'{PILOTS[a]}-{PILOTS[b]}':_pair_summary(offsets[p,segment])
                    for p,(a,b) in enumerate(PAIRS)} for k,segment in (('early',slice(0,half)),('late',slice(half,windows)))}
        return dict(sample_rate_hz=rate,source_frames=len(source),windows=windows,mode=mode if support else None,
                    guard_support=support,guard=timing,pilot_pairs=pairs,**_qualify(support,timing,pairs))
