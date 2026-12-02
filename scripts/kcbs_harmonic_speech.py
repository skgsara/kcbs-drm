"""Restore the observed pitch to the contextual speech waveform on native KCBS word times."""
from contextlib import ExitStack
from hashlib import file_digest
import json
from pathlib import Path
from tempfile import NamedTemporaryFile
import wave

import numpy as np
from scipy.io import wavfile
from scipy.signal import firwin
from scipy.signal.windows import hann

RATE = 32000
WORD = 640
HOP = 320
WINDOW = hann(2 * WORD, sym=False)
FREQUENCIES = np.fft.rfftfreq(2 * WORD, 1 / RATE)
LOWPASS = firwin(257, [80, 4000], pass_zero=False, fs=RATE)
SCALE = 2 / np.sqrt(2 * WORD * np.sum(WINDOW**2))
EDGE = np.sin(np.linspace(0, np.pi / 2, 160))**2
CHUNK_WORDS = 64


def digest(path):
    with path.open("rb") as handle:
        return file_digest(handle, "sha256").hexdigest()


def received_pitch(receiver):
    report = json.loads((receiver / "report.json").read_bytes())
    diversity = report.get("diversity", {})
    native = diversity if diversity.get("status") == "combined" else report
    with np.load(receiver / native["estimated_voiced_pitch"]["file"], allow_pickle=False) as src:
        voiced = 20 * src["ticks"].astype(np.int64) + src["slots"]
        voiced_hz = src["estimated_pitch_hz"][:, 3]
    with np.load(receiver / native["direct_generic_pitch"]["file"], allow_pickle=False) as src:
        late = src["lag_samples"][:, :, 1]
        same = np.isfinite(late).all(axis=1) & (late[:, 0] == late[:, 1])
        generic = (20 * src["ticks"].astype(np.int64) + src["slots"])[same]
        generic_hz = 12800 / late[same, 0]
    coords = np.concatenate((voiced, generic))
    hz = np.concatenate((voiced_hz, generic_hz))
    idx = np.argsort(coords)
    if np.any(np.diff(coords[idx]) <= 0) or not np.all(np.isfinite(hz) & (hz > 0)):
        raise ValueError("Invalid native pitch coordinates or frequencies")
    return coords[idx], hz[idx]


def windowed(x, lo, length):
    """Read a fixed analysis frame, padding only at the ends of the source file."""
    left, right = max(0, lo), min(len(x), lo + length)
    return np.pad(x[left:right].astype(float), (left - lo, lo + length - right))


def blocks(x, pitch, start, end, first):
    """Yield revised samples while carrying the oscillator phase through each pitched run."""
    elapsed = 0.
    phase_zero = ((int(first + start) * 2654435761) % 65536) / 65536
    run_length = (end - start) * WORD
    for word in range(start, end, CHUNK_WORDS):
        stop = min(end, word + CHUNK_WORDS)
        a, b = (word - start) * WORD, (stop - start) * WORD
        sample = word * WORD
        freq = np.repeat(pitch[word:stop], WORD)
        total = np.cumsum(np.r_[elapsed, freq[:-1]])
        elapsed = total[-1] + freq[-1]
        phase = 2 * np.pi * (phase_zero + total / RATE)
        value, norm = np.zeros(b-a), np.zeros(b-a)
        for c in range(max(0, a - WORD + HOP), min(run_length, b + WORD - HOP) + 1, HOP):
            center = pitch[start + min(c, run_length - 1) // WORD]
            num = int(4000 // center)
            if num == 0:
                continue
            ix = np.rint(FREQUENCIES / center).astype(int)
            bins = (FREQUENCIES >= 80) & (FREQUENCIES <= 4000) & (ix >= 1) & (ix <= num)
            frame = windowed(x, start * WORD + c - WORD, 2 * WORD)
            spectrum = np.fft.rfft(frame * WINDOW)
            power = np.bincount(ix[bins], np.abs(spectrum[bins])**2, minlength=num+1)[1:]
            coeff = SCALE * np.sqrt(power)
            orders = np.arange(1, num+1)
            coeff[orders * center < 80] = 0
            lo, hi = max(a, c - WORD), min(b, c + WORD)
            overlap = slice(lo - a, hi - a)
            weight = WINDOW[lo - c + WORD:hi - c + WORD]
            value[overlap] += weight * (np.sin(phase[overlap, None] * orders) @ coeff)
            norm[overlap] += weight
        taper = np.ones(b-a)
        if word == start:
            taper[:len(EDGE)] = EDGE
        if stop == end:
            taper[-len(EDGE):] = EDGE[::-1]
        low = np.convolve(windowed(x, sample - 128, b - a + 256), LOWPASS, "valid")
        yield sample, x[sample:stop*WORD] - taper*low + taper*value/np.maximum(norm, 1e-8)


def synthesize(source, dest, pitch, first, raw_path):
    fs, x = wavfile.read(source, mmap=True)
    if fs != RATE or x.ndim != 1 or x.dtype != np.int16 or len(x) != len(pitch) * WORD or not len(x):
        raise ValueError("Unexpected speech playback format or native timeline")
    eligible = np.isfinite(pitch) & x.reshape(-1, WORD).any(axis=1)
    edges = np.r_[0, np.flatnonzero(eligible[1:] != eligible[:-1]) + 1, len(pitch)]
    eligible_words = int(eligible.sum())
    chunk = CHUNK_WORDS * WORD

    with ExitStack() as cleanup:
        scratch = None
        if eligible_words:
            handle = raw_path.open("w+b")
            cleanup.callback(raw_path.unlink, missing_ok=True)
            scratch = cleanup.enter_context(handle)

        peak = 0.
        for start, end in zip(edges[:-1], edges[1:]):
            if eligible[start]:
                for _, revised in blocks(x, pitch, start, end, first):
                    revised.tofile(scratch)
                    peak = max(peak, abs(float(revised.min())), abs(float(revised.max())))
            else:
                # The input is memory-mapped. Its untouched samples need no
                # writable copy or temporary float conversion for the reduction.
                original = x[start*WORD:end*WORD]
                peak = max(peak, abs(float(original.min())), abs(float(original.max())))
        if scratch is not None:
            if scratch.tell() != eligible_words * WORD * np.dtype(np.float64).itemsize:
                raise ValueError("Incomplete harmonic speech scratch")
            scratch.seek(0)

        gain = min(1., 31456 / max(1., peak))
        magnitude = 0
        output = Path(dest)
        # Preserve in-place use, where truncating the output would invalidate
        # the same mapping from which unchanged samples are still being read.
        in_place = output.exists() and output.samefile(source)
        if in_place:
            with NamedTemporaryFile(dir=output.parent, delete=False) as temp:
                output = Path(temp.name)
            cleanup.callback(output.unlink, missing_ok=True)
        with wave.open(str(output), "wb") as out:
            out.setparams((1, 2, RATE, len(x), "NONE", "not compressed"))
            for start, end in zip(edges[:-1], edges[1:]):
                for lo in range(start*WORD, end*WORD, chunk):
                    hi = min(lo + chunk, end*WORD)
                    if eligible[start]:
                        values = np.fromfile(scratch, dtype=np.float64, count=hi-lo)
                        if len(values) != hi-lo:
                            raise ValueError("Short read of harmonic speech scratch")
                    else:
                        values = x[lo:hi]
                    pcm = np.rint(values * gain).astype("<i2")
                    magnitude = max(magnitude, int(np.abs(pcm.astype(np.int32)).max()))
                    out.writeframesraw(pcm.tobytes())
        if in_place:
            output.replace(dest)
    return dict(harmonic_words=eligible_words, gain=gain, maximum_signed_magnitude=magnitude)


def apply_received(receiver, directory, rows):
    if not rows:
        return
    coords, frequencies = received_pitch(receiver)
    for i, row in enumerate(rows):
        first = 20 * row["first_native_tick"] + row["first_slot"]
        samples = row["samples"]
        if samples % WORD:
            raise ValueError("Invalid native word clock")
        pitch = np.full(samples // WORD, np.nan)
        for offset, length in row["received_ranges"]:
            word = first + offset
            a, b = np.searchsorted(coords, [word, word + length])
            pitch[coords[a:b] - first] = frequencies[a:b]
        source = directory / row["file"]
        if digest(source) != row["sha256"]:
            raise ValueError("Contextual waveform differs from its signed receipt")
        dest = directory / f"harmonic-{i:03d}.wav"
        health = synthesize(source, dest, pitch, first, directory / f"harmonic-{i:03d}.raw")
        row.update(health, contextual_sha256=row["sha256"], file=dest.name, sha256=digest(dest))
