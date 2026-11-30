"""Python API for hq_pulse_probe: EVS HQ low-rate MDCT (LR-MDCT) pulse spectra.

The probe (src/hq_pulse_probe.c, built by build.py) is the 3GPP EVS float
reference decoder (TS 26.443) with read-only hooks in copies of
lib_dec/hq_lr_dec.c and lib_dec/tcq_core_dec.c (hq_probe.diff).  For every frame
that goes through hq_lr_dec() it reports the integer spectrum inp_vector[0..639]
right before mdct_spectrum_denorm() ("pulses"; the handoff's inp_vector), the same
vector before the LSB-TCQ restore ("pulses_raw"), the log2 band energies, the
TCQ band layout / decode order and the bit positions of every stage.

Frames are 264-bit EVS 13.2 kbps frames (..., 33) uint8 (mode byte + 32 payload
bytes, MSB first).  Bit b of a frame is frame byte b >> 3; payload byte p is frame
byte p + 1 = bits 8 + 8p .. 15 + 8p (masked byte j = payload byte 3j: bits 8+24j..).

    from pulse import PulseProbe, ProbePool, pulse_matrix
    with PulseProbe() as pp:
        rec, pcm = pp.stream(frames, good)      # exact stateful decode + PCM
        rec = pp.light(frames)                  # each frame from reset (fast, no PCM)
        rec = pp.light(frames, chain=True)      # contiguous stream; == stream pulses
    P, ok = pulse_matrix(rec)                   # (n, 640) int16, (n,) bool

History: a frame's pulses depend on decoder history only through
st->prev_hqswb_clas and st->prev_SWB_peak_pos[4] (HQ_NORMAL spectral-peak band
shortening of the last 4 bands).  LIGHT takes them as an optional per-frame
context `ctx` (n, 5) int16 = (prev_hqswb_clas, peak0..peak3); see README.md.
"""
from dataclasses import dataclass
from pathlib import Path
import struct
import subprocess
import threading

import numpy as np

HERE = Path(__file__).resolve().parent
DEFAULT_BINARY = HERE/'hq_pulse_probe'

FRAME_BITS = 264
FRAME_BYTES = 33
NBIN = 640
NB = 32
KEYED = np.arange(0, 32, 3)          # payload byte of mask index j
PROTOCOL_VERSION = 1
CMD_INIT, CMD_STREAM, CMD_LIGHT, CMD_RESET, CMD_QUIT = 1, 2, 3, 4, 5

KIND_NONE, KIND_PULSES, KIND_HQ_NO_PULSES, KIND_OTHER = 0, 1, 2, 3
FLAG_LIGHT, FLAG_CTX, FLAG_PEEK_SKIP, FLAG_CLIPPED, FLAG_PEEK_MISMATCH, FLAG_STOPPED = 1, 2, 4, 8, 16, 32
HQ_NORMAL, HQ_TRANSIENT, HQ_HARMONIC = 0, 1, 2
HQ_CORE = 3
#: pristine (post-init / reset) context: prev_hqswb_clas = HQ_NORMAL, no peaks
RESET_CTX = np.zeros(5, np.int16)
#: the handoff's four probe suffixes (bytes assigned in order to unknown positions)
PROBE_SUFFIXES = tuple(bytes.fromhex(h) for h in ('00000000', 'ffffffff', '55aa55aa', 'aa55aa55'))

_I = '<i2'
#: one record per frame; field meanings in src/hq_pulse_probe.c (struct probe_rec)
REC_DTYPE = np.dtype([
    ('kind', _I), ('stage', _I), ('bfi_in', _I), ('bfi_out', _I), ('ber_detect', _I), ('ber_hq', _I),
    ('codec_mode', _I), ('core', _I), ('coder_type', _I), ('bwidth', _I), ('hq_core_type', _I),
    ('nbits', _I), ('next_bit_pos', _I), ('clip_count', _I), ('last_core_out', _I), ('flags', _I),
    ('hqswb_clas', _I), ('is_transient', _I), ('bands', _I), ('num_bits', _I), ('inner_frame', _I),
    ('flag_spt', _I), ('spt_shortened', _I),
    ('bit_hq_start', _I), ('bit_env_start', _I), ('bit_env_end', _I), ('bit_tcq_start', _I),
    ('tcq_bits', _I), ('bit_tcq_block_end', _I), ('ar_loaded_raw', _I), ('ar_loaded', _I),
    ('bit_ar_end', _I), ('bit_hq_end', _I),
    ('prev_clas_in', _I), ('prev_peak_in', _I, 4), ('prev_clas_out', _I), ('prev_peak_out', _I, 4),
    ('nz', _I), ('nz_raw', _I), ('pad0', _I),
    ('ebits', '<f4'), ('Rk_fx', '<i4', NB), ('band_energy', '<f4', NB),
    ('band_start', _I, NB), ('band_end', _I, NB), ('band_width', _I, NB), ('npulses', _I, NB),
    ('k_sort', _I, NB), ('band_ar_loaded', _I, NB), ('p2a_flags', _I, NB),
    ('pulses', _I, NBIN), ('pulses_raw', _I, NBIN)])
assert REC_DTYPE.itemsize == 3360


class ProbeError(RuntimeError):
    """The probe process reported an error or went away."""


# --------------------------------------------------------------------------
# wire format
# --------------------------------------------------------------------------

def _frames_and_flags(frames, good):
    frames = np.ascontiguousarray(frames, np.uint8)
    if frames.shape[-1] != FRAME_BYTES:
        raise ValueError('frames must be (..., 33) uint8 (264-bit EVS frames)')
    lead = frames.shape[:-1]
    good = np.ones(lead, bool) if good is None else np.broadcast_to(np.asarray(good, bool), lead)
    return frames.reshape(-1, FRAME_BYTES), np.ascontiguousarray(good).reshape(-1), lead


def encode_frames(flat, ok):
    """Wire records: good -> G.192 0x6B21 / 264 bits, erased -> 0x6B20 / 0 bits."""
    rec = np.zeros((len(flat), 4 + FRAME_BYTES), np.uint8)
    rec[:, 0] = ~ok
    rec[ok, 2] = FRAME_BITS & 0xff
    rec[ok, 3] = FRAME_BITS >> 8
    rec[:, 4:] = flat
    keep = np.ones(rec.shape, bool)
    keep[~ok, 4:] = False
    return rec[keep].tobytes()


def _ctx_array(ctx, n):
    c = np.ascontiguousarray(np.broadcast_to(np.asarray(ctx, np.int16), (n, 5)) if np.ndim(ctx) < 2
                             else np.asarray(ctx, np.int16).reshape(n, 5))
    return c


# --------------------------------------------------------------------------
# the probe process
# --------------------------------------------------------------------------

class PulseProbe:
    """One hq_pulse_probe process: a STREAM decoder state plus a LIGHT scratch state.

    rate             output sampling rate for STREAM PCM (8000/16000/32000/48000).
                     Pulses do not depend on it (checked in the README).
    first_good_bits  length of the stream's first good frame (io_ini_dec probe; 264)
    """

    def __init__(self, rate=48000, binary=None, first_good_bits=FRAME_BITS, quiet=True):
        self.binary = Path(binary) if binary else DEFAULT_BINARY
        if not self.binary.exists():
            raise FileNotFoundError('%s not built; run python3 %s' % (self.binary, HERE/'build.py'))
        self._proc = subprocess.Popen([str(self.binary)], stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                      stderr=subprocess.DEVNULL if quiet else None)
        self.first_good_bits = first_good_bits
        self.rate = rate
        self.init(rate)

    # -- transport ----------------------------------------------------------
    def _call(self, cmd, payload=b''):
        if self._proc is None:
            raise ProbeError('probe closed')
        try:
            self._proc.stdin.write(struct.pack('<II', cmd, len(payload)))
            self._proc.stdin.write(payload)
            self._proc.stdin.flush()
        except BrokenPipeError as e:
            raise ProbeError('probe process exited') from e
        status, length = struct.unpack('<II', self._read(8))
        body = self._read(length)
        if status:
            raise ProbeError(bytes(body).decode('utf-8', 'replace'))
        return body

    def _read(self, n):
        buf = bytearray(n)
        view, got = memoryview(buf), 0
        while got < n:
            k = self._proc.stdout.readinto(view[got:])
            if not k:
                raise ProbeError('probe process exited')
            got += k
        return buf

    # -- commands -----------------------------------------------------------
    def init(self, rate=None):
        """(Re)create both decoder states at `rate`."""
        rate = int(rate or self.rate)
        body = self._call(CMD_INIT, struct.pack('<II', rate, self.first_good_bits))
        (version, self.rate, self.output_frame, self.dec_delay, rec_size, self.state_bytes,
         off_ebits, off_pulses) = struct.unpack('<8I', body[:32])
        if (version != PROTOCOL_VERSION or rec_size != REC_DTYPE.itemsize
                or off_ebits != REC_DTYPE.fields['ebits'][1] or off_pulses != REC_DTYPE.fields['pulses'][1]):
            raise ProbeError('record layout mismatch (version %d, size %d)' % (version, rec_size))
        return self

    def reset_stream(self):
        """Fresh STREAM state (as after INIT); the LIGHT state is unaffected."""
        self._call(CMD_RESET)

    def stream(self, frames, good=None, pcm=True):
        """Decode and COMMIT frames (n, 33) on the STREAM state, exactly like
        'EVS_dec -q -no_delay_cmp'.  Returns (rec (n,) REC_DTYPE, pcm (n, L) int16 or None)."""
        flat, ok, _ = _frames_and_flags(frames, good)
        payload = struct.pack('<II', len(flat), 0 if pcm else 1) + encode_frames(flat, ok)
        body = self._call(CMD_STREAM, payload)
        n, L = struct.unpack('<II', body[:8])
        out = np.frombuffer(body, '<i2', n*L, 8).reshape(n, L) if L else None
        rec = np.frombuffer(body, REC_DTYPE, n, 8 + 2*n*L)
        return rec, out

    def light(self, frames, good=None, ctx=None, chain=False, noskip=False, stop_at_pulses=False):
        """Decode every frame (..., 33) from the pristine post-INIT state (no PCM).

        ctx    None (reset context), (5,) for all frames, or (..., 5) per frame:
               (prev_hqswb_clas, prev_SWB_peak_pos[0..3]) applied before decoding.
        chain  treat the frames as ONE contiguous stream: frame i uses the context
               left by frame i-1 (ctx, if given, is the initial (5,) context).
               Reproduces STREAM pulses (README: validation).
        noskip run evs_dec() also on frames the LR-MDCT pre-check rejects (testing).
        stop_at_pulses  leave hq_lr_dec() right after the pulses are captured (~10%
               faster; skips fine gains / noise filling / BWE, so prev_*_out,
               bit_hq_end and BER flags of those later stages are not available;
               not allowed with chain).
        Returns rec with shape frames.shape[:-1]."""
        flat, ok, lead = _frames_and_flags(frames, good)
        n = len(flat)
        if chain and stop_at_pulses:
            raise ValueError('chain needs the full hq_lr_dec() (prev_SWB_peak_pos update)')
        flags = (2 if noskip else 0) | (4 if chain else 0) | (8 if stop_at_pulses else 0)
        ctx_bytes = b''
        if ctx is not None:
            flags |= 1
            ctx_bytes = (np.asarray(ctx, np.int16).reshape(5) if chain else _ctx_array(ctx, n)).tobytes()
        payload = struct.pack('<II', n, flags) + ctx_bytes + encode_frames(flat, ok)
        body = self._call(CMD_LIGHT, payload)
        (m,) = struct.unpack('<I', body[:4])
        assert m == n
        return np.frombuffer(body, REC_DTYPE, n, 4).reshape(lead)

    def close(self):
        if self._proc is None:
            return
        try:
            self._call(CMD_QUIT)
        except (ProbeError, OSError):
            pass
        for s in (self._proc.stdin, self._proc.stdout):
            try:
                s.close()
            except OSError:
                pass
        try:
            self._proc.wait(timeout=10)
        except subprocess.TimeoutExpired:
            self._proc.kill()
            self._proc.wait()
        self._proc = None

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        self.close()

    def __del__(self):
        try:
            self.close()
        except Exception:
            pass


class ProbePool:
    """`procs` PulseProbe processes (default 2, the project's CPU budget); light()
    splits independent frames across them (chain=False only)."""

    def __init__(self, procs=2, **kw):
        self.probes = [PulseProbe(**kw) for _ in range(procs)]

    def light(self, frames, good=None, ctx=None, noskip=False, stop_at_pulses=False, chunk=4096):
        flat, ok, lead = _frames_and_flags(frames, good)
        n = len(flat)
        cflat = None if ctx is None else _ctx_array(ctx, n)
        bounds = list(range(0, n, chunk)) + [n]
        jobs = list(zip(bounds[:-1], bounds[1:]))
        out = np.zeros(n, REC_DTYPE)
        errors = []
        lock = threading.Lock()

        def worker(pp):
            while True:
                with lock:
                    if not jobs:
                        return
                    a, b = jobs.pop(0)
                try:
                    out[a:b] = pp.light(flat[a:b], ok[a:b], None if cflat is None else cflat[a:b],
                                        noskip=noskip, stop_at_pulses=stop_at_pulses)
                except Exception as e:      # pragma: no cover
                    errors.append(e)
                    return

        threads = [threading.Thread(target=worker, args=(pp,)) for pp in self.probes]
        for t in threads:
            t.start()
        for t in threads:
            t.join()
        if errors:
            raise errors[0]
        return out.reshape(lead)

    def close(self):
        for pp in self.probes:
            pp.close()

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        self.close()


# --------------------------------------------------------------------------
# record helpers
# --------------------------------------------------------------------------

def pulse_matrix(rec, raw=False):
    """(P (..., 640) int16, valid (...) bool): pulses (or pulses_raw) of frames whose
    hq_lr_dec() reached the TCQ output (kind 1); zeros elsewhere."""
    rec = np.asarray(rec)
    valid = rec['kind'] == KIND_PULSES
    P = np.where(valid[..., None], rec['pulses_raw' if raw else 'pulses'], 0).astype(np.int16)
    return P, valid


def band_energies(rec):
    """(..., 32) float32 log2 band energies, NaN beyond rec['bands'] or when not decoded."""
    rec = np.asarray(rec)
    e = rec['band_energy'].astype(np.float32).copy()
    have = rec['stage'] >= 3
    idx = np.arange(NB)
    e[~(have[..., None] & (idx < rec['bands'][..., None]))] = np.nan
    return e


def band_horizon(rec):
    """(..., 32) int: exclusive absolute frame-bit index h such that the RAW TCQ pulses
    (pulses_raw) of band b are a function of frame bits [0, h) only: the arithmetic decoder
    had pulled exactly bits [bit_tcq_start, h) (incl. its 16-bit look-ahead window) when
    band b was finished; positions past the TCQ block are zero padding and are clipped to
    bit_tcq_block_end.  Bands with no bit allocation (Rk_fx <= 0: pulses always 0) get
    h = bit_tcq_start.  -1 where the frame did not reach the TCQ band loop.
    The FINAL pulses may additionally change by +-1 on up to 20 nonzero bins through the
    LSB-TCQ path decoded at the very end of the TCQ block (RestoreTCQdec)."""
    rec = np.asarray(rec)
    loaded = rec['band_ar_loaded'].astype(np.int32)
    start = rec['bit_tcq_start'].astype(np.int32)[..., None]
    end = rec['bit_tcq_block_end'].astype(np.int32)[..., None]
    h = np.minimum(start + loaded, end)
    h = np.where(rec['Rk_fx'] <= 0, start, h)
    nb = np.arange(NB) < rec['bands'][..., None]
    return np.where((loaded >= 0) & nb & (rec['stage'][..., None] >= 6), h, -1)


def bin_horizon(rec):
    """(..., 640) int: band_horizon() spread to the MDCT bins of each band
    (band_start..band_end as used by TCQ); -1 for bins outside decoded bands."""
    rec = np.asarray(rec)
    flat = rec.reshape(-1)
    hb = band_horizon(flat)
    out = np.full((len(flat), NBIN), -1, np.int32)
    for i, r in enumerate(flat):
        if r['stage'] < 6:
            continue
        for b in range(int(r['bands'])):
            s, e = int(r['band_start'][b]), int(r['band_end'][b])
            out[i, s:e + 1] = hb[i, b]
    return out.reshape(rec.shape + (NBIN,))


def determined_bins(rec, first_unknown_bit):
    """(..., 640) bool: bins whose RAW pulse is provably independent of every frame bit
    >= first_unknown_bit (band horizon <= first_unknown_bit).  For masked byte j the first
    bit is 8 + 24*j (j=7, payload byte 21: bit 176).  Exact, unlike the 4-suffix
    invariant_bins() heuristic (see README: target_analysis)."""
    h = bin_horizon(rec)
    return (h >= 0) & (h <= first_unknown_bit)


def _ctx_step(run, r):
    """Context after record r given the context `run` before it (see ctx_from_stream)."""
    run = np.array(run, np.int16, copy=True)
    if not r['flags'] & FLAG_LIGHT:
        # STREAM record: exact decoder state after the whole frame
        run[0] = r['prev_clas_out']
        run[1:] = r['prev_peak_out'] if r['last_core_out'] == HQ_CORE else 0
    elif r['kind'] in (KIND_PULSES, KIND_HQ_NO_PULSES):
        if r['flags'] & FLAG_STOPPED:
            raise ValueError('stop_at_pulses records carry no output context')
        run[0] = r['prev_clas_out']
        run[1:] = r['prev_peak_out']
    elif r['kind'] == KIND_OTHER:
        run[1:] = 0      # next HQ frame resets the peaks (core_switching_pre_dec: last core not HQ)
    # KIND_NONE (erased frame in LIGHT): unchanged
    return run


def ctx_from_stream(rec, initial=RESET_CTX):
    """LIGHT context (n, 5) reproducing a contiguous stream: row i = state left by frame
    i-1 of `rec` (STREAM or chained LIGHT records), with peaks zeroed when frame i-1 was
    a good frame of another core (core_switching_pre_dec() resets them when the
    previous core was not HQ).  Row 0 = `initial`."""
    rec = np.asarray(rec).reshape(-1)
    ctx = np.zeros((len(rec), 5), np.int16)
    run = np.asarray(initial, np.int16)
    for i, r in enumerate(rec):
        ctx[i] = run
        run = _ctx_step(run, r)
    return ctx


def ctx_after(rec, initial=RESET_CTX):
    """(5,) context left after the LAST record of `rec`: pass it as ctx with chain=True
    to continue the stream statelessly, e.g. candidate groups after a decoded history:
        h, _ = pp.stream(history, hgood); c0 = ctx_after(h)
        rec = pp.light(candidate_group, ctx=c0, chain=True)   # == STREAM pulses"""
    run = np.asarray(initial, np.int16)
    for r in np.asarray(rec).reshape(-1):
        run = _ctx_step(run, r)
    return run


# --------------------------------------------------------------------------
# spectral similarity helpers (the handoff's definitions)
# --------------------------------------------------------------------------

def smooth3(x, axis=-1):
    """3-point smoothing along `axis`: kernel [0.25, 0.5, 0.25]; edges [0.75, 0.25]
    (y[0] = 0.75 x[0] + 0.25 x[1], y[-1] = 0.75 x[-1] + 0.25 x[-2])."""
    x = np.moveaxis(np.asarray(x, np.float64), axis, -1)
    y = np.empty_like(x)
    if x.shape[-1] == 1:
        y[...] = x
    else:
        y[..., 1:-1] = 0.25*x[..., :-2] + 0.5*x[..., 1:-1] + 0.25*x[..., 2:]
        y[..., 0] = 0.75*x[..., 0] + 0.25*x[..., 1]
        y[..., -1] = 0.75*x[..., -1] + 0.25*x[..., -2]
    return np.moveaxis(y, -1, axis)


def cosine(a, b, axis=-1, eps=1e-12):
    """Cosine similarity along `axis` (0 where either vector is zero)."""
    a = np.asarray(a, np.float64)
    b = np.asarray(b, np.float64)
    num = (a*b).sum(axis)
    den = np.sqrt((a*a).sum(axis) * (b*b).sum(axis))
    return np.where(den > 0, num/np.maximum(den, eps), 0.0)


def mdct_cos(pa, pb, axis=-1):
    """The handoff's 'pure MDCT smooth3 cosine': cos(smooth3(|pa|), smooth3(|pb|))."""
    return cosine(smooth3(np.abs(pa), axis), smooth3(np.abs(pb), axis), axis)


def zscore(value, baseline):
    """(value - mean(baseline)) / std(baseline) (std with ddof=1)."""
    baseline = np.asarray(baseline, np.float64)
    return (value - baseline.mean()) / baseline.std(ddof=1)


# --------------------------------------------------------------------------
# masking helpers and the handoff's invariant-bin probe
# --------------------------------------------------------------------------

def plaintext(frames, mask, unknown=(), fill=None):
    """Plaintext frames (N, 33) from received masked frames (N, 33).

    mask     (11,) or (N, 11) mask bytes ks[11r + j] of each frame's role (role-3 j=10: 0)
    unknown  mask indices j whose byte is unknown: payload byte 3j is NOT unmasked but
             set to fill[t] (t = position in `unknown`), or left as received if fill is None
    """
    out = np.array(frames, np.uint8, copy=True)
    if out.ndim != 2 or out.shape[1] != FRAME_BYTES:
        raise ValueError('frames must be (N, 33)')
    mask = np.broadcast_to(np.asarray(mask, np.uint8), (len(out), 11))
    unknown = list(unknown)
    for j in range(11):
        if j not in unknown:
            out[:, 1 + KEYED[j]] ^= mask[:, j]
    if fill is not None:
        for t, j in enumerate(unknown):
            out[:, 1 + KEYED[j]] = fill[t]
    return out


def suffix_fill(pattern, count):
    """Bytes for `count` unknown positions from a 4-byte probe pattern, cycling."""
    pattern = bytes(pattern)
    return np.array([pattern[t % len(pattern)] for t in range(count)], np.uint8)


@dataclass
class Invariant:
    inv: np.ndarray       # (N, 640) bool: Q0 == Q1 == Q2 == Q3 (False where any probe invalid)
    Q0: np.ndarray        # (N, 640) int16 pulses with the first suffix (00000000)
    Q: np.ndarray         # (4, N, 640) int16 pulses for every suffix
    valid: np.ndarray     # (4, N) bool: kind == 1 for that suffix
    rec: np.ndarray       # (4, N) REC_DTYPE


def invariant_bins(probe, frames, mask, unknown, ctx=None, suffixes=PROBE_SUFFIXES, raw=False):
    """The handoff's invariant-bin probe.

    frames   (N, 33) received (masked) frames, e.g. one role's HQ frames
    mask     (11,) or (N, 11): mask bytes for every j NOT in `unknown` (known values or
             the candidate being scored); role 3 j=10 is clear -> 0
    unknown  ordered mask indices j (0..10) still unknown; their payload bytes 3j are set
             to the probe suffix bytes, assigned in order and cycling the 4-byte pattern
    ctx      LIGHT context (see PulseProbe.light); default: reset context
    probe    PulseProbe or ProbePool
    Returns Invariant(inv=(Q0==Q1)&(Q0==Q2)&(Q0==Q3) on rows where all four decodes
    reached the TCQ output, Q0, Q, valid, rec)."""
    frames = np.asarray(frames, np.uint8)
    N = len(frames)
    unknown = list(unknown)
    stack = np.stack([plaintext(frames, mask, unknown, suffix_fill(s, len(unknown))) for s in suffixes])
    ctx4 = None
    if ctx is not None:
        ctx4 = np.broadcast_to(_ctx_array(ctx, N), (len(suffixes), N, 5)).reshape(-1, 5)
    rec = probe.light(stack.reshape(-1, FRAME_BYTES), ctx=ctx4).reshape(len(suffixes), N)
    Q, valid = pulse_matrix(rec, raw=raw)
    allv = valid.all(0)
    inv = np.ones((N, NBIN), bool)
    for k in range(1, len(suffixes)):
        inv &= Q[0] == Q[k]
    inv &= allv[:, None]
    return Invariant(inv, Q[0], Q, valid, rec)
