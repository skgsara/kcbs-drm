"""Python API for tcx_probe: EVS 13.2 kbps SWB TCX20 bitstream layout and integer spectrum.

The probe (src/tcx_probe.c, built by build.py) is the 3GPP EVS float reference decoder
(TS 26.443) with read-only hooks in copies of lib_dec/dec_prm.c and
lib_dec/ACcontextMapping_dec.c (tcx_probe.diff).  For every TCX20 frame it reports the
frame-bit position of every dec_prm field, the arithmetic-coded block (start, end of the
arithmetic code, signs, residual-quantisation bits, escape LSBs read from the block end),
the coder's final state (for the termination check), and the decoded integer lines
x[0..nt) (before noise filling and gains) with, per line, the KCBS masked bytes the
line's magnitude can depend on (`dep`, bit j = masked byte j; see tcx_probe.c header).

Frames: (..., 33) uint8, mode byte + 32 payload bytes, MSB first.  Masked byte j is
payload byte 3j = frame bits 8+24j .. 15+24j (j = 0..10).

    from tcxprobe import TcxProbe, TcxPool
    with TcxProbe() as tp:
        rec, pcm = tp.stream(frames)          # exact stateful decode + PCM (== EVS_dec)
        rec = tp.light(frames)                # each frame from reset, stops after dec_prm
        rec = tp.light(frames, compact=320)   # header + x/dep/depm/xa2 for 320 lines only
"""
from pathlib import Path
import struct
import subprocess
import threading

import numpy as np

HERE = Path(__file__).resolve().parent
DEFAULT_BINARY = HERE/'tcx_probe'
FRAME_BITS, FRAME_BYTES = 264, 33
NL = 800
CMD_INIT, CMD_STREAM, CMD_LIGHT, CMD_RESET, CMD_QUIT = 1, 2, 3, 4, 5
KIND_NONE, KIND_SPEC, KIND_TCX_BER, KIND_OTHER = 0, 1, 2, 3
Q1, Q2, Q3 = 0x4000, 0x8000, 0xC000
MASK_START = 8 + 24*np.arange(11)        # first frame bit of masked byte j

# dec_prm hook points (marks[i] = st->next_bit_pos there) and values
MARKS = ['prm_enter', 'after_coder_type', 'after_last_core_bs', 'after_overlap', 'before_lpc', 'after_lpc',
         'before_gain', 'after_gain', 'after_nf', 'after_ltp', 'after_tns', 'before_ctx_hm', 'after_ctx_hm',
         'after_igf_level', 'after_igf_data', 'ac_start']
VALS = ['coder_type', 'last_core_bs', 'overlap_mode', 'gain_idx', 'nf_idx', 'ltp_on', 'ltp_lag_idx',
        'ltp_gain_idx', 'tns_bits', 'ctx_hm_flag', 'ctx_hm_idx', 'igf_all_zero', 'lg', 'lgFB', 'nbits_tcx']

_I, _U = '<i2', '<u2'
_HDR = [('kind', _I), ('stage', _I), ('bfi_in', _I), ('bfi_out', _I), ('ber_detect', _I), ('ber_prm', _I),
        ('codec_mode', _I), ('core', _I), ('bwidth', _I), ('nbits', _I), ('next_bit_pos', _I),
        ('clip_count', _I), ('last_core_out', _I), ('flags', _I),
        ('marks', _I, 16), ('vals', _I, 16),
        ('ac_start', _I), ('ac_nbits', _I), ('ac_nt', _I), ('ac_resq_max', _I), ('ac_ntup_bits', _I),
        ('ac_lastnz', _I), ('ac_hm', _I), ('ac_k_end', _I), ('ac_overflow', _I), ('ac_ber_code', _I),
        ('ac_ber_k', _I), ('ac_ber_dep', _U), ('ac_last_pos', _I), ('ac_end', _I),
        ('signs_start', _I), ('signs_end', _I), ('n_signs', _I), ('lsb_next', _I), ('n_lsbs', _I),
        ('resq_bits', _I), ('n_stored', _I), ('last_a', _I), ('last_b', _I), ('nz', _I),
        ('flow_dep', _U), ('ac_dep', _U), ('pad0', _I), ('pad1', _I),
        ('term_low', '<i4'), ('term_high', '<i4'), ('term_val', '<i4')]
HDR_DTYPE = np.dtype(_HDR)
REC_DTYPE = np.dtype(_HDR + [('x', _I, NL), ('dep', _U, NL), ('depm', _U, NL), ('xa2', _I, NL),
                             ('msbh', _I, NL), ('lsb0', _I, NL), ('lev', 'i1', NL)])
assert HDR_DTYPE.itemsize == 160 and REC_DTYPE.itemsize == 10560


def compact_dtype(nc):
    return np.dtype(_HDR + [('x', _I, nc), ('dep', _U, nc), ('depm', _U, nc), ('xa2', _I, nc)])


class ProbeError(RuntimeError):
    pass


def _flat(frames, good):
    frames = np.ascontiguousarray(frames, np.uint8)
    if frames.shape[-1] != FRAME_BYTES:
        raise ValueError('frames must be (..., 33) uint8')
    lead = frames.shape[:-1]
    good = np.ones(lead, bool) if good is None else np.broadcast_to(np.asarray(good, bool), lead)
    return frames.reshape(-1, FRAME_BYTES), np.ascontiguousarray(good).reshape(-1), lead


def encode_frames(flat, ok):
    rec = np.zeros((len(flat), 4 + FRAME_BYTES), np.uint8)
    rec[:, 0] = ~ok
    rec[ok, 2] = FRAME_BITS & 0xff
    rec[ok, 3] = FRAME_BITS >> 8
    rec[:, 4:] = flat
    keep = np.ones(rec.shape, bool)
    keep[~ok, 4:] = False
    return rec[keep].tobytes()


class TcxProbe:
    def __init__(self, rate=48000, binary=None, quiet=True):
        self.binary = Path(binary) if binary else DEFAULT_BINARY
        if not self.binary.exists():
            raise FileNotFoundError('%s not built; run python3 %s' % (self.binary, HERE/'build.py'))
        self._proc = subprocess.Popen([str(self.binary)], stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                      stderr=subprocess.DEVNULL if quiet else None)
        self.rate = rate
        self.init(rate)

    def _read(self, n):
        buf = bytearray(n)
        view, got = memoryview(buf), 0
        while got < n:
            k = self._proc.stdout.readinto(view[got:])
            if not k:
                raise ProbeError('probe process exited')
            got += k
        return buf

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

    def init(self, rate=None):
        rate = int(rate or self.rate)
        body = self._call(CMD_INIT, struct.pack('<II', rate, FRAME_BITS))
        version, self.rate, self.output_frame, rec_size, hdr_size, nl = struct.unpack('<6I', body[:24])
        if version != 1 or rec_size != REC_DTYPE.itemsize or hdr_size != HDR_DTYPE.itemsize or nl != NL:
            raise ProbeError('record layout mismatch (size %d / %d)' % (rec_size, hdr_size))
        return self

    def reset_stream(self):
        self._call(CMD_RESET)

    def stream(self, frames, good=None, pcm=True):
        flat, ok, _ = _flat(frames, good)
        body = self._call(CMD_STREAM, struct.pack('<II', len(flat), 0 if pcm else 1) + encode_frames(flat, ok))
        n, L = struct.unpack('<II', body[:8])
        out = np.frombuffer(body, '<i2', n*L, 8).reshape(n, L) if L else None
        return np.frombuffer(body, REC_DTYPE, n, 8 + 2*n*L), out

    def light(self, frames, good=None, compact=0):
        flat, ok, lead = _flat(frames, good)
        n = len(flat)
        flags = 8 if compact else 0
        body = self._call(CMD_LIGHT, struct.pack('<III', n, flags, int(compact)) + encode_frames(flat, ok))
        (m,) = struct.unpack('<I', body[:4])
        assert m == n
        dt = compact_dtype(compact) if compact else REC_DTYPE
        return np.frombuffer(body, dt, n, 4).reshape(lead)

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


class TcxPool:
    """`procs` TcxProbe processes (default 2: the CPU budget); light() splits frames."""

    def __init__(self, procs=2, **kw):
        self.probes = [TcxProbe(**kw) for _ in range(procs)]

    def light(self, frames, good=None, compact=0, chunk=4096):
        flat, ok, lead = _flat(frames, good)
        n = len(flat)
        bounds = list(range(0, n, chunk)) + [n]
        jobs = list(zip(bounds[:-1], bounds[1:]))
        out = np.zeros(n, compact_dtype(compact) if compact else REC_DTYPE)
        errors, lock = [], threading.Lock()

        def worker(tp):
            while True:
                with lock:
                    if not jobs:
                        return
                    a, b = jobs.pop(0)
                try:
                    out[a:b] = tp.light(flat[a:b], ok[a:b], compact=compact)
                except Exception as e:   # pragma: no cover
                    errors.append(e)
                    return

        threads = [threading.Thread(target=worker, args=(tp,)) for tp in self.probes]
        for t in threads:
            t.start()
        for t in threads:
            t.join()
        if errors:
            raise errors[0]
        return out.reshape(lead)

    def close(self):
        for tp in self.probes:
            tp.close()

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        self.close()


# --------------------------------------------------------------------------
# helpers
# --------------------------------------------------------------------------

def is_tcx20(frames):
    """Mode byte 0xFC-0xFF (13.2 kbps SWB TCX20)."""
    return (np.asarray(frames)[..., 0] & 0xFC) == 0xFC


def frame_bits(frames):
    return np.unpackbits(np.asarray(frames, np.uint8), axis=-1)


def canonical(rec, frames, strict=True):
    """Exact encoder-consistency checks of the TCX20 arithmetic-coded block (decoder side).

    Derived from lib_enc/ACcontextMapping_enc.c (ACcontextMapping_encode2_no_mem_s17_LC) and
    lib_enc/ari_enc.c (ari_done_encoding_14bits):
      term   the 14-bit coder ends with bit b = [low >= Q1] followed by (pending+1) copies of !b,
             so after the last coded tuple the decoder register must satisfy
             value >> 14 == (2 if b else 1)  (register bits 13..0 are the sign bits that follow,
             so, unlike HQ, there is no zero padding inside the register).
      lastnz without ctx-HM the encoder trims lastnz to the last non-zero 2-tuple, so the last
             decoded tuple is non-zero, unless the encoder ran out of bits (then lastnz = k
             and this can fail on genuine frames; measured).
      noovf  without ctx-HM the encoder truncates lastnz on overflow, so a genuine frame never
             makes the decoder take its overflow branch.
      fill   if the gap between the signs and the LSBs exceeds resQMaxBits (100), the encoder
             writes zero filler bits between the signs and the residual bits.
      Frames with ctx-HM AND decoder overflow are exempt from term (and from the HM zero-fill
      region [AC end, signs start)): the reference encoder's overflow branch leaves a1/b1 stale
      for the next peak/hole context update, so encoder and decoder may desynchronise there.
    The residual-quantisation bits themselves (up to 100) are free: every pattern decodes.
    Returns dict of bool arrays (rec.shape)."""
    rec = np.asarray(rec)
    bits = frame_bits(frames)
    ok_kind = (rec['kind'] == KIND_SPEC) & (rec['ber_prm'] == 0)
    low, val = rec['term_low'].astype(np.int64), rec['term_val'].astype(np.int64)
    # no stored tuple: initial state low=0 -> b=0, register = first 16 coded bits
    none = rec['n_stored'] == 0
    s0 = rec['ac_start'].astype(np.int64) + rec['ac_ntup_bits']
    if none.any():
        pos = np.clip(s0[..., None] + np.arange(16), 0, 263)
        v0 = (np.take_along_axis(bits.reshape(-1, 264), pos.reshape(-1, 16), 1)
              .reshape(pos.shape) * (1 << np.arange(15, -1, -1))).sum(-1)
        val = np.where(none, v0, val)
        low = np.where(none, 0, low)
    b = low >= Q1
    hm = rec['ac_hm'] != 0
    ovf = rec['ac_overflow'] != 0
    # ctx-HM + overflow: the reference encoder updates the next peak/hole context with the stale
    # MSBs of the dropped tuple (a1, b1 are not reset in its overflow branch), while the decoder
    # decodes a zero tuple there, so the two can desynchronise after the overflow point.  The
    # termination and zero-fill tests are therefore not applied to such frames (accepted).
    hmovf = (hm & ovf) if strict else np.zeros(hm.shape, bool)
    term = ((val >> 14) == np.where(b, 2, 1)) | hmovf
    last_nz = (rec['last_a'] != 0) | (rec['last_b'] != 0)
    lastnz_ok = hm | ovf | last_nz            # only defined without ctx-HM and without overflow
    noovf = hm | ~ovf
    p = np.arange(264)
    # zero fill after an HM overflow: [ac_end, signs_start)
    if strict:
        reg1 = np.zeros(rec.shape + (264,), bool)  # HM-overflow zero fill: not applied (see above)
    else:
        reg1 = ((p >= rec['ac_end'][..., None]) & (p < rec['signs_start'][..., None])
                & (hm & ovf)[..., None])
    # filler between signs and residual bits: positions lsb_next - k for k in [resq_bits, lsb_next+1-signs_end)
    gap = rec['lsb_next'].astype(np.int64) + 1 - rec['signs_end']
    hi = rec['lsb_next'].astype(np.int64) - rec['resq_bits']       # highest filler position (inclusive)
    reg2 = (p >= rec['signs_end'][..., None]) & (p <= hi[..., None]) & (gap > rec['resq_bits'])[..., None]
    fill = ~(((reg1 | reg2) & (bits == 1)).any(-1))
    ok = ok_kind & term & lastnz_ok & noovf & fill
    return dict(ok=ok, kind_ok=ok_kind, term=term, lastnz=lastnz_ok, noovf=noovf, fill=fill, hm=hm, ovf=ovf,
                gap=gap, filler=np.maximum(gap - rec['resq_bits'], 0))


def determined(rec, level, role3=False, approx=False):
    """Lines whose magnitude is fixed when masked bytes j < level are known and masked
    bytes j >= level are unknown (KCBS layout; role 3's j10 is clear, pass role3=True).
    approx=False: exact |x| determined (dep).  approx=True: MSB part determined (depm);
    use xa2/2 as the magnitude estimate on those lines.  Returns bool (..., nl)."""
    unknown = (0x7FF >> level) << level
    if role3:
        unknown &= 0x3FF
    d = np.asarray(rec['depm' if approx else 'dep']).astype(np.int32)
    return (d & unknown) == 0


def smooth3(x, axis=-1):
    x = np.moveaxis(np.asarray(x, np.float64), axis, -1)
    y = np.empty_like(x)
    y[..., 1:-1] = 0.25*x[..., :-2] + 0.5*x[..., 1:-1] + 0.25*x[..., 2:]
    y[..., 0] = 0.75*x[..., 0] + 0.25*x[..., 1]
    y[..., -1] = 0.75*x[..., -1] + 0.25*x[..., -2]
    return np.moveaxis(y, -1, axis)


def cosine(a, b, axis=-1):
    na = np.sqrt((a*a).sum(axis))
    nb = np.sqrt((b*b).sum(axis))
    num = (a*b).sum(axis)
    with np.errstate(invalid='ignore', divide='ignore'):
        c = num/(na*nb)
    return np.where((na > 0) & (nb > 0), c, 0.0)
