"""Python client for tcx_ea (make_ea.py): stream decoding with a per-frame erasure-aware control byte.

    from ea import EADecoder, ea_byte
    with EADecoder(32000) as d:
        pcm = d.decode(frames, good, ea)     # frames (N, 33) uint8, good (N,) bool, ea (N,) uint8 -> (N*640,) int16

ea_byte(k, role3=False, policy=0): EA on, masked bytes k..10 unknown (role 3: j10 known); policy 0 zero
unknown-sign lines, 1 random sign, 2 keep. 0 = EA off (plain decode, identical to the probe / EVS_dec
-no_delay_cmp). The decoder is reset before each decode() call.

At 13.2 kb/s the codec runs in MODE1, where a BER flag raised inside the TCX parse does not conceal the
frame. When a field before the spectrum (IGF, tuple count) lies in an unknown byte, the EA hook can
only flag the frame (record flag 128); decode() then runs a second pass with those frames marked bad,
so they are concealed (fallback='conceal', the default). The flag depends only on the frame's bits,
because the TCX20 parse has no decoder history, so the two passes agree on which frames are flagged.
"""
import struct
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[4]
EA_DIR = ROOT/'work/a3h/tcx20/ea'
sys.path.insert(0, str(EA_DIR))
import tcxprobe  # noqa: E402

FRAME_BYTES, FRAME_BITS = 33, 264


def ea_byte(k, role3=False, policy=0):
    return 0x80 | (int(k) & 0x0F) | (0x10 if role3 else 0) | ((int(policy) & 3) << 5)


def encode(frames, good, ea):
    n = len(frames)
    rec = np.zeros((n, 4 + FRAME_BYTES), np.uint8)
    rec[:, 0] = ~good
    rec[:, 1] = np.where(good, ea, 0)
    rec[good, 2] = FRAME_BITS & 0xff
    rec[good, 3] = FRAME_BITS >> 8
    rec[:, 4:] = frames
    keep = np.ones(rec.shape, bool)
    keep[~good, 4:] = False
    return rec[keep].tobytes()


class EADecoder(tcxprobe.TcxProbe):
    def __init__(self, rate=32000):
        super().__init__(rate, binary=EA_DIR/'tcx_ea')

    def decode(self, frames, good=None, ea=None, records=False, fallback='conceal'):
        frames = np.ascontiguousarray(frames, np.uint8)
        n = len(frames)
        good = np.ones(n, bool) if good is None else np.asarray(good, bool)
        ea = np.zeros(n, np.uint8) if ea is None else np.asarray(ea, np.uint8)
        if fallback == 'conceal' and (ea & 0x80).any():
            out = self._decode(frames, good, ea, True)
            bad = (out[1]['flags'] & 128) > 0
            if bad.any():
                out = self._decode(frames, good & ~bad, ea, True)
            return out if records else out[0]
        return self._decode(frames, good, ea, records)

    def _decode(self, frames, good, ea, records):
        n = len(frames)
        self.reset_stream()
        pcm, recs = [], []
        for s in range(0, n, 1500):
            sl = slice(s, min(n, s + 1500))
            body = self._call(tcxprobe.CMD_STREAM, struct.pack('<II', sl.stop - sl.start, 0)
                              + encode(frames[sl], good[sl], ea[sl]))
            m, L = struct.unpack('<II', body[:8])
            pcm.append(np.frombuffer(body, '<i2', m * L, 8).copy())
            if records:
                r = np.frombuffer(body, tcxprobe.REC_DTYPE, m, 8 + 2 * m * L)
                recs.append(np.array(r[list(tcxprobe.HDR_DTYPE.names)]))
        out = np.concatenate(pcm)
        return (out, np.concatenate(recs)) if records else out
