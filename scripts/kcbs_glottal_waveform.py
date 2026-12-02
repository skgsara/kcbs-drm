"""Shape directly received TC_0_0 glottal impulses for estimated speech playback."""
import numpy as np
from scipy.signal import butter, resample_poly, sosfiltfilt

from evs_transition_glottal import transition_glottal


RATE = 32000
HOP = 640
SPAN = 256
_WIDTH = 2 * HOP
_FREQUENCIES = np.fft.rfftfreq(_WIDTH, 1 / RATE)
_FREQ_MEL = 2595 * np.log10(1 + _FREQUENCIES / 700)
_EDGES = np.linspace(0, _FREQ_MEL[-1], 33)
_CENTERS = (_EDGES[:-1] + _EDGES[1:]) / 2
_CUTOFF = np.where(_FREQUENCIES <= 3500, 1., np.where(_FREQUENCIES < 4000,
                   .5 + .5 * np.cos(np.pi * (_FREQUENCIES-3500) / 500), 0.))
_FADE = np.ones(SPAN)
_FADE[:32] = .5 - .5 * np.cos(np.pi * np.arange(32) / 31)
_FADE[-32:] = _FADE[:32][::-1]
_VISIBLE = np.arange(33) % 3 != 1


def minimum_phase(bands):
    """Factor the frozen log-magnitude envelope and taper at 3.5–4 kHz."""
    logmag = np.interp(_FREQ_MEL, _CENTERS, bands)
    cepstrum = np.fft.irfft(logmag - logmag.mean(), _WIDTH)
    causal = np.zeros_like(cepstrum)
    causal[[0, _WIDTH//2]] = cepstrum[[0, _WIDTH//2]]
    causal[1:_WIDTH//2] = 2 * cepstrum[1:_WIDTH//2]
    response = np.exp(np.fft.rfft(causal)) * _CUTOFF
    return np.fft.irfft(response, _WIDTH)[:SPAN]


def ordered_onsets(words, bands, pcm):
    """Yield (word index, 256 rounded PCM samples) for verified complete words.

    Supply one uninterrupted run of received 33-octet projections, one row
    of 32 predicted log magnitudes per word, and the original calibrated
    PCM16 baseline (640 samples per word). The caller has already checked
    the direct mask. Unavailable octets must be zero placeholders. Returned
    values precede final saturation. No input samples are modified.
    """
    words, bands, pcm = np.asarray(words), np.asarray(bands), np.asarray(pcm)
    if (words.ndim != 2 or words.shape[1] != 33 or words.dtype != np.uint8
            or np.any(words[:, ~_VISIBLE]) or bands.shape != (len(words), 32)
            or not np.isfinite(bands).all() or pcm.shape != (len(words)*HOP,) or pcm.dtype != np.int16):
        raise ValueError("expected complete direct words, finite 32-band estimates and calibrated PCM16")
    data = transition_glottal(words, np.broadcast_to(_VISIBLE, words.shape))
    rows = data["source_row"]
    if not len(rows):
        return

    # Filter the original uninterrupted run once. Keep the original samples
    # for every insertion even if the caller applies yielded updates in place.
    lower = sosfiltfilt(butter(4, 4000, fs=RATE, output="sos"), pcm.astype(float))
    indices = rows[:, None]*HOP + np.arange(SPAN)
    baseline_regions = pcm[indices]
    for i, row in enumerate(rows):
        core = np.pad(data["prototype"][i].astype(float), (0, 64))
        raised = resample_poly(core, 5, 2)
        signal = np.convolve(raised, minimum_phase(bands[row]))[:SPAN]
        norm = np.linalg.norm(signal)
        if not np.isfinite(norm) or norm <= 0:
            raise ValueError("invalid synthesized transition excitation")
        low = lower[indices[i]]
        insertion = baseline_regions[i] + _FADE * (signal * (np.linalg.norm(low) / norm) - low)
        rounded = np.rint(insertion)
        if not np.isfinite(rounded).all():
            raise ValueError("nonfinite transition PCM")
        yield int(row), rounded
