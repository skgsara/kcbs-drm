"""Measure persistent off-grid carriers and subtract them from pilot-centred DRM IQ."""
from hashlib import file_digest
from pathlib import Path
from tempfile import TemporaryDirectory

import numpy as np
import soundfile as sf
from scipy.ndimage import median_filter
from scipy.signal import butter, find_peaks, sosfiltfilt

from resample_iq import pcm16_container


def survey(iq, scratch):
    """Measure the registered eight-second line excess on the original sample clock."""
    frequencies = np.arange(-36000, 36000) / 8
    with sf.SoundFile(iq) as source, TemporaryDirectory(dir=scratch) as temp:
        rate = source.samplerate
        if source.channels != 2 or rate < 9000:
            raise ValueError("line survey requires complex IQ covering ±4.5 kHz")
        size = 8 * rate
        windows = len(source) // size
        if not windows:
            return dict(windows=0, lines=[])
        # Preserve float64 medians at every bin without keeping the full survey in RAM.
        excess = np.memmap(Path(temp) / "line-excess.bin", mode="w+", dtype=np.float64,
                           shape=(windows, len(frequencies)))
        support = np.zeros(len(frequencies), dtype=np.int64)
        centers = frequencies.reshape(-1, 32).mean(axis=1)
        hann = np.hanning(size)
        for window in range(windows):
            data = source.read(size, dtype="float64")
            if len(data) != size or not np.isfinite(data).all():
                raise ValueError("invalid IQ in line survey")
            signal = data[:, 0] + 1j * data[:, 1]
            fft = np.fft.fftshift(np.fft.fft(signal * hann))
            power = 20 * np.log10(np.maximum(abs(fft[size // 2 - 36000:size // 2 + 36000]), 1e-18))
            background = median_filter(np.median(power.reshape(-1, 32), axis=1), size=11, mode="nearest")
            row = power - np.interp(frequencies, centers, background)
            excess[window] = row
            support += row > 12

        median = np.empty(len(frequencies))
        # A transposed chunk makes the time samples contiguous for the median.
        cols = max(1, min(1024, (8 * 1024**2) // (windows * median.itemsize)))
        for start in range(0, len(frequencies), cols):
            stop = min(len(frequencies), start + cols)
            time_series = excess[:, start:stop].T.copy()
            median[start:stop] = np.median(time_series, axis=1, overwrite_input=True)
        del excess
    peaks, _ = find_peaks(median, height=15)
    lines = []
    for index in peaks[np.argsort(median[peaks])[::-1]]:
        hz = float(frequencies[index])
        if min(abs(hz - protected) for protected in (0, 750, 2250, 3000)) <= 60:
            continue
        if abs(hz - 46.875 * round(hz / 46.875)) <= 3:
            continue
        fraction = float(support[index] / windows)
        if fraction < .60 or any(abs(hz - line["hz"]) < 15 for line in lines):
            continue
        lines.append(dict(hz=hz, median_excess_db=float(median[index]), fraction_excess_12db=fraction))
        if len(lines) == 4:
            break
    return dict(windows=windows, lines=lines)


def subtract(iq, output, lines):
    """Apply the fixed two-Hz subtraction to each original, unmixed narrow carrier."""
    clipped = 0
    input_power = 0.0
    frequencies = [float(line["hz"]) for line in lines]
    removed = np.zeros(len(lines))
    with sf.SoundFile(iq) as source:
        rate, frames = source.samplerate, len(source)
        if source.channels != 2 or frames < 1 or rate < 9000:
            raise ValueError("narrow-line subtraction requires nonempty complex IQ covering ±4.5 kHz")
        if Path(iq).resolve() == Path(output).resolve():
            raise ValueError("filtered IQ requires a separate output file")
        sos = butter(2, 2, fs=rate, output="sos")
        with sf.SoundFile(output, "w", rate, 2, subtype="PCM_16", format=pcm16_container(frames)) as target:
            # At 2 Hz the two-pole filter's slowest decay is exp(-8.88 t).
            # An eight-second halo puts each artificial end below PCM16 resolution.
            for start in range(0, frames, 16 * rate):
                stop = min(start + 16 * rate, frames)
                left, right = max(0, start - 8 * rate), min(frames, stop + 8 * rate)
                source.seek(left)
                data = source.read(right - left, dtype="float64")
                if len(data) != right - left or not np.isfinite(data).all():
                    raise ValueError("invalid IQ in line subtraction")
                signal = data[:, 0] + 1j * data[:, 1]
                core = slice(start - left, stop - left)
                result = signal[core].copy()
                input_power += float(np.vdot(result, result).real)
                time = np.arange(left, right) / rate
                for i, hz in enumerate(frequencies):
                    oscillator = np.exp(2j * np.pi * hz * time)
                    baseband = sosfiltfilt(sos, signal * oscillator.conj())
                    line = oscillator[core] * baseband[core]
                    removed[i] += float(np.vdot(line, line).real)
                    result -= line
                components = np.column_stack((result.real, result.imag))
                clipped += int(np.count_nonzero((components < -1) | (components > 32767 / 32768)))
                target.write(np.clip(np.rint(components * 32768), -32768, 32767).astype(np.int16))
            if target.tell() != frames:
                raise ValueError("line subtraction changed sample count")
    fractions = {str(hz): float(power / input_power) if input_power else 0.0
                 for hz, power in zip(frequencies, removed, strict=True)}
    with Path(output).open("rb") as stream:
        digest = file_digest(stream, "sha256").hexdigest()
    return dict(source_samples=frames, clipped_components=clipped, filtered_sha256=digest,
                removed_power_fractions=fractions)
