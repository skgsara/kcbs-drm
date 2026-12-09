"""Audio level, LSD, LR1 matching, fade, TPDF dither, canonical WAV and stored kit zip helpers
(LISTEN-SESSION-SPEC.md sections 7.3 B3/B4/B5/B11/B12, 8 LR0-LR2/8.1, 9.5).

Importing this module has no side effects and creates no files until a writer is called.
"""
import calendar
from dataclasses import dataclass
import io
import os
from pathlib import Path
import re
import wave
import zipfile

import numpy as np

from . import contract
from . import listen_constants as K
from . import listen_pins as LP
from . import listen_select as LS

SAMPLE_RATE = 32000
CHANNELS = 1
SAMPWIDTH = 2
FRAME_SAMPLES = K.SAMPLES_PER_SLOT      # 640
CLIP_SAMPLES = K.SAMPLES_PER_EXCERPT    # 307200
FADE_SAMPLES = FRAME_SAMPLES            # 640
WAV_HEADER_BYTES = 44
WAV_TOTAL_BYTES = WAV_HEADER_BYTES + SAMPWIDTH * CLIP_SAMPLES   # 614444
WAV_MTIME_UTC = calendar.timegm((2026, 12, 5, 12, 0, 0, 0, 0, 0))
ZIP_DATE_TIME = (1980, 1, 1, 0, 0, 0)

ACTIVE_ENERGY_THR = FRAME_SAMPLES * (32768.0 * (10.0 ** (K.ACTIVE_DBFS / 20.0))) ** 2
LR1_MIN_GAIN = 0.125
LR1_MAX_GAIN = 8.0
LR1_PEAK_CAP = 32000.0
DITHER_TAG = 31
DITHER_MAX_R = 9

CLIP_NAME_RE = re.compile(r'^s[12]_\d{2}_[12]\.wav$')
PILOT_CLIP_NAME_RE = re.compile(r'^p\d{2}_[12]\.wav$')


@dataclass(frozen=True)
class LR1Result:
    audio: np.ndarray
    gain: float
    l_s_db: object
    l_e_db: object
    clamped: bool
    peak_capped: bool
    active_frames: int


@dataclass(frozen=True)
class DitherResult:
    audio: np.ndarray
    clip_serial: int
    dither_r: int


def rail_count(x):
    """Count samples equal to -32768 or 32767."""
    a = np.asarray(x, dtype=np.int16)
    return int(((a == -32768) | (a == 32767)).sum())


def has_rail(x):
    """True iff any sample equals -32768 or 32767."""
    return rail_count(x) > 0


def rms_dbfs(x):
    """20 log10(rms / 32768) on int16/float samples; -inf for digital silence (0 rms)."""
    arr = np.asarray(x, dtype=np.float64).reshape(-1)
    if arr.size == 0:
        raise ValueError('empty audio array')
    ms = float(np.mean(arr ** 2))
    if ms <= 0.0:
        return float('-inf')
    return float(20.0 * np.log10(np.sqrt(ms) / 32768.0))


def active_frame_mask(x):
    """Boolean mask (n_frames,) over whole 640-sample frames whose sum of squares exceeds ACTIVE_ENERGY_THR (-60 dBFS)."""
    arr = np.asarray(x, dtype=np.float64).reshape(-1)
    n_f = arr.size // FRAME_SAMPLES
    if n_f == 0:
        return np.zeros(0, dtype=bool)
    frames = arr[:n_f * FRAME_SAMPLES].reshape(n_f, FRAME_SAMPLES)
    return (frames ** 2).sum(axis=1) > ACTIVE_ENERGY_THR


def lsd(x, ref):
    """Log-spectral distance (section 8.1, exact panel.py definition): mean over active ref frames of
    sqrt(mean_{50<=f<8000 Hz} ((20 log10(PX+1) - 20 log10(PR+1))^2)). Returns None when ref has no active frame."""
    x_arr = np.asarray(x).reshape(-1)
    r_arr = np.asarray(ref).reshape(-1)
    if x_arr.size != r_arr.size:
        raise ValueError('lsd length mismatch: %d vs %d' % (x_arr.size, r_arr.size))
    n_f = r_arr.size // FRAME_SAMPLES
    if n_f == 0:
        raise ValueError('lsd requires at least one 640-sample frame')
    X = x_arr[:n_f * FRAME_SAMPLES].astype(np.float32).reshape(n_f, FRAME_SAMPLES)
    R = r_arr[:n_f * FRAME_SAMPLES].astype(np.float32).reshape(n_f, FRAME_SAMPLES)
    act = (R.astype(np.float64) ** 2).sum(axis=1) > ACTIVE_ENERGY_THR
    if not act.any():
        return None
    w = np.hanning(FRAME_SAMPLES).astype(np.float32)
    PX = np.abs(np.fft.rfft(X * w, axis=1))
    PR = np.abs(np.fft.rfft(R * w, axis=1))
    fq = np.fft.rfftfreq(FRAME_SAMPLES, 1.0 / SAMPLE_RATE)
    lo = (fq >= 50.0) & (fq < 8000.0)
    S = 20.0 * np.log10(PX + 1.0) - 20.0 * np.log10(PR + 1.0)
    return float(np.sqrt((S[act][:, lo] ** 2).mean(axis=1)).mean())


def apply_lr1(s_clip, e_clip):
    """Rule LR1 (section 8): one scalar gain on E per excerpt matched over the frames active in S."""
    s = np.asarray(s_clip, dtype=np.float64).reshape(-1)
    e = np.asarray(e_clip, dtype=np.float64).reshape(-1)
    if s.size != e.size or s.size == 0 or (s.size % FRAME_SAMPLES) != 0:
        raise ValueError('LR1 requires equal non-empty multiples of %d samples (got %d vs %d)'
                         % (FRAME_SAMPLES, s.size, e.size))
    sf = s.reshape(-1, FRAME_SAMPLES)
    ef = e.reshape(-1, FRAME_SAMPLES)
    act = (sf ** 2).sum(axis=1) > ACTIVE_ENERGY_THR
    n_act = int(act.sum())
    if n_act == 0:
        l_s_db = None
        l_e_db = None
        g = 1.0
        clamped = False
    else:
        ms_s = float((sf[act] ** 2).mean())
        ms_e = float((ef[act] ** 2).mean())
        l_s_db = float(10.0 * np.log10(ms_s))
        if ms_e <= 0.0:
            l_e_db = float('-inf')
            g_raw = float('inf')
            g = LR1_MAX_GAIN
        else:
            l_e_db = float(10.0 * np.log10(ms_e))
            g_raw = float(10.0 ** ((l_s_db - l_e_db) / 20.0))
            g = min(max(g_raw, LR1_MIN_GAIN), LR1_MAX_GAIN)
        clamped = (g != g_raw)
    max_abs_e = float(np.abs(e).max())
    peak_capped = False
    if max_abs_e > 0.0 and (g * max_abs_e) > LR1_PEAK_CAP:
        g = float(LR1_PEAK_CAP / max_abs_e)
        peak_capped = True
    audio = np.clip(np.rint(g * e), -32768, 32767).astype(np.int16)
    return LR1Result(audio, float(g), l_s_db, l_e_db, clamped, peak_capped, n_act)


def apply_fade(y):
    """9.5 raised cosine fade over 640 samples (20 ms) at start and end; returns float64."""
    arr = np.asarray(y, dtype=np.float64).copy().reshape(-1)
    if arr.size < 2 * FADE_SAMPLES:
        raise ValueError('clip length %d shorter than 2 * fade (%d)' % (arr.size, 2 * FADE_SAMPLES))
    r = np.sin(0.5 * np.pi * (np.arange(FADE_SAMPLES, dtype=np.float64) + 0.5) / FADE_SAMPLES) ** 2
    arr[:FADE_SAMPLES] *= r
    arr[-FADE_SAMPLES:] *= r[::-1]
    return arr


def fade_and_dither(x, clip_serial, *, seed=K.SEED, max_r=DITHER_MAX_R):
    """Apply 640-sample raised-cosine edge fade and independent TPDF dither stream [SEED, 31, k, r],
    re-drawing with r+1 up to max_r (9) on dither rail (9.5, B5)."""
    faded = apply_fade(x)
    n = faded.size
    k = int(clip_serial)
    for r in range(int(max_r) + 1):
        rng = np.random.default_rng([int(seed), DITHER_TAG, k, r])
        d = rng.random(n) - rng.random(n)
        out = np.clip(np.rint(faded + d), -32768, 32767).astype(np.int16)
        if not has_rail(out):
            return DitherResult(out, k, r)
    raise LS.BuildCheckFailed('B5', {
        'what': 'clip still has rail sample (-32768 or 32767) after dither redraw r=%d' % max_r,
        'clip_serial': k,
    })


def _assert_canonical_header(data):
    if len(data) < WAV_HEADER_BYTES:
        raise LS.BuildCheckFailed('B3', {'what': 'WAV shorter than 44 bytes', 'bytes': len(data)})
    if data[:4] != b'RIFF' or data[8:16] != b'WAVEfmt ' or data[36:40] != b'data':
        raise LS.BuildCheckFailed('B3', {'what': 'non-canonical WAV header'})
    riff_size = int.from_bytes(data[4:8], 'little')
    fmt_size = int.from_bytes(data[16:20], 'little')
    audio_fmt = int.from_bytes(data[20:22], 'little')
    channels = int.from_bytes(data[22:24], 'little')
    rate = int.from_bytes(data[24:28], 'little')
    byte_rate = int.from_bytes(data[28:32], 'little')
    block_align = int.from_bytes(data[32:34], 'little')
    bits = int.from_bytes(data[34:36], 'little')
    data_bytes = int.from_bytes(data[40:44], 'little')
    if (fmt_size, audio_fmt, channels, rate, byte_rate, block_align, bits) != (
        16, 1, CHANNELS, SAMPLE_RATE, SAMPLE_RATE * CHANNELS * SAMPWIDTH, CHANNELS * SAMPWIDTH, SAMPWIDTH * 8
    ):
        raise LS.BuildCheckFailed('B3', {
            'what': 'unexpected WAV format fields',
            'fmt': (fmt_size, audio_fmt, channels, rate, byte_rate, block_align, bits),
        })
    if riff_size != WAV_TOTAL_BYTES - 8 or data_bytes != CLIP_SAMPLES * SAMPWIDTH or len(data) != WAV_TOTAL_BYTES:
        raise LS.BuildCheckFailed('B3', {
            'what': 'unexpected WAV size',
            'riff_size': riff_size, 'data_bytes': data_bytes, 'total_bytes': len(data),
        })


def wav_bytes(samples, *, check_length=True, check_rail=True):
    """Serialize mono 32 kHz 16-bit PCM WAV with canonical 44-byte header (B3, B5)."""
    arr = np.asarray(samples)
    if arr.ndim != 1 or arr.dtype != np.int16:
        raise ValueError('samples must be 1D int16 array (got ndim=%d dtype=%s)' % (arr.ndim, arr.dtype))
    if check_length and arr.size != CLIP_SAMPLES:
        raise LS.BuildCheckFailed('B3', {'what': 'clip does not have 307200 samples', 'samples': int(arr.size)})
    if check_rail and has_rail(arr):
        raise LS.BuildCheckFailed('B5', {'what': 'clip contains rail sample (-32768 or 32767)',
                                         'rail_samples': rail_count(arr)})
    buf = io.BytesIO()
    with wave.open(buf, 'wb') as w:
        w.setnchannels(CHANNELS)
        w.setsampwidth(SAMPWIDTH)
        w.setframerate(SAMPLE_RATE)
        w.writeframes(arr.astype('<i2', copy=False).tobytes())
    raw = buf.getvalue()
    if check_length:
        _assert_canonical_header(raw)
    return raw


def write_wav(path, samples, *, repo_root=None, check_rail=True):
    """Write canonical WAV file with fixed mtime 2026-12-05T12:00:00Z, refusing tracked directories (B3, B4, B5, B11)."""
    path = Path(path)
    if repo_root is not None:
        LP.refuse_if_tracked_path(path, repo_root)
    raw = wav_bytes(samples, check_length=True, check_rail=check_rail)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(raw)
    os.utime(path, (WAV_MTIME_UTC, WAV_MTIME_UTC))
    return path


def write_kit_zip(zip_path, clip_entries, *, repo_root=None, name_re=CLIP_NAME_RE):
    """Write a sitting kit zip (ZIP_STORED, fixed 1980-01-01 timestamps, sorted names, clips only, B3/B4/B5/B11/B12).
    `clip_entries`: iterable of (filename, wav_bytes_or_int16_samples).
    """
    zip_path = Path(zip_path)
    if repo_root is not None:
        LP.refuse_if_tracked_path(zip_path, repo_root)
    items = []
    seen = set()
    for name, payload in clip_entries:
        if not isinstance(name, str) or name_re.match(name) is None:
            raise LS.BuildCheckFailed('B12', {'what': 'invalid clip name in kit zip', 'name': name})
        if name in seen:
            raise LS.BuildCheckFailed('B12', {'what': 'duplicate clip name in kit zip', 'name': name})
        seen.add(name)
        data = wav_bytes(payload) if isinstance(payload, np.ndarray) else bytes(payload)
        _assert_canonical_header(data)
        pcm = np.frombuffer(data, dtype='<i2', offset=WAV_HEADER_BYTES)
        if has_rail(pcm):
            raise LS.BuildCheckFailed('B5', {'what': 'rail sample in zip clip payload', 'name': name})
        items.append((name, data))
    if not items or (len(items) % 2) != 0:
        raise LS.BuildCheckFailed('B12', {'what': 'kit zip must contain a positive even number of clips',
                                          'count': len(items)})
    items.sort(key=lambda kv: kv[0])
    hdr0 = items[0][1][:WAV_HEADER_BYTES]
    for name, data in items[1:]:
        if data[:WAV_HEADER_BYTES] != hdr0:
            raise LS.BuildCheckFailed('B4', {'what': 'WAV header mismatch across kit entries', 'name': name})
    zip_path.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(zip_path, 'w', compression=zipfile.ZIP_STORED) as zf:
        for name, data in items:
            zi = zipfile.ZipInfo(name, date_time=ZIP_DATE_TIME)
            zi.compress_type = zipfile.ZIP_STORED
            zi.external_attr = 0o644 << 16
            zf.writestr(zi, data)
    return zip_path


def check_kit_zip(zip_path, *, expected_names=None, name_re=CLIP_NAME_RE):
    """Independently verify B3, B4, B5 and B12 on a built kit zip and return summary metrics."""
    zip_path = Path(zip_path)
    entries = []
    crcs = set()
    hdr0 = None
    with zipfile.ZipFile(zip_path, 'r') as zf:
        infos = zf.infolist()
        names = [i.filename for i in infos]
        if names != sorted(names):
            raise LS.BuildCheckFailed('B12', {'what': 'kit zip entries not sorted by name', 'names': names})
        for info in infos:
            if name_re.match(info.filename) is None:
                raise LS.BuildCheckFailed('B12', {'what': 'unexpected entry in kit zip', 'name': info.filename})
            if info.compress_type != zipfile.ZIP_STORED or info.compress_size != WAV_TOTAL_BYTES:
                raise LS.BuildCheckFailed('B12', {'what': 'kit zip entry not stored/sized cleanly', 'name': info.filename})
            if info.date_time != ZIP_DATE_TIME:
                raise LS.BuildCheckFailed('B12', {'what': 'kit zip entry has non-fixed timestamp',
                                                  'name': info.filename, 'date_time': info.date_time})
            data = zf.read(info.filename)
            _assert_canonical_header(data)
            if hdr0 is None:
                hdr0 = data[:WAV_HEADER_BYTES]
            elif data[:WAV_HEADER_BYTES] != hdr0:
                raise LS.BuildCheckFailed('B4', {'what': 'WAV header differs inside zip', 'name': info.filename})
            pcm = np.frombuffer(data, dtype='<i2', offset=WAV_HEADER_BYTES)
            if has_rail(pcm):
                raise LS.BuildCheckFailed('B5', {'what': 'rail sample in kit zip WAV', 'name': info.filename})
            entries.append((info.filename, info.file_size, info.compress_size, info.compress_type))
            crcs.add(info.CRC)
        if expected_names is not None and names != sorted(expected_names):
            raise LS.BuildCheckFailed('B12', {'what': 'kit zip entries differ from expected',
                                              'got': names, 'expected': sorted(expected_names)})
    return {
        'entries': entries,
        'header_equal': True,
        'distinct_crcs': len(crcs),
        'sha256': contract.sha256_file(zip_path),
    }
